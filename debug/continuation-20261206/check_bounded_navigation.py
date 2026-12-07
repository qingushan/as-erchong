"""验证连续纠偏上限和停滞优先恢复，避免等待完美对准阻塞整段。"""
from check_navigation_equivalence import ROOT, load_method, make
from types import SimpleNamespace

step, namespace = load_method(ROOT / "debug/continuation-20261206/formal-v6-AutoAnhei4Task.py", "AutoAnhei4Task", "navigate_lxmj_flora")
task = make(namespace)
task.point, task.distance = SimpleNamespace(x=430, y=250), None
for _ in range(6):
    task.calls.clear()
    assert step(task) is False
task.calls.clear()
assert step(task) is True
assert any(call[0] == "gesture" for call in task.calls)
task.now += 13
task.calls.clear()
assert step(task) is True
assert any(call[0] == "slide" and call[2]["dur"] == 1200 for call in task.calls)
task.now += 13
task.calls.clear()
assert step(task) is True
assert any(call[0] == "slide" and call[2]["dur"] == 2400 for call in task.calls)
task.now = 1141
assert step(task) is False and task.lxmj_navigation_failed
print("PASS: six repeated alignment steps lead to movement; stalled alignment triggers recovery before further turning; 140s timeout")
