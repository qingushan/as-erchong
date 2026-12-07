import json
import inspect
from ascript.android import action
names = [n for n in dir(action) if any(s in n.lower() for s in ["gest", "touch", "down", "move", "press"])]
sources = {}
for name in names:
    try:
        sources[name] = inspect.getsource(getattr(action, name))
    except Exception:
        pass
_result = json.dumps({"names": names, "source": sources}, ensure_ascii=False)
