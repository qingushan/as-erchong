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
        radians = np.deg2rad(np.arange(360))[:, None]
        radius = np.arange(20, 31)[None, :]
        self.ring_x = np.rint(124 + np.cos(radians) * radius).astype(int)
        self.ring_y = np.rint(113 + np.sin(radians) * radius).astype(int)
        self.search_turns = 0
        self.search_side = 1
        self.last_target_at = 0
        self.last_target_pixels = None
        self.last_nav_at = 0
        self.near_steps = 0
        self.transfers = 0
        self.combat_since = None
        self.status_at = 0
        self.forward_steps = 0
        self.in_navigation = False
        self.alignment_started = None
        self.enemy_checked_at = 0
        self.pixel_samples = []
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
        cv2.imwrite(os.path.join(ROOT, run_id + '_' + label + '.jpg'), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])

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
            self.snapshot('transfer_%02d_start' % self.transfers)
            print('HYBRID_TRANSFER_START', self.transfers)
            for _ in range(3):
                self.rotate_view_to_down(400, dur=300, after_sleep=0.2)
            self.rotate_view_to_top(300, dur=500, after_sleep=0.5)
        if now - self.simple_started > 100:
            self.lxmj_navigation_failed = True
            print('SIMPLE_TIMEOUT', self.transfers)
            return False
        point = self.find_lxmj_marker()
        if not point:
            self.simple_miss += 1
            if self.simple_miss >= 3:
                self.rotate_view_to_right(80, dur=200, after_sleep=0.25)
                self.simple_miss = 0
            return False
        self.simple_miss = 0
        if abs(point.x - 640) > 65:
            amount = max(8, min(160, round(abs(point.x - 640) * 0.3)))
            if point.x > 640:
                self.rotate_view_to_right(amount, dur=200, after_sleep=0.3)
            else:
                self.rotate_view_to_left(amount, dur=200, after_sleep=0.3)
            return False
        if point.y >= 470:
            print('SIMPLE_REAR', point.x, point.y)
            self.rotate_view_to_right(450, dur=500, after_sleep=0.5)
            return False
        distance = self.read_next_map_dis(point, max_regions=1)
        print('SIMPLE_MOVE', self.transfers, point.x, point.y, distance)
        if distance is not None:
            if self.simple_last_distance is None or abs(distance - self.simple_last_distance) >= 3:
                self.simple_last_distance = distance
                self.simple_progress_at = now
        if now - self.simple_progress_at > 12:
            side = -1 if self.simple_side % 2 == 0 else 1
            self.simple_side += 1
            print('SIMPLE_SIDE', side)
            self.slide(209, 553, 209 + side * 100, 553, dur=1200)
            self.sleep(1.3)
            self.simple_progress_at = self.time()
            return True
        if distance is not None and distance <= 15:
            self.walk_to_w(300)
            self.sleep(0.4)
            return True
        walk = Path(0, 2600)
        walk.moveTo(209, 553)
        walk.lineTo(209, 453)
        jump = Path(300, 200)
        jump.moveTo(1013, 421)
        jump.lineTo(1013, 321)
        skill = Path(700, 1600)
        x, y = self.action_button_position['小技能']
        skill.moveTo(x, y)
        skill.lineTo(x + 1, y + 1)
        action.gesture([walk, jump, skill])
        self.sleep(2.8)
        return True

    def combat_tick(self):
        if not self.find_my_color(common_color, '角色血条-绿色'):
            return False
        if self.in_navigation or self.combat_since is None:
            if not (self.is_text_re_in_ocr(rect=[144, 141, 410, 218], pattern='解锁') or self.get_boss()):
                return False
        self.in_navigation = False
        if self.combat_since is None:
            self.combat_since = time.time()
            self.snapshot('combat_%02d' % self.transfers)
            print('HYBRID_COMBAT_START', self.transfers)
        if time.time() - self.status_at >= 5:
            self.status_at = time.time()
            text = [r.text for r in self.ocr(rect=[145, 142, 410, 215]) or []]
            print('HYBRID_COMBAT_PROGRESS', self.transfers, text)
        return super().combat_tick()

