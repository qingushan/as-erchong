# 已通过新截图确认从选择页进入全新副本，记录这次独立测试的Q初始状态。
import json
import time
from ascript.android.screen import Ocr
from ascript.android.system import KeyValue
texts = [r.text for r in Ocr.mlkitocr_v2() or []]
if any("前往下" in text or "解锁下" in text for text in texts):
    state = {"run_id": "confirmed-entry-" + str(time.time()), "opened": False}
    KeyValue.save("anhei4_lxmj_q_state", json.dumps(state))
    _result = json.dumps(state)
else:
    _result = json.dumps({"recorded": False})
