# 独立设备测试工程入口。需要同目录的_sources.zip，不启动原工程UI或日常任务。
# Q状态使用独立KeyValue键；只在确认进入新副本后重置，同副本重启会恢复。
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
from ascript.android import action
from ascript.android.action import Path
from ascript.android.system import KeyValue

ROOT = os.path.dirname(__file__)
with zipfile.ZipFile(os.path.join(ROOT, "_sources.zip")) as archive:
    archive.extractall(os.path.join(ROOT, "res"))
from .res.task.AutoAnhei4Task import AutoAnhei4Task
from .res.assets.color import common_color
from .map_motion import calibrate, map_frame, map_translation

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
        self.pixel_samples = []  # 仅目标未饱和且距离OCR不可用时，观测真实平面推进。
        self.pixel_checked_at = 0
        self.distance_reference = None
        self.distance_progress_at = None
        self.distance_stalled = False
        self.near_anchor = None
        self.near_anchor_at = 0
        self.near_overhead = False
        self.unknown_moves = 0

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
        mask = ((brightness >= 55) & (brightness <= 210) & (saturation <= 55))
        hits = mask.sum(axis=1) >= 7
        # 灰色地形会产生离散杂点，分别评估连续扇形，不能把相反方向一起求均值。
        for i in range(360):
            if hits[i] and not hits[(i + 1) % 360]:
                for gap in range(1, 4):
                    if hits[(i + gap + 1) % 360]:
                        for j in range(1, gap + 1):
                            hits[(i + j) % 360] = True
                        break
        arcs = []
        for i in range(360):
            if hits[i] and not hits[(i - 1) % 360]:
                length = 0
                while length < 360 and hits[(i + length) % 360]:
                    length += 1
                arcs.append((length, i))
        arcs.sort(reverse=True)
        angles = np.array([], dtype=int)
        if (arcs and 40 <= arcs[0][0] <= 110
                and (len(arcs) == 1 or arcs[1][0] < arcs[0][0] * .6)):
            length, start = arcs[0]
            angles = (np.arange(length) + start) % 360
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
        # 外缘目标会变暗，不能只取白亮中心；先限小地图圆域，再取完整金色菱形。
        my, mx = np.indices(crop.shape[:2])
        radius_squared = (mx + 44 - 124) ** 2 + (my + 35 - 113) ** 2
        mask = ((red >= 150) & (green >= 130)
                & (green.astype("int16") - blue >= 15)
                & (red.astype("int16") - green >= 0)
                & (radius_squared < 78 ** 2) & (radius_squared > 13 ** 2)).astype("uint8") * 255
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
            pixels_squared = (ex - 124) ** 2 + (ey - 113) ** 2
            valid = (pixels_squared > 9 ** 2) & (pixels_squared < 70 ** 2)
            if valid.sum() >= 5:
                enemy = [float(np.median(ex[valid])), float(np.median(ey[valid]))]
        error = None
        if heading is not None and target:
            desired = math.degrees(math.atan2(target[1] - 113, target[0] - 124)) % 360
            error = (desired - heading + 180) % 360 - 180
        return dict(heading=heading, error=error, target=target, enemy=enemy,
                    samples=len(angles), quality=round(quality, 3))

    def combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        now = self.time()
        if not self.in_navigation:
            self.in_navigation = True
            self.transfers += 1
            self.combat_since = None
            self.simple_started = now
            self.simple_last_distance = None
            self.simple_progress_at = now
            self.simple_side = 0
            self.simple_miss = 0
            self.snapshot("transfer_%02d_start" % self.transfers)
            print("HYBRID_TRANSFER_START", self.transfers)
            for _ in range(3):
                self.rotate_view_to_down(400, dur=300, after_sleep=.2)
            self.rotate_view_to_top(300, dur=500, after_sleep=.5)
        if now - self.simple_started > 100:
            self.lxmj_navigation_failed = True
            print("SIMPLE_TIMEOUT", self.transfers)
            return False
        point = self.find_lxmj_marker()
        if not point:
            self.simple_miss += 1
            if self.simple_miss >= 3:
                self.rotate_view_to_right(80, dur=200, after_sleep=.25)
                self.simple_miss = 0
            return False
        self.simple_miss = 0
        if abs(point.x - 640) > 65:
            amount = max(8, min(160, round(abs(point.x - 640) * .3)))
            if point.x > 640:
                self.rotate_view_to_right(amount, dur=200, after_sleep=.3)
            else:
                self.rotate_view_to_left(amount, dur=200, after_sleep=.3)
            return False
        if point.y >= 470:
            print("SIMPLE_REAR", point.x, point.y)
            self.rotate_view_to_right(450, dur=500, after_sleep=.5)
            return False
        distance = self.read_next_map_dis(point, max_regions=1)
        print("SIMPLE_MOVE", self.transfers, point.x, point.y, distance)
        if distance is not None:
            if self.simple_last_distance is None or abs(distance - self.simple_last_distance) >= 3:
                self.simple_last_distance = distance
                self.simple_progress_at = now
        if now - self.simple_progress_at > 12:
            side = -1 if self.simple_side % 2 == 0 else 1
            self.simple_side += 1
            print("SIMPLE_SIDE", side)
            self.slide(209, 553, 209 + side * 100, 553, dur=1200)
            self.sleep(1.3)
            self.simple_progress_at = self.time()
            return True
        if distance is not None and distance <= 15:
            self.walk_to_w(300)
            self.sleep(.4)
            return True
        walk = Path(0, 2600)
        walk.moveTo(209, 553)
        walk.lineTo(209, 453)
        jump = Path(300, 200)
        jump.moveTo(1013, 421)
        jump.lineTo(1013, 321)
        skill = Path(700, 1600)
        x, y = self.action_button_position["小技能"]
        skill.moveTo(x, y)
        skill.lineTo(x + 1, y + 1)
        action.gesture([walk, jump, skill])
        self.sleep(2.8)
        return True

    def motion_combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        now = time.time()
        if not self.in_navigation:
            self.in_navigation = True
            self.transfers += 1
            self.combat_since = None
            self.motion_started = now
            self.motion_forward = getattr(self, "fixed_map_forward", None)
            self.motion_anchor = None
            self.motion_anchor_at = now
            self.motion_escape = 0
            self.motion_missing = 0
            self.motion_last_stick = None
            self.motion_last_pixels = None
            self.motion_last_at = 0
            self.snapshot("transfer_%02d_start" % self.transfers)
            print("HYBRID_TRANSFER_START", self.transfers)
            for _ in range(3):
                self.rotate_view_to_down(400, dur=300, after_sleep=.35)
        if now - self.motion_started > 120:
            print("MAP_NAV_TIMEOUT", self.transfers)
            self.lxmj_navigation_failed = True
            return False
        if self.motion_forward is None:
            self.motion_forward = calibrate(self)
            if self.motion_forward is None:
                self.walk_to_s(700)
                self.sleep(.8)
                self.action_jump_fly(after_sleep=.5)
                return False
            self.fixed_map_forward = self.motion_forward
        state = self.minimap()
        target = state["target"]
        if not target:
            self.motion_missing += 1
            if (self.motion_last_stick is not None and self.motion_last_pixels <= 24
                    and now - self.motion_last_at < 10 and self.motion_missing <= 8):
                tx, ty = self.motion_last_stick
                self.slide(self.walk_button_center_x, self.walk_button_center_y, tx, ty, dur=220)
                self.sleep(.3)
                return True
            if self.motion_missing >= 5:
                print("MAP_TARGET_MISSING")
                # 不拿丢失目标当0米。原地等待或小幅搜索后重校准相机坐标。
                self.walk_to_w(300)
                self.motion_missing = 0
            self.sleep(.2)
            return False
        self.motion_missing = 0
        self.motion_last_pixels = target[2]
        self.motion_last_at = now
        if self.motion_anchor is None or math.hypot(target[0] - self.motion_anchor[0], target[1] - self.motion_anchor[1]) > 2:
            self.motion_anchor = target[:2]
            self.motion_anchor_at = now
        forward = np.array(self.motion_forward)
        right = np.array([-forward[1], forward[0]])
        desired = np.array([target[0] - 124, target[1] - 113], dtype=float)
        desired /= max(1, np.linalg.norm(desired))
        sx, sy = float(np.dot(desired, right)), float(-np.dot(desired, forward))
        if now - self.motion_anchor_at > 7:
            side = -1 if self.motion_escape % 2 == 0 else 1
            print("MAP_SIDE_ESCAPE", self.transfers, side)
            sx, sy = side * -sy, side * sx
            self.motion_escape += 1
            self.motion_anchor_at = now
            duration = 1200 + min(self.motion_escape, 3) * 400
        else:
            duration = 900 if target[2] > 28 else 280
        tx = round(self.walk_button_center_x + sx * 100)
        ty = round(self.walk_button_center_y + sy * 100)
        self.motion_last_stick = (tx, ty)
        print("MAP_STICK", self.transfers, target, self.motion_forward, tx, ty, duration)
        before = map_frame()
        if target[2] > 30:
            duration = 2600
            walk = Path(0, duration)
            walk.moveTo(self.walk_button_center_x, self.walk_button_center_y)
            walk.lineTo(tx, ty)
            jump = Path(250, 200)
            x, y = self.action_button_position["跳跃"]
            jump.moveTo(x, y)
            jump.lineTo(x, y - 100)
            skill = Path(550, 1700)
            x, y = self.action_button_position["小技能"]
            skill.moveTo(x, y)
            skill.lineTo(x + 1, y + 1)
            action.gesture([walk, jump, skill])
        else:
            self.slide(self.walk_button_center_x, self.walk_button_center_y, tx, ty, dur=duration)
        self.sleep(duration / 1000 + .2)
        after = map_frame()
        measured = map_translation(before, after)
        velocity = np.array(measured["delta"], dtype=float)
        if np.linalg.norm(velocity) >= 2 and measured["improvement"] > .008:
            world_angle = math.atan2(velocity[1], velocity[0])
            stick_angle = math.atan2(sx, -sy)
            angle = world_angle - stick_angle
            self.motion_forward = [math.cos(angle), math.sin(angle)]
            self.fixed_map_forward = self.motion_forward
            print("MAP_MOTION_UPDATE", measured, self.motion_forward)
        return True

    def overhead_combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        now = time.time()
        if not self.in_navigation:
            self.in_navigation = True
            self.transfers += 1
            self.combat_since = None
            self.overhead_started = now
            self.overhead_missing = 0
            self.overhead_anchor = None
            self.overhead_anchor_at = now
            self.overhead_escape = 0
            self.overhead_last_jump = 0
            self.overhead_last_point = None
            self.snapshot("transfer_%02d_start" % self.transfers)
            print("HYBRID_TRANSFER_START", self.transfers)
            for _ in range(4):
                self.rotate_view_to_down(400, dur=300, after_sleep=.35)
        if now - self.overhead_started > 150:
            print("OVERHEAD_NAV_TIMEOUT", self.transfers)
            self.lxmj_navigation_failed = True
            return False
        point = self.find_lxmj_marker()
        if not point:
            self.overhead_missing += 1
            # 近处图标可能被角色挡住，短暂沿最后方向接近；不连续盲走。
            if self.overhead_last_point is not None and self.overhead_missing <= 3:
                self.walk_to_box(self.overhead_last_point, walk_time=200)
                self.sleep(.25)
            elif self.overhead_missing >= 5:
                self.rotate_view_to_right(40, dur=200, after_sleep=.25)
                self.overhead_missing = 0
            return False
        self.overhead_missing = 0
        self.overhead_last_point = point
        state = self.minimap()
        target = state["target"]
        # 极限俯视实测：前推600ms使地图平移(-4,-2)，实际前进约27度，
        # 同帧灰色扇形中心205.5度；俯视时扇形指向相机位置，实际前向须加180度。
        if target is not None and state["heading"] is not None:
            desired = math.degrees(math.atan2(target[1] - 113, target[0] - 124))
            forward = (state["heading"] + 180) % 360
            state["error"] = (desired - forward + 180) % 360 - 180
        if target is not None and target[2] > 25 and state["error"] is not None and abs(state["error"]) > 18:
            angle = state["error"]
            amount = round(min(250, max(12, abs(angle) * 3.2)))
            print("OVERHEAD_MINIMAP_ALIGN", angle, amount)
            if angle > 0:
                self.rotate_view_to_right(amount, dur=300, after_sleep=.4)
            else:
                self.rotate_view_to_left(amount, dur=300, after_sleep=.4)
            return False
        if (state["error"] is None and point.y > self.center_y + 70
                and target is not None and target[2] > 45):
            angle = math.degrees(math.atan2(point.x - self.center_x, self.center_y - point.y))
            amount = round(min(500, max(80, abs(angle) * 3.5)))
            print("OVERHEAD_FACE_REAR", angle, amount)
            if angle > 0:
                self.rotate_view_to_right(amount, dur=450, after_sleep=.5)
            else:
                self.rotate_view_to_left(amount, dur=450, after_sleep=.5)
            for _ in range(2):
                self.rotate_view_to_down(400, dur=300, after_sleep=.35)
            return False
        anchor = (target[0], target[1]) if target else (point.x / 5, point.y / 5)
        if self.overhead_anchor is None or math.hypot(anchor[0] - self.overhead_anchor[0], anchor[1] - self.overhead_anchor[1]) > 2:
            self.overhead_anchor = anchor
            self.overhead_anchor_at = now
        elif now - self.overhead_anchor_at >= 7:
            # 沿目标射线的垂线侧移离开碰撞面，逐次换侧，不旋转镜头。
            dx, dy = point.x - self.center_x, point.y - self.center_y
            length = max(1, math.hypot(dx, dy))
            side = -1 if self.overhead_escape % 2 == 0 else 1
            tx = round(self.walk_button_center_x + side * -dy / length * 100)
            ty = round(self.walk_button_center_y + side * dx / length * 100)
            print("OVERHEAD_SIDE_ROUTE", self.transfers, side, anchor)
            duration = 1000 if self.overhead_escape == 0 else min(3500, 1500 + self.overhead_escape * 500)
            self.slide(self.walk_button_center_x, self.walk_button_center_y, tx, ty, dur=duration)
            self.sleep(duration / 1000 + .2)
            self.overhead_escape += 1
            self.overhead_anchor_at = self.time()
            return True
        dx, dy = point.x - self.center_x, point.y - self.center_y
        length = math.hypot(dx, dy)
        if length < 10:
            # 标记投影与角色重叠而阶段未改变时短跳，不能归一化零向量。
            self.action_jump_fly(after_sleep=.5)
            return True
        tx = round(self.walk_button_center_x + dx / length * 100)
        ty = round(self.walk_button_center_y + dy / length * 100)
        near = target is None or target[2] <= 30
        print("OVERHEAD_MOVE", self.transfers, point.x, point.y, target)
        if near:
            self.slide(self.walk_button_center_x, self.walk_button_center_y, tx, ty, dur=300)
            self.sleep(.4)
        else:
            # 从起跳前开始维持移动方向，避免先原地起跳再撞到平台侧壁。
            walk = Path(0, 2600)
            walk.moveTo(self.walk_button_center_x, self.walk_button_center_y)
            walk.lineTo(tx, ty)
            jump = Path(150, 200)
            x, y = self.action_button_position["跳跃"]
            jump.moveTo(x, y)
            jump.lineTo(x, y - 100)
            skill = Path(550, 1700)
            x, y = self.action_button_position["小技能"]
            skill.moveTo(x, y)
            skill.lineTo(x + 1, y + 1)
            action.gesture([walk, jump, skill])
            self.sleep(2.8)
        return True

    def legacy_combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        now = time.time()
        if not self.in_navigation:
            self.in_navigation = True
            self.transfers += 1
            self.search_turns = 0
            self.near_steps = 0
            self.last_target_pixels = None
            self.pixel_samples = []
            self.distance_reference = None
            self.distance_progress_at = None
            self.distance_stalled = False
            self.near_anchor = None
            self.near_overhead = False
            self.unknown_moves = 0
            self.combat_since = None
            self.alignment_started = None
            self.lxmj_alignment = None
            self.snapshot("transfer_%02d_start" % self.transfers)
            print("HYBRID_TRANSFER_START", self.transfers)
        self.last_nav_at = now
        if self.alignment_started is not None and now - self.alignment_started >= 25:
            print("HYBRID_ALIGNMENT_TIMEOUT", self.transfers)
            self.lxmj_navigation_failed = True
            return False
        state = self.minimap()
        point = self.find_lxmj_marker()
        print("HYBRID_NAV", self.transfers, json.dumps(state))
        if self.distance_stalled and point:
            if self.lxmj_last_escape_at is None or now - self.lxmj_last_escape_at >= 8:
                self.distance_stalled = False
                self.distance_progress_at = now
                print("HYBRID_DISTANCE_STUCK", self.distance_reference)
                self.snapshot("distance_stuck_%02d" % self.transfers)
                return self.escape_lxmj_wall(point)
        if state["target"]:
            self.last_target_at = now
            self.last_target_pixels = state["target"][2]
            self.near_steps = 0
        if state["target"] and (state["target"][2] <= 35
                                or (self.near_overhead and state["target"][2] <= 42)):
            # 近处直接推摇杆接近，不再为了水平对准反复转镜头而绕过目标。
            self.lxmj_alignment = None
            self.alignment_started = None
            x, y = state["target"][:2]
            if self.near_anchor is None or math.hypot(x - self.near_anchor[0], y - self.near_anchor[1]) > 1.5:
                self.near_anchor = (x, y)
                self.near_anchor_at = now
            elif now - self.near_anchor_at >= 6:
                self.near_anchor_at = now
                if self.lxmj_last_escape_at is None or now - self.lxmj_last_escape_at >= 8:
                    print("HYBRID_NEAR_STUCK", state["target"])
                    return self.escape_lxmj_wall(point)
            if state["error"] is not None and not self.near_overhead and not point:
                angle = math.radians(state["error"])
                tx = round(self.walk_button_center_x + math.sin(angle) * 100)
                ty = round(self.walk_button_center_y - math.cos(angle) * 100)
                print("HYBRID_NEAR_STICK", state["error"])
                self.slide(self.walk_button_center_x, self.walk_button_center_y, tx, ty, dur=250)
                return True
            if point:
                if not self.near_overhead:
                    self.rotate_view_to_down(400, dur=500, after_sleep=.2)
                    self.rotate_view_to_down(400, dur=500, after_sleep=.2)
                    self.near_overhead = True
                    return False
                print("HYBRID_NEAR_SCREEN_STICK", point.x, point.y)
                self.walk_to_box(point, walk_time=250)
                return True
        # 近处菱形与中心图标重叠时短走，不能把它当成远处图标丢失而不停转镜头。
        if (not state["target"] and self.last_target_pixels is not None
                and self.last_target_pixels <= 20 and now - self.last_target_at < 6
                and self.near_steps < 6):
            self.near_steps += 1
            self.alignment_started = None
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
            if self.alignment_started is None:
                self.alignment_started = now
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
            if self.alignment_started is None:
                self.alignment_started = now
            self.search_side = 1 if error > 0 else -1
            delta = round(max(12, min(120, abs(error) * 3.5)))
            if error > 0:
                self.rotate_view_to_right(delta, dur=300, after_sleep=.15)
            else:
                self.rotate_view_to_left(delta, dur=300, after_sleep=.15)
            return False
        self.alignment_started = None
        # 小地图只负责水平朝向，不为读取距离反复抬低镜头。
        point = self.find_lxmj_marker()
        if self.lxmj_distance_checked_at is None or now - self.lxmj_distance_checked_at >= 2:
            self.lxmj_distance = self.read_next_map_dis(point, max_regions=1) if point else None
            self.lxmj_distance_checked_at = time.time()
            if self.lxmj_distance is not None and self.check_lxmj_stuck(self.lxmj_distance):
                return self.escape_lxmj_wall(point)
        distance = self.lxmj_distance
        print("HYBRID_MOVE", "meters", distance, "pixels", self.last_target_pixels)
        if distance is None:
            self.unknown_moves += 1
            if self.unknown_moves >= 8:
                self.unknown_moves = 0
                print("HYBRID_UNKNOWN_DISTANCE_ROUTE")
                return self.escape_lxmj_wall(point)
        else:
            self.unknown_moves = 0
        if distance is None and state["target"] and state["target"][2] < 60:
            if now - self.pixel_checked_at >= 2:
                self.pixel_checked_at = now
                x, y = state["target"][:2]
                self.pixel_samples.append((now, x, y))
                self.pixel_samples = [p for p in self.pixel_samples if now - p[0] <= 12][-6:]
                samples = self.pixel_samples
                stable = (len(samples) >= 4 and samples[-1][0] - samples[0][0] >= 6
                          and max(p[1] for p in samples) - min(p[1] for p in samples) <= 1.5
                          and max(p[2] for p in samples) - min(p[2] for p in samples) <= 1.5)
                if stable and (self.lxmj_last_escape_at is None or now - self.lxmj_last_escape_at >= 8):
                    print("HYBRID_PIXEL_STUCK", samples)
                    self.snapshot("pixel_stuck_%02d" % self.transfers)
                    self.pixel_samples = []
                    return self.escape_lxmj_wall(point)
        else:
            self.pixel_samples = []
        if distance is not None and distance > 50:
            self.fly_lxmj_long_distance()
        elif ((distance is not None and distance <= 20)
              or (self.last_target_pixels is not None and self.last_target_pixels <= 24)):
            self.walk_to_w(350)
        elif distance is not None:
            self.action_jump_fly(after_sleep=.35)
            self.skill_e(dur=350, after_sleep=.1)
        else:
            # 未知距离先短走验证平面进展，不盲目长飞。
            self.walk_to_w(600)
        return True

    def read_next_map_dis(self, *args, **kwargs):
        value = super().read_next_map_dis(*args, **kwargs)
        if value is not None:
            now = time.time()
            if self.distance_reference is None or abs(value - self.distance_reference) >= 3:
                self.distance_reference = value
                self.distance_progress_at = now
                self.distance_stalled = False
            elif now - self.distance_progress_at >= 25:
                # 镜头恢复/长飞会超过原20秒观测间隔，独立记录长期无进展。
                self.distance_stalled = True
        return value

    def fly_lxmj_long_distance(self, side=None):
        # 实验：旧长飞只按E时反复原地升空，长按期间同时维持前推摇杆。
        self.rotate_view_to_top(40, dur=200, after_sleep=.2)
        if side == "left":
            self.rotate_view_to_left(100, dur=200, after_sleep=.15)
        elif side == "right":
            self.rotate_view_to_right(100, dur=200, after_sleep=.15)
        self.action_jump_fly(after_sleep=.35)
        walk = Path(0, 2000)
        walk.moveTo(self.walk_button_center_x, self.walk_button_center_y)
        walk.lineTo(self.walk_button_center_x, self.walk_button_center_y - 100)
        skill = Path(0, 2000)
        x, y = self.action_button_position["小技能"]
        skill.moveTo(x, y)
        skill.lineTo(x + 1, y + 1)
        print("HYBRID_FORWARD_E_FLIGHT", side)
        action.gesture([walk, skill])
        self.sleep(2)
        self.combat_left_click()
        self.sleep(2)
        self.lxmj_distance = None
        self.lxmj_distance_checked_at = None

    def escape_lxmj_wall(self, map_label=None):
        # 贴壁时仅转镜头起跳会反复顶墙；先用实际侧移离开碰撞面再前跳。
        point = map_label or self.find_lxmj_marker()
        side = "left" if self.lxmj_escape_side != "left" else "right"
        print("HYBRID_WALL_ROUTE", side)
        self.snapshot("wall_route_%02d_%s" % (self.transfers, side))
        offset = -100 if side == "left" else 100
        self.slide(self.walk_button_center_x, self.walk_button_center_y,
                   self.walk_button_center_x + offset, self.walk_button_center_y, dur=1300)
        self.sleep(1.7)
        self.action_jump_fly(after_sleep=.6)
        self.walk_to_w(1400)
        self.sleep(1.7)
        self.lxmj_escape_side = side
        self.lxmj_last_escape_at = time.time()
        self.lxmj_progress_samples = []
        self.lxmj_alignment = None
        self.alignment_started = None
        self.lxmj_distance = None
        self.lxmj_distance_checked_at = None
        return True

    def screen_step(self, point):
        # 回退使用正式分段纠偏，保留俯视前后复核、停滞与25秒总时限。
        if self.alignment_started is None:
            self.alignment_started = time.time()
        moved = super().combat_lxmj_go_to_next_map(map_label=point)
        if moved:
            self.alignment_started = None
        return moved

    def combat_tick(self):
        # 转场OCR消失不等于到了战斗区：必须有副本HUD和明确战斗文字/首领。
        if not self.find_my_color(common_color, "角色血条-绿色"):
            return False
        if self.in_navigation or self.combat_since is None:
            if not (self.is_text_re_in_ocr(rect=[144, 141, 410, 218], pattern="解锁")
                    or self.get_boss()):
                return False
        self.in_navigation = False
        if self.combat_since is None:
            self.combat_since = time.time()
            self.snapshot("combat_%02d" % self.transfers)
            print("HYBRID_COMBAT_START", self.transfers)
        if time.time() - self.status_at >= 5:
            self.status_at = time.time()
            text = [r.text for r in self.ocr(rect=[145, 142, 410, 215]) or []]
            print("HYBRID_COMBAT_PROGRESS", self.transfers, text)
        if False and time.time() - self.enemy_checked_at >= 8:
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
    print("HYBRID_Q_STATE", KeyValue.get("anhei4_lxmj_q_state", "{}"))
    # 选择页启动时进入新副本；副本中热重启不重新初始化Q。
    selection_ready = False
    for _ in range(5):
        screen.cache(False)
        words = [item.text for item in (task.ocr(rect=[0, 0, 1280, 720]) or [])]
        selection_ready = any("开始探索" in word for word in words)
        if selection_ready or task.find_my_color(common_color, "角色血条-绿色") or task.get_lxmj_result() is False:
            break
        task.sleep(.5)
    print("HYBRID_ENTRY_WORDS", words)
    if selection_ready:
        task.click(1119, 635, after_sleep=.3)
        if not task.await_until_color(common_color, "角色血条-绿色", time_out=60):
            raise RuntimeError("进入螺旋迷境失败")
        task.begin_lxmj_run()
        task.go_to_activate_level()
    elif task.get_lxmj_result() is False:
        if task.go_in_level() is False:
            raise RuntimeError("进入螺旋迷境失败")
        task.go_to_activate_level()
    elif not task.find_my_color(common_color, "角色血条-绿色"):
        raise RuntimeError("当前不是副本选择页或副本HUD，停止测试")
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
