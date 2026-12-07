import json
import inspect
from ascript.android import system
_result = json.dumps({"open": inspect.getsource(system.open), "control": inspect.getsource(system.Control), "R": inspect.getsource(system.R)}, ensure_ascii=False)
