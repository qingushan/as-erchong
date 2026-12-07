import hashlib
import json
import os
root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
paths = ["__init__.py", "_sources.zip", "res/task/AutoAnhei4Task.py"]
files = {}
for path in paths:
    content = open(os.path.join(root, path), "rb").read()
    files[path] = {"sha256": hashlib.sha256(content).hexdigest(), "size": len(content)}
lines = open(os.path.join(root, "hybrid.log"), encoding="utf-8").readlines()
start = [i for i, line in enumerate(lines) if "HYBRID_RUN_START" in line][-1]
_result = json.dumps({"files": files, "start": lines[start:start + 10], "tail": lines[-8:]}, ensure_ascii=False)
