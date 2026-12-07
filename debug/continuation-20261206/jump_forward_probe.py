import time
from ascript.android import action
from ascript.android.action import Path
walk = Path(0, 4000)
walk.moveTo(209, 553)
walk.lineTo(209, 453)
jump1 = Path(100, 200)
jump1.moveTo(1013, 421)
jump1.lineTo(1013, 321)
jump2 = Path(900, 200)
jump2.moveTo(1013, 421)
jump2.lineTo(1013, 321)
action.gesture([walk, jump1, jump2])
time.sleep(2)
_result = "forward double jump"
