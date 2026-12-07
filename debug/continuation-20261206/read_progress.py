import json
import os
from ascript.android.screen import Ocr
from ascript.android.system import KeyValue

root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
log = os.path.join(root, "hybrid.log")
lines = open(log, encoding="utf-8").readlines() if os.path.isfile(log) else []
starts = [i for i, line in enumerate(lines) if "HYBRID_RUN_START" in line]
current = lines[starts[-1]:] if starts else lines
_result = json.dumps({
    "tail": lines[-12:],
    "events": [line for line in current if any(key in line for key in [
        "Q_OPEN", "Q_NEW", "HYBRID_RUN", "COMBAT_START", "TRANSFER_START",
        "HYBRID_RESULT", "HYBRID_ERROR", "HYBRID_FINISHED", "首领",
    ])],
    "q_state": KeyValue.get("anhei4_lxmj_q_state", "{}"),
    "stage": [r.text for r in Ocr.mlkitocr_v2(rect=[144, 141, 410, 218]) or []],
}, ensure_ascii=False)
