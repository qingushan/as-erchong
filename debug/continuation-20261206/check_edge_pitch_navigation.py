"""Verify edge-pitch corrections are directional, distance-loss gated and capped."""
from types import SimpleNamespace
from check_navigation_equivalence import ROOT, load_method, make

step, namespace = load_method(ROOT / "res/task/AutoAnhei4Task.py",
                              "AutoAnhei4Task", "navigate_lxmj_flora")
stick, _ = load_method(ROOT / "res/task/AutoAnhei4Task.py",
                       "AutoAnhei4Task", "make_lxmj_stick_path")


def task_at(y, nudges=0):
    task = make(namespace)
    task.make_lxmj_stick_path = lambda x, y, duration: stick(task, x, y, duration)
    task.in_navigation = task.lxmj_in_navigation = True
    task.lxmj_simple_started = 900
    task.lxmj_simple_progress_at = 1009  # A sidestep reset must not mask a stale distance read.
    task.lxmj_simple_last_distance = 60
    task.lxmj_simple_side = task.lxmj_simple_miss = task.lxmj_simple_alignment_steps = 0
    task.lxmj_simple_pitch_at = 0
    task.lxmj_simple_pitch_nudges = nudges
    task.lxmj_simple_distance_at = 1000
    task.lxmj_simple_side_best_distance = 60
    task.lxmj_navigation_failed = False
    task.point = SimpleNamespace(x=640, y=y)
    task.distance = 60
    task.now = 1010
    return task


top = task_at(180)
assert step(top) is False
assert top.calls[-1][0] == "rotate_view_to_top" and top.calls[-1][1][0] == 50
assert top.lxmj_simple_pitch_nudges == 1
assert top.lxmj_simple_progress_at == 1009

bottom = task_at(480)
assert step(bottom) is False
assert bottom.calls[-1][0] == "rotate_view_to_down" and bottom.calls[-1][1][0] == 40

capped = task_at(180, nudges=3)
assert step(capped) is True
assert not any(call[0] in ("rotate_view_to_top", "rotate_view_to_down") for call in capped.calls)
assert any(call[0] == "gesture" for call in capped.calls)
print("PASS: missing-distance upper/lower-edge targets get one small correction despite sidestep timer resets; capped at three per segment")
