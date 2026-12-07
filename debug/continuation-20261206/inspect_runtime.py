import json
import ascript.android.system as system
from ascript.android import action
_result = json.dumps({"system": [n for n in dir(system) if not n.startswith("_")], "action": [n for n in dir(action) if not n.startswith("_")]})
