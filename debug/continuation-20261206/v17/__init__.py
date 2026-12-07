# 独立设备测试工程入口。需要同目录的formal-validation-sources.zip，不启动原工程UI或日常任务。
# Q状态使用独立KeyValue键；只在确认进入新副本后重置，同副本重启会恢复。
import builtins
import hashlib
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
EXPECTED_TASK_SHA256 = "1d94dd9ef5cee1fd2a466b8a387d7b9f626825efaf99f4385f9626acd68f13d6"
with zipfile.ZipFile(os.path.join(ROOT, "formal-validation-sources.zip")) as archive:
    task_bytes = archive.read("task/AutoAnhei4Task.py")
    if hashlib.sha256(task_bytes).hexdigest() != EXPECTED_TASK_SHA256:
        raise RuntimeError("Frozen validation source archive hash mismatch")
    archive.extractall(os.path.join(ROOT, "res"))
task_path = os.path.join(ROOT, "res", "task", "AutoAnhei4Task.py")
with open(task_path, "rb") as source_file:
    if hashlib.sha256(source_file.read()).hexdigest() != EXPECTED_TASK_SHA256:
        raise RuntimeError("Extracted validation source hash mismatch")
print("DEVICE_SOURCE_SHA256", EXPECTED_TASK_SHA256)
with open(os.path.join(ROOT, "hybrid.log"), "a", encoding="utf-8") as source_log:
    source_log.write(time.strftime("%H:%M:%S") + " | DEVICE_SOURCE_SHA256 " + EXPECTED_TASK_SHA256 + chr(10))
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
    # 只添加日志、截图和外部测试时限，游戏动作来自正式AutoAnhei4Task。
    def __init__(self, config):
        super().__init__(config)
        self.transfers = 0
        self.combat_since = None
        self.status_at = 0

    def sleep(self, seconds):
        if time.time() >= deadline:
            raise Deadline()
        time.sleep(seconds)
        if time.time() >= deadline:
            raise Deadline()

    def snapshot(self, label):
        screen.cache(False)
        cv2.imwrite(os.path.join(ROOT, run_id + "_" + label + ".jpg"),
                    screen.capture_cv(), [cv2.IMWRITE_JPEG_QUALITY, 85])

    def combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        if not self.lxmj_in_navigation:
            self.transfers += 1
            self.combat_since = None
            self.snapshot("transfer_%02d_start" % self.transfers)
            print("HYBRID_TRANSFER_START", self.transfers)
        previous_side = getattr(self, "lxmj_simple_side", 0)
        result = super().combat_lxmj_go_to_next_map(dis, map_label)
        if self.lxmj_simple_side != previous_side:
            self.snapshot("transfer_%02d_escape_%02d" % (self.transfers, self.lxmj_simple_side))
        return result

    def combat_tick(self):
        result = super().combat_tick()
        if not self.lxmj_combat_confirmed or self.lxmj_in_navigation:
            return result
        if self.combat_since is None:
            self.combat_since = time.time()
            self.snapshot("combat_%02d" % self.transfers)
            print("HYBRID_COMBAT_START", self.transfers)
        if time.time() - self.status_at >= 5:
            self.status_at = time.time()
            print("HYBRID_COMBAT_PROGRESS", self.transfers,
                  [r.text for r in self.ocr(rect=[145, 142, 410, 215]) or []])
        return result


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
        if task.is_text_re_in_ocr(rect=[976, 600, 1275, 671], pattern="开始探索"):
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
        if os.path.exists(os.path.join(ROOT, "stop_after_run")):
            print("VALIDATION_REQUESTED_STOP")
            break
        started = time.time()
        deadline = started + 560
        run_id = validation_id + "_%02d" % attempt
        task = HybridTask(config)
        task.level = "螺旋迷境"
        task.get_level_type()
        task.set_skill_config({"name": "螺旋迷境", "role": "8"})
        print("VALIDATION_ATTEMPT", validation_id, attempt)
        screen.cache(False)
        settled = None
        words = []
        success_page = False
        failure_page = False
        probe_until = time.time() + 18
        while time.time() < probe_until:
            screen.cache(False)
            settled = task.get_lxmj_result()
            words = [r.text for r in task.ocr(rect=[0, 0, 1280, 720]) or []]
            normalized = "".join(" ".join(words).split())
            success_page = "挑战成功" in normalized and "100层" in normalized
            failure_page = "挑战失败" in normalized and "再次挑战" in normalized
            if settled is not None or success_page or failure_page:
                break
            time.sleep(.5)
        print("VALIDATION_ENTRY_PROBE", json.dumps({"settled": settled,
              "success_page": success_page, "failure_page": failure_page,
              "text": words}, ensure_ascii=False))
        if settled is True or success_page:
            task.click(300, 632, after_sleep=.5)
        elif settled is False or failure_page:
            task.click(794, 632, after_sleep=.5)
        elif task.is_lxmj_selection() or any("开始探索" in word for word in words):
            # 验证前由用户选定100层，不自动改变层数。
            if not task.enter_lxmj_from(1119, 635):
                raise RuntimeError("新副本HUD等待超时")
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
        # commbat_lxmj只在成功/失败界面返回布尔值。加载动画期间颜色和OCR可能暂时漏检；
        # 已确认成功的报告值不可在单次结算复核失败时降级成未结算。
        actual = task.get_lxmj_result()
        settle_source = "result_probe" if actual is not None else None
        settle_started = time.time()
        while actual is None and time.time() - settle_started < 12:
            if reported is True:
                actual = True
                settle_source = "combat_result_return"
                break
            screen.cache(False)
            actual = task.get_lxmj_result()
            if actual is not None:
                settle_source = "result_probe"
                break
            time.sleep(.5)
        task.snapshot("result")
        record = {
            "validation_id": validation_id, "attempt": attempt, "run_id": run_id,
            "floor": 100, "success": actual is True, "reported": reported,
            "settled": actual, "transfers": task.transfers,
            "settle_source": settle_source,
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
