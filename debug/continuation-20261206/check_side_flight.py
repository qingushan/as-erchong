"""验证绕障摇杆、跳跃、E并行，时长足够推足摇杆并保持到技能结束。"""
from check_navigation_equivalence import ROOT, load_method, make
from types import SimpleNamespace

path = ROOT / "res/task/AutoAnhei4Task.py"
build, _ = load_method(path, "AutoAnhei4Task", "make_lxmj_stick_path")
step, namespace = load_method(path, "AutoAnhei4Task", "navigate_lxmj_flora")
sidestep, _ = load_method(path, "AutoAnhei4Task", "get_lxmj_sidestep_target")
task = make(namespace)
task.center_x, task.center_y = 640, 360
task.make_lxmj_stick_path = lambda x, y, duration: build(task, x, y, duration)
task.get_lxmj_sidestep_target = lambda point, side: sidestep(task, point, side)
task.point, task.distance = SimpleNamespace(x=640, y=182), None
assert step(task) is True
for i, elapsed in enumerate((13, 26, 39, 52), 1):
    task.now = 1000 + elapsed
    task.calls.clear()
    assert step(task) is True
    stick, jump, skill = next(call[1] for call in task.calls if call[0] == "gesture")
    assert stick[0][1] == min(5600,1600+1000*i)
    assert jump[0] == (700,200) and skill[0] == (1100,1200)
    assert stick[0][1] >= 2300
    target_x = 109 if i % 2 else 309
    assert stick[2] == ("line", target_x, 553)
print("PASS: alternating wider side flights include jump/E with continuous full stick")
