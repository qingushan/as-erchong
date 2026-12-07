"""Unit-check the archived v13 short-exit approach and its one-shot timeout grace."""
from types import SimpleNamespace
from check_navigation_equivalence import ROOT, load_method, make

path = ROOT / "debug/continuation-20261206/formal-v13-AutoAnhei4Task.py"
step, namespace = load_method(path,
                              "AutoAnhei4Task", "navigate_lxmj_flora")
make_path, _ = load_method(path,
                           "AutoAnhei4Task", "make_lxmj_stick_path")


def ready_task(now, last_distance_at):
    task = make(namespace)
    task.make_lxmj_stick_path = lambda x, y, duration: make_path(task, x, y, duration)
    task.in_navigation = task.lxmj_in_navigation = True
    task.lxmj_simple_started = 1000
    task.lxmj_simple_progress_at = 1020
    task.lxmj_simple_last_distance = 10
    task.lxmj_simple_distance_at = last_distance_at
    task.lxmj_simple_near_goal_steps = 0
    task.lxmj_simple_near_goal_deadline = None
    task.lxmj_simple_side = task.lxmj_simple_miss = task.lxmj_simple_alignment_steps = 0
    task.lxmj_navigation_failed = False
    task.point = SimpleNamespace(x=640, y=340)
    task.distance = 10
    task.now = now
    return task


task = ready_task(1141, 1140)
assert step(task) is True and task.lxmj_navigation_failed is False
assert task.lxmj_simple_near_goal_deadline == 1176
paths = next(call[1] for call in task.calls if call[0] == "gesture")
assert paths[0][0][1] == 500  # 500ms short approach, even if distance just stopped improving.

task.now = 1142
task.lxmj_simple_distance_at = 1141
task.calls.clear()
assert step(task) is True
assert task.lxmj_simple_near_goal_deadline == 1176  # repeated close reads cannot extend the grace.

task.now = 1177
task.lxmj_simple_distance_at = 1142
assert step(task) is False and task.lxmj_navigation_failed is True

stale = ready_task(1141, 1100)
assert step(stale) is False and stale.lxmj_navigation_failed is True
print("PASS: <=15m always uses a short walk; recent proximity earns one fixed 35s grace; stale or expired approaches fail")
