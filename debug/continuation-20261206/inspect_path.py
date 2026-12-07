import json
import inspect
from ascript.android.action import Path
try:
    source = inspect.getsource(Path)
except Exception as error:
    source = str(error)
_result = json.dumps({"source": source, "doc": Path.__doc__, "methods": [name for name in dir(Path) if not name.startswith("_")]}, ensure_ascii=False)
