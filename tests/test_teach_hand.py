"""The RH56F1 hand in teaching: registers as sim2real sends them, and events placed on a replay."""

import sys

import numpy as np
import pytest

from robot_control import teach_hand as hand


@pytest.fixture(scope="module")
def hand_map():
    if not hand.DEFAULT_MAP.exists():
        pytest.skip(f"no sim2real hand map at {hand.DEFAULT_MAP}")
    return hand.load_map()


def _sim2real_map():
    root = hand.DEFAULT_MAP.parents[1]
    if not (root / "policy_control" / "rh56f1_map.py").exists():
        pytest.skip("sim2real policy_control is not beside robot_control")
    sys.path.insert(0, str(root))
    try:
        from policy_control import rh56f1_map
    except ImportError as error:
        pytest.skip(f"cannot import sim2real's map: {error}")
    finally:
        sys.path.remove(str(root))
    return rh56f1_map.load(hand.DEFAULT_MAP)


@pytest.mark.parametrize("side", hand.SIDES)
def test_registers_match_sim2real_for_the_contract_poses_and_a_sweep(hand_map, side):
    reference = _sim2real_map()
    poses = [hand.GRIP_RAD, hand.OPEN_RAD, (0.0,) * 6, (2.1, 0.5, 1.6, 1.6, 1.6, 1.6)]
    poses += [tuple(np.random.default_rng(i).uniform(0, 1.6, 6)) for i in range(20)]
    for pose in poses:
        assert hand_map.to_register(pose, side) == reference.to_register(pose, side=side), pose


def test_the_grip_closes_and_the_open_opens(hand_map):
    grip = hand_map.to_register(hand.GRIP_RAD, "right")
    opened = hand_map.to_register(hand.OPEN_RAD, "right")
    # Slots pinky..index: larger register = more open.
    assert all(g < o for g, o in zip(grip[:4], opened[:4]))


def test_a_bad_pose_is_refused():
    with pytest.raises(hand.HandError):
        hand.parse_pose("1,2,3", hand.GRIP_RAD, "--hand-grip")
    assert np.allclose(hand.parse_pose(None, hand.GRIP_RAD, "--hand-grip"), hand.GRIP_RAD)


def test_events_land_before_during_and_at_the_end_of_the_motion():
    s = 1_000_000_000
    events = [
        hand.HandEvent(hand.GRIP, 1 * s, hand.GRIP_RAD),
        hand.HandEvent(hand.OPEN, 4 * s, hand.OPEN_RAD),
        hand.HandEvent(hand.OPEN, 9 * s, hand.OPEN_RAD),
    ]
    placed = hand.place_events(events, first_ns=2 * s, last_ns=6 * s, rate=100, speed=1.0, count=401)
    assert [p.index for p in placed] == [-1, 200, 400]
    slower = hand.place_events(events[1:2], 2 * s, 6 * s, rate=100, speed=0.5, count=801)
    assert slower[0].index == 400


def test_event_arrays_round_trip(tmp_path):
    events = [hand.HandEvent(hand.GRIP, 5, hand.GRIP_RAD), hand.HandEvent(hand.OPEN, 9, hand.OPEN_RAD)]
    path = tmp_path / "e.npz"
    np.savez(path, **hand.event_arrays("left", events))
    with np.load(path, allow_pickle=False) as raw:
        side, back = hand.read_events(raw)
    assert side == "left" and back == events
    assert hand.event_arrays(None, events) == {}
