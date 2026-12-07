import json
from ascript.android.screen import Ocr
_result = json.dumps({"crop": [r.text for r in Ocr.mlkitocr_v2(rect=[976, 600, 1275, 671]) or []], "full": [r.text for r in Ocr.mlkitocr_v2(rect=[0,0,1280,720]) or []]}, ensure_ascii=False)
