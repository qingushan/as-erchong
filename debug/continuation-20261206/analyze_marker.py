from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

root = Path(__file__).parent
for name in ["round2-progress.jpg", "round2-stopped.jpg", "round2-start.jpg"]:
    image = Image.open(root / name).convert("RGB")
    rgb = np.array(image).astype("int16")
    r, g, b = [rgb[:, :, i] for i in range(3)]
    yy, xx = np.indices(r.shape)
    radius = (xx - 124) ** 2 + (yy - 113) ** 2
    mask = ((r >= 150) & (g >= 130) & (g - b >= 15) & (r - g >= 0)
            & (radius < 78 ** 2) & (radius > 13 ** 2))
    components = []
    for y, x in zip(*np.nonzero(mask.copy())):
        if not mask[y, x]:
            continue
        queue = deque([(y, x)])
        mask[y, x] = False
        pixels = []
        while queue:
            py, px = queue.popleft()
            pixels.append((py, px))
            for dy in [-1, 0, 1]:
                for dx in [-1, 0, 1]:
                    ny, nx = py + dy, px + dx
                    if mask[ny, nx]:
                        mask[ny, nx] = False
                        queue.append((ny, nx))
        if len(pixels) < 6:
            continue
        ys, xs = zip(*pixels)
        box = (min(xs), min(ys), max(xs), max(ys))
        components.append((box, len(pixels)))
    print(name, components)
    draw = ImageDraw.Draw(image)
    for box, size in components:
        draw.rectangle(box, outline="red")
    image.crop((30, 20, 220, 205)).resize((760, 740)).save(root / (name + "-minimap.png"))
