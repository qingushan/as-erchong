import time
from ascript.android import action
action.slide(209, 553, 109, 553, dur=1300)
time.sleep(1.7)
action.slide(1013, 421, 1013, 321, dur=200)
time.sleep(.6)
action.slide(209, 553, 209, 453, dur=2000)
time.sleep(2.5)
_result = "left then forward jump"
