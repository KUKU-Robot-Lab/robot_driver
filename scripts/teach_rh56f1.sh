#!/usr/bin/env bash
# Teach one arm of the RH56F1 robot by hand, with its hand: `robotctl teach` with the RH56F1 profile,
# the asset URDF and hand payload for gravity feedforward (sim2real pd_rh56f1.yaml gravity), and the hand
# on the sim2real EtherCAT node (g = grip, o = open).
#
#   scripts/teach_rh56f1.sh right goto   --name pour_start_right --execute   # tilt start pose, 0.1 rad/s
#   scripts/teach_rh56f1.sh right record --output places/holder1.npz --execute
#   scripts/teach_rh56f1.sh right replay --input places/holder1.npz --execute
#   scripts/teach_rh56f1.sh right hold   --execute
#
# Without --execute every stage is a dry run that publishes nothing.
#
# Before an --execute run the script checks the robot is in the state teaching needs, and refuses
# otherwise: ROS_DOMAIN_ID is the real domain, the side's joint_trajectory_controller is active (the
# stream goes there), its forward_effort_controller is active (gravity feedforward; load it with
# ros_ws/load_effort_controllers.sh <side>), and its forward_position_controller is NOT active (an
# engaged sim2real pd node owns the arm). Afterwards pd will not engage while the effort controller is
# active: ros_ws/load_effort_controllers.sh --unload <side>.
set -euo pipefail

usage() { sed -n 2,11p "$0" >&2; exit 2; }
[[ $# -ge 2 ]] || usage
SIDE=$1 STAGE=$2
shift 2
case "$SIDE" in right|left) ;; *) usage ;; esac
case "$STAGE" in hold|record|replay|goto|list) ;; *) usage ;; esac

ROOT=$(cd "$(dirname "$0")/.." && pwd)
URDF="$ROOT/../learning_ws/drl_ws/assets/robot/openarm_rh56f1_bi_rl/openarm_rh56f1_bi_rl.urdf"
# Hand payload [kg, com x y z in *_al_7] — sim2real deploy/policy_control/config/pd_rh56f1.yaml gravity.payload.
declare -A PAYLOAD=([right]="0.19158,0.014897,-0.031431,0.179734" [left]="0.19158,0.020847,0.011958,0.179547")
REAL_DOMAIN=50

ARGS=(teach "$STAGE" --profile openarm_rh56f1)
case "$STAGE" in
    hold|record) ARGS+=(--group "openarm_${SIDE}_arm" --hand "$SIDE" --gravity 1.0) ;;
    goto) ARGS+=(--group "openarm_${SIDE}_arm") ;;
esac
case "$STAGE" in hold|record|replay|goto) ARGS+=(--urdf "$URDF" --payload "${PAYLOAD[$SIDE]}") ;; esac

EXECUTE=false
for a in "$@"; do [[ "$a" == "--execute" ]] && EXECUTE=true; done

set +u
[[ -n "${AMENT_PREFIX_PATH:-}" ]] || source /opt/ros/humble/setup.bash
source "$ROOT/ros_ws/install/setup.bash"
set -u

if $EXECUTE; then
    if [[ "${ROS_DOMAIN_ID:-0}" != "$REAL_DOMAIN" ]]; then
        echo "refused: ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-unset}; the real robot is on $REAL_DOMAIN" >&2
        exit 3
    fi
    STATES=$(timeout 15 ros2 control list_controllers 2>&1) || {
        echo "refused: cannot list controllers: $STATES" >&2; exit 3; }
    state_of() { awk -v c="$1" '$1 == c { for (i = 2; i <= NF; i++) if ($i ~ /^(active|inactive|unconfigured|finalized)$/) print $i }' <<<"$STATES"; }
    need() {  # controller, wanted state ("active" or "not-active")
        local got; got=$(state_of "$1")
        if [[ "$2" == active && "$got" != active ]]; then
            echo "refused: $1 is ${got:-not loaded}, needs to be active" >&2; exit 3
        fi
        if [[ "$2" == not-active && "$got" == active ]]; then
            echo "refused: $1 is active — sim2real pd is engaged on this arm; release it first" >&2; exit 3
        fi
    }
    need "${SIDE}_joint_trajectory_controller" active
    need "${SIDE}_forward_position_controller" not-active
    need "${SIDE}_forward_velocity_controller" not-active
    need "${SIDE}_forward_effort_controller" active
    if [[ "$STAGE" == hold || "$STAGE" == record || "$STAGE" == replay ]]; then
        if ! timeout 5 ros2 topic echo --once "/hand_${SIDE}/angle_actual" > /dev/null 2>&1; then
            echo "refused: no /hand_${SIDE}/angle_actual — the ${SIDE} hand's EtherCAT node is not up" >&2
            exit 3
        fi
    fi
fi

cd "$ROOT"
exec env PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 -c 'import sys; from robot_control.cli import main; sys.exit(main(sys.argv[1:]))' "${ARGS[@]}" "$@"
