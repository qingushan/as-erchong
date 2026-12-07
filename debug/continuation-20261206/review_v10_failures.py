import json
from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parent
records = [json.loads(line) for line in (root / "validation.jsonl").read_text(encoding="utf-8").splitlines()]
rows = [r for r in records if r["validation_id"] == "20261207T050937" and not r["success"]]
print("V10 failures:", json.dumps(rows, ensure_ascii=False))
for row in rows:
    log = (root / "formal-v10-device.log").read_text(encoding="utf-8", errors="replace").splitlines()
    start = next((i for i, line in enumerate(log) if "VALIDATION_ATTEMPT 20261207T050937 %d" % row["attempt"] in line), 0)
    end = next((i for i in range(start + 1, len(log)) if "VALIDATION_RESULT" in log[i]), len(log))
    relevant = [line for line in log[start:end] if any(s in line for s in ["HYBRID_TRANSFER_START", "COMBAT_START", "SIMPLE", "扩大绕障", "纠偏", "超时", "战斗成功", "战斗失败", "首领", "前往阶段结束"])]
    print("ATTEMPT", row["attempt"], "EVENTS", " | ".join(relevant[-18:]))
images = []
for row in rows:
    path = root / (row["run_id"] + "_result.jpg")
    if path.exists():
        image = Image.open(path).convert("RGB").resize((640, 360))
        ImageDraw.Draw(image).rectangle((0, 0, 180, 35), fill="black")
        ImageDraw.Draw(image).text((8, 8), "Attempt %d" % row["attempt"], fill="white")
        images.append(image)
if images:
    sheet = Image.new("RGB", (1280, 360 * ((len(images) + 1) // 2)), "#222222")
    for i, image in enumerate(images):
        sheet.paste(image, ((i % 2) * 640, (i // 2) * 360))
    sheet.save(root / "v10-failure-contact-sheet.jpg", quality=90)
