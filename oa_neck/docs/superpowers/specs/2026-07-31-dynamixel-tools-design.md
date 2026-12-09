# Dynamixel Tools Design

## Goal

Create a standalone, Git-managed Python package for administering and
diagnosing ROBOTIS DYNAMIXEL devices through U2D2 or an OpenRB-150 running the
`usb_to_dynamixel` bridge. The package must work independently of `sim2real`,
ROS, and `perception_plus_plus`, and must be installable on another desktop
after cloning `https://github.com/divingyoon/dynamixel-tools.git`.

## Scope

The initial package provides:

- serial port connection through DYNAMIXEL Protocol 2.0;
- baud-rate and ID discovery;
- health inspection for X-series control-table fields;
- safe ID changes;
- safe baud-rate changes with post-change verification;
- reusable Python APIs for other repositories;
- console entry points for shell use;
- Docker and cross-repository integration examples;
- an OpenRB-150 bridge upload helper and documentation.

The initial package does not provide:

- robot-specific pan/tilt semantics;
- head forward kinematics;
- camera calibration;
- ROS nodes or `ros2_control` plugins;
- arbitrary control-table writes;
- continuous motion control.

Those behaviors belong in consuming robot repositories.

## Repository Boundary

The repository root is:

```text
/home/usr/rl_ws/dynamixel_tools
```

The planned GitHub remote is:

```text
https://github.com/divingyoon/dynamixel-tools.git
```

The package must not modify or vendor files from:

- `/home/usr/rl_ws/sim2real`;
- `/home/usr/rl_ws/perception_plus_plus`;
- ROBOTIS `DynamixelSDK`;
- ROBOTIS `dynamixel_hardware_interface`.

The ROBOTIS SDK is consumed as a Python dependency.

## Architecture

```text
dynamixel_tools/
├── pyproject.toml
├── README.md
├── src/dynamixel_tools/
│   ├── __init__.py
│   ├── bus.py
│   ├── cli.py
│   ├── models.py
│   └── operations.py
├── tests/
│   ├── test_cli.py
│   ├── test_models.py
│   └── test_operations.py
├── scripts/
│   └── upload_openrb_usb_bridge.sh
├── docker/
│   ├── Dockerfile
│   └── compose.example.yaml
└── docs/
    ├── integration.md
    └── superpowers/
```

### `models.py`

Defines immutable data structures and known X-series control-table addresses.
It contains baud value mappings, health error bit decoding, and result types.
It performs no serial I/O.

### `bus.py`

Wraps `dynamixel_sdk.PortHandler` and `PacketHandler`. It owns port lifecycle,
baud changes, ping, typed reads, typed writes, torque disable, and reboot.
Operations depend on this interface instead of importing the SDK directly,
which permits deterministic hardware-free tests.

### `operations.py`

Implements scan, health inspection, ID changes, and baud changes. Every
configuration write follows this sequence:

1. validate user input;
2. connect using the existing settings;
3. ping every target;
4. reject a target with a hardware alert unless the operation explicitly
   allows diagnostic reads;
5. disable torque for EEPROM writes;
6. write one setting;
7. reconnect using the new setting when required;
8. ping and read back the new value;
9. return a structured result.

No command silently clamps an ID, baud, or voltage-related value.

### `cli.py`

Provides these console entry points:

```text
dxl-scan
dxl-health
dxl-set-id
dxl-set-baud
```

All commands accept an explicit `--port`. Defaults may use common Linux ports,
but documentation recommends `/dev/serial/by-id/...` for stable deployments.
Commands return nonzero exit codes on validation, communication, hardware
alert, write, or verification failures.

## Public Python Interface

The stable initial API is:

```python
from dynamixel_tools import DynamixelBus
from dynamixel_tools.operations import (
    scan_bus,
    inspect_health,
    change_id,
    change_baud,
)
```

Robot repositories may depend on this API but keep robot-specific behavior in
their own code.

## CLI Contract

Examples:

