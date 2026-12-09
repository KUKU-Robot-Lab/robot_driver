# dynamixel-tools

공식 `usb_to_dynamixel` 브리지를 실행하는 U2D2 또는 OpenRB-150을 통해
ROBOTIS DYNAMIXEL Protocol 2.0 장치를 관리하는 이식성 높은 Python API와
명령줄 도구입니다.

이 저장소는 범용 버스 관리 기능만 포함합니다. 로봇별 관절 역할, 기구학,
제한값 및 모션 로직은 이 도구를 사용하는 로봇 저장소에서 관리합니다.

## 안전

> **XC330-M288-T는 5 V급 모터입니다.** 동작 전압 범위는 3.7–6.0 V이며
> 권장 전압은 5.0 V입니다. 전압 사양이 다른 XC330-T288-T와 혼동하지
> 마십시오.

- 모터를 연결하기 전에 정확한 모델명과 전원 사양을 확인하십시오.
- DYNAMIXEL 케이블이나 인터페이스를 변경하기 전에 모터 전원을 끄십시오.
- 발열, 냄새, 연기 또는 비정상적인 LED 동작이 발생하면 즉시 중지하십시오.
- 하드웨어 경고가 활성화된 동안에는 설정 명령이 EEPROM 쓰기를 거부합니다.

## 새 데스크톱에 설치

```bash
git clone https://github.com/divingyoon/dynamixel-tools.git
cd dynamixel-tools

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -e .

sudo usermod -aG dialout "$USER"
newgrp dialout
id
```

`id` 출력에 `dialout`이 있어야 직렬 포트를 열 수 있습니다. 그룹 변경은 이미
실행 중인 터미널이나 GUI 프로세스에 소급 적용되지 않습니다. `newgrp dialout`로
새 셸을 시작하거나 완전히 로그아웃한 뒤 다시 로그인하고, 권한이 적용된 셸에서
아래 명령을 실행하십시오.

설치를 확인합니다.

```bash
.venv/bin/dxl-scan --help
.venv/bin/dxl-health --help
.venv/bin/dxl-set-id --help
.venv/bin/dxl-set-baud --help
```

## 직렬 포트 식별

안정적인 by-id 경로를 우선 사용하십시오.

```bash
ls -l /dev/serial/by-id/
```

일반적인 포트는 다음과 같습니다.

- U2D2: `/dev/ttyUSB0`
- OpenRB-150: `/dev/ttyACM0`

접근 권한을 확인합니다.

```bash
test -r /dev/ttyUSB0 && test -w /dev/ttyUSB0
sudo fuser -v /dev/ttyUSB0
```

## 빠른 시작

일반적으로 사용하는 baud를 스캔합니다.

```bash
.venv/bin/dxl-scan --port /dev/ttyUSB0
```

상태를 읽습니다.

```bash
.venv/bin/dxl-health \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --ids 3,11
```

모터 하나의 ID를 변경합니다.

```bash
.venv/bin/dxl-set-id \
  --port /dev/ttyUSB0 \
  --baud 1000000 \
  --old-id 3 \
  --new-id 7
```

여러 모터의 baud를 4 Mbps에서 1 Mbps로 변경합니다.

```bash
.venv/bin/dxl-set-baud \
  --port /dev/ttyUSB0 \
  --old-baud 4000000 \
  --new-baud 1000000 \
  --ids 3,11
```

이 명령은 쓰기 전에 모든 대상 모터를 사전 점검하고, 토크를 끈 뒤 EEPROM
설정을 기록합니다. 이어서 새 baud로 다시 연결하고 모든 모터를 검증합니다.

## U2D2 및 OpenRB-150

U2D2는 4 Mbps를 지원합니다. 공식 OpenRB-150 `usb_to_dynamixel` 브리지는
최대 1 Mbps를 지원합니다. 모터가 현재 4 Mbps를 사용한다면 다음 순서로
진행하십시오.

1. U2D2를 통해 모터를 연결합니다.
2. `dxl-set-baud`로 baud를 1 Mbps로 변경합니다.
3. 모터 전원을 끕니다.
4. U2D2를 OpenRB-150으로 교체합니다.
5. `/dev/ttyACM0`을 스캔합니다.

저장소에 포함된 OpenRB 브리지를 업로드합니다.

```bash
scripts/upload_openrb_usb_bridge.sh \
  --port /dev/ttyACM0
```

Arduino CLI 사전 요구사항, Docker, Git 버전 고정 및 다른 저장소와의 연동
방법은 [docs/integration.md](docs/integration.md)를 참고하십시오.

## SIM2REAL 헤드 설정 흐름

이 저장소에서는 DYNAMIXEL을 연결하고 ID/baud를 맞춘 뒤, 노드 연결이
가능한지 확인하는 범용 설정 절차를 관리합니다. 실제 헤드 캘리브레이션 UI와
위치 홀드 제어 노드는 형상, 축 이름, 제한각, 동작 규칙이 로봇별로 다르기
때문에 형제 저장소인 `sim2real`에 둡니다.

권장 흐름은 다음과 같습니다.

1. U2D2에 모터를 하나씩 연결합니다.
2. 버스를 스캔하여 현재 ID와 baud를 확인합니다.
3. 모터마다 고유 ID를 부여하고, U2D2와 OpenRB-150에서 공통으로 사용하기
   위해 baud를 `1000000`으로 맞춥니다.
4. 모터 2개를 직렬로 연결한 뒤 `1000000` baud에서 둘 다 응답하는지
   확인합니다.
5. `sim2real` 캘리브레이션 UI에서 모터 자체 절대 엔코더를 기준으로 축 범위를
   설정하고 파트별 YAML 파일을 저장합니다.
