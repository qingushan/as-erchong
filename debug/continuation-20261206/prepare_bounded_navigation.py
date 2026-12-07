"""以v2为基础，只修复纠偏阻塞移动/恢复的控制流程。"""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[2]
path = root / "res/task/AutoAnhei4Task.py"
source = path.read_text(encoding="utf-8")
old = (root / "debug/continuation-20261206/formal-v2-AutoAnhei4Task.py").read_text(encoding="utf-8")
tree = ast.parse(old)
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "AutoAnhei4Task")
method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "navigate_lxmj_flora")
nav = "\n".join(old.splitlines()[method.lineno - 1:method.end_lineno]) + "\n"
nav = nav.replace("self.lxmj_simple_miss = 0\n            #", "self.lxmj_simple_miss = 0\n            self.lxmj_simple_alignment_steps = 0\n            #", 1)
nav = nav.replace(" > 100:", " > 140:").replace("超过100秒", "超过140秒")
start = nav.index("        if abs(point.x - 640) > 35:")
end = nav.index("        distance = self.read_next_map_dis", start)
alignment = nav[start:end]
alignment = alignment.replace("        if abs(point.x - 640) > 35:", "        forced = self.lxmj_simple_alignment_steps >= 6\n        if abs(point.x - 640) > 35 and not forced:")
alignment = alignment.replace("            amount =", "            self.lxmj_simple_alignment_steps += 1\n            amount =", 1)
alignment = alignment.replace("        if point.y >= 470:", "        if point.y >= 470 and not forced:\n            self.lxmj_simple_alignment_steps += 1")
nav = nav[:start] + alignment + nav[end:]
# 在水平纠偏前检查停滞，原版一直纠偏会跳过此分支。
start = nav.index("        if now - self.lxmj_simple_progress_at > 12:")
end = nav.index("        if distance is not None and distance <= 15:", start)
recovery = nav[start:end]
nav = nav[:start] + nav[end:]
recovery = recovery.replace("            self.lxmj_simple_progress_at = self.time()", "            self.lxmj_simple_progress_at = self.time()\n            self.lxmj_simple_alignment_steps = 0")
position = nav.index("        forced =")
nav = nav[:position] + recovery + nav[position:]
nav = nav.replace("        if distance is not None and distance <= 15:", '''        target_x, target_y = 209, 453
        if forced:
            dx, dy = point.x - 640, point.y - 360
            length = max(1, math.hypot(dx, dy))
            target_x = round(209 + dx / length * 100)
            target_y = round(553 + dy / length * 100)
            print("螺旋迷境纠偏已达6轮，定向移动", point.x, point.y)
        self.lxmj_simple_alignment_steps = 0
        if distance is not None and distance <= 15:''')
nav = nav.replace("            self.walk_to_w(300)", "            self.slide(209, 553, target_x, target_y, dur=300)")
nav = nav.replace("        walk.lineTo(209, 453)", "        walk.lineTo(target_x, target_y)")
current = ast.parse(source)
cls = next(n for n in current.body if isinstance(n, ast.ClassDef) and n.name == "AutoAnhei4Task")
method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "navigate_lxmj_flora")
lines = source.splitlines(keepends=True)
lines[method.lineno - 1:method.end_lineno] = [nav]
path.write_text("".join(lines), encoding="utf-8")
ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 8))
print("Bounded alignment navigation generated")
