"""确认常规前进与近距离短步使用完整摇杆手势，丢标时不会误移动。"""
from check_navigation_equivalence import ROOT, load_method, make
from types import SimpleNamespace

path = ROOT / "res/task/AutoAnhei4Task.py"
step, namespace = load_method(path, "AutoAnhei4Task", "navigate_lxmj_flora")
make_path, _ = load_method(path, "AutoAnhei4Task", "make_lxmj_stick_path")
task = make(namespace)
task.center_x, task.center_y = 640, 360
task.make_lxmj_stick_path = lambda tx, ty, duration: make_path(task, tx, ty, duration)
task.get_lxmj_sidestep_target = lambda point, side: sidestep(task, point, side)
task.in_navigation = task.lxmj_in_navigation = True
task.lxmj_simple_started = 980
task.lxmj_simple_progress_at = task.lxmj_simple_distance_at = task.lxmj_simple_pitch_at = 1000
task.lxmj_simple_pitch_nudges = task.lxmj_simple_side = 0
task.lxmj_simple_side_best_distance = task.lxmj_simple_last_distance = None
task.lxmj_simple_miss = task.lxmj_simple_alignment_steps = 0
task.lxmj_navigation_failed = False
task.now = 1000
task.point, task.distance = SimpleNamespace(x=640, y=300), 60
assert step(task) is True
normal = next(call[1][0] for call in task.calls if call[0] == "gesture")
assert normal[0][1] == 2600
assert normal[2] == ("line", 209, 453)

task.now += 1
task.distance = 8
task.calls.clear()
assert step(task) is True
near = next(call[1][0] for call in task.calls if call[0] == "gesture")
assert near[0][1] == 300

task.point = None
task.calls.clear()
assert step(task) is False
assert not any(call[0] in ("gesture", "slide") for call in task.calls)
print("PASS: full-stick approach, 300ms near-goal step and no movement when the marker is missing")
