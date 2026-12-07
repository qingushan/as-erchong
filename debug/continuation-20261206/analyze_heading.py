from pathlib import Path
import math
import numpy as np
from PIL import Image

root = Path(__file__).parent
for path in root.glob("round*.jpg"):
    frame = np.array(Image.open(path).convert("RGB"))
    angles = np.deg2rad(np.arange(360))[:, None]
    radii = np.arange(20, 31)[None, :]
    x = np.rint(124 + np.cos(angles) * radii).astype(int)
    y = np.rint(113 + np.sin(angles) * radii).astype(int)
    color = frame[y, x].astype(float)
    gray = color[:, :, 0] * .299 + color[:, :, 1] * .587 + color[:, :, 2] * .114
    maxi = color.max(axis=2)
    mini = color.min(axis=2)
    saturation = np.divide((maxi - mini) * 255, maxi, out=np.zeros_like(maxi), where=maxi != 0)
    hits = (((gray >= 55) & (gray <= 165) & (saturation <= 25)).sum(axis=1) >= 7)
    # 仅闭合最长3度的小缺口，保留相互分离的候选扇形。
    for i in range(360):
        if hits[i] and not hits[(i + 1) % 360]:
            for gap in range(1, 4):
                if hits[(i + gap + 1) % 360]:
                    for j in range(1, gap + 1):
                        hits[(i + j) % 360] = True
                    break
    runs = []
    for i in range(360):
        if hits[i] and not hits[(i - 1) % 360]:
            length = 0
            while length < 360 and hits[(i + length) % 360]:
                length += 1
            runs.append((length, (i + (length - 1) / 2) % 360))
    print(path.name, "samples", int(hits.sum()), "runs", sorted(runs, reverse=True)[:5])
