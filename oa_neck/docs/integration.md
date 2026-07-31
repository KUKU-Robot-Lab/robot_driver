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

## SIM2REAL 헤드 캘리브레이션 및 노드 연결 확인

`dynamixel-tools`는 먼저 모터가 정상적으로 검색되고, ID/baud 설정이 일관된지
확인하는 데 사용한다. 이후 `sim2real`에서 로봇별 캘리브레이션 UI, YAML 파일,
제어 노드를 관리한다. 역할을 분리한다: 로봇별 제한각이나 제어 노드 로직을 이
범용 관리 패키지로 옮기지 않는다.

### 1. U2D2에서 모터별 기본 설정

모터를 하나씩 연결한다. 먼저 가능성이 높은 baud들을 스캔한다:

```bash
dxl-scan --port /dev/ttyUSB0 --bauds 57600,1000000,4000000
```

검색 예:

```text
baud=57600 id=4 model=1240 firmware=52
```

설정을 변경할 때는 반드시 스캔에서 발견된 ID를 사용한다. 스캔 결과가 `id=4`라면
`--ids 2`로 명령하지 않는다. 해당 ID의 모터가 없으므로 응답하지 않는다.

모터 baud를 `1000000`으로 변경한다:

```bash
dxl-set-baud \
  --port /dev/ttyUSB0 \
  --old-baud 57600 \
  --new-baud 1000000 \
  --ids 4
```

필요하면 baud 변경 후 원하는 고유 ID로 변경한다:

```bash
dxl-set-id \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --old-id 4 \
  --new-id 2
```

모든 모터에 대해 반복한다. 2축 헤드라면 모터 2개를 직렬로 연결한 뒤 둘 다
응답하는지 확인한다:

```bash
dxl-scan --port /dev/ttyUSB0 --bauds 1000000
dxl-health --port /dev/ttyUSB0 --baud 1000000 --ids 1,2
```

예상 스캔 형태:

```text
baud=1000000 id=1 model=1240 firmware=52
baud=1000000 id=2 model=1240 firmware=52
```

동일한 모터를 U2D2와 OpenRB-150 `usb_to_dynamixel` bridge에서 모두 사용해야
한다면 `1000000` baud로 맞춘다. U2D2는 더 높은 baud도 가능하지만, OpenRB
bridge는 1 Mbps 경로로 취급한다.

### 2. SIM2REAL에서 절대 엔코더 범위 캘리브레이션

sibling 저장소인 `sim2real`에서 캘리브레이션 UI를 실행한다:

```bash
cd /home/yg/rl_ws/sim2real
python3 scripts/head_calibration_ui.py \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --ids 1,2 \
  --output /home/yg/rl_ws/sim2real/config/head_dynamixel_calibration.yaml
```

UI는 모터 자체 절대 엔코더 좌표계를 기준으로 동작한다:

```text
0 deg   -> tick 0
180 deg -> tick 2048
360 deg -> tick 4095
```

UI에서 수행할 작업:

- 각 축을 움직이며 실제 물리 방향을 확인한다.
- 안전한 물리 제한 위치를 기준으로 `min_deg`, `max_deg`를 설정한다.
- UI상 양의 방향과 실제 모터 방향이 반대라면 `inverted: true`로 설정한다.
- 헤드 또는 모터 파트별로 YAML 파일을 하나씩 저장한다.

YAML 예:

```yaml
port: /dev/ttyUSB0
baud: 1000000
motors:
  pan:
    id: 1
    min_deg: 45.0
    max_deg: 135.0
    inverted: false
  tilt:
    id: 2
    min_deg: 105.0
    max_deg: 325.0
    inverted: false
```

파트가 여러 개라면 파일을 분리하고, 실행 시 해당 파트의 YAML을 넘긴다:

```text
config/head_front.yaml
config/head_left.yaml
config/head_right.yaml
config/neck_camera.yaml
```

`motors:` 아래 순서가 comma-separated 명령 offset의 순서를 정의한다. 작업자가
헷갈리지 않도록 `pan`, `tilt`처럼 이름과 순서를 안정적으로 유지한다.

### 3. SIM2REAL 위치 홀드 노드 실행

YAML 파일을 만든 뒤, 중앙 기준 offset을 명령한다:

```bash
cd /home/yg/rl_ws/sim2real
source /opt/ros/humble/setup.bash

python3 scripts/head_position_hold_node.py \
  --ros-args \
  -p calibration_file:=/home/yg/rl_ws/sim2real/config/head_dynamixel_calibration.yaml \
  -p offsets_deg:=0,0
```

`offsets_deg:=0,0`은 각 축에 저장된 범위의 중앙을 의미한다. 위 YAML 예시 기준:

```text
pan center  = (45 + 135) / 2 = 90 deg
tilt center = (105 + 325) / 2 = 215 deg
```

해당 중앙점 기준으로 양수/음수 offset을 명령한다:

```bash
python3 scripts/head_position_hold_node.py \
  --ros-args \
  -p calibration_file:=/home/yg/rl_ws/sim2real/config/head_dynamixel_calibration.yaml \
  -p offsets_deg:=10,-20
```

노드는 이 offset을 다시 모터 절대 엔코더 각도로 변환하고 `Goal Position`에
쓴다. 이후 토크를 켠 상태로 유지해서 모터가 위치를 hold한다. YAML에 저장된
범위를 벗어나는 명령은 거부한다.

쉘에서 파일 경로는 하나의 argument로 유지해야 한다. 아래는 올바른 예다:

```bash
-p calibration_file:=/home/yg/rl_ws/sim2real/config/head_dynamixel_calibration.yaml
```

아래는 잘못된 예다. 디렉터리만 파라미터로 전달되고, YAML 파일명은 별도 쉘
명령으로 실행된다:

```bash
-p calibration_file:=/home/yg/rl_ws/sim2real/config/
head_dynamixel_calibration.yaml
```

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
