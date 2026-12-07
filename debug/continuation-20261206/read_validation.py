import json
import os

root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
lines = open(os.path.join(root, "hybrid.log"), encoding="utf-8").readlines()
starts = [i for i, line in enumerate(lines) if "VALIDATION_ATTEMPT" in line]
current = lines[starts[-1]:] if starts else lines[-20:]
records_path = os.path.join(root, "validation.jsonl")
records = [json.loads(line) for line in open(records_path, encoding="utf-8") if line.strip()] if os.path.isfile(records_path) else []
_result = json.dumps({"tail": lines[-15:], "events": [line for line in current if any(key in line for key in ["VALIDATION_", "Q_OPEN", "COMBAT_START", "TRANSFER_START", "战斗成功", "战斗失败", "首领"])], "records": records}, ensure_ascii=False)
