"""保留成功版本，仅替换独立测试入口为固定10局验证驱动。"""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[2]
source = (root / "debug/continuation-20261206/first-success-entry.py").read_text(encoding="utf-8")
tree = ast.parse(source)
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "HybridTask")
keep = {"__init__", "sleep", "snapshot", "combat_lxmj_go_to_next_map", "combat_tick"}
cls.body = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in keep]
# 成功版的combat_tick里已禁用朝向代码，移除不可达实验分支以独立化。
tick = next(n for n in cls.body if n.name == "combat_tick")
tick.body = [n for n in tick.body if not (isinstance(n, ast.If) and isinstance(n.test, ast.BoolOp)
             and isinstance(n.test.values[0], ast.Constant) and n.test.values[0].value is False)]
header = source[:source.index("class HybridTask")]
header = header.replace("from .map_motion import calibrate, map_frame, map_translation\n", "")
driver = r'''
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
'''
destination = root / "debug/hybrid-navigation-20261206/__init__.py"
destination.write_text(header + ast.unparse(cls) + "\n" + driver, encoding="utf-8")
print(destination)
