import json
import cv2
import numpy as np
from ascript.android import screen
screen.cache(False)
frame = screen.capture_cv()
crop = frame[25:205, 34:215]
b, g, r = cv2.split(crop)
yy, xx = np.indices(crop.shape[:2])
radius = (xx + 34 - 124) ** 2 + (yy + 25 - 113) ** 2
mask = ((r >= 115) & (g >= 95) & (g.astype("int16") - b >= 22)
        & (r.astype("int16") - g >= 8) & (radius < 78 ** 2)
        & (radius > 13 ** 2)).astype("uint8") * 255
contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]
items = []
for contour in contours:
    x, y, w, h = cv2.boundingRect(contour)
    area = cv2.contourArea(contour)
    if area >= 2:
        items.append({"rect": [x + 34, y + 25, w, h], "area": area})
_result = json.dumps({"shape": frame.shape, "pixels": frame[96:108:4, 188:200:4].tolist(), "contours": items})
