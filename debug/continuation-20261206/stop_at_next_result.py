"""等当前整局记录写入后停止，避免在副本中途切换待验证版本。"""
import json
import time
import requests

session = requests.Session()
session.trust_env = False
base = "http://172.16.3.150:9096"
code = "import os\np='/storage/emulated/0/airscript/model/erchong_hybrid_debug/validation.jsonl'\n_result=open(p).read() if os.path.isfile(p) else ''"


def records():
    response = session.post(base + "/api/gp/eval", data={"code": code, "image": ""}, timeout=15)
    response.raise_for_status()
    return [json.loads(line) for line in response.json()["data"].splitlines() if line.strip()]


initial = len(records())
print("Waiting for result after", initial, flush=True)
deadline = time.monotonic() + 700
while time.monotonic() < deadline:
    found = records()
    if len(found) > initial:
        response = session.post(base + "/api/model/stop", timeout=15)
        response.raise_for_status()
        print("Stopped after complete result", json.dumps(found[-1], ensure_ascii=False), flush=True)
        break
    time.sleep(.5)
else:
    raise TimeoutError("No new full result; did not stop the device")
