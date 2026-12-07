"""在70%版本上补高度调整；不再把所有转场保持固定偏低仰角。"""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[2]
path = root / "res/task/AutoAnhei4Task.py"
source = path.read_text(encoding="utf-8")
baseline = (root / "debug/continuation-20261206/formal-v8-AutoAnhei4Task.py").read_text(encoding="utf-8")
def method(text):
    cls = next(n for n in ast.parse(text).body if isinstance(n,ast.ClassDef) and n.name=="AutoAnhei4Task")
    return next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=="navigate_lxmj_flora")
node = method(baseline)
nav = "\n".join(baseline.splitlines()[node.lineno-1:node.end_lineno]) + "\n"
nav = nav.replace("self.lxmj_simple_alignment_steps = 0\n            #", "self.lxmj_simple_alignment_steps = 0\n            self.lxmj_simple_pitch_at = 0\n            #",1)
nav = nav.replace("        self.lxmj_simple_miss = 0\n        if now", '''        self.lxmj_simple_miss = 0
        # 上边缘菱形是视野外的方向提示，必须抬头找到实际目标高度。
        if point.y <= 200 and now - self.lxmj_simple_pitch_at >= 3:
            self.rotate_view_to_top(70, dur=250, after_sleep=0.3)
            self.lxmj_simple_pitch_at = self.time()
            return False
        if point.y >= 450 and now - self.lxmj_simple_pitch_at >= 3:
            self.rotate_view_to_down(50, dur=250, after_sleep=0.3)
            self.lxmj_simple_pitch_at = self.time()
            return False
        if now''')
current = method(source)
lines = source.splitlines(keepends=True)
lines[current.lineno-1:current.end_lineno]=[nav]
path.write_text("".join(lines),encoding="utf-8")
print("Restored v8 and added edge marker pitch recovery")
