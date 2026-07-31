import pytest

from dynamixel_tools.operations import (
    HardwareAlertError,
    change_baud,
    change_id,
    inspect_health,
    scan_bus,
)
from tests.fakes import FakeBus


@pytest.fixture
def fake_bus():
    return FakeBus()


def test_change_id_pings_and_disables_torque_before_write(fake_bus):
    fake_bus.add_motor(baud=1_000_000, dxl_id=3, model=1240)

    changed = change_id(fake_bus, 1_000_000, 3, 7)

    assert changed.dxl_id == 7
    assert fake_bus.events == [
        ("set_baud", 1_000_000),
        ("ping", 3),
        ("read1", 3, 70),
        ("ping", 7),
        ("write1", 3, 64, 0),
        ("write1", 3, 7, 7),
        ("ping", 7),
        ("read1", 7, 7),
    ]


def test_change_baud_reconnects_and_verifies_every_motor(fake_bus):
    fake_bus.add_motor(baud=4_000_000, dxl_id=3, model=1240)
    fake_bus.add_motor(baud=4_000_000, dxl_id=11, model=1240)

    changed = change_baud(fake_bus, 4_000_000, 1_000_000, (3, 11))

    assert [motor.dxl_id for motor in changed] == [3, 11]
    assert ("set_baud", 1_000_000) in fake_bus.events
    assert fake_bus.events[-2:] == [("ping", 11), ("read1", 11, 8)]


def test_configuration_rejects_hardware_alert(fake_bus):
    fake_bus.add_motor(
        baud=1_000_000,
        dxl_id=11,
        model=1240,
        hardware_status=0x01,
    )

    with pytest.raises(HardwareAlertError, match="input_voltage"):
        change_id(fake_bus, 1_000_000, 11, 12)

    assert not any(event[0].startswith("write") for event in fake_bus.events)


def test_health_can_read_through_status_packet_alert(fake_bus):
    fake_bus.add_motor(
        baud=1_000_000,
        dxl_id=11,
        model=1240,
        hardware_status=0x01,
        voltage_raw=50,
        temperature=24,
    )

    report = inspect_health(fake_bus, 1_000_000, (11,))[0]

    assert report.errors == ("input_voltage",)
    assert report.input_voltage_v == 5.0
    assert report.temperature_c == 24


def test_scan_continues_after_host_rejects_a_baud(fake_bus):
    fake_bus.unsupported_bauds.add(4_500_000)
    fake_bus.add_motor(baud=1_000_000, dxl_id=11, model=1240)

    result = scan_bus(fake_bus, (4_500_000, 1_000_000))

    assert [motor.dxl_id for motor in result.motors] == [11]
    assert result.failures[0].baud == 4_500_000


def test_change_baud_preflights_all_targets_before_any_write(fake_bus):
    fake_bus.add_motor(baud=4_000_000, dxl_id=3, model=1240)

    with pytest.raises(RuntimeError, match="no status packet"):
        change_baud(fake_bus, 4_000_000, 1_000_000, (3, 11))

    assert not any(event[0].startswith("write") for event in fake_bus.events)
