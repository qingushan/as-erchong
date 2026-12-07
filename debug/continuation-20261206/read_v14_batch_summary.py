import json, os
root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
lines = open(os.path.join(root, "hybrid.log"), encoding="utf-8").read().splitlines()
starts = [i for i, line in enumerate(lines) if "VALIDATION_ATTEMPT" in line]
idx = starts[-1] if starts else 0
tail = lines[idx:]
records = [json.loads(line) for line in open(os.path.join(root, "validation.jsonl"), encoding="utf-8") if line.strip()]
batch_id = lines[idx].split()[3] if starts else None
batch_records = [r for r in records if r["validation_id"] == batch_id]
_result = json.dumps({"validation_id": batch_id, "records": batch_records,
                      "pitch_events": [line for line in tail if "有限" in line],
                      "timeouts": [line for line in tail if "超过140秒" in line],
                      "transfers": [line for line in tail if "HYBRID_TRANSFER_START" in line][-12:],
                      "tail": tail[-8:]}, ensure_ascii=False)
