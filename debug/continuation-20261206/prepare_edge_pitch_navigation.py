"""Use at most three small camera-pitch corrections when the marker hugs a screen edge."""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[2]
target = root / "res/task/AutoAnhei4Task.py"
baseline = root / "debug/continuation-20261206/formal-v8-AutoAnhei4Task.py"
current = target.read_text(encoding="utf-8")
old = baseline.read_text(encoding="utf-8")


def get_method(source):
    cls = next(n for n in ast.parse(source, feature_version=(3, 8)).body
               if isinstance(n, ast.ClassDef) and n.name == "AutoAnhei4Task")
    return next(n for n in cls.body
                if isinstance(n, ast.FunctionDef) and n.name == "navigate_lxmj_flora")


old_node, new_node = get_method(old), get_method(current)
method = "\n".join(old.splitlines()[old_node.lineno - 1:old_node.end_lineno]) + "\n"
method = method.replace(
    "            self.lxmj_simple_alignment_steps = 0\n",
    "            self.lxmj_simple_alignment_steps = 0\n"
    "            self.lxmj_simple_pitch_at = 0\n"
    "            self.lxmj_simple_pitch_nudges = 0\n", 1)
edge = (
    "        if (self.lxmj_simple_pitch_nudges < 3\n"
    "                and now - self.lxmj_simple_progress_at >= 6\n"
    "                and now - self.lxmj_simple_pitch_at >= 8):\n"
    "            if point.y <= 190:\n"
    "                self.rotate_view_to_top(50, dur=250, after_sleep=0.3)\n"
    "                self.lxmj_simple_pitch_at = self.time()\n"
    "                self.lxmj_simple_pitch_nudges += 1\n"
    "                print(\"目标在画面上沿，有限抬镜头一次\", self.lxmj_simple_pitch_nudges)\n"
    "                return False\n"
    "            if point.y >= 470:\n"
    "                self.rotate_view_to_down(40, dur=250, after_sleep=0.3)\n"
    "                self.lxmj_simple_pitch_at = self.time()\n"
    "                self.lxmj_simple_pitch_nudges += 1\n"
    "                print(\"目标在画面下沿，有限压镜头一次\", self.lxmj_simple_pitch_nudges)\n"
    "                return False\n")
marker = (
    "        self.lxmj_simple_miss = 0\n"
    "        if now - self.lxmj_simple_progress_at > 12:\n")
assert method.count(marker) == 1
method = method.replace(marker, "        self.lxmj_simple_miss = 0\n" + edge
                       + "        if now - self.lxmj_simple_progress_at > 12:\n", 1)
lines = current.splitlines(keepends=True)
lines[new_node.lineno - 1:new_node.end_lineno] = [method]
target.write_text("".join(lines), encoding="utf-8")
ast.parse(target.read_text(encoding="utf-8"), feature_version=(3, 8))
print("Restored fixed v8 navigation; added at most three 50/40-pixel edge-pitch nudges, only after stalled movement")
