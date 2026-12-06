# 独立设备测试工程入口。需要同目录的_sources.zip，不启动原工程UI或日常任务。
# 交接警告：当前入口重启会重新初始化8-1并再次按Q，可能取消同一副本已开的Q。
# 用户要求每副本只开一次；继续测试前先修复，详见同目录《交接记录.md》。
import builtins
import json
import math
import os
import time
import traceback
import zipfile

import cv2
import numpy as np
from ascript.android import screen
from ascript.android.system import KeyValue

ROOT = os.path.dirname(__file__)
with zipfile.ZipFile(os.path.join(ROOT, "_sources.zip")) as archive:
    archive.extractall(os.path.join(ROOT, "res"))
from .res.task.AutoAnhei4Task import AutoAnhei4Task

original_print = builtins.print
started = time.time()
deadline = started + 540  # 本轮最多9分钟，超时只停止，不自动重开或退出副本。
run_id = time.strftime("%H%M%S")


def debug_print(*args, **kwargs):
    original_print(*args, **kwargs)
    with open(os.path.join(ROOT, "hybrid.log"), "a", encoding="utf-8") as stream:
        stream.write(time.strftime("%H:%M:%S") + " | " + " ".join(str(arg) for arg in args) + "\n")


class Deadline(Exception):
    pass


