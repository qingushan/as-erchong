"""验证更精确的前进门槛及扩大绕障，防止左右等长原路返回。"""
from check_navigation_equivalence import ROOT, load_method, make
from types import SimpleNamespace

step, namespace = load_method(ROOT / "debug/continuation-20261206/formal-v4-AutoAnhei4Task.py", "AutoAnhei4Task", "navigate_lxmj_flora")
task = make(namespace)
task.point = SimpleNamespace(x=680, y=300)
task.distance = None
assert step(task) is False
assert not any(call[0] == "gesture" for call in task.calls), "40px误差应先纠偏"
task.point.x = 640
task.calls.clear()
assert step(task) is True
assert any(call[0] == "gesture" for call in task.calls)
offset = 0
offsets = []
for elapsed in (13, 26, 39, 52):
    task.now = 1000 + elapsed
    task.calls.clear()
    assert step(task) is True
    slides = [call for call in task.calls if call[0] == "slide"]
    assert len(slides) == 1
    _, points, options = slides[0]
    duration = options["dur"]
    assert duration <= 4800
    offset += (1 if points[2] > points[0] else -1) * duration
    offsets.append(offset)
assert offsets[1] > 0 and offsets[0] < 0, "第二次绕障必须越过原点搜索另一侧"
assert abs(offsets[2]) > abs(offsets[0]) and abs(offsets[3]) > abs(offsets[1])
task.now = 1101
assert step(task) is False and task.lxmj_navigation_failed
task = make(namespace)
task.point = SimpleNamespace(x=467, y=446)
task.distance = None
assert step(task) is False
turns = [call for call in task.calls if call[0] == "rotate_view_to_right"]
assert len(turns) == 1 and turns[0][1][0] == 450
assert not any(call[0] == "rotate_view_to_left" for call in task.calls)
task.calls.clear()
assert step(task) is False
assert step(task) is False
assert any(call[0] == "walk_to_w" for call in task.calls)
print("PASS: tighter alignment, progressively wider search on both sides, bounded gesture duration and navigation timeout")
print("PASS: lower target direction is handled before horizontal alignment; repeated lower targets eventually move")
