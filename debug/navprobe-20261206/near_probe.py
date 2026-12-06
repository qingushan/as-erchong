import time,json,os,traceback
from ascript.android import action,screen
from ascript.android.screen import Ocr
import cv2
root=os.path.dirname(__file__)
rows=[]
try:
    for i in range(8):
        texts=[r.text for r in Ocr.mlkitocr_v2(rect=[145,142,365,215]) or []]
        rows.append({"step":i,"stage":texts})
        if any("解锁" in text for text in texts):
            print("NEAR_TRANSFER_REACHED",texts);break
        # 先前小地图已确认朝向；近处图标与角色重叠，仅补250毫秒短步，禁止长飞。
        action.slide(209,553,209,453,dur=250);time.sleep(.3)
    screen.cache(False)
    cv2.imwrite(os.path.join(root,"near_final.png"),screen.capture_cv())
    with open(os.path.join(root,"near_results.json"),"w",encoding="utf-8") as stream:json.dump(rows,stream,ensure_ascii=False)
    print("NEAR_DONE",rows)
except Exception:
    print("NEAR_ERROR",traceback.format_exc())