```bash
dxl-scan --port /dev/ttyUSB0

dxl-health \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --ids 3,11

dxl-set-id \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --old-id 3 \
  --new-id 7

dxl-set-baud \
  --port /dev/ttyUSB0 \
  --old-baud 4000000 \
  --new-baud 1000000 \
  --ids 3,11
```

`dxl-scan` uses broadcast ping where supported and covers this explicit baud
set:

```text
9600, 19200, 38400, 57600, 115200, 230400, 460800,
576000, 1000000, 2000000, 3000000, 4000000, 4500000
```

A host inability to configure one baud is reported and scanning continues.

## Model and Safety Policy

The first supported health profile is XC330-M288-T, model number 1240. The
package records that this model is a 5 V-class device and distinguishes it
from XC330-T288-T.

The software cannot guarantee the physical supply voltage before connection.
Documentation and CLI warnings therefore state:

- XC330-M288-T operating range: 3.7–6.0 V;
- recommended voltage: 5.0 V;
- do not connect or disconnect DYNAMIXEL cables while powered;
- stop immediately on heat, odor, smoke, or abnormal LED behavior.

Health inspection reads:

- Hardware Error Status at address 70;
- Present Input Voltage at address 144;
- Present Temperature at address 146;
- Shutdown mask at address 63.

Health reads remain available when the status packet Alert bit is set so the
root cause can be diagnosed. Configuration writes fail closed when a hardware
alert is present.

## Dependency and Installation Design

`pyproject.toml` uses a standard `src` layout and declares:

```text
dynamixel-sdk
pyserial
```

Development dependencies provide `pytest`.

Supported installation modes:

```bash
# Local editable checkout
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'

# Future Git remote
pip install \
  'dynamixel-tools @ git+https://github.com/divingyoon/dynamixel-tools.git@main'
```

No code contains `/home/usr` or another machine-specific path.

## Cross-Repository Integration

Other repositories integrate in one of three ways:

1. developer checkout: `pip install -e ../dynamixel_tools`;
2. pinned Git dependency using a commit SHA or release tag;
3. Docker image installation from the same pinned Git revision.

Consumers do not copy package source files. Application repositories retain
their own device configuration such as port aliases, motor role mapping, and
robot-specific joint limits.

The integration guide includes:

- Linux `dialout` membership;
- stable `/dev/serial/by-id` paths;
- direct Python use;
- CLI use;
- Docker `--device` and group mapping;
- editable and pinned Git installation.

## OpenRB-150 Support

U2D2 and OpenRB-150 expose serial ports to the same SDK interface. OpenRB-150
with the official bridge supports up to 1 Mbps, so the guide requires changing
motors to 1 Mbps through U2D2 before switching when they currently use 4 Mbps.

The repository includes a portable upload helper. It resolves its paths
relative to the repository root, accepts the serial port as an argument, and
does not embed `/home/usr`. Large Arduino build outputs and downloaded board
packages are excluded from Git.

## Docker Design

The example image installs the package and sets the CLI as its working
environment. The Compose example demonstrates:

- mapping `/dev/serial/by-id/...` to `/dev/dynamixel`;
- adding the host `dialout` group ID;
- no privileged container requirement.

Hardware tests are not run during the image build.

## Testing Strategy

All normal tests run without hardware.

- model tests verify baud mappings and error-bit decoding;
- operation tests use a fake bus implementing the same interface;
- tests verify ping-before-write, torque-off-before-EEPROM-write, reconnect
  after baud change, read-back verification, and fail-closed alerts;
- CLI tests verify parsing, output, and nonzero failure exits;
- packaging tests verify console entry points after editable installation.

An optional manual checklist covers U2D2 and OpenRB hardware. Automated tests
never write to a real motor.

## Success Criteria

The design is complete when:

- a fresh clone installs into a new Python virtual environment;
- all tests pass without connected hardware;
- all four CLI commands expose `--help`;
- U2D2 can scan and inspect an XC330-M288-T;
- a baud change is verified at the new baud;
- OpenRB-150 can find a motor configured at 1 Mbps;
- another repository can import the public API without referencing
  `sim2real` or `perception_plus_plus`;
- no machine-specific absolute path exists in tracked package files.
