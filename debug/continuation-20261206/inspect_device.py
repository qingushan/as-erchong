import json
import os
from ascript.android.screen import Ocr

root = "/storage/emulated/0/airscript/model"
names = [name for name in os.listdir(root) if "erchong" in name]
test = os.path.join(root, "erchong_hybrid_debug")
_result = json.dumps({
    "projects": names,
    "test_files": os.listdir(test) if os.path.isdir(test) else [],
    "texts": [r.text for r in Ocr.mlkitocr_v2(rect=[0, 0, 1280, 720]) or []],
}, ensure_ascii=False)
