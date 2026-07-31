# dynamixel-tools

Portable Python APIs and command-line tools for administering ROBOTIS
DYNAMIXEL Protocol 2.0 devices through U2D2 or an OpenRB-150 running the
official `usb_to_dynamixel` bridge.

This repository contains only generic bus administration. Robot-specific
joint roles, kinematics, limits, and motion logic stay in the consuming robot
repository.

## Safety

> **XC330-M288-T is a 5 V-class motor.** Its operating range is 3.7–6.0 V and
> its recommended voltage is 5.0 V. Do not confuse it with XC330-T288-T,
> which has a different voltage rating.

- Verify the exact model label and power supply before connecting a motor.
- Turn motor power off before changing DYNAMIXEL cables or interfaces.
- Stop immediately on heat, odor, smoke, or abnormal LED behavior.
- Configuration commands refuse EEPROM writes while a hardware alert is
  active.

## Install on a New Desktop

```bash
git clone https://github.com/divingyoon/dynamixel-tools.git
cd dynamixel-tools

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -e .

sudo usermod -aG dialout "$USER"
newgrp dialout
```

Verify the installation:

```bash
.venv/bin/dxl-scan --help
.venv/bin/dxl-health --help
.venv/bin/dxl-set-id --help
.venv/bin/dxl-set-baud --help
```

## Identify the Serial Port

Prefer a stable by-id path:

```bash
ls -l /dev/serial/by-id/
```

Typical ports:

- U2D2: `/dev/ttyUSB0`
- OpenRB-150: `/dev/ttyACM0`

Check access:

```bash
test -r /dev/ttyUSB0 && test -w /dev/ttyUSB0
sudo fuser -v /dev/ttyUSB0
```

## Quick Start

Scan common baud rates:

```bash
.venv/bin/dxl-scan --port /dev/ttyUSB0
```

Read health:

```bash
.venv/bin/dxl-health \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --ids 3,11
```

Change one ID:

```bash
.venv/bin/dxl-set-id \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --old-id 3 \
  --new-id 7
```

Change multiple motors from 4 Mbps to 1 Mbps:

```bash
.venv/bin/dxl-set-baud \
  --port /dev/ttyUSB0 \
  --old-baud 4000000 \
  --new-baud 1000000 \
  --ids 3,11
```

The command preflights every target before writing anything, disables torque,
writes the EEPROM setting, reconnects at the new baud, and verifies every
motor.

## U2D2 and OpenRB-150

U2D2 supports 4 Mbps. The official OpenRB-150 `usb_to_dynamixel` bridge
supports up to 1 Mbps. When a motor currently uses 4 Mbps:

1. connect it through U2D2;
2. use `dxl-set-baud` to change it to 1 Mbps;
3. turn motor power off;
4. replace U2D2 with OpenRB-150;
5. scan `/dev/ttyACM0`.

Upload the bundled OpenRB bridge:

```bash
scripts/upload_openrb_usb_bridge.sh \
  --port /dev/ttyACM0
```

See [docs/integration.md](docs/integration.md) for Arduino CLI prerequisites,
Docker, Git pinning, and integration with other repositories.

## Python API

```python
from dynamixel_tools import DynamixelBus, inspect_health

with DynamixelBus("/dev/ttyUSB0") as bus:
    reports = inspect_health(bus, 1_000_000, (3, 11))

for report in reports:
    print(report.identity.dxl_id, report.input_voltage_v, report.errors)
```

Public operations:

```python
from dynamixel_tools import (
    DynamixelBus,
    scan_bus,
    inspect_health,
    change_id,
    change_baud,
)
```

## Test

```bash
.venv/bin/pip install -e '.[test]'
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q
```

Automated tests use an in-memory fake bus and never touch real hardware.

