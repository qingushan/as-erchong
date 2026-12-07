import json
from ascript.android.action import Path
from ascript.android import action
p = Path(0,200,True)
_result = json.dumps({"path_type": str(type(p.mpath)), "path_methods": dir(p.mpath), "perform_methods": dir(action.asgesture), "touch_type": str(type(action.astouch))}, ensure_ascii=False)
