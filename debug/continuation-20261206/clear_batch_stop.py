import os
path = "/storage/emulated/0/airscript/model/erchong_hybrid_debug/stop_after_run"
if os.path.isfile(path):
    os.remove(path)
_result = "stop flag cleared"
