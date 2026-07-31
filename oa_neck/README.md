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

## SIM2REAL 헤드 세팅 흐름

이 저장소에서는 다이나믹셀을 연결하고 ID/baud를 맞춘 뒤, 노드 연결이
가능한지 확인하는 범용 세팅 절차를 관리한다. 실제 헤드 캘리브레이션 UI와
위치 홀드 제어 노드는 형상, 축 이름, 제한각, 동작 규칙이 로봇별로 다르기
때문에 sibling 저장소인 `sim2real`에 둔다.

권장 흐름:

1. U2D2에 모터를 하나씩 연결한다.
2. bus를 스캔해서 현재 ID와 baud를 확인한다.
3. 모터마다 고유 ID를 부여하고, U2D2와 OpenRB-150에서 공통으로 쓰기 위해
   baud를 `1000000`으로 맞춘다.
4. 모터 2개를 직렬로 연결한 뒤 `1000000` baud에서 둘 다 응답하는지 확인한다.
5. `sim2real` 캘리브레이션 UI에서 모터 자체 절대 엔코더 기준으로 축 범위를
   잡고, 파트별 YAML 파일을 저장한다.
6. `sim2real` 위치 홀드 노드에 해당 YAML 파일을 넘겨 중앙 기준 `-/+` 각도로
   제어 연결을 확인한다.

이 저장소에서 수행하는 기본 확인 예:

```bash
dxl-scan --port /dev/ttyUSB0 --bauds 57600,1000000,4000000
dxl-set-baud --port /dev/ttyUSB0 --old-baud 57600 --new-baud 1000000 --ids 1
dxl-scan --port /dev/ttyUSB0 --bauds 1000000
dxl-health --port /dev/ttyUSB0 --baud 1000000 --ids 1,2
```

캘리브레이션 이후 `sim2real` 제어 연결 확인 예:

```bash
cd /home/yg/rl_ws/sim2real
python3 scripts/head_position_hold_node.py \
  --ros-args \
  -p calibration_file:=/home/yg/rl_ws/sim2real/config/head_dynamixel_calibration.yaml \
  -p offsets_deg:=0,0
```

이 모드에서 `offsets_deg:=0,0`은 각 축의 저장된 범위 중앙을 의미한다.
양수/음수 값은 이 중앙점 기준의 상대 각도이며, 노드는 YAML에 저장된 범위를
벗어나는 명령을 거부한다.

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
