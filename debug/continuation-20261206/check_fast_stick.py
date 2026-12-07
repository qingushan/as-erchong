"""确认接管摇杆后在起跳前推足，后续保持满幅且不越出摇杆区域。"""
import math
from check_navigation_equivalence import ROOT, load_method, make
from types import SimpleNamespace

path = ROOT / "debug/continuation-20261206/formal-v8-AutoAnhei4Task.py"
make_path, _ = load_method(path, "AutoAnhei4Task", "make_lxmj_stick_path")
step, namespace = load_method(path, "AutoAnhei4Task", "navigate_lxmj_flora")
task = make(namespace)
task.make_lxmj_stick_path = lambda x, y, duration: make_path(task, x, y, duration)
task.point, task.distance = SimpleNamespace(x=640, y=182), 80
assert step(task) is True
walk, jump, skill = next(call[1] for call in task.calls if call[0] == "gesture")
points = [(p[1], p[2]) for p in walk[1:]]
assert points[0] == (209, 553) and points[1] == (209, 453)
length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))
arrival_ms = 2600 * 100 / length
assert arrival_ms < jump[0][0] < skill[0][0]
assert all(abs(x - 209) <= 2 and y == 453 for x, y in points[1:])
task.now += 13
task.calls.clear()
assert step(task) is True
side = next(call[1][0] for call in task.calls if call[0] == "gesture")
assert side[1] == ("move", 209, 553) and side[2] == ("line", 109, 553)
print("PASS: centre takeover, full stick at %.0fms before jump/E, bounded hold path and side recovery" % arrival_ms)