6. `sim2real` 위치 홀드 노드에 해당 YAML 파일을 전달하여 중앙 기준 `-/+`
   각도로 제어 연결을 확인합니다.

이 저장소에서 수행하는 기본 확인 예시는 다음과 같습니다.

```bash
.venv/bin/dxl-scan --port auto --bauds 57600,1000000,4000000
.venv/bin/dxl-set-baud --port auto --old-baud 57600 --new-baud 1000000 --ids 1
.venv/bin/dxl-scan --port auto --bauds 1000000
.venv/bin/dxl-health --port auto --baud 1000000 --ids 1,2
```

U2D2는 보통 `/dev/ttyUSB0`, OpenRB-150은 보통 `/dev/ttyACM0`입니다.
`--port auto`는 `/dev/serial/by-id`, `/dev/ttyACM0`, `/dev/ttyUSB0` 순서로
사용 가능한 포트를 찾습니다. 포트가 확실하면 직접 지정해도 됩니다.

```bash
.venv/bin/dxl-scan --port /dev/ttyACM0 --bauds 1000000
.venv/bin/dxl-health --port /dev/ttyACM0 --baud 1000000 --ids 1,2
```

권한이 적용된 동일 터미널에서 `sim2real`의 헤드 캘리브레이션 GUI로
`head_v1.yaml`을 확인하고 저장하는 예시는 다음과 같습니다.

```bash
cd /home/usr/rl_ws/dynamixel-tools

.venv/bin/python \
  /home/usr/rl_ws/sim2real/scripts/head_calibration_ui.py \
  --port auto \
  --baud 1000000 \
  --ids 1,2 \
  --output /home/usr/rl_ws/sim2real/config/head_v1.yaml
```

GUI에서 `Connect`를 누른 뒤 `Refresh Present`로 현재 엔코더 값을 확인합니다.
`head_v1.yaml`은 unwrapped signed absolute encoder 기준값을 저장합니다. 모터 한
바퀴는 기본적으로 `-180..0..+180 deg`로 보지만, 기구 범위가 경계를 지나면
`145..215 deg`처럼 `+180`을 넘겨 연속 범위로 기록합니다. 이때 GUI와 위치
홀드 노드는 Extended Position Mode를 사용하여 `MIN -> MAX` 방향의 unwrapped
tick을 그대로 보냅니다.

```text
pan:  id=1, min_deg=<현장 확인값>, max_deg=<현장 확인값>, inverted=false
tilt: id=2, min_deg=-75.0,        max_deg=145.0,       inverted=false
```

중요한 기준은 `min_deg -> max_deg`가 실제 기구에서 허용된 이동 방향이라는
점입니다. `min_deg`가 `max_deg`보다 크면 `+180/-180` 경계를 통과하는 directed
range로 해석합니다. 예를 들어 `min_deg=90`, `max_deg=-90`이면 내부적으로
`90 -> 180 -> 270(=-90)` 구간으로 계산하며, 50% 위치는 `180(=-180)`입니다.
Move 명령은 가장 가까운 각도로 이동하지 않고 이 unwrapped 범위의 목표 tick으로
이동합니다. 실행할 때는 현재 encoder tick을 먼저 읽고, 현재 위치가 속한 range
copy 안에서 목표 각도의 동등값을 선택합니다. 따라서 현재가 `-90`이고 목표가
`90`이면 목표를 `-270(=90)`으로 정하여 `-90 -> -180 -> 90` 방향으로
이동합니다.

현재값을 실제 기구 끝점으로 맞춘 뒤 `Set Min = Current`, `Set Max = Current`,
`Save YAML` 순서로 저장합니다. 저장된 YAML의 `port`도 실제 연결 포트
(`/dev/ttyACM0` 또는 `/dev/ttyUSB0`)와 일치해야 합니다.

`dxl-health`에서 `hardware_status=0x01 errors=input_voltage`가 나오면 모터가
입력 전압 이상을 보고한 상태입니다. XC330-M288-T는 5 V급 모터이므로 유휴
상태에서 `voltage_v`가 4.6 V처럼 낮게 표시되면 움직일 때 전압 강하로 알람이
발생할 수 있습니다. 기구 한계에 닿은 상태로 계속 Move해도 같은 알람이 날 수
있으므로, 이 경우 모터 구동을 멈추고 전원 용량, 케이블 전압 강하, 커넥터 접촉,
축 걸림 또는 과부하를 먼저 확인하십시오.

캘리브레이션 이후 `sim2real` 제어 연결을 확인하는 예시는 다음과 같습니다.

```bash
cd /home/usr/rl_ws/sim2real
python3 scripts/head_position_hold_node.py \
  --ros-args \
  -p calibration_file:=/home/usr/rl_ws/sim2real/config/head_v1.yaml \
  -p offsets_deg:=0,0
```

이 모드에서 `offsets_deg:=0,0`은 각 축에 저장된 범위의 중앙을 의미합니다.
양수/음수 값은 이 중앙점을 기준으로 한 상대 각도이며, 노드는 YAML에 저장된
범위를 벗어나는 명령을 거부합니다.

## Python API

```python
from dynamixel_tools import DynamixelBus, inspect_health

with DynamixelBus("/dev/ttyUSB0") as bus:
    reports = inspect_health(bus, 1_000_000, (3, 11))

for report in reports:
    print(report.identity.dxl_id, report.input_voltage_v, report.errors)
```

공개 작업은 다음과 같습니다.

```python
from dynamixel_tools import (
    DynamixelBus,
    scan_bus,
    inspect_health,
    change_id,
    change_baud,
)
```

## 테스트

```bash
.venv/bin/pip install -e '.[test]'
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q
```

자동화 테스트는 메모리 내 가짜 버스를 사용하며 실제 하드웨어에는 접근하지
않습니다.
