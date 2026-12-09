"""Console entry points for portable DYNAMIXEL administration."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .bus import BusLike, DynamixelBus, DynamixelError
from .operations import change_baud, change_id, inspect_health, scan_bus


DEFAULT_SCAN_BAUDS = (
    9_600,
    19_200,
    38_400,
    57_600,
    115_200,
    230_400,
    460_800,
    576_000,
    1_000_000,
    2_000_000,
    3_000_000,
    4_000_000,
    4_500_000,
)
DEFAULT_PORT_CANDIDATES = ("/dev/ttyACM0", "/dev/ttyUSB0")


def _parse_ids(text: str) -> tuple[int, ...]:
    try:
        ids = tuple(int(value.strip()) for value in text.split(","))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"ids must be comma-separated integers: {text}"
        ) from exc
    if not ids or any(not 0 <= value <= 252 for value in ids):
        raise argparse.ArgumentTypeError("ids must be in 0..252")
    if len(set(ids)) != len(ids):
        raise argparse.ArgumentTypeError("ids must be unique")
    return ids


def _parse_bauds(text: str) -> tuple[int, ...]:
    try:
        bauds = tuple(int(value.strip()) for value in text.split(","))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"bauds must be comma-separated integers: {text}"
        ) from exc
    if not bauds or any(value <= 0 for value in bauds):
        raise argparse.ArgumentTypeError("bauds must be positive")
    return bauds


def _resolve_port(port: str) -> str:
    if port and port != "auto":
        if not Path(port).exists():
            raise DynamixelError(
                f"port does not exist: {port}; checked explicit path only"
            )
        return port

    by_id_dir = Path("/dev/serial/by-id")
    if by_id_dir.exists():
        for path in sorted(by_id_dir.iterdir()):
            if path.exists():
                return str(path)
    for candidate in DEFAULT_PORT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    raise DynamixelError(
        "no serial port found; checked /dev/serial/by-id, /dev/ttyACM0, "
        "and /dev/ttyUSB0"
    )


def _run_scan(bus: BusLike, bauds: Sequence[int]) -> int:
    result = scan_bus(bus, bauds)
    for failure in result.failures:
        print(
            f"scan_error baud={failure.baud} message={failure.message}",
            file=sys.stderr,
        )
    for motor in result.motors:
        firmware = "unknown" if motor.firmware is None else motor.firmware
        print(
            f"baud={motor.baud} id={motor.dxl_id} model={motor.model} "
            f"firmware={firmware}"
        )
    return 0 if result.motors else 1


def _run_health(bus: BusLike, baud: int, ids: Sequence[int]) -> int:
    try:
        reports = inspect_health(bus, baud, ids)
    except DynamixelError as exc:
        print(f"health_error message={exc}", file=sys.stderr)
        return 1
    for report in reports:
        errors = ",".join(report.errors) if report.errors else "none"
        identity = report.identity
        print(
            f"baud={identity.baud} id={identity.dxl_id} "
            f"model={identity.model} "
            f"voltage_v={report.input_voltage_v:.1f} "
            f"temperature_c={report.temperature_c} "
            f"hardware_status=0x{report.hardware_status:02x} "
            f"errors={errors} shutdown=0x{report.shutdown_mask:02x}"
        )
    return 0


def _run_set_id(
    bus: BusLike,
    baud: int,
    old_id: int,
    new_id: int,
) -> int:
    try:
        changed = change_id(bus, baud, old_id, new_id)
    except DynamixelError as exc:
        print(f"set_id_error message={exc}", file=sys.stderr)
        return 1
    print(
        f"changed old_id={old_id} new_id={changed.dxl_id} "
        f"baud={changed.baud} model={changed.model}"
    )
    return 0


def _run_set_baud(
    bus: BusLike,
    old_baud: int,
    new_baud: int,
    ids: Sequence[int],
) -> int:
    try:
        changed = change_baud(bus, old_baud, new_baud, ids)
    except DynamixelError as exc:
        print(f"set_baud_error message={exc}", file=sys.stderr)
        return 1
    for motor in changed:
        print(
            f"changed id={motor.dxl_id} old_baud={old_baud} "
            f"new_baud={motor.baud} model={motor.model}"
        )
    return 0


def _common_parser(description: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--port",
        default="auto",
        help="serial port path, or 'auto' for /dev/serial/by-id, ttyACM0, ttyUSB0",
    )
    parser.add_argument("--protocol", type=float, default=2.0)
    return parser


def scan_main(argv: Sequence[str] | None = None) -> int:
    parser = _common_parser("Scan DYNAMIXEL motors across baud rates")
    parser.add_argument(
        "--bauds",
        type=_parse_bauds,
        default=DEFAULT_SCAN_BAUDS,
        help="comma-separated baud rates",
    )
    args = parser.parse_args(argv)
    try:
        with DynamixelBus(_resolve_port(args.port), args.protocol) as bus:
            return _run_scan(bus, args.bauds)
    except DynamixelError as exc:
        print(f"scan_error message={exc}", file=sys.stderr)
        return 1


def health_main(argv: Sequence[str] | None = None) -> int:
    parser = _common_parser("Read DYNAMIXEL hardware health")
    parser.add_argument("--baud", type=int, required=True)
    parser.add_argument("--ids", type=_parse_ids, required=True)
    args = parser.parse_args(argv)
    try:
        with DynamixelBus(_resolve_port(args.port), args.protocol) as bus:
            return _run_health(bus, args.baud, args.ids)
    except DynamixelError as exc:
        print(f"health_error message={exc}", file=sys.stderr)
        return 1


def set_id_main(argv: Sequence[str] | None = None) -> int:
    parser = _common_parser("Safely change one DYNAMIXEL ID")
    parser.add_argument("--baud", type=int, required=True)
    parser.add_argument("--old-id", type=int, required=True)
    parser.add_argument("--new-id", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        with DynamixelBus(_resolve_port(args.port), args.protocol) as bus:
            return _run_set_id(bus, args.baud, args.old_id, args.new_id)
    except DynamixelError as exc:
        print(f"set_id_error message={exc}", file=sys.stderr)
        return 1


def set_baud_main(argv: Sequence[str] | None = None) -> int:
    parser = _common_parser("Safely change DYNAMIXEL baud rates")
    parser.add_argument("--old-baud", type=int, required=True)
    parser.add_argument("--new-baud", type=int, required=True)
    parser.add_argument("--ids", type=_parse_ids, required=True)
    args = parser.parse_args(argv)
    try:
        with DynamixelBus(_resolve_port(args.port), args.protocol) as bus:
            return _run_set_baud(
                bus,
                args.old_baud,
                args.new_baud,
                args.ids,
            )
    except DynamixelError as exc:
        print(f"set_baud_error message={exc}", file=sys.stderr)
        return 1
