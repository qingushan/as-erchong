"""边缘位置先调整仰角，前进只用受控满幅手势。"""
from check_navigation_equivalence import ROOT, GesturePath, load_method, make
from types import SimpleNamespace as Obj
from types import SimpleNamespace

path, namespace = load_method(ROOT / "debug/continuation-20261206/formal-v12-AutoAnhei4Task.py", "AutoAnhei4Task", "navigate_lxmj_flora")
stick, _ = load_method(ROOT / "res/task/AutoAnhei4Task.py", "AutoAnhei4Task", "make_lxmj_stick_path")

def task_at(x, y):
    task = make(namespace)
    task.make_lxmj_stick_path = lambda x,y,duration: stick(task,x,y,duration)
    task.in_navigation = True
    task.lxmj_in_navigation = True
    task.lxmj_simple_started = 990
    task.lxmj_simple_last_distance = None
    task.lxmj_simple_progress_at = 1000
    task.lxmj_simple_side = 0
    task.lxmj_simple_miss = 0
    task.lxmj_simple_alignment_steps = 0
    task.lxmj_simple_pitch_at = 0
    task.point = SimpleNamespace(x=x, y=y)
    task.distance = None
    # Leave the mock point outside the current upper-edge trigger, as a successful camera adjustment would.
    task.rotate_view_to_top = lambda amount, **kwargs: (task.calls.append(("rotate_view_to_top", (amount,), kwargs)), setattr(task.point, "y", 270))
    task.rotate_view_to_down = lambda amount, **kwargs: (task.calls.append(("rotate_view_to_down", (amount,), kwargs)), setattr(task.point, "y", 360))
    return task

for point, method_name, amount in [((640,220),"rotate_view_to_top",90),((640,410),"rotate_view_to_down",70)]:
    task=task_at(*point)
    assert path(task) is False
    assert any(call[0] == method_name and call[1][0] == amount for call in task.calls)
    task.calls.clear()
    task.now += 1
    task.now += 3
    assert path(task) is True
    assert any(call[0] == "gesture" for call in task.calls)
print("PASS: top/bottom markers adjust pitch then resume controlled traversal")