class HybridTask(AutoAnhei4Task):
    def __init__(self, config):
        super().__init__(config)
        # 小地图参数来自上一轮1280×720实测；只在独立测试工程使用。
        radians = np.deg2rad(np.arange(360))[:, None]
        radius = np.arange(20, 31)[None, :]
        self.ring_x = np.rint(124 + np.cos(radians) * radius).astype(int)
        self.ring_y = np.rint(113 + np.sin(radians) * radius).astype(int)
        self.search_turns = 0  # 连续无可信朝向时只朝同一方向搜索，避免左右振荡。
        self.search_side = 1
        self.last_target_at = 0
        self.last_target_pixels = None
        self.last_nav_at = 0
        self.near_steps = 0
        self.transfers = 0
        self.combat_since = None
        self.status_at = 0
        self.forward_steps = 0
        self.in_navigation = False  # 飞行动作耗时超过5秒不代表新转场；由实际战斗切换判定。
        self.alignment_started = None  # 水平纠偏总计时，不能在“找回/丢失”之间无限刷新。
        self.enemy_checked_at = 0

    def sleep(self, seconds):
        if time.time() >= deadline:
            raise Deadline()
        time.sleep(seconds)
        if time.time() >= deadline:
            raise Deadline()

    def snapshot(self, label):
        screen.cache(False)
        frame = screen.capture_cv()
        cv2.imwrite(os.path.join(ROOT, run_id + "_" + label + ".jpg"), frame,
                    [cv2.IMWRITE_JPEG_QUALITY, 85])

    def minimap(self):
        screen.cache(False)
        frame = screen.capture_cv()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        brightness = gray[self.ring_y, self.ring_x]
        saturation = hsv[self.ring_y, self.ring_x, 1]
        mask = ((brightness >= 55) & (brightness <= 165) & (saturation <= 25))
        angles = np.flatnonzero(mask.sum(axis=1) >= 7)
        heading = None
        quality = 0
        if 40 <= len(angles) <= 110:
            radians = np.deg2rad(angles)
            sx, sy = float(np.cos(radians).sum()), float(np.sin(radians).sum())
            quality = math.hypot(sx, sy) / len(angles)
            if quality >= .87:
                heading = math.degrees(math.atan2(sy, sx)) % 360
        crop = frame[35:195, 44:205]
        blue, green, red = cv2.split(crop)
        mask = ((red >= 210) & (green >= 180) & (blue <= 235)
                & (green.astype("int16") - blue >= 18)).astype("uint8") * 255
        contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]
        candidates = []
        for contour in contours:
            x, y, width, height = cv2.boundingRect(contour)
            area = cv2.contourArea(contour)
            if (7 <= width <= 20 and 7 <= height <= 20 and 15 <= area <= 200
                    and .65 <= width / float(height) <= 1.5):
                tx, ty = x + (width - 1) / 2 + 44, y + (height - 1) / 2 + 35
                pixels = math.hypot(tx - 124, ty - 113)
                if 13 < pixels < 78:
                    candidates.append((tx, ty, pixels))
        target = candidates[0] if len(candidates) == 1 else None
        # 战斗时红色敌人小箭头比灰色扇形更容易定位；只统计小地图内、排除玩家中心。
        small = frame[40:190, 49:199]
        eb, eg, er = cv2.split(small)
        enemy_mask = ((er > 145) & (er.astype("int16") - eg > 60)
                      & (er.astype("int16") - eb > 35)).astype("uint8")
        ey, ex = np.nonzero(enemy_mask)
        enemy = None
        if len(ex) >= 5:
            ex, ey = ex + 49, ey + 40
            valid = (ex - 124) ** 2 + (ey - 113) ** 2 > 9 ** 2
            if valid.sum() >= 5:
                enemy = [float(np.median(ex[valid])), float(np.median(ey[valid]))]
        error = None
        if heading is not None and target:
            desired = math.degrees(math.atan2(target[1] - 113, target[0] - 124)) % 360
            error = (desired - heading + 180) % 360 - 180
        return dict(heading=heading, error=error, target=target, enemy=enemy,
                    samples=len(angles), quality=round(quality, 3))

    def combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        now = time.time()
        if not self.in_navigation:
            self.in_navigation = True
            self.transfers += 1
            self.search_turns = 0
            self.near_steps = 0
            self.last_target_pixels = None
            self.combat_since = None
            self.alignment_started = None
            self.lxmj_alignment = None
            self.snapshot("transfer_%02d_start" % self.transfers)
            print("HYBRID_TRANSFER_START", self.transfers)
        self.last_nav_at = now
        state = self.minimap()
        point = self.find_lxmj_marker()
        print("HYBRID_NAV", self.transfers, json.dumps(state))
        if state["target"]:
            self.last_target_at = now
            self.last_target_pixels = state["target"][2]
            self.near_steps = 0
        # 近处菱形与中心图标重叠时短走，不能把它当成远处图标丢失而不停转镜头。
        if (not state["target"] and self.last_target_pixels is not None
                and self.last_target_pixels <= 20 and now - self.last_target_at < 6
                and self.near_steps < 6):
            self.near_steps += 1
            self.walk_to_w(250)
            return True
        if state["error"] is None and point:
            self.search_turns = 0
            return self.screen_step(point)
        if (state["error"] is not None and point and abs(state["error"]) > 90
                and abs(point.x - 640) <= 70 and point.y < 440):
            # 灰色背景可能冒充扇形；与屏幕前侧目标冲突时不据此强行转身。
            print("HYBRID_HEADING_CONFLICT_SCREEN_FALLBACK")
            return self.screen_step(point)
        if state["target"] is None:
            # 外缘标记可能被任务条裁去半个；此时改读屏幕图标，不能原地搜索整圈。
            point = self.find_lxmj_marker()
            if point:
                return self.screen_step(point)
        if state["error"] is None:
            self.search_turns += 1
            if self.search_turns <= 3:
                # 朝向短暂漏读时沿上次纠偏方向继续，不能固定右转抵消刚才的左转。
                if self.search_side > 0:
                    self.rotate_view_to_right(120, dur=300, after_sleep=.2)
                else:
                    self.rotate_view_to_left(120, dur=300, after_sleep=.2)
                return False
            print("HYBRID_SCREEN_FALLBACK")
            return super().combat_lxmj_go_to_next_map(dis, map_label)
        self.search_turns = 0
        error = state["error"]
        if abs(error) > 12:
            self.search_side = 1 if error > 0 else -1
            delta = round(max(12, min(120, abs(error) * 3.5)))
            if error > 0:
                self.rotate_view_to_right(delta, dur=300, after_sleep=.15)
            else:
                self.rotate_view_to_left(delta, dur=300, after_sleep=.15)
            return False
        # 小地图只负责水平朝向，不为读取距离反复抬低镜头。
        point = self.find_lxmj_marker()
        if self.lxmj_distance_checked_at is None or now - self.lxmj_distance_checked_at >= 2:
            self.lxmj_distance = self.read_next_map_dis(point, max_regions=1) if point else None
            self.lxmj_distance_checked_at = time.time()
            if self.lxmj_distance is not None and self.check_lxmj_stuck(self.lxmj_distance):
                return self.escape_lxmj_wall(point)
        distance = self.lxmj_distance
        print("HYBRID_MOVE", "meters", distance, "pixels", self.last_target_pixels)
        if distance is not None and distance > 50:
            self.fly_lxmj_long_distance()
        elif (distance is not None and distance <= 20) or self.last_target_pixels <= 24:
            self.walk_to_w(350)
        elif distance is not None:
            self.action_jump_fly(after_sleep=.35)
            self.skill_e(dur=350, after_sleep=.1)
        else:
            # 未知距离先短走验证平面进展，不盲目长飞。
            self.walk_to_w(600)
        return True

    def screen_step(self, point):
        # 只按水平误差对准，不追着图标纵坐标调镜头；不再用低位直接推断后方。
        if abs(point.x - 640) > 70:
            amount = max(8, min(70, round(abs(point.x - 640) * .22)))
            if point.x < 640:
                self.rotate_view_to_left(amount, dur=200, after_sleep=.15)
            else:
                self.rotate_view_to_right(amount, dur=200, after_sleep=.15)
            return False
        # 俯视会隐藏距离，也会削弱扇形可见度；前方高位图标仅抬一次很小的角度。
        if point.y < 240:
            self.rotate_view_to_top(25, dur=200, after_sleep=.15)
            point = self.find_lxmj_marker() or point
        distance = self.read_next_map_dis(point, max_regions=1)
        print("HYBRID_SCREEN_MOVE", point.x, point.y, distance)
        if distance is not None and self.check_lxmj_stuck(distance):
            return self.escape_lxmj_wall(point)
        if distance is not None and distance > 50:
            self.fly_lxmj_long_distance()
        elif distance is not None and distance <= 20:
            self.walk_to_w(350)
        else:
            self.action_jump_fly(after_sleep=.35)
            if distance is not None:
                self.skill_e(dur=350, after_sleep=.1)
        return True

    def combat_tick(self):
        self.in_navigation = False
        if self.combat_since is None:
            self.combat_since = time.time()
            self.snapshot("combat_%02d" % self.transfers)
            print("HYBRID_COMBAT_START", self.transfers)
        if time.time() - self.status_at >= 5:
            self.status_at = time.time()
            text = [r.text for r in self.ocr(rect=[145, 142, 410, 215]) or []]
            print("HYBRID_COMBAT_PROGRESS", self.transfers, text)
        if time.time() - self.enemy_checked_at >= 8:
            self.enemy_checked_at = time.time()
            state = self.minimap()
            if state["enemy"] and state["heading"] is not None:
                x, y = state["enemy"]
                desired = math.degrees(math.atan2(y - 113, x - 124)) % 360
                error = (desired - state["heading"] + 180) % 360 - 180
                print("HYBRID_FACE_ENEMIES", error, state["enemy"])
                # 最多3个镜头动作，只转向不盲目跨平台；下一次8秒后再检查。
                for _ in range(3):
                    if abs(error) <= 15:
                        break
                    amount = round(max(12, min(150, abs(error) * 3.5)))
                    if error > 0:
                        self.rotate_view_to_right(amount, dur=300, after_sleep=.15)
                    else:
                        self.rotate_view_to_left(amount, dur=300, after_sleep=.15)
                    state = self.minimap()
                    if state["heading"] is None:
                        break
                    error = (desired - state["heading"] + 180) % 360 - 180
        return super().combat_tick()


builtins.print = debug_print
task = None
try:
    raw = KeyValue.get("asdata", "{}")
    config = json.loads(raw) if isinstance(raw, str) else dict(raw)
    task = HybridTask(config)
    task.level = "螺旋迷境"
    task.get_level_type()
    task.set_skill_config({"name": "螺旋迷境", "role": "8"})
    print("HYBRID_RUN_START", run_id)
    result = task.commbat_lxmj()
    print("HYBRID_RESULT", result, "transfers", task.transfers,
          "elapsed", round(time.time() - started, 1))
except Deadline:
    print("HYBRID_DEADLINE", round(time.time() - started, 1))
except Exception:
    print("HYBRID_ERROR", traceback.format_exc())
finally:
    if task:
        task.snapshot("end")
    print("HYBRID_FINISHED", run_id)
    builtins.print = original_print
