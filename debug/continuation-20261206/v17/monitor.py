"""Poll device results for v17 while ignoring previous v16b completion markers."""
import base64
import json
from pathlib import Path
import re
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8")
folder = Path(__file__).resolve().parent
device_folder = folder.parent
session = requests.Session()
session.trust_env = False
base = "http://172.16.3.150:9096"
remote = "/storage/emulated/0/airscript/model/erchong_hybrid_debug/"
previous_batch = "20261207T171216"


def evaluate(code):
    response = session.post(base + "/api/gp/eval", data={"code": code, "image": ""}, timeout=40)
    response.raise_for_status()
    body = response.json()
    if body.get("code") != 1:
        raise RuntimeError(str(body)[:300])
    return body["data"]


def pull(name, target):
    encoded = evaluate("import base64\n_result=base64.b64encode(open(" + repr(remote + name) + ", 'rb').read()).decode()")
    target.write_bytes(base64.b64decode(encoded))


probe = (device_folder / "read_validation.py").read_text(encoding="utf-8")
batch_id = None
while True:
    try:
        state = json.loads(evaluate(probe))
        events = state.get("events", [])
        starts = [line for line in events if "VALIDATION_ATTEMPT" in line]
        if starts:
            match = re.search(r"VALIDATION_ATTEMPT\s+(\S+)\s+(\d+)", starts[-1])
            if match and match.group(1) != previous_batch:
                batch_id = match.group(1)
        (folder / "monitor-state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        records = state.get("records", [])
        (device_folder / "validation.jsonl").write_text(
            "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records), encoding="utf-8")
        matching = [r for r in records if batch_id and r.get("validation_id") == batch_id]
        for record in matching:
            for label in ("entered_floor100", "result"):
                name = record["run_id"] + "_" + label + ".jpg"
                target = device_folder / name
                if not target.is_file():
                    pull(name, target)
        tail = "".join(state.get("tail", []))
        if batch_id and ("VALIDATION_COMPLETE " + batch_id in tail or "VALIDATION_STOPPED " + batch_id in tail):
            log = evaluate("_result=open(" + repr(remote + "hybrid.log") + ",encoding='utf-8').read()")
            (folder / "hybrid.log").write_text(log, encoding="utf-8")
            print(json.dumps({"batch": batch_id, "records": matching,
                              "events": [line for line in events if batch_id in line]}, ensure_ascii=False), flush=True)
            break
        print(json.dumps({"at": time.strftime("%H:%M:%S"), "batch": batch_id,
                          "latest": matching[-1:] if matching else [], "events": events[-4:]}, ensure_ascii=False), flush=True)
    except Exception as error:
        print("MONITOR_RETRY", repr(error), flush=True)
    time.sleep(40)
