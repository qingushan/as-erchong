"""持续归档设备结算记录、每局入口/结果截图及最新日志，不发送游戏动作。"""
import base64
import json
from pathlib import Path
import time
import sys
import requests

sys.stdout.reconfigure(encoding="utf-8")

folder = Path(__file__).resolve().parent
session = requests.Session()
session.trust_env = False
base = "http://172.16.3.150:9096"
remote = "/storage/emulated/0/airscript/model/erchong_hybrid_debug/"


def evaluate(code):
    response = session.post(base + "/api/gp/eval", data={"code": code, "image": ""}, timeout=30)
    response.raise_for_status()
    data = response.json()
    if data.get("code") != 1:
        raise RuntimeError(str(data)[:200])
    return data["data"]


def pull(name):
    target = folder / name
    if target.is_file():
        return
    target.write_bytes(base64.b64decode(evaluate("import base64\n_result=base64.b64encode(open(" + repr(remote + name) + ", 'rb').read()).decode()")))


probe = (folder / "read_validation.py").read_text(encoding="utf-8")
while True:
    try:
        state = json.loads(evaluate(probe))
        (folder / "monitor-state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        records = state["records"]
        (folder / "validation.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
        for record in records:
            for label in ("entered_floor100", "result"):
                pull(record["run_id"] + "_" + label + ".jpg")
        print(json.dumps({"at": time.strftime("%H:%M:%S"), "tail": state["tail"][-4:],
                          "events": state["events"][-4:], "records": records[-2:]}, ensure_ascii=False), flush=True)
        tail = "".join(state["tail"])
        if "VALIDATION_COMPLETE" in tail or "VALIDATION_ERROR" in tail or "VALIDATION_STOPPED" in tail:
            log = evaluate("_result=open(" + repr(remote + "hybrid.log") + ",encoding='utf-8').read()")
            (folder / "formal-validation-device.log").write_text(log, encoding="utf-8")
            print("MONITOR_FINISHED", flush=True)
            break
    except Exception as error:
        print("MONITOR_RETRY", repr(error), flush=True)
    time.sleep(45)
