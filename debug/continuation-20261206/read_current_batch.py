import json, os
root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
records_path = os.path.join(root, "validation.jsonl")
records = [json.loads(line) for line in open(records_path, encoding="utf-8") if line.strip()]
lines = open(os.path.join(root, "hybrid.log"), encoding="utf-8").readlines()
starts = [i for i, line in enumerate(lines) if "VALIDATION_ATTEMPT" in line]
validation_id = None
if starts:
    fields = lines[starts[-1]].split()
    validation_id = fields[fields.index("VALIDATION_ATTEMPT") + 1]
current = [row for row in records if row["validation_id"] == validation_id]
tail = lines[starts[-1]:] if starts else lines[-15:]
_result = json.dumps({"tail": tail[-12:], "records": current}, ensure_ascii=False)
