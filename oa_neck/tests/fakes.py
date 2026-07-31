from __future__ import annotations

from dataclasses import dataclass

from dynamixel_tools.bus import CommunicationError
from dynamixel_tools.models import (
    ADDR_BAUD_RATE,
    ADDR_HARDWARE_ERROR_STATUS,
    ADDR_ID,
    ADDR_PRESENT_INPUT_VOLTAGE,
    ADDR_PRESENT_TEMPERATURE,
    ADDR_SHUTDOWN,
    BAUD_TO_VALUE,
    MotorIdentity,
)


@dataclass
class FakeMotor:
    baud: int
    dxl_id: int
    model: int
    firmware: int
    hardware_status: int
    voltage_raw: int
    temperature: int
    shutdown_mask: int


class FakeBus:
    def __init__(self):
        self.events: list[tuple] = []
        self.motors: list[FakeMotor] = []
        self.baud: int | None = None
        self.is_open = False
        self.unsupported_bauds: set[int] = set()

    def add_motor(
        self,
        *,
        baud: int,
        dxl_id: int,
        model: int,
        firmware: int = 51,
        hardware_status: int = 0,
        voltage_raw: int = 50,
        temperature: int = 24,
        shutdown_mask: int = 0x34,
    ) -> None:
        self.motors.append(
            FakeMotor(
                baud=baud,
                dxl_id=dxl_id,
                model=model,
                firmware=firmware,
                hardware_status=hardware_status,
                voltage_raw=voltage_raw,
                temperature=temperature,
                shutdown_mask=shutdown_mask,
            )
        )

    def open(self) -> None:
        self.is_open = True

    def close(self) -> None:
        self.is_open = False

    def set_baud(self, baud: int) -> None:
        self.events.append(("set_baud", baud))
        if baud in self.unsupported_bauds:
            raise ValueError(f"unsupported baud: {baud}")
        self.baud = baud

    def _find(self, dxl_id: int) -> FakeMotor:
        for motor in self.motors:
            if motor.baud == self.baud and motor.dxl_id == dxl_id:
                return motor
        raise CommunicationError(f"no status packet for id={dxl_id}")

    def broadcast_ping(self) -> dict[int, tuple[int, int]]:
        self.events.append(("broadcast_ping",))
        return {
            motor.dxl_id: (motor.model, motor.firmware)
            for motor in self.motors
            if motor.baud == self.baud
        }

    def ping(self, dxl_id: int) -> MotorIdentity:
        self.events.append(("ping", dxl_id))
        motor = self._find(dxl_id)
        return MotorIdentity(
            baud=motor.baud,
            dxl_id=motor.dxl_id,
            model=motor.model,
            firmware=motor.firmware,
        )

    def read1(
        self, dxl_id: int, address: int, *, allow_alert: bool = False
    ) -> int:
        self.events.append(("read1", dxl_id, address))
        motor = self._find(dxl_id)
        values = {
            ADDR_ID: motor.dxl_id,
            ADDR_BAUD_RATE: BAUD_TO_VALUE[motor.baud],
            ADDR_SHUTDOWN: motor.shutdown_mask,
            ADDR_HARDWARE_ERROR_STATUS: motor.hardware_status,
            ADDR_PRESENT_TEMPERATURE: motor.temperature,
        }
        return values[address]

    def read2(
        self, dxl_id: int, address: int, *, allow_alert: bool = False
    ) -> int:
        self.events.append(("read2", dxl_id, address))
        motor = self._find(dxl_id)
        if address != ADDR_PRESENT_INPUT_VOLTAGE:
            raise KeyError(address)
        return motor.voltage_raw

    def write1(self, dxl_id: int, address: int, value: int) -> None:
        self.events.append(("write1", dxl_id, address, value))
        motor = self._find(dxl_id)
        if address == ADDR_ID:
            motor.dxl_id = value
        elif address == ADDR_BAUD_RATE:
            motor.baud = next(
                baud for baud, encoded in BAUD_TO_VALUE.items() if encoded == value
            )
