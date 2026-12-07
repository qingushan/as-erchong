import json
from ascript.android.screen import Ocr
_result = json.dumps({"screen": [r.text for r in Ocr.mlkitocr_v2(rect=[0,0,1280,720]) or []], "buttons": [r.text for r in Ocr.mlkitocr_v2(rect=[976,600,1275,671]) or []], "warning": [r.text for r in Ocr.mlkitocr_v2(rect=[350,380,1250,450]) or []]},ensure_ascii=False)
