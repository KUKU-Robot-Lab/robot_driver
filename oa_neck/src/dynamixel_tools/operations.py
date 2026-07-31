"""Hardware-independent DYNAMIXEL administration workflows."""

from __future__ import annotations

from collections.abc import Iterable

from .bus import BusLike, CommunicationError, DynamixelError
from .models import (
    ADDR_BAUD_RATE,
    ADDR_HARDWARE_ERROR_STATUS,
    ADDR_ID,
    ADDR_PRESENT_INPUT_VOLTAGE,
    ADDR_PRESENT_TEMPERATURE,
    ADDR_SHUTDOWN,
    ADDR_TORQUE_ENABLE,
    BAUD_TO_VALUE,
    BaudScanResult,
    HealthReport,
    MotorIdentity,
    ScanFailure,
    decode_hardware_errors,
)


class ValidationError(DynamixelError):
    """User configuration is invalid before hardware is touched."""


class HardwareAlertError(DynamixelError):
    """A motor reports a hardware condition that blocks EEPROM writes."""


class VerificationError(DynamixelError):
    """A configuration write did not read back as requested."""


def _validate_id(dxl_id: int, label: str = "id") -> None:
    if not 0 <= dxl_id <= 252:
        raise ValidationError(f"{label} must be in 0..252: {dxl_id}")


def _unique_ids(ids: Iterable[int]) -> tuple[int, ...]:
    result = tuple(ids)
    if not result:
        raise ValidationError("at least one motor id is required")
    for dxl_id in result:
        _validate_id(dxl_id)
    if len(set(result)) != len(result):
        raise ValidationError(f"motor ids must be unique: {result}")
    return result


def _require_healthy(bus: BusLike, dxl_id: int) -> None:
    status = bus.read1(
        dxl_id,
        ADDR_HARDWARE_ERROR_STATUS,
        allow_alert=True,
    )
    errors = decode_hardware_errors(status)
    if errors:
        raise HardwareAlertError(
            f"id={dxl_id} hardware alert: {', '.join(errors)}"
        )


def scan_bus(bus: BusLike, bauds: Iterable[int]) -> BaudScanResult:
    motors: list[MotorIdentity] = []
    failures: list[ScanFailure] = []
    for baud in bauds:
        try:
            bus.set_baud(baud)
            found = bus.broadcast_ping()
        except (DynamixelError, ValueError) as exc:
            failures.append(ScanFailure(baud=baud, message=str(exc)))
            continue
        motors.extend(
            MotorIdentity(
                baud=baud,
                dxl_id=dxl_id,
                model=model,
                firmware=firmware,
            )
            for dxl_id, (model, firmware) in sorted(found.items())
        )
    return BaudScanResult(motors=tuple(motors), failures=tuple(failures))


def inspect_health(
    bus: BusLike, baud: int, ids: Iterable[int]
) -> tuple[HealthReport, ...]:
    target_ids = _unique_ids(ids)
    bus.set_baud(baud)
    reports: list[HealthReport] = []
    for dxl_id in target_ids:
        identity = bus.ping(dxl_id)
        status = bus.read1(
            dxl_id,
            ADDR_HARDWARE_ERROR_STATUS,
            allow_alert=True,
        )
        voltage_raw = bus.read2(
            dxl_id,
            ADDR_PRESENT_INPUT_VOLTAGE,
            allow_alert=True,
        )
        temperature = bus.read1(
            dxl_id,
            ADDR_PRESENT_TEMPERATURE,
            allow_alert=True,
        )
        shutdown = bus.read1(
            dxl_id,
            ADDR_SHUTDOWN,
            allow_alert=True,
        )
        reports.append(
            HealthReport(
                identity=identity,
                hardware_status=status,
                errors=decode_hardware_errors(status),
                input_voltage_v=voltage_raw / 10.0,
                temperature_c=temperature,
                shutdown_mask=shutdown,
            )
        )
    return tuple(reports)


def change_id(
    bus: BusLike,
    baud: int,
    old_id: int,
    new_id: int,
) -> MotorIdentity:
    _validate_id(old_id, "old id")
    _validate_id(new_id, "new id")
    if old_id == new_id:
        raise ValidationError("old id and new id must differ")

    bus.set_baud(baud)
    bus.ping(old_id)
    _require_healthy(bus, old_id)
    try:
        bus.ping(new_id)
    except CommunicationError:
        pass
    else:
        raise ValidationError(f"new id is already in use: {new_id}")

    bus.write1(old_id, ADDR_TORQUE_ENABLE, 0)
    bus.write1(old_id, ADDR_ID, new_id)
    identity = bus.ping(new_id)
    if bus.read1(new_id, ADDR_ID) != new_id:
        raise VerificationError(f"id read-back failed: expected {new_id}")
    return identity


def change_baud(
    bus: BusLike,
    old_baud: int,
    new_baud: int,
    ids: Iterable[int],
) -> tuple[MotorIdentity, ...]:
    target_ids = _unique_ids(ids)
    if old_baud == new_baud:
        raise ValidationError("old baud and new baud must differ")
    if new_baud not in BAUD_TO_VALUE:
        raise ValidationError(f"unsupported DYNAMIXEL baud: {new_baud}")

    bus.set_baud(old_baud)
    for dxl_id in target_ids:
        bus.ping(dxl_id)
        _require_healthy(bus, dxl_id)

    for dxl_id in target_ids:
        bus.write1(dxl_id, ADDR_TORQUE_ENABLE, 0)
        bus.write1(dxl_id, ADDR_BAUD_RATE, BAUD_TO_VALUE[new_baud])

    bus.set_baud(new_baud)
    changed: list[MotorIdentity] = []
    for dxl_id in target_ids:
        identity = bus.ping(dxl_id)
        value = bus.read1(dxl_id, ADDR_BAUD_RATE)
        if value != BAUD_TO_VALUE[new_baud]:
            raise VerificationError(
                f"baud read-back failed for id={dxl_id}: "
                f"expected value={BAUD_TO_VALUE[new_baud]}, got={value}"
            )
        changed.append(identity)
    return tuple(changed)
