# Dynamixel Tools Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a standalone, installable Python package that provides safe DYNAMIXEL Protocol 2.0 scan, health, ID-change, and baud-change APIs and CLIs for U2D2 and OpenRB-150.

**Architecture:** A hardware-independent operations layer consumes a small bus protocol, while the production bus adapter owns `dynamixel_sdk` serial I/O. Console entry points call the same operations layer, allowing robot repositories to import the package without copying scripts or depending on `sim2real`.

**Tech Stack:** Python 3.10+, `dynamixel-sdk`, `pyserial`, `pytest`, standard-library `argparse`, Docker.

## Global Constraints

- Repository root is `/home/usr/rl_ws/dynamixel_tools`.
- GitHub remote will later be `https://github.com/divingyoon/dynamixel-tools.git`; do not configure or push it in this plan.
- Do not modify `sim2real`, `perception_plus_plus`, or either ROBOTIS upstream checkout.
- Do not embed `/home/usr` or another machine-specific absolute path in tracked package files.
- Support DYNAMIXEL Protocol 2.0.
- First health profile is XC330-M288-T, model number 1240, recommended supply 5.0 V.
- Automated tests must never open a real serial device or write to real hardware.
- Configuration writes must ping first, reject hardware alerts, disable torque before EEPROM writes, and verify the new value.

---

## Planned File Map

```text
pyproject.toml                         Package metadata, dependencies, CLI entry points
README.md                              Installation, safety, quick start
.gitignore                             Python/build/local-environment exclusions
src/dynamixel_tools/__init__.py        Stable public API exports
src/dynamixel_tools/models.py          Constants, mappings, result data structures
src/dynamixel_tools/bus.py             SDK adapter and bus protocol
src/dynamixel_tools/operations.py      Scan, health, ID, and baud workflows
src/dynamixel_tools/cli.py             argparse entry points and output
tests/fakes.py                         Deterministic in-memory fake bus
tests/test_models.py                   Pure mapping and decoding tests
tests/test_operations.py               Safety ordering and verification tests
tests/test_cli.py                      CLI parsing, output, and exit-code tests
scripts/upload_openrb_usb_bridge.sh     Portable OpenRB uploader wrapper
docker/Dockerfile                      Reusable CLI image
docker/compose.example.yaml            Stable device and group mapping example
docs/integration.md                    Git, sibling checkout, Docker, and consumer usage
```

### Task 1: Package Skeleton and Model Definitions

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `src/dynamixel_tools/__init__.py`
- Create: `src/dynamixel_tools/models.py`
- Create: `tests/test_models.py`

**Interfaces:**
- Produces: `BAUD_TO_VALUE: dict[int, int]`
- Produces: `VALUE_TO_BAUD: dict[int, int]`
- Produces: `decode_hardware_errors(status: int) -> tuple[str, ...]`
- Produces: `MotorIdentity`, `HealthReport`, `ScanFailure`, and `BaudScanResult` frozen dataclasses

- [ ] **Step 1: Write failing model tests**

```python
from dynamixel_tools.models import (
    BAUD_TO_VALUE,
    VALUE_TO_BAUD,
    decode_hardware_errors,
)


def test_x_series_baud_mapping_round_trips():
    assert BAUD_TO_VALUE[1_000_000] == 3
    assert BAUD_TO_VALUE[4_000_000] == 6
    assert VALUE_TO_BAUD[3] == 1_000_000
    assert VALUE_TO_BAUD[6] == 4_000_000


def test_hardware_error_bits_are_decoded_in_bit_order():
    assert decode_hardware_errors(0x01 | 0x04 | 0x20) == (
        "input_voltage",
        "overheating",
        "overload",
    )


def test_unknown_hardware_error_bits_are_preserved():
    assert decode_hardware_errors(0x42) == ("unknown_0x02", "unknown_0x40")
```

- [ ] **Step 2: Run tests and verify the expected import failure**

Run:

```bash
python3 -m pytest tests/test_models.py -q
```

Expected: collection fails because `dynamixel_tools.models` does not exist.

- [ ] **Step 3: Add package metadata**

Create `pyproject.toml` with:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "dynamixel-tools"
version = "0.1.0"
description = "Portable DYNAMIXEL Protocol 2.0 administration tools"
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
  "dynamixel-sdk>=3.7",
  "pyserial>=3.5",
]

[project.optional-dependencies]
test = ["pytest>=7.4"]

[project.scripts]
dxl-scan = "dynamixel_tools.cli:scan_main"
dxl-health = "dynamixel_tools.cli:health_main"
dxl-set-id = "dynamixel_tools.cli:set_id_main"
dxl-set-baud = "dynamixel_tools.cli:set_baud_main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

- [ ] **Step 4: Implement the minimal model module**

Implement:

```python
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
```

