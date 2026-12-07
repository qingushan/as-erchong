import json
from ascript.android import action
from ascript.android.screen import Ocr
texts = [r.text for r in Ocr.mlkitocr_v2() or []]
if any("开始探索" in text for text in texts):
    action.click(1119, 635)
    _result = json.dumps({"clicked_start": True}, ensure_ascii=False)
else:
    _result = json.dumps({"clicked_start": False, "texts": texts}, ensure_ascii=False)
