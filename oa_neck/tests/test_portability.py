import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_openrb_uploader_help_works_outside_repository(tmp_path):
    script = ROOT / "scripts" / "upload_openrb_usb_bridge.sh"

    completed = subprocess.run(
        ["bash", str(script), "--help"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "--port" in completed.stdout
    assert "--arduino-cli" in completed.stdout


def test_openrb_uploader_dry_run_resolves_bundled_sketch(tmp_path):
    script = ROOT / "scripts" / "upload_openrb_usb_bridge.sh"

    completed = subprocess.run(
        [
            "bash",
            str(script),
            "--port",
            "/dev/ttyTEST0",
            "--arduino-cli",
            "/opt/bin/arduino-cli",
            "--dry-run",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert str(ROOT / "openrb" / "usb_to_dynamixel") in completed.stdout
    assert "/dev/ttyTEST0" in completed.stdout