`decode_hardware_errors` must iterate all eight bits and produce
`unknown_0xNN` for set bits absent from `HARDWARE_ERROR_BITS`.

- [ ] **Step 5: Run model tests**

Run:

```bash
python3 -m pytest tests/test_models.py -q
```

Expected: all model tests pass.

- [ ] **Step 6: Commit Task 1**

```bash
git add pyproject.toml .gitignore src tests/test_models.py
git commit -m "feat: scaffold dynamixel tools package"
```

### Task 2: Bus Adapter and Hardware-Independent Operations

**Files:**
- Create: `src/dynamixel_tools/bus.py`
- Create: `src/dynamixel_tools/operations.py`
- Create: `tests/fakes.py`
- Create: `tests/test_operations.py`

**Interfaces:**
- Consumes: model constants and dataclasses from Task 1
- Produces: `BusLike` protocol
- Produces: `DynamixelBus(port: str, protocol: float = 2.0)`
- Produces: `scan_bus(bus, bauds) -> BaudScanResult`
- Produces: `inspect_health(bus, baud, ids) -> tuple[HealthReport, ...]`
- Produces: `change_id(bus, baud, old_id, new_id) -> MotorIdentity`
- Produces: `change_baud(bus, old_baud, new_baud, ids) -> tuple[MotorIdentity, ...]`

- [ ] **Step 1: Write failing operation tests**

The fake bus records calls as tuples in `events`. Add tests that assert:

```python
def test_change_id_pings_and_disables_torque_before_write(fake_bus):
    fake_bus.add_motor(baud=1_000_000, dxl_id=3, model=1240)
    changed = change_id(fake_bus, 1_000_000, 3, 7)
    assert changed.dxl_id == 7
    assert fake_bus.events == [
        ("set_baud", 1_000_000),
        ("ping", 3),
        ("read1", 3, 70),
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
```

- [ ] **Step 2: Run operation tests and verify failure**

Run:

```bash
python3 -m pytest tests/test_operations.py -q
```

Expected: import failure for the missing bus and operations modules.

- [ ] **Step 3: Implement `BusLike` and `DynamixelBus`**

`BusLike` exposes:

```python
def open(self) -> None: ...
def close(self) -> None: ...
def set_baud(self, baud: int) -> None: ...
def broadcast_ping(self) -> dict[int, tuple[int, int]]: ...
def ping(self, dxl_id: int) -> MotorIdentity: ...
def read1(self, dxl_id: int, address: int, *, allow_alert: bool = False) -> int: ...
def read2(self, dxl_id: int, address: int, *, allow_alert: bool = False) -> int: ...
def write1(self, dxl_id: int, address: int, value: int) -> None: ...
```

The SDK adapter converts communication failures and packet errors into package
exceptions. `allow_alert=True` permits only the Protocol 2.0 Alert bit while
still rejecting transport failures.

- [ ] **Step 4: Implement scan and health operations**

Use addresses:

```python
ADDR_ID = 7
ADDR_BAUD_RATE = 8
ADDR_SHUTDOWN = 63
ADDR_TORQUE_ENABLE = 64
ADDR_HARDWARE_ERROR_STATUS = 70
ADDR_PRESENT_INPUT_VOLTAGE = 144
ADDR_PRESENT_TEMPERATURE = 146
```

`scan_bus` continues after an unsupported host baud and records a
`ScanFailure`. `inspect_health` reads address 70 first with alerts allowed,
then voltage, temperature, and shutdown with alerts allowed.

- [ ] **Step 5: Implement safe configuration operations**

`change_id` validates IDs in `0..252`, rejects equal IDs, checks that the new
ID is unused, and verifies address 7 after the write.

`change_baud` accepts only a baud in `BAUD_TO_VALUE`, validates unique target
IDs, performs all old-baud preflight checks before any write, writes address 8,
switches the host baud, and verifies each motor's address 8.

- [ ] **Step 6: Run operation and model tests**

Run:

```bash
python3 -m pytest tests/test_models.py tests/test_operations.py -q
```

Expected: all tests pass without opening a serial device.

- [ ] **Step 7: Commit Task 2**

```bash
git add src/dynamixel_tools/bus.py src/dynamixel_tools/operations.py tests
git commit -m "feat: add safe dynamixel operations"
```

### Task 3: Console Commands

**Files:**
- Create: `src/dynamixel_tools/cli.py`
- Create: `tests/test_cli.py`
- Modify: `src/dynamixel_tools/__init__.py`

**Interfaces:**
- Consumes: `DynamixelBus` and Task 2 operations
- Produces: `scan_main(argv: Sequence[str] | None = None) -> int`
- Produces: `health_main(argv: Sequence[str] | None = None) -> int`
- Produces: `set_id_main(argv: Sequence[str] | None = None) -> int`
- Produces: `set_baud_main(argv: Sequence[str] | None = None) -> int`

