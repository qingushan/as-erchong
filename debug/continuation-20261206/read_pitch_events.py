import json, os
root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
lines = open(os.path.join(root, "hybrid.log"), encoding="utf-8").read().splitlines()
starts = [i for i, line in enumerate(lines) if "VALIDATION_ATTEMPT" in line]
idx = starts[-1] if starts else max(0, len(lines)-200)
batch = lines[idx].split()[3] if starts else None
tail = lines[idx:]
_result = json.dumps({"batch": batch,
                      "pitch_events": [line for line in tail if "有限" in line or "画面上沿" in line or "画面下沿" in line],
                      "recent_markers": [line for line in tail if "螺旋迷境前进" in line][-24:],
                      "tail": tail[-12:]}, ensure_ascii=False)
