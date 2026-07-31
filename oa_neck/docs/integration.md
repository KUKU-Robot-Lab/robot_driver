# Integration Guide

## Repository Ownership

`dynamixel-tools` owns generic DYNAMIXEL communication and administration:

- scan;
- health inspection;
- ID configuration;
- baud configuration;
- U2D2/OpenRB serial transport setup.

A consuming repository owns:

- motor role mapping such as pan, tilt, left, and right;
- robot joint limits and offsets;
- motion profiles and control loops;
- ROS nodes and launch files;
- calibration and perception logic;
- deployment-specific device configuration.

Do not copy files from `src/dynamixel_tools` into another repository. Install
the package and import its public API.

## Local Sibling Development

Example workspace:

```text
workspace/
├── dynamixel_tools/
├── sim2real/
└── robot_control/
```

Install the sibling checkout into a consumer virtual environment:

```bash
cd robot_control
python3 -m venv .venv
.venv/bin/pip install -e ../dynamixel_tools
```

Changes in the sibling package become visible immediately. The consumer does
not need a relative import or a modified `PYTHONPATH`.

## Pin a Git Revision

Applications should pin an immutable commit SHA or release tag rather than
following `main`.

Capture the current revision:

```bash
DYNAMIXEL_TOOLS_REV="$(git -C ../dynamixel_tools rev-parse HEAD)"
printf '%s\n' "$DYNAMIXEL_TOOLS_REV"
```

Install that revision:

```bash
python -m pip install \
  "dynamixel-tools @ git+https://github.com/divingyoon/dynamixel-tools.git@$DYNAMIXEL_TOOLS_REV"
```

A consumer may record the same PEP 508 URL in its requirements or project
metadata after replacing the shell variable with the actual SHA.

## Direct Python Integration

```python
from dynamixel_tools import DynamixelBus, inspect_health


def read_neck_health(port: str, baud: int, ids: tuple[int, ...]):
    with DynamixelBus(port) as bus:
        return inspect_health(bus, baud, ids)
```

Keep `port`, `baud`, IDs, and their robot roles in consumer configuration.

## Linux Device Access

Add the user to `dialout` once:

```bash
sudo usermod -aG dialout "$USER"
newgrp dialout
```

Discover stable device names:

```bash
ls -l /dev/serial/by-id/
```

Use the by-id path in persistent configurations. `/dev/ttyUSB0` and
`/dev/ttyACM0` are convenient interactive defaults but may change after
reconnection.

Check which process owns a port:

```bash
sudo fuser -v /dev/ttyUSB0
```

## Docker

Set the host device and `dialout` group ID:

```bash
export DXL_DEVICE=/dev/ttyUSB0
export DIALOUT_GID="$(getent group dialout | cut -d: -f3)"
```

Build and run:

```bash
docker compose -f docker/compose.example.yaml build
docker compose -f docker/compose.example.yaml run --rm dynamixel \
  dxl-scan --port /dev/dynamixel
```

For stable deployment, set `DXL_DEVICE` to the matching
`/dev/serial/by-id/...` path. The container does not require privileged mode.

An already running container cannot receive a new `--device` mapping. Recreate
the container after changing the device configuration.

## OpenRB-150 Bridge Setup

Install Arduino CLI using the official Arduino instructions, then configure
the ROBOTIS board index:

```bash
arduino-cli config init
arduino-cli config add board_manager.additional_urls \
  https://raw.githubusercontent.com/ROBOTIS-GIT/OpenRB-150/master/package_openrb_index.json
arduino-cli core update-index
arduino-cli core install arduino:samd@1.8.14
arduino-cli core install OpenRB-150:samd@0.2.1
arduino-cli lib install Dynamixel2Arduino@0.8.1
```

Upload the repository-bundled official bridge sketch:

```bash
scripts/upload_openrb_usb_bridge.sh \
  --port /dev/ttyACM0 \
  --arduino-cli "$(command -v arduino-cli)"
```

Use `--config-file` when Arduino CLI uses a non-default configuration:

```bash
scripts/upload_openrb_usb_bridge.sh \
  --port /dev/ttyACM0 \
  --config-file ./arduino-cli.yaml
```

The upload overwrites the current OpenRB firmware and requires typing `YES`.

The official bridge supports baud rates up to 1 Mbps. Use U2D2 to lower a
4 Mbps motor before switching interfaces.

## Hardware Validation Checklist

Run with one motor first:

```bash
dxl-scan --port /dev/ttyUSB0
dxl-health --port /dev/ttyUSB0 --baud 1000000 --ids 11
```

Proceed only when:

- the model number matches the physical label;
- supply voltage matches the exact motor variant;
- Hardware Error Status is clear;
- temperature is near ambient before motion;
- there is no abnormal heat, odor, smoke, or LED behavior.

Configuration commands are not motion commands. Robot-specific motion remains
in the consuming repository.
