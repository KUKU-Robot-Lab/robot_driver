"""Pure data models and X-series control-table constants."""

from __future__ import annotations

from dataclasses import dataclass


BAUD_TO_VALUE = {
    9_600: 0,
    57_600: 1,
    115_200: 2,
    1_000_000: 3,
    2_000_000: 4,
    3_000_000: 5,
    4_000_000: 6,
}
VALUE_TO_BAUD = {value: baud for baud, value in BAUD_TO_VALUE.items()}

HARDWARE_ERROR_BITS = {
    0x01: "input_voltage",
    0x04: "overheating",
    0x08: "motor_encoder",
    0x10: "electrical_shock",
    0x20: "overload",
}

ADDR_ID = 7
ADDR_BAUD_RATE = 8
ADDR_SHUTDOWN = 63
ADDR_TORQUE_ENABLE = 64
ADDR_HARDWARE_ERROR_STATUS = 70
ADDR_PRESENT_INPUT_VOLTAGE = 144
ADDR_PRESENT_TEMPERATURE = 146

MODEL_XC330_M288_T = 1240


def decode_hardware_errors(status: int) -> tuple[str, ...]:
    """Decode every set hardware-status bit without discarding unknown bits."""
    if not 0 <= status <= 0xFF:
        raise ValueError(f"hardware status must be one byte: {status}")
    return tuple(
        HARDWARE_ERROR_BITS.get(bit, f"unknown_0x{bit:02x}")
        for bit in (1 << index for index in range(8))
        if status & bit
    )


@dataclass(frozen=True)
class MotorIdentity:
    baud: int
    dxl_id: int
    model: int
    firmware: int | None = None


@dataclass(frozen=True)
class HealthReport:
    identity: MotorIdentity
    hardware_status: int
    errors: tuple[str, ...]
    input_voltage_v: float
    temperature_c: int
    shutdown_mask: int


@dataclass(frozen=True)
class ScanFailure:
    baud: int
    message: str


@dataclass(frozen=True)
class BaudScanResult:
    motors: tuple[MotorIdentity, ...]
    failures: tuple[ScanFailure, ...]