- [ ] **Step 1: Write failing CLI tests**

Use dependency injection through a private `_run_*` function receiving a bus.
Test:

```python
def test_scan_cli_prints_machine_readable_identity(fake_bus, capsys):
    fake_bus.add_motor(baud=1_000_000, dxl_id=11, model=1240, firmware=51)
    code = _run_scan(fake_bus, (1_000_000,))
    assert code == 0
    assert "baud=1000000 id=11 model=1240 firmware=51" in capsys.readouterr().out


def test_set_baud_cli_failure_is_nonzero(fake_bus, capsys):
    code = _run_set_baud(fake_bus, 4_000_000, 1_000_000, (3,))
    assert code != 0
    assert "no status packet" in capsys.readouterr().err.lower()


@pytest.mark.parametrize(
    "main",
    [scan_main, health_main, set_id_main, set_baud_main],
)
def test_each_cli_exposes_help(main):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
```

- [ ] **Step 2: Run CLI tests and verify failure**

Run:

```bash
python3 -m pytest tests/test_cli.py -q
```

Expected: import failure because `dynamixel_tools.cli` does not exist.

- [ ] **Step 3: Implement parsers and output**

Common defaults:

```text
--port /dev/ttyUSB0
--protocol 2.0
```

`dxl-scan` defaults to:

```python
(
    9_600, 19_200, 38_400, 57_600, 115_200, 230_400, 460_800,
    576_000, 1_000_000, 2_000_000, 3_000_000, 4_000_000, 4_500_000,
)
```

All commands print concise key-value results to stdout and errors to stderr.
Unexpected exceptions are not reported as success.

- [ ] **Step 4: Export the stable API**

`src/dynamixel_tools/__init__.py` exports:

```python
from .bus import DynamixelBus
from .operations import change_baud, change_id, inspect_health, scan_bus

__all__ = [
    "DynamixelBus",
    "scan_bus",
    "inspect_health",
    "change_id",
    "change_baud",
]
```

- [ ] **Step 5: Run all tests**

Run:

```bash
python3 -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 6: Verify installed entry points**

Run:

```bash
python3 -m venv .venv
.venv/bin/pip install --no-deps -e .
.venv/bin/dxl-scan --help
.venv/bin/dxl-health --help
.venv/bin/dxl-set-id --help
.venv/bin/dxl-set-baud --help
```

Expected: each command exits zero and prints usage.

- [ ] **Step 7: Commit Task 3**

```bash
git add src/dynamixel_tools tests/test_cli.py
git commit -m "feat: add dynamixel administration cli"
```

### Task 4: Portable OpenRB and Docker Integration

**Files:**
- Create: `scripts/upload_openrb_usb_bridge.sh`
- Create: `docker/Dockerfile`
- Create: `docker/compose.example.yaml`
- Create: `tests/test_portability.py`

**Interfaces:**
- Consumes: installed console scripts from Task 3
- Produces: repository-relative OpenRB upload helper
- Produces: non-privileged device-mapped Docker example

- [ ] **Step 1: Write failing portability tests**

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_tracked_runtime_files_do_not_embed_machine_home():
    runtime_files = [
        ROOT / "src",
        ROOT / "scripts",
        ROOT / "docker",
        ROOT / "README.md",
        ROOT / "docs" / "integration.md",
    ]
    text = "\n".join(
        path.read_text()
        for item in runtime_files
        for path in ([item] if item.is_file() else item.rglob("*"))
        if path.is_file()
    )
    assert "/home/usr" not in text


def test_openrb_uploader_resolves_repository_root():
    text = (ROOT / "scripts" / "upload_openrb_usb_bridge.sh").read_text()
    assert 'REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"' in text
```

- [ ] **Step 2: Run portability tests and verify failure**

Run:

```bash
python3 -m pytest tests/test_portability.py -q
```

Expected: failure because integration files do not exist.

- [ ] **Step 3: Add the OpenRB upload helper**

The script:

- uses `set -euo pipefail`;
- accepts `--port`, defaulting to `/dev/ttyACM0`;
- resolves Arduino CLI, config, build, and sketch paths from `REPO_ROOT`;
- refuses to upload unless the user types `YES`;
- waits for the serial port to reappear;
- contains no absolute home path.

- [ ] **Step 4: Add Docker examples**

The Dockerfile installs the package into a small Python image and defaults to
`dxl-scan --help`.

The Compose example maps:

```yaml
devices:
  - "${DXL_DEVICE:-/dev/ttyUSB0}:/dev/dynamixel"
group_add:
  - "${DIALOUT_GID}"
```

It does not use `privileged: true`.

- [ ] **Step 5: Run portability and full tests**

Run:

