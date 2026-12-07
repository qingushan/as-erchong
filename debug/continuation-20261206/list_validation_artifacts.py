import json, os
root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
prefix = "20261207T063428_"
_result = json.dumps(sorted(name for name in os.listdir(root) if name.startswith(prefix)), ensure_ascii=False)