def wait_hud(task):
    stable = 0
    begin = time.time()
    while time.time() - begin < 60:
        screen.cache(False)
        hud = task.find_my_color(common_color, "角色血条-绿色")
        stable = stable + 1 if hud else 0
        if stable >= 2:
            return True
        time.sleep(.5)
    return False


def settle_failure(task):
    # 只有未结算的流程失败才退出当前副本，结算失败页不再点菜单。
    if task.get_lxmj_result() is not None:
        return
    task.click(40, 29, after_sleep=1)
    task.click(1190, 650, after_sleep=1)
    task.click(794, 429, after_sleep=2)
    begin = time.time()
    while time.time() - begin < 20:
        if task.get_lxmj_result() is not None:
            return
        time.sleep(.5)
    raise RuntimeError("退出失败，停止验证，保留现场")


builtins.print = debug_print
validation_id = time.strftime("%Y%m%dT%H%M%S")
try:
    raw = KeyValue.get("asdata", "{}")
    config = json.loads(raw) if isinstance(raw, str) else dict(raw)
    records = []
    for attempt in range(1, 11):
        started = time.time()
        deadline = started + 560
        run_id = validation_id + "_%02d" % attempt
        task = HybridTask(config)
        task.level = "螺旋迷境"
        task.get_level_type()
        task.set_skill_config({"name": "螺旋迷境", "role": "8"})
        print("VALIDATION_ATTEMPT", validation_id, attempt)
        screen.cache(False)
        words = [r.text for r in task.ocr(rect=[0, 0, 1280, 720]) or []]
        settled = task.get_lxmj_result()
        if settled is True:
            # 成功页左侧回环图标重开本层；绝不点“前往”跳117层。
            task.click(300, 632, after_sleep=.5)
        elif settled is False:
            task.click(794, 632, after_sleep=.5)
        elif any("开始探索" in word for word in words):
            # 验证前由用户选定100层，不自动改变层数。
            task.click(1119, 635, after_sleep=.5)
        else:
            raise RuntimeError("验证必须从入口或结算页开始，不能用中途副本统计成功率")
        if not wait_hud(task):
            raise RuntimeError("新副本HUD等待超时")
        # 第1局已通过主机截图确认从100层成功页点击回环进入；之后均由上局结算重开。
        task.begin_lxmj_run()
        task.snapshot("entered_floor100")
        floor_text = ""
        for _ in range(4):
            screen.cache(False)
            floor_text = " ".join(r.text for r in task.ocr(rect=[0, 208, 350, 260]) or [])
            if "100" in floor_text:
                break
            floor_text += " " + " ".join(r.text for r in task.ocr(rect=[0, 0, 1280, 720]) or [])
            if "100" in floor_text:
                break
            time.sleep(.5)
        print("VALIDATION_FLOOR", floor_text)
        if "100" not in floor_text:
            raise RuntimeError("未确认第100层，保留现场停止验证")
        task.go_to_activate_level()
        reported = None
        error = None
        try:
            reported = task.commbat_lxmj()
        except Deadline:
            error = "deadline"
        except Exception:
            error = traceback.format_exc()
        deadline = time.time() + 90
        actual = task.get_lxmj_result()
        task.snapshot("result")
        record = {
            "validation_id": validation_id, "attempt": attempt, "run_id": run_id,
            "floor": 100, "success": actual is True, "reported": reported,
            "settled": actual, "transfers": task.transfers,
            "elapsed": round(time.time() - started, 1), "error": error,
        }
        records.append(record)
        with open(os.path.join(ROOT, "validation.jsonl"), "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        print("VALIDATION_RESULT", json.dumps(record, ensure_ascii=False))
        print("VALIDATION_RATE", sum(r["success"] for r in records), len(records))
        if actual is None:
            settle_failure(task)
        time.sleep(2)
    print("VALIDATION_COMPLETE", validation_id, sum(r["success"] for r in records), len(records))
except Exception:
    print("VALIDATION_ERROR", traceback.format_exc())
finally:
    print("VALIDATION_STOPPED", validation_id)
    builtins.print = original_print
