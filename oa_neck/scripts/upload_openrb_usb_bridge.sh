#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKETCH_DIR="$REPO_ROOT/openrb/usb_to_dynamixel"
PORT="/dev/ttyACM0"
ARDUINO_CLI="${ARDUINO_CLI:-arduino-cli}"
FQBN="OpenRB-150:samd:OpenRB-150"
CONFIG_FILE=""
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: upload_openrb_usb_bridge.sh [options]

Compile and upload ROBOTIS usb_to_dynamixel to OpenRB-150.

Options:
  --port PATH          Serial port (default: /dev/ttyACM0)
  --arduino-cli PATH   Arduino CLI executable (default: arduino-cli)
  --config-file PATH   Optional Arduino CLI configuration
  --dry-run            Print resolved paths without compiling or uploading
  -h, --help           Show this help
EOF
}

while (($#)); do
  case "$1" in
    --port)
      PORT="${2:?--port requires a path}"
      shift 2
      ;;
    --arduino-cli)
      ARDUINO_CLI="${2:?--arduino-cli requires a path}"
      shift 2
      ;;
    --config-file)
      CONFIG_FILE="${2:?--config-file requires a path}"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "ERROR: unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

CLI_ARGS=()
if [[ -n "$CONFIG_FILE" ]]; then
  CLI_ARGS+=(--config-file "$CONFIG_FILE")
fi

if ((DRY_RUN)); then
  printf 'repo_root=%s\n' "$REPO_ROOT"
  printf 'sketch=%s\n' "$SKETCH_DIR"
  printf 'port=%s\n' "$PORT"
  printf 'arduino_cli=%s\n' "$ARDUINO_CLI"
  printf 'fqbn=%s\n' "$FQBN"
  exit 0
fi

if ! command -v "$ARDUINO_CLI" >/dev/null 2>&1; then
  echo "ERROR: Arduino CLI not found: $ARDUINO_CLI" >&2
  exit 1
fi
if [[ ! -f "$SKETCH_DIR/usb_to_dynamixel.ino" ]]; then
  echo "ERROR: bundled sketch not found: $SKETCH_DIR" >&2
  exit 1
fi
if [[ ! -e "$PORT" ]]; then
  echo "ERROR: serial port not found: $PORT" >&2
  exit 1
fi
if [[ ! -r "$PORT" || ! -w "$PORT" ]]; then
  echo "ERROR: serial port permission denied: $PORT" >&2
  exit 1
fi

echo "WARNING: this overwrites the current OpenRB-150 firmware."
read -r -p "Type YES to continue: " answer
if [[ "$answer" != "YES" ]]; then
  echo "Cancelled."
  exit 1
fi

BUILD_DIR="$(mktemp -d -t dynamixel-openrb-build.XXXXXX)"
cleanup() {
  rm -rf -- "$BUILD_DIR"
}
trap cleanup EXIT

"$ARDUINO_CLI" compile \
  "${CLI_ARGS[@]}" \
  --fqbn "$FQBN" \
  --build-path "$BUILD_DIR" \
  "$SKETCH_DIR"

"$ARDUINO_CLI" upload \
  "${CLI_ARGS[@]}" \
  --fqbn "$FQBN" \
  --port "$PORT" \
  --build-path "$BUILD_DIR" \
  --verify \
  "$SKETCH_DIR"

echo "OpenRB-150 usb_to_dynamixel upload complete."
