"""从小地图轮廓短步平移校准摇杆到地图的局部坐标变换。"""
import math
import cv2
import numpy as np
from ascript.android import screen


def map_frame():
    screen.cache(False)
    frame = screen.capture_cv()
    crop = frame[30:195, 40:210]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    return gray


def map_translation(before, after):
    # 以地图暗轮廓为主，排除屏幕固定的玩家、队友、目标与圆框。
    # 地图有深色与浅色底，使用局部灰度梯度，避免固定黑色阈值在浅图上失效。
    a = (before < 48).astype(np.float32)
    b = (after < 48).astype(np.float32)
    yy, xx = np.indices(a.shape)
    radius = (xx - 84) ** 2 + (yy - 83) ** 2
    roi = ((radius < 62 ** 2) & (radius > 16 ** 2))
    scores = []
    for dy in range(-14, 15):
        for dx in range(-14, 15):
            shifted = np.roll(b, (dy, dx), axis=(0, 1))
            valid = roi.copy()
            valid[:15] = False
            valid[-15:] = False
            valid[:, :15] = False
            valid[:, -15:] = False
            mismatch = np.mean(np.abs(a[valid] - shifted[valid]))
            scores.append((float(mismatch), dx, dy))
    scores.sort()
    score, dx, dy = scores[0]
    # b要平移(dx,dy)回到a，角色世界前进方向正好是(dx,dy)。
    improvement = next(s[0] for s in scores if s[1] == 0 and s[2] == 0) - score
    return {"delta": [dx, dy], "score": score, "improvement": improvement}


def calibrate(task):
    task.sleep(.6)
    before = map_frame()
    task.snapshot("motion_before")
    task.walk_to_w(700)
    task.sleep(.8)
    after = map_frame()
    task.snapshot("motion_forward")
    f = map_translation(before, after)
    task.walk_to_d(700)
    task.sleep(.8)
    third = map_frame()
    task.snapshot("motion_right")
    r = map_translation(after, third)
    print("MAP_MOTION_CALIBRATION", f, r)
    forward = np.array(f["delta"], dtype=float)
    right = np.array(r["delta"], dtype=float)
    if np.linalg.norm(forward) >= 2 and f["improvement"] > .004:
        forward /= np.linalg.norm(forward)
        # 右方向可由前方向旋转90度，实际右移若可信则用于校验。
        expected = np.array([-forward[1], forward[0]])
        if np.linalg.norm(right) >= 2 and r["improvement"] > .004:
            right /= np.linalg.norm(right)
            if np.dot(expected, right) < .3:
                print("MAP_CALIBRATION_CONFLICT")
                return forward.tolist()
        return forward.tolist()
    if np.linalg.norm(right) >= 2 and r["improvement"] > .004:
        right /= np.linalg.norm(right)
        return [float(right[1]), float(-right[0])]
    return None
