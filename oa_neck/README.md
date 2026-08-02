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
.venv/bin/dxl-scan --port auto --bauds 57600,1000000,4000000
.venv/bin/dxl-set-baud --port auto --old-baud 57600 --new-baud 1000000 --ids 1
.venv/bin/dxl-scan --port auto --bauds 1000000
.venv/bin/dxl-health --port auto --baud 1000000 --ids 1,2
```

U2D2는 보통 `/dev/ttyUSB0`, OpenRB-150은 보통 `/dev/ttyACM0`이다. `--port auto`는
`/dev/serial/by-id`, `/dev/ttyACM0`, `/dev/ttyUSB0` 순서로 사용 가능한 포트를
찾는다. 포트가 확실하면 직접 지정해도 된다:

```bash
.venv/bin/dxl-scan --port /dev/ttyACM0 --bauds 1000000
.venv/bin/dxl-health --port /dev/ttyACM0 --baud 1000000 --ids 1,2
```

`sim2real`의 헤드 캘리브레이션 GUI로 `head_v1.yaml`을 확인/저장하는 예:

```bash
cd /home/usr/rl_ws/sim2real
/home/usr/rl_ws/dynamixel-tools/.venv/bin/python scripts/head_calibration_ui.py \
  --port auto \
  --baud 1000000 \
  --ids 1,2 \
  --output /home/usr/rl_ws/sim2real/config/head_v1.yaml
```

GUI에서 `Connect`를 누른 뒤 `Refresh Present`로 현재 엔코더 값을 확인한다.
`head_v1.yaml`은 unwrapped signed absolute encoder 기준값을 저장한다. 모터 한
바퀴는 기본적으로 `-180..0..+180 deg`로 보지만, 기구 범위가 경계를 지나면
`145..215 deg`처럼 `+180`을 넘겨서 연속 범위로 적는다. 이때 GUI와 위치 홀드
노드는 Extended Position Mode를 사용해서 `MIN -> MAX` 방향의 unwrapped tick을
그대로 보낸다.

```text
pan:  id=1, min_deg=<현장 확인값>, max_deg=<현장 확인값>, inverted=false
tilt: id=2, min_deg=-75.0,        max_deg=145.0,       inverted=false
```

중요한 기준은 `min_deg -> max_deg`가 실제 기구에서 허용된 이동 방향이라는
점이다. `min_deg`가 `max_deg`보다 크면 `+180/-180` 경계를 지나가는 directed
range로 해석한다. 예를 들어 `min_deg=90`, `max_deg=-90`이면 내부적으로
`90 -> 180 -> 270(=-90)` 구간으로 계산하고, 50% 위치는 `180(=-180)`이다.
Move 명령은 가장 가까운 각도로 가지 않고 이 unwrapped 범위의 목표 tick으로
간다. 실행 시에는 현재 encoder tick을 먼저 읽고, 현재 위치가 속한 range copy
안에서 목표 각도의 동등값을 고른다. 따라서 현재가 `-90`이고 목표가 `90`이면
목표를 `-270(=90)`으로 잡아 `-90 -> -180 -> 90` 방향으로 이동한다.

현재값을 실제 기구 끝점으로 맞춘 뒤 `Set Min = Current`, `Set Max = Current`,
`Save YAML` 순서로 저장한다. 저장된 YAML의 `port`도 실제 연결 포트
(`/dev/ttyACM0` 또는 `/dev/ttyUSB0`)와 일치해야 한다.

`dxl-health`에서 `hardware_status=0x01 errors=input_voltage`가 나오면 모터가
입력 전압 이상을 보고한 상태다. XC330-M288-T는 5 V급 모터이므로 idle에서
`voltage_v`가 4.6 V처럼 낮게 보이면 움직일 때 전압 강하로 알람이 날 수 있다.
기구 한계에 닿은 상태로 계속 move해도 같은 알람이 날 수 있으므로, 이 경우
모터 구동을 멈추고 전원 용량, 케이블 전압 강하, 커넥터 접촉, 축 걸림 또는
과부하를 먼저 확인한다.

캘리브레이션 이후 `sim2real` 제어 연결 확인 예:

```bash
cd /home/usr/rl_ws/sim2real
python3 scripts/head_position_hold_node.py \
  --ros-args \
  -p calibration_file:=/home/usr/rl_ws/sim2real/config/head_v1.yaml \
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
