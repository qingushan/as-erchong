"""比较正式寻路与首个成功版本的手势、镜头及停滞恢复行为。"""
import ast
import math
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]


class GesturePath:
    def __init__(self, *timing):
        self.data = [timing]

    def moveTo(self, *point):
        self.data.append(("move",) + point)

    def lineTo(self, *point):
        self.data.append(("line",) + point)


def load_method(path, class_name, name):
    tree = ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 8))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name)
    namespace = {"Path": GesturePath, "action": None, "print": lambda *args: None, "math": math}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(path), "exec"), namespace)
    return namespace[name], namespace


old, old_ns = load_method(ROOT / "debug/continuation-20261206/first-success-entry.py", "HybridTask", "combat_lxmj_go_to_next_map")
new, new_ns = load_method(ROOT / "debug/continuation-20261206/formal-v1-AutoAnhei4Task.py", "AutoAnhei4Task", "navigate_lxmj_flora")


def make(namespace):
    task = SimpleNamespace(in_navigation=False, lxmj_in_navigation=False, transfers=0,
                           combat_since=None, lxmj_navigation_failed=False,
                           action_button_position={"小技能": (896, 638)}, calls=[], now=1000)
    task.lxmj_simple_pitch_at = 0
    task.lxmj_simple_pitch_nudges = 0
    task.lxmj_simple_distance_at = 1000
    task.time = lambda: task.now
    task.snapshot = lambda *args: None
    task.find_lxmj_marker = lambda: task.point
    task.read_next_map_dis = lambda *args, **kwargs: task.distance
    for name in ("rotate_view_to_down", "rotate_view_to_top", "rotate_view_to_left",
                 "rotate_view_to_right", "slide", "walk_to_w", "sleep"):
        setattr(task, name, lambda *args, _name=name, **kwargs: task.calls.append((_name, args, kwargs)))
    namespace["action"] = SimpleNamespace(gesture=lambda paths: task.calls.append(("gesture", [p.data for p in (paths if isinstance(paths, list) else [paths])])))
    return task


a, b = make(old_ns), make(new_ns)
scenarios = [(0, None, None), (1, None, None), (2, None, None),
             (3, (850, 300), None), (4, (350, 300), None),
             (5, (640, 480), None), (6, (640, 300), 70),
             (10, (640, 300), 64), (23, (640, 300), 64),
             (25, (640, 300), 12), (39, (640, 300), None),
             (101, (640, 300), 10)]
for elapsed, point, distance in scenarios:
    for task in (a, b):
        task.now = 1000 + elapsed
        task.point = SimpleNamespace(x=point[0], y=point[1]) if point else None
        task.distance = distance
        task.calls.clear()
    assert old(a) == new(b), (elapsed, "return")
    assert a.calls == b.calls, (elapsed, a.calls, b.calls)
    assert a.lxmj_navigation_failed == b.lxmj_navigation_failed
print("PASS: successful navigation and formal navigation produce identical actions across search, alignment, near/far movement, stalls and timeout")
