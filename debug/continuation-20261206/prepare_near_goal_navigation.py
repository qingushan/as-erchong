"""Restore the fixed v8 camera logic, then improve near-exit traversal."""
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
    "            self.lxmj_simple_near_goal_steps = 0\n"
    "            self.lxmj_simple_near_goal_deadline = None\n"
    "            self.lxmj_simple_distance_at = None\n", 1)

timeout = (
    "        if now - self.lxmj_simple_started > 140:\n"
    "            self.lxmj_navigation_failed = True\n"
    "            print(\"螺旋迷境本段寻路超过140秒\")\n"
    "            return False\n")
timeout_replacement = (
    "        if now - self.lxmj_simple_started > 140:\n"
    "            near_age = (now - self.lxmj_simple_distance_at\n"
    "                        if self.lxmj_simple_distance_at is not None else 999)\n"
    "            if (self.lxmj_simple_near_goal_deadline is None\n"
    "                    and self.lxmj_simple_last_distance is not None\n"
    "                    and self.lxmj_simple_last_distance <= 15 and near_age <= 6):\n"
    "                self.lxmj_simple_near_goal_deadline = now + 35\n"
    "                print(\"接近出口，延长最后一段寻路35秒\")\n"
    "            if (self.lxmj_simple_near_goal_deadline is None\n"
    "                    or now > self.lxmj_simple_near_goal_deadline):\n"
    "                self.lxmj_navigation_failed = True\n"
    "                print(\"螺旋迷境本段寻路超过140秒且未接近出口\")\n"
    "                return False\n")
assert method.count(timeout) == 1
method = method.replace(timeout, timeout_replacement, 1)

stuck = (
    "        if now - self.lxmj_simple_progress_at > 12:\n"
    "            # 距离长期不变或不可读时交替横移，绕开直向飞跃无法越过的平台边。\n"
    "            side = -1 if self.lxmj_simple_side % 2 == 0 else 1\n"
    "            self.lxmj_simple_side += 1\n"
    "            # 等长左右移动会回到同一堵墙；逐次扩大横移才能搜索到两侧通路。\n"
    "            duration = min(4800, 1200 * self.lxmj_simple_side)\n"
    "            print(\"螺旋迷境扩大绕障\", side, duration)\n"
    "            action.gesture(self.make_lxmj_stick_path(209 + side * 100, 553, duration))\n"
    "            self.sleep(duration / 1000 + 0.1)\n"
    "            self.lxmj_simple_progress_at = self.time()\n"
    "            self.lxmj_simple_alignment_steps = 0\n"
    "            return True\n")
assert method.count(stuck) == 1
method = method.replace(stuck, "", 1)

distance_start = (
    "        print(\"螺旋迷境前进\", point.x, point.y, distance)\n"
    "        if distance is not None:\n")
distance_update = (
    "        print(\"螺旋迷境前进\", point.x, point.y, distance)\n"
    "        if distance is not None:\n"
    "            self.lxmj_simple_distance_at = now\n"
    "            previous_distance = self.lxmj_simple_last_distance\n"
    "            if distance <= 15:\n"
    "                if previous_distance is None or distance < previous_distance:\n"
    "                    self.lxmj_simple_last_distance = distance\n"
    "                    self.lxmj_simple_near_goal_steps = 0\n"
    "                    self.lxmj_simple_progress_at = now\n"
    "                self.lxmj_simple_near_goal_steps += 1\n"
    "            else:\n"
    "                self.lxmj_simple_near_goal_steps = 0\n")
assert method.count(distance_start) == 1
method = method.replace(distance_start, distance_update, 1)

near_old = (
    "        if (distance is not None and distance <= 15\n"
    "                and now - self.lxmj_simple_progress_at < 3):\n"
    "            action.gesture(self.make_lxmj_stick_path(target_x, target_y, 300))\n"
    "            self.sleep(0.4)\n"
    "            return True\n")
near_new = (
    "        if (distance is not None and distance <= 15\n"
    "                and self.lxmj_simple_near_goal_steps <= 3):\n"
    "            # Short walking steps are safer than another jump at the exit threshold.\n"
    "            action.gesture(self.make_lxmj_stick_path(target_x, target_y, 500))\n"
    "            self.sleep(0.6)\n"
    "            return True\n")
assert method.count(near_old) == 1
method = method.replace(near_old, near_new, 1)

recovery = stuck.replace(
    "        if now - self.lxmj_simple_progress_at > 12:\n",
    "        if (now - self.lxmj_simple_progress_at > 12\n"
    "                or self.lxmj_simple_near_goal_steps >= 4) and not (\n"
    "                distance is not None and distance <= 15\n"
    "                and self.lxmj_simple_near_goal_steps <= 3):\n", 1)
assert method.count(near_new) == 1
method = method.replace(near_new, recovery + near_new, 1)
assert "lxmj_simple_near_goal_deadline" in method

lines = current.splitlines(keepends=True)
lines[new_node.lineno - 1:new_node.end_lineno] = [method]
target.write_text("".join(lines), encoding="utf-8")
ast.parse(target.read_text(encoding="utf-8"), feature_version=(3, 8))
print("Restored v8 camera thresholds; close goals get short walks, recent close goals get one fixed 35s grace")
