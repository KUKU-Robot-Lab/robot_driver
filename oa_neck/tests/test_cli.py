import pytest

from dynamixel_tools.cli import (
    _resolve_port,
    _run_health,
    _run_scan,
    _run_set_baud,
    health_main,
    scan_main,
    set_baud_main,
    set_id_main,
)
from tests.fakes import FakeBus


def test_scan_cli_prints_machine_readable_identity(capsys):
    bus = FakeBus()
    bus.add_motor(
        baud=1_000_000,
        dxl_id=11,
        model=1240,
        firmware=51,
    )

    code = _run_scan(bus, (1_000_000,))

    assert code == 0
    assert (
        "baud=1000000 id=11 model=1240 firmware=51"
        in capsys.readouterr().out
    )


def test_scan_cli_reports_unsupported_host_baud_but_succeeds_when_motor_found(
    capsys,
):
    bus = FakeBus()
    bus.unsupported_bauds.add(4_500_000)
    bus.add_motor(baud=1_000_000, dxl_id=11, model=1240)

    code = _run_scan(bus, (4_500_000, 1_000_000))

    captured = capsys.readouterr()
    assert code == 0
    assert "baud=4500000" in captured.err
    assert "id=11" in captured.out


def test_set_baud_cli_failure_is_nonzero(capsys):
    bus = FakeBus()

    code = _run_set_baud(bus, 4_000_000, 1_000_000, (3,))

    assert code != 0
    assert "no status packet" in capsys.readouterr().err.lower()


def test_health_cli_prints_voltage_temperature_and_errors(capsys):
    bus = FakeBus()
    bus.add_motor(
        baud=1_000_000,
        dxl_id=11,
        model=1240,
        hardware_status=0x01,
        voltage_raw=50,
        temperature=24,
    )

    code = _run_health(bus, 1_000_000, (11,))

    assert code == 0
    assert (
        "baud=1000000 id=11 model=1240 voltage_v=5.0 "
        "temperature_c=24 hardware_status=0x01 errors=input_voltage"
        in capsys.readouterr().out
    )


def test_resolve_port_prefers_acm_when_auto_and_no_by_id(monkeypatch):
    def fake_exists(self):
        return str(self) == "/dev/ttyACM0"

    monkeypatch.setattr("pathlib.Path.exists", fake_exists)

    assert _resolve_port("auto") == "/dev/ttyACM0"


def test_resolve_port_rejects_missing_explicit_path(monkeypatch):
    monkeypatch.setattr("pathlib.Path.exists", lambda self: False)

    with pytest.raises(Exception, match="port does not exist"):
        _resolve_port("/dev/ttyACM0")


@pytest.mark.parametrize(
    "main",
    [scan_main, health_main, set_id_main, set_baud_main],
)
def test_each_cli_exposes_help(main):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
