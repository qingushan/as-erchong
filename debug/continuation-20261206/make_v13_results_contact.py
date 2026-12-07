from pathlib import Path
from PIL import Image, ImageDraw

folder = Path(__file__).resolve().parent / "v13-device-snapshots"
names = sorted(folder.glob("20261207T075651_*_result.jpg"))
thumb_w, thumb_h, caption_h, cols = 480, 270, 26, 2
rows = (len(names) + cols - 1) // cols
sheet = Image.new("RGB", (cols * thumb_w, rows * (thumb_h + caption_h)), "white")
draw = ImageDraw.Draw(sheet)
for i, path in enumerate(names):
    image = Image.open(path).convert("RGB")
    image.thumbnail((thumb_w, thumb_h))
    x, y = (i % cols) * thumb_w, (i // cols) * (thumb_h + caption_h)
    sheet.paste(image, (x, y))
    draw.text((x + 4, y + thumb_h + 3), path.name, fill="black")
out = folder.parent / "v13-results-contact.jpg"
sheet.save(out, quality=90)
print(out, sheet.size, len(names))
