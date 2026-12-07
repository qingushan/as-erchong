import json
from pathlib import Path

folder = Path(__file__).resolve().parent
lines = (folder / "formal-validation-device.log").read_text(encoding="utf-8").splitlines()
batch = "20261207T063428"
attempt = None
transfer = None
events = []
for i, line in enumerate(lines):
    if batch in line and "VALIDATION_ATTEMPT" in line:
        attempt = line.rsplit(" ", 1)[-1]
        transfer = None
        continue
    if attempt is None or attempt not in {str(i) for i in range(1, 11)}:
        continue
    if "HYBRID_TRANSFER_START" in line:
        transfer = line.rsplit(" ", 1)[-1]
    elif "螺旋迷境本段寻路超过140秒" in line:
        history = [item for item in lines[max(0, i - 100):i]
                   if ("螺旋迷境前进" in item or "扩大绕障" in item
                                         or "调整下一地点镜头" in item)]
        events.append({"attempt": attempt, "transfer": transfer,
                       "timeout": line, "last_events": history[-8:]})
print(json.dumps(events, ensure_ascii=False, indent=2))
