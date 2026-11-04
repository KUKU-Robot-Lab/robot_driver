"""The RH56F1 hand in a teaching session: grip and open on a key, and the events in the file.

A taught place is an arm motion with two hand moments in it: the hand closes on the cup before the arm
moves, and opens over the holder so the cup drops in. The arm lanes record the motion; this module sends
the two hand moments and keeps their times, so a replay closes and opens the hand where the operator did.

The hand is not a ros2_control lane. On the RH56F1 robot it runs under the sim2real EtherCAT node, which
takes vendor angle registers (0.1 deg, larger = more open, slot order pinky first) on
``/hand_<side>/angle_set`` (rh56f1_interfaces/msg/SetAngle1). Poses here are in the asset's radians
(joint order thumb_1, thumb_2, index_1, middle_1, ring_1, pinky_1, 0 = open). The conversion reads
sim2real's hand map (``deploy/policy_control/config/rh56f1_hand_map.yaml``) and reproduces
``policy_control.rh56f1_map`` exactly: per-side calibration where the map has one, the command clipped
to the default register range, and an axis whose direction is unverified left alone (-1).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import yaml

from .layout import repository_root

N = 6
LEAVE = -1
SIDES = ("right", "left")
JOINT_ORDER = ("thumb_1", "thumb_2", "index_1", "middle_1", "ring_1", "pinky_1")
DEFAULT_MAP = (
    repository_root().parent / "sim2real" / "deploy" / "policy_control" / "config" / "rh56f1_hand_map.yaml"
)
#: The cocktail grasp contract's hand poses (sim2real rh_aglt_contract.json hand_open · hand_grip).
OPEN_RAD = (1.57, 0.0, 0.0, 0.0, 0.0, 0.0)
GRIP_RAD = (1.2, 0.24, 1.08, 1.08, 0.85, 0.85)
#: Vendor force-stop threshold [g] and speed (2000 = full stroke in 1 s), as sim2real pd sets them
#: (pd_rh56f1.yaml hand.hw_force · hw_speed) before its first angle command.
HW_FORCE = 600
HW_SPEED = 2000

GRIP, OPEN = "grip", "open"


class HandError(ValueError):
    pass


@dataclass(frozen=True)
class Axis:
    name: str
    slot: int
    rad: tuple[float, float]
    reg: tuple[float, float]
    verified: bool
    cmd: tuple[int, int] | None = None

    def to_reg(self, q: float) -> int:
        lo, hi = self.rad
        t = (float(np.clip(q, min(lo, hi), max(lo, hi))) - lo) / (hi - lo)
        r = int(round(self.reg[0] + t * (self.reg[1] - self.reg[0])))
        return int(np.clip(r, *self.cmd)) if self.cmd else r


@dataclass(frozen=True)
class HandMap:
    axes: Mapping[str, tuple[Axis, ...]]  # side -> axes in JOINT_ORDER

    def to_register(self, q: Sequence[float] | np.ndarray, side: str) -> list[int]:
        values = np.asarray(q, dtype=float).reshape(-1)
        if values.shape[0] != N or not np.all(np.isfinite(values)):
            raise HandError(f"a hand pose is {N} finite values, got {list(values)}")
        out = [LEAVE] * N
        for axis, value in zip(self.axes[side], values):
            out[axis.slot] = axis.to_reg(value) if axis.verified else LEAVE
        return out


def parse_map(raw: Mapping[str, Any]) -> HandMap:
    slots = list(raw["slot_order"])
    if tuple(raw["joint_order"]) != JOINT_ORDER or sorted(slots) != sorted(JOINT_ORDER):
        raise HandError(f"the hand map's joint order is not {JOINT_ORDER}")
    base = []
    for name in JOINT_ORDER:
        joint = raw["joints"][name]
        rad = (float(joint["rad"][0]), float(joint["rad"][1]))
        reg = (float(int(joint["reg"][0])), float(int(joint["reg"][1])))
        verified = joint.get("verified", False)
        if isinstance(verified, (list, tuple)):
            verified = set(verified) == set(SIDES)
        base.append(Axis(name, slots.index(name), rad, reg, bool(verified)))
    axes = {}
    calibration = raw.get("calibration") or {}
    for side in SIDES:
        out = []
        for axis in base:
            entry = (calibration.get(side) or {}).get(axis.name)
            if entry is None:
                out.append(axis)
                continue
            reg0, slope = float(entry["reg0"]), float(entry["deg_per_10reg"])
            if slope <= 0:
                raise HandError(f"calibration.{side}.{axis.name}: deg_per_10reg must be positive")
            end = axis.reg[1] + 50 * int(np.sign(axis.reg[1] - axis.reg[0]))
            q_end = float(np.radians((reg0 - end) * slope / 10.0))
            cmd = (int(min(axis.reg)), int(max(axis.reg)))
            out.append(Axis(axis.name, axis.slot, (0.0, q_end), (reg0, float(end)), axis.verified, cmd))
        axes[side] = tuple(out)
    return HandMap(axes)


def load_map(path: Path | None = None) -> HandMap:
    path = Path(path or DEFAULT_MAP)
    try:
        return parse_map(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, KeyError, TypeError, yaml.YAMLError) as error:
        raise HandError(f"cannot read the RH56F1 hand map {path}: {error}") from error


def parse_pose(text: str | None, default: Sequence[float], flag: str) -> np.ndarray:
    if text is None:
        return np.asarray(default, dtype=float)
    try:
        values = [float(v) for v in text.split(",")]
    except ValueError:
        raise HandError(f"{flag}: {text!r} is not six comma-separated numbers") from None
    if len(values) != N or not all(np.isfinite(values)):
        raise HandError(f"{flag} needs {N} values in {', '.join(JOINT_ORDER)} order, got {len(values)}")
    return np.asarray(values)


@dataclass(frozen=True)
class HandEvent:
    name: str  # GRIP or OPEN
    stamp_ns: int  # wall clock, the clock the arm's joint-state stamps run on
    pose: tuple[float, ...]  # rad, JOINT_ORDER


class Hand:
    """Sends a hand pose and remembers when. *publisher* takes the six registers."""

    def __init__(self, side: str, hand_map: HandMap, poses: Mapping[str, np.ndarray], publisher, clock_ns):
        if side not in SIDES:
            raise HandError(f"--hand is right or left, got {side!r}")
        self.side, self.map, self.poses = side, hand_map, dict(poses)
        self._publish, self._clock_ns = publisher, clock_ns
        self.events: list[HandEvent] = []
        for pose in self.poses.values():
            hand_map.to_register(pose, side)  # refuse a bad pose before the session

    def send(self, name: str, pose: Sequence[float] | None = None, record: bool = True) -> str:
        values = np.asarray(self.poses[name] if pose is None else pose, dtype=float)
        registers = self.map.to_register(values, self.side)
        self._publish(registers)
        if record:
            self.events.append(HandEvent(name, int(self._clock_ns()), tuple(float(v) for v in values)))
        return f"{self.side} hand {name}: registers {registers}"


class RosHandPublisher:
    """``/hand_<side>/angle_set`` on its own node; force and speed set once, as pd does."""

    def __init__(self, side: str):
        import rclpy
        from rh56f1_interfaces.msg import SetAngle1, SetForce1, SetSpeed1

        if not rclpy.ok():
            rclpy.init()
        self._rclpy = rclpy
        self._node = rclpy.create_node(f"robotctl_teach_hand_{side}")
        self._angle_type = SetAngle1
        self._angle = self._node.create_publisher(SetAngle1, f"/hand_{side}/angle_set", 10)
        self._force = self._node.create_publisher(SetForce1, f"/hand_{side}/force_set", 10)
        self._speed = self._node.create_publisher(SetSpeed1, f"/hand_{side}/speed_set", 10)
        self._settings = ((self._force, SetForce1, HW_FORCE), (self._speed, SetSpeed1, HW_SPEED))
        self._configured = False

    def __call__(self, registers: Sequence[int]) -> None:
        if not self._configured:
            for publisher, kind, value in self._settings:
                message = kind()
                message.joint_values = [int(value)] * N
                publisher.publish(message)
            self._configured = True
        message = self._angle_type()
        message.joint_values = [int(r) for r in registers]
        self._angle.publish(message)

    def close(self) -> None:
        self._node.destroy_node()


# --- events in a recording -------------------------------------------------------------------


def event_arrays(side: str | None, events: Sequence[HandEvent]) -> dict[str, np.ndarray]:
    """The npz fields a recording carries for its hand; none when there is no hand."""
    if side is None:
        return {}
    return {
        "hand_side": np.array(side),
        "hand_event_names": np.array([event.name for event in events], dtype=str),
        "hand_event_ns": np.array([event.stamp_ns for event in events], dtype=np.int64),
        "hand_event_rad": np.array([event.pose for event in events], dtype=float).reshape(-1, N),
    }


def read_events(raw) -> tuple[str | None, list[HandEvent]]:
    if "hand_side" not in raw:
        return None, []
    events = [
        HandEvent(str(name), int(stamp), tuple(float(v) for v in pose))
        for name, stamp, pose in zip(raw["hand_event_names"], raw["hand_event_ns"], raw["hand_event_rad"])
    ]
    return str(raw["hand_side"]), events


@dataclass(frozen=True)
class PlacedEvent:
    """An event on the replay's sample grid: before the motion (index -1), or at a motion sample."""

    index: int
    event: HandEvent


def place_events(events: Sequence[HandEvent], first_ns: int, last_ns: int, rate: float, speed: float,
                 count: int) -> list[PlacedEvent]:
    """Map event times onto the resampled motion. Still time was trimmed off both ends of the arm
    recording, so a grip taught before the arm moved lands before the motion, and an open taught after
    it stopped lands on the last sample."""
    placed = []
    for event in sorted(events, key=lambda e: e.stamp_ns):
        if event.stamp_ns <= first_ns:
            index = -1
        elif event.stamp_ns >= last_ns:
            index = count - 1
        else:
            index = min(count - 1, int(round((event.stamp_ns - first_ns) * 1e-9 / speed * rate)))
        placed.append(PlacedEvent(index, event))
    return placed
