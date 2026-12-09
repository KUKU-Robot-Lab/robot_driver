"""DYNAMIXEL SDK adapter with a small testable interface."""

from __future__ import annotations

from typing import Protocol

from .models import MotorIdentity


class DynamixelError(RuntimeError):
    """Base error for package-level communication failures."""


class CommunicationError(DynamixelError):
    """The host did not complete a packet exchange."""


class DevicePacketError(DynamixelError):
    """A device returned a non-alert packet error."""


class UnsupportedBaudError(DynamixelError):
    """The host serial adapter cannot configure the requested baud."""


class BusLike(Protocol):
    def open(self) -> None: ...
    def close(self) -> None: ...
    def set_baud(self, baud: int) -> None: ...
    def broadcast_ping(self) -> dict[int, tuple[int, int]]: ...
    def ping(self, dxl_id: int) -> MotorIdentity: ...
    def read1(
        self, dxl_id: int, address: int, *, allow_alert: bool = False
    ) -> int: ...
    def read2(
        self, dxl_id: int, address: int, *, allow_alert: bool = False
    ) -> int: ...
    def write1(self, dxl_id: int, address: int, value: int) -> None: ...


class DynamixelBus:
    """Own a serial port and expose typed Protocol 2.0 packet operations."""

    ALERT_BIT = 0x80

    def __init__(self, port: str, protocol: float = 2.0):
        from dynamixel_sdk import PacketHandler, PortHandler

        self.port_name = port
        self.protocol = protocol
        self._port = PortHandler(port)
        self._packet = PacketHandler(protocol)
        self._is_open = False
        self.baud: int | None = None

    def __enter__(self) -> "DynamixelBus":
        self.open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def open(self) -> None:
        if self._is_open:
            return
        if not self._port.openPort():
            raise CommunicationError(f"failed to open port: {self.port_name}")
        self._is_open = True

    def close(self) -> None:
        if self._is_open:
            self._port.closePort()
            self._is_open = False

    def set_baud(self, baud: int) -> None:
        if not self._is_open:
            self.open()
        if not self._port.setBaudRate(baud):
            raise UnsupportedBaudError(f"host rejected baud={baud}")
        self.baud = baud

    def _check(
        self,
        comm_result: int,
        packet_error: int,
        context: str,
        *,
        allow_alert: bool = False,
    ) -> None:
        from dynamixel_sdk import COMM_SUCCESS

        if comm_result != COMM_SUCCESS:
            detail = self._packet.getTxRxResult(comm_result)
            raise CommunicationError(f"{context}: {detail}")
        remaining_error = packet_error
        if allow_alert:
            remaining_error &= ~self.ALERT_BIT
        if remaining_error:
            detail = self._packet.getRxPacketError(remaining_error)
            raise DevicePacketError(f"{context}: {detail}")

    def broadcast_ping(self) -> dict[int, tuple[int, int]]:
        motors, comm_result = self._packet.broadcastPing(self._port)
        from dynamixel_sdk import COMM_SUCCESS

        if comm_result != COMM_SUCCESS:
            detail = self._packet.getTxRxResult(comm_result)
            raise CommunicationError(f"broadcast ping: {detail}")
        return {
            int(dxl_id): (int(info[0]), int(info[1]))
            for dxl_id, info in motors.items()
        }

    def ping(self, dxl_id: int) -> MotorIdentity:
        model, comm_result, packet_error = self._packet.ping(self._port, dxl_id)
        self._check(
            comm_result,
            packet_error,
            f"ping id={dxl_id}",
            allow_alert=True,
        )
        return MotorIdentity(
            baud=int(self.baud or 0),
            dxl_id=dxl_id,
            model=int(model),
            firmware=None,
        )

    def read1(
        self, dxl_id: int, address: int, *, allow_alert: bool = False
    ) -> int:
        value, comm_result, packet_error = self._packet.read1ByteTxRx(
            self._port, dxl_id, address
        )
        self._check(
            comm_result,
            packet_error,
            f"read1 id={dxl_id} address={address}",
            allow_alert=allow_alert,
        )
        return int(value)

    def read2(
        self, dxl_id: int, address: int, *, allow_alert: bool = False
    ) -> int:
        value, comm_result, packet_error = self._packet.read2ByteTxRx(
            self._port, dxl_id, address
        )
        self._check(
            comm_result,
            packet_error,
            f"read2 id={dxl_id} address={address}",
            allow_alert=allow_alert,
        )
        return int(value)

    def write1(self, dxl_id: int, address: int, value: int) -> None:
        comm_result, packet_error = self._packet.write1ByteTxRx(
            self._port, dxl_id, address, value
        )
        self._check(
            comm_result,
            packet_error,
            f"write1 id={dxl_id} address={address}",
        )

