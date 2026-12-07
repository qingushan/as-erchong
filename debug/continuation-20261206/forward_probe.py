# 截图确认在平台边缘后，短走一秒验证是否卡在起跳/落地循环。
import time
from ascript.android import action
action.slide(209, 553, 209, 453, dur=1000)
time.sleep(2)
_result = "forward probe completed"