```bash
python3 -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 6: Validate shell and Compose syntax**

Run:

```bash
bash -n scripts/upload_openrb_usb_bridge.sh
DXL_DEVICE=/dev/null DIALOUT_GID="$(id -g)" \
  docker compose -f docker/compose.example.yaml config
```

Expected: both commands exit zero; Compose output maps `/dev/null` to
`/dev/dynamixel` only for syntax validation.

- [ ] **Step 7: Commit Task 4**

```bash
git add scripts docker tests/test_portability.py
git commit -m "feat: add portable openrb and docker support"
```

### Task 5: Documentation and Cross-Repository Verification

**Files:**
- Create: `README.md`
- Create: `docs/integration.md`
- Modify: `.gitignore`

**Interfaces:**
- Documents: fresh desktop installation
- Documents: editable sibling checkout and pinned Git dependency
- Documents: direct Python API and CLI
- Documents: U2D2/OpenRB device mapping and voltage safety

- [ ] **Step 1: Write the README**

Include:

```bash
git clone https://github.com/divingyoon/dynamixel-tools.git
cd dynamixel-tools
python3 -m venv .venv
.venv/bin/pip install -e .
sudo usermod -aG dialout "$USER"
```

Include quick-start commands for all four CLIs and the XC330-M288-T 5 V
warning.

- [ ] **Step 2: Write the integration guide**

Document these exact consumer patterns:

```bash
# Sibling development checkout
python -m pip install -e ../dynamixel_tools

# Pinned Git revision
DYNAMIXEL_TOOLS_REV="$(git -C ../dynamixel_tools rev-parse HEAD)"
python -m pip install \
  "dynamixel-tools @ git+https://github.com/divingyoon/dynamixel-tools.git@$DYNAMIXEL_TOOLS_REV"
```

Explain that production consumers should record an immutable commit SHA or
release tag and that robot-specific port, joint, role, and limit configuration
stays in the consumer repository.

Document Docker setup:

```bash
export DXL_DEVICE=/dev/ttyUSB0
export DIALOUT_GID="$(getent group dialout | cut -d: -f3)"
docker compose -f docker/compose.example.yaml run --rm dynamixel \
  dxl-scan --port /dev/dynamixel
```

- [ ] **Step 3: Run documentation and path checks**

Run:

```bash
rg -n '/home/usr|/home/user|/home/oem' \
  README.md src scripts docker docs/integration.md
```

Expected: no matches.

- [ ] **Step 4: Test a clean editable installation**

Run:

```bash
python3 -m venv /tmp/dynamixel-tools-verify
/tmp/dynamixel-tools-verify/bin/pip install --no-deps -e .
/tmp/dynamixel-tools-verify/bin/python -c \
  'from dynamixel_tools import DynamixelBus; print(DynamixelBus.__name__)'
/tmp/dynamixel-tools-verify/bin/dxl-scan --help
```

Expected:

```text
DynamixelBus
```

and zero exit status from `dxl-scan --help`.

- [ ] **Step 5: Run the complete test suite**

Run:

```bash
python3 -m pytest -q
```

Expected: all tests pass with no hardware attached.

- [ ] **Step 6: Inspect repository state**

Run:

```bash
git status --short
git log --oneline --decorate -6
```

Expected: only intentional documentation changes remain before the final
commit; no remote is configured by this plan.

- [ ] **Step 7: Commit Task 5**

```bash
git add README.md docs/integration.md .gitignore
git commit -m "docs: add portable installation and integration guide"
```

### Task 6: Final Verification

**Files:**
- Verify only; modify a file only when a failing verification identifies a
  concrete defect, and add a failing regression test before that modification.

**Interfaces:**
- Verifies all deliverables and safety constraints from the design.

- [ ] **Step 1: Run all automated tests**

```bash
python3 -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 2: Verify all CLI help commands**

```bash
.venv/bin/dxl-scan --help
.venv/bin/dxl-health --help
.venv/bin/dxl-set-id --help
.venv/bin/dxl-set-baud --help
```

Expected: all commands exit zero.

- [ ] **Step 3: Verify packaging metadata**

```bash
.venv/bin/python -m pip show dynamixel-tools
.venv/bin/python -c \
  'from dynamixel_tools import DynamixelBus, scan_bus, inspect_health, change_id, change_baud'
```

Expected: package metadata prints and the import exits zero.

- [ ] **Step 4: Verify portability**

```bash
rg -n '/home/usr|/home/user|/home/oem' \
  README.md pyproject.toml src scripts docker docs/integration.md
bash -n scripts/upload_openrb_usb_bridge.sh
git status --short
```

Expected: no machine paths, valid shell syntax, and a clean worktree.

- [ ] **Step 5: Record the final commit**

```bash
git log -1 --oneline
git remote -v
```

Expected: final documentation commit is present and no remote exists until the
user configures it.
