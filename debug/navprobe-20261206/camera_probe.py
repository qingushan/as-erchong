# 小地图方向验证：仅做有界镜头动作和两次短步，不运行日常任务。
import os, time, json, traceback
import cv2
import numpy as np
from ascript.android import action, screen
from ascript.android.screen import Ocr
root = os.path.dirname(__file__)
records = []
tiles = []
def observe(label):
    screen.cache(False)
    frame = screen.capture_cv()
    if frame is None:
        raise RuntimeError("screen capture returned None")
    cv2.imwrite(os.path.join(root, label + ".png"), frame)
    mini = frame[20:201, 30:215].copy()
    tile = cv2.resize(mini, (370, 362), interpolation=cv2.INTER_NEAREST)
    cv2.rectangle(tile, (0,0), (370,28), (0,0,0), -1)
    cv2.putText(tile, label, (6,21), cv2.FONT_HERSHEY_SIMPLEX, .58, (255,255,255), 1)
    tiles.append(tile)
    texts = [r.text for r in Ocr.mlkitocr_v2(rect=[145,142,365,215]) or []]
    records.append({"label":label, "time":time.time(), "stage":texts, "checksum":int(frame.sum())})
    print("PROBE", records[-1])
def yaw(dx):
    # 坐标来自项目镜头操作和当前游戏画布；只旋转镜头，不移动角色。
    action.slide(640,210,640+dx,210,dur=300)
    time.sleep(.6)
try:
    time.sleep(1)
    observe("00_baseline")
    yaw(100); observe("01_yaw_right_100")
    yaw(100); observe("02_yaw_right_200")
    yaw(-200); observe("03_yaw_return")
    action.slide(790,600,790,540,dur=300); time.sleep(.6); observe("04_pitch_up_60")
    action.slide(790,150,790,210,dur=300); time.sleep(.6); observe("05_pitch_return")
    # 起点前方截图为平台，仅短走350毫秒测量小地图位移；不飞行、不自动战斗。
    action.slide(209,553,209,453,dur=350); time.sleep(.6); observe("06_step_forward")
    action.slide(209,553,209,653,dur=350); time.sleep(.6); observe("07_step_back")
except Exception:
    print("PROBE_ERROR", traceback.format_exc())
finally:
    with open(os.path.join(root,"records.json"),"w",encoding="utf-8") as stream:
        json.dump(records,stream,ensure_ascii=False)
    if tiles:
        while len(tiles)%4:
            tiles.append(np.zeros_like(tiles[0]))
        board = np.vstack([np.hstack(tiles[i:i+4]) for i in range(0,len(tiles),4)])
        cv2.imwrite(os.path.join(root,"minimap_probe.jpg"),board,[cv2.IMWRITE_JPEG_QUALITY,92])
    print("PROBE_DONE",len(records))
