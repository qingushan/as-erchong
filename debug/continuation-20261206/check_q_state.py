"""无Android依赖的行为验证：副本级Q、重置/热重启以及拒绝释放时的冷却。"""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Store:
    data = {}

    @classmethod
    def save(cls, key, value):
        cls.data[key] = value

    @classmethod
    def get(cls, key, default):
        return cls.data.get(key, default)


class Base:
    def skill_q(self, after_sleep=1):
        self.presses += 1


def load_class(path, name, namespace):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
    return namespace[name]


Task = load_class(ROOT / "res/task/AutoAnhei4Task.py", "AutoAnhei4Task", {
    "BaseTask": Base, "KeyValue": Store, "json": json, "common_color": {},
    "print": lambda *args: None,
})
Controller = load_class(ROOT / "res/combat/local/CombatSkillController.py", "CombatSkillController", {})


def make_task():
    task = Task.__new__(Task)
    task.level = "螺旋迷境"
    task.lxmj_q_state = None
    task.lxmj_q_unknown_logged = False
    task.presses = 0
    task.now = 200000
    task.hud = True
    task.time = lambda: task.now
    task.find_my_color = lambda *args: task.hud
    task.is_text_re_in_ocr = lambda **kwargs: task.hud
    task.get_boss = lambda: None
    task.active_combat = Controller(task)
    task.active_combat.skill_type = "8-1"
    task.active_combat.skill_config = {"skill_q_max_time": 99999, "skill_q_last_time": 0}
    return task


task = make_task()
assert task.skill_q() is False and task.presses == 0  # 中途接管未知状态时不盲按。
task.begin_lxmj_run()
task.hud = False
assert task.active_combat._cast("skill_q", task.skill_q) is False
assert task.active_combat.skill_config["skill_q_last_time"] == 0
task.hud = True
assert task.active_combat._cast("skill_q", task.skill_q) is True
assert task.presses == 1
task.active_combat.skill_config["skill_q_last_time"] = 0  # 模拟configure/reset重建冷却。
assert task.active_combat._cast("skill_q", task.skill_q) is False
assert task.presses == 1
restarted = make_task()
assert restarted.skill_q() is False and restarted.presses == 0
restarted.begin_lxmj_run()
assert restarted.skill_q() is True and restarted.presses == 1
restarted.level = "委托-探险"
restarted.skill_q()
assert restarted.presses == 2  # 其他任务仍可正常按Q。
print("PASS: Q once per dungeon, HUD gating, cooldown reset, hot restart, new entry, other tasks")
