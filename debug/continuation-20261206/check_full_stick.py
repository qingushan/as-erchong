"""固定摇杆从满幅开始并覆盖起跳；近点停滞改飞跃。"""
from check_navigation_equivalence import ROOT, load_method, make
from types import SimpleNamespace

step, namespace = load_method(ROOT / "debug/continuation-20261206/formal-v7-AutoAnhei4Task.py", "AutoAnhei4Task", "navigate_lxmj_flora")
task = make(namespace)
task.point, task.distance = SimpleNamespace(x=640, y=182), 80
assert step(task) is True
gesture = next(call for call in task.calls if call[0] == "gesture")
walk, jump, skill = gesture[1]
assert walk[1] == ("move", 209, 453) and walk[2] == ("line", 210, 453)
assert jump[0][0] > walk[0][0] and skill[0][0] > jump[0][0]
task.distance = 12
task.now += 1
task.calls.clear()
assert step(task) is True
assert any(call[0] == "slide" and call[1][:2] == (209, 453) for call in task.calls)
task.now += 4
task.calls.clear()
assert step(task) is True
assert any(call[0] == "gesture" for call in task.calls), "近处停滞必须飞跃，不可无限短走"
task.now += 13
task.calls.clear()
assert step(task) is True
slide = next(call for call in task.calls if call[0] == "slide")
assert slide[1][:2] == (109, 553) and slide[1][2:] == (110, 553)
print("PASS: full joystick from gesture start, delayed jump/E, near-stall leap and full side recovery")
