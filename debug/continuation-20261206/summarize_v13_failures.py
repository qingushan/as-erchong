"""Summarize the last navigation observations for each v13 timeout."""
import re
from pathlib import Path

path = Path(__file__).resolve().parent / "formal-validation-device.log"
lines = path.read_text(encoding="utf-8").splitlines()
validation = None
attempt = None
transfer = None
events = []
for index, line in enumerate(lines):
    if "VALIDATION_ATTEMPT 20261207T075651 " in line:
        attempt = line.rsplit(" ", 1)[-1]
        validation = attempt
        transfer = None
        events = []
        continue
    if validation is None:
        continue
    if "HYBRID_TRANSFER_START" in line:
        transfer = line.rsplit(" ", 1)[-1]
        events = []
    elif "螺旋迷境前进" in line or "扩大绕障" in line:
        events.append(line)
    elif "螺旋迷境本段寻路超过140秒" in line:
        print("attempt", attempt, "transfer", transfer, "timeout", line)
        for item in events[-16:]:
            print("  " + item)
    elif "VALIDATION_RESULT" in line and '"attempt": %s,' % attempt in line:
        validation = None
