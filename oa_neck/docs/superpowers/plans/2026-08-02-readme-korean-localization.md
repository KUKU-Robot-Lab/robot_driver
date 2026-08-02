# README 전체 한국어화 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `dynamixel-tools` README의 기술 내용과 구조를 보존하면서 전체 설명을 자연스러운 한국어로 번역하고, 검증된 설치·권한·SIM2REAL GUI 실행 절차를 반영한다.

**Architecture:** 문서 구조와 코드 블록은 유지하고 서술 텍스트만 한국어로 현지화한다. 설치와 GUI 실행 부분은 `dynamixel-tools`에서 시작하고, `dialout`이 적용된 동일 셸에서 절대경로의 GUI 스크립트를 실행하는 흐름으로 정정한다.

**Tech Stack:** Markdown, Bash 명령 예제, Git

## Global Constraints

- 셸 명령, 파일 경로, 패키지명, Python 식별자와 API 이름은 원문 그대로 유지한다.
- 안전 경고와 기존 수치 및 인자를 약화하거나 임의로 변경하지 않는다.
- DYNAMIXEL, U2D2, OpenRB-150, EEPROM, baud 등 고유명사와 기술 용어를 유지한다.
- GUI 실행 명령은 작업 디렉터리에 의존하지 않는 절대경로를 사용한다.

---

### Task 1: README 전체 한국어화 및 실행 절차 정정

**Files:**
- Modify: `README.md`
- Reference: `docs/superpowers/specs/2026-08-02-readme-korean-localization-design.md`

**Interfaces:**
- Consumes: 현재 README의 문서 구조, 명령 예제, 제품 안전 정보 및 Python API 목록
- Produces: 동일 기술 범위를 보존한 한국어 README와 재현 가능한 설치·GUI 실행 명령

- [x] **Step 1: README 전체 서술을 한국어로 번역한다**

제목과 본문을 자연스러운 한국어로 바꾸되 코드 블록, URL, 경로, Python 식별자는 유지한다. `Safety`, `Install on a New Desktop`, `Identify the Serial Port`, `Quick Start`, `U2D2 and OpenRB-150`, `Python API`, `Test`, 개발 구조 관련 모든 영문 설명을 빠짐없이 포함한다.

- [x] **Step 2: 설치 및 권한 적용 절차를 실제 흐름으로 정정한다**

설치는 다음 순서를 명시한다.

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

`newgrp dialout` 전에 시작한 터미널과 GUI에는 그룹 변경이 소급 적용되지 않으며, `id` 출력에서 `dialout`을 확인하도록 설명한다.

- [x] **Step 3: SIM2REAL GUI 실행 예제를 성공한 작업 위치로 정정한다**

다음처럼 `dynamixel-tools`에서 권한이 적용된 동일 셸을 사용하고 GUI 스크립트는 절대경로로 실행한다.

```bash
cd /home/usr/rl_ws/dynamixel-tools

.venv/bin/python \
  /home/usr/rl_ws/sim2real/scripts/head_calibration_ui.py \
  --port auto \
  --baud 1000000 \
  --ids 1,2 \
  --output /home/usr/rl_ws/sim2real/config/head_v1.yaml
```

- [x] **Step 4: 문서 무결성을 검증한다**

Run:

```bash
git diff --check -- README.md
rg -n '^## ' README.md
rg -n 'dynamixel_tools|dynamixel-tools|head_calibration_ui|dialout|newgrp|dxl-(scan|health|set-id|set-baud)' README.md
```

Expected: whitespace 오류 없음, 모든 주요 절 존재, 저장소명은 `dynamixel-tools`로 일관됨, 설치·CLI·GUI·권한 명령이 모두 검색됨.

- [ ] **Step 5: 문서 변경을 검토하고 커밋한다**

```bash
git diff -- README.md
git add README.md docs/superpowers/plans/2026-08-02-readme-korean-localization.md
git commit -m "docs: translate README to Korean"
```

- [ ] **Step 6: GitHub 게시 전 상태를 검증하고 push한다**

```bash
git status -sb
gh --version
gh auth status
git push origin main
```

Expected: 의도한 문서 변경만 커밋되어 있고, GitHub 인증이 유효하며 `main`이 `origin/main`으로 push됨.
