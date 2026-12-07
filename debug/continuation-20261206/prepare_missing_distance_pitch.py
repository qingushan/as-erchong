"""Trigger small edge-pitch corrections from missing-distance time, independent of sidesteps."""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[2]
path = root / "res/task/AutoAnhei4Task.py"
source = path.read_text(encoding="utf-8")
tree = ast.parse(source, feature_version=(3, 8))
cls = next(n for n in tree.body
           if isinstance(n, ast.ClassDef) and n.name == "AutoAnhei4Task")
node = next(n for n in cls.body
            if isinstance(n, ast.FunctionDef) and n.name == "navigate_lxmj_flora")
method = "\n".join(source.splitlines()[node.lineno - 1:node.end_lineno]) + "\n"
method = method.replace(
    "            self.lxmj_simple_pitch_at = 0\n",
    "            self.lxmj_simple_pitch_at = 0\n"
    "            self.lxmj_simple_distance_at = now\n", 1)
method = method.replace(
    "                and now - self.lxmj_simple_progress_at >= 6\n"
    "                and now - self.lxmj_simple_pitch_at >= 8):\n",
    "                and now - self.lxmj_simple_distance_at >= 6\n"
    "                and now - self.lxmj_simple_pitch_at >= 8):\n", 1)
method = method.replace(
    "        if distance is not None:\n"
    "            if (self.lxmj_simple_last_distance is None\n",
    "        if distance is not None:\n"
    "            self.lxmj_simple_distance_at = now\n"
    "            if (self.lxmj_simple_last_distance is None\n", 1)
if "now - self.lxmj_simple_distance_at >= 6" not in method:
    raise RuntimeError("Could not install independent missing-distance trigger")
lines = source.splitlines(keepends=True)
lines[node.lineno - 1:node.end_lineno] = [method]
path.write_text("".join(lines), encoding="utf-8")
ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 8))
print("Pitch corrections now use time since last valid distance, not the sidestep reset timer")
