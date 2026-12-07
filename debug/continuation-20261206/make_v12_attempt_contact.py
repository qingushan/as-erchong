from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageDraw, ImageFont

folder = Path(__file__).resolve().parent
archive = folder / "v12-device-evidence.zip"
attempt = "20261207T063428_10"
with ZipFile(archive) as source:
    names = [n for n in source.namelist()
             if n.startswith(attempt + "_transfer_02") and n.endswith(".jpg")]
    names += [attempt + "_result.jpg"]
    cols, thumb_w, thumb_h, caption_h = 3, 480, 270, 26
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb_w, rows * (thumb_h + caption_h)), "white")
    draw = ImageDraw.Draw(sheet)
    for i, name in enumerate(names):
        image = Image.open(source.open(name)).convert("RGB")
        image.thumbnail((thumb_w, thumb_h))
        x, y = (i % cols) * thumb_w, (i // cols) * (thumb_h + caption_h)
        sheet.paste(image, (x, y))
        draw.text((x + 4, y + thumb_h + 3), name, fill="black")
    out = folder / "v12-attempt10-transfer02-contact.jpg"
    sheet.save(out, quality=92)
    print(out, len(names), sheet.size)
