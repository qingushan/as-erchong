"""Check diagonal target-directed recovery sweeps, durations and progress reset."""
from types import SimpleNamespace
from check_navigation_equivalence import ROOT, load_method, make

path = ROOT / "res/task/AutoAnhei4Task.py"
step, namespace = load_method(path, "AutoAnhei4Task", "navigate_lxmj_flora")
make_path, _ = load_method(path, "AutoAnhei4Task", "make_lxmj_stick_path")
sidestep, _ = load_method(path, "AutoAnhei4Task", "get_lxmj_sidestep_target")


def ready_task():
    task = make(namespace)
    task.center_x, task.center_y = 640, 360
    task.make_lxmj_stick_path = lambda x, y, duration: make_path(task, x, y, duration)
    task.get_lxmj_sidestep_target = lambda point, side: sidestep(task, point, side)
    task.in_navigation = task.lxmj_in_navigation = True
    task.lxmj_simple_started = 950
    task.lxmj_simple_progress_at = 1000
    task.lxmj_simple_distance_at = 1000
    task.lxmj_simple_pitch_at = 1000
    task.lxmj_simple_pitch_nudges = 0
    task.lxmj_simple_side = 0
    task.lxmj_simple_side_best_distance = 80
    task.lxmj_simple_miss = task.lxmj_simple_alignment_steps = 0
    task.lxmj_simple_last_distance = 80
    task.lxmj_navigation_failed = False
    task.point = SimpleNamespace(x=640, y=300)
    task.distance = None
    task.now = 1013
    return task


task = ready_task()
for index, duration in enumerate((1200, 2400, 3600, 4800)):
    task.calls.clear()
    result = step(task)
    assert result is True, (index, result, task.now, task.lxmj_simple_started,
                            task.lxmj_simple_progress_at, task.lxmj_simple_distance_at,
                            task.lxmj_simple_side, task.calls[-4:])
    path_data = next(call[1][0] for call in task.calls if call[0] == "gesture")
    assert path_data[0] == (0, duration)
    expected = sidestep(task, task.point, -1)
    assert path_data[2] == ("line", expected[0], expected[1])
    assert expected[1] < 553  # retain forward motion while detouring
    task.now += 13
assert task.lxmj_simple_side == 4

task.calls.clear()
assert step(task) is True
path_data = next(call[1][0] for call in task.calls if call[0] == "gesture")
expected = sidestep(task, task.point, 1)
assert path_data[0] == (0, 1200) and path_data[2] == ("line", expected[0], expected[1])
assert expected[0] != sidestep(task, task.point, -1)[0]

# A 20m distance improvement starts a fresh sweep, so the next escape explores left again.
task.lxmj_simple_side = 4
task.lxmj_simple_progress_at = task.now
task.distance = 60
task.calls.clear()
assert step(task) is True and task.lxmj_simple_side == 0
task.distance = None
task.now += 13
task.calls.clear()
assert step(task) is True
path_data = next(call[1][0] for call in task.calls if call[0] == "gesture")
expected = sidestep(task, task.point, -1)
assert path_data[0] == (0, 1200) and path_data[2] == ("line", expected[0], expected[1])

# All marker quadrants produce a bounded diagonal vector with forward projection.
for point in (SimpleNamespace(x=640,y=182), SimpleNamespace(x=900,y=360),
              SimpleNamespace(x=640,y=500), SimpleNamespace(x=398,y=392)):
    task = ready_task()
    for side in (-1, 1):
        x, y = sidestep(task, point, side)
        fx, fy = point.x - 640, point.y - 360
        vx, vy = x - 209, y - 553
        assert 109 <= x <= 309 and 453 <= y <= 653
        assert vx * fx + vy * fy > 0
print("PASS: four-step target-directed diagonal sweep, then opposite-side sweep; meaningful progress resets recovery")
