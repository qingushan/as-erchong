from pathlib import Path
import json

folder=Path(__file__).resolve().parent
lines=(folder/"formal-validation-device.log").read_text(encoding="utf-8").splitlines()
batch="20261207T132006"
attempt=None; transfer=None; nav=[]; failures={}
for line in lines:
    if "VALIDATION_ATTEMPT "+batch+" " in line:
        attempt=line.rsplit(" ",1)[-1]; transfer=None; nav=[]
    elif attempt is not None and "HYBRID_TRANSFER_START" in line:
        transfer=line.rsplit(" ",1)[-1]; nav=[]
    elif attempt is not None and ("螺旋迷境前进" in line or "扩大绕障" in line
                                  or "有限抬镜头" in line or "有限压镜头" in line):
        nav.append(line)
    elif attempt is not None and "螺旋迷境本段寻路超过140秒" in line:
        failures[attempt]={"transfer":transfer,"timeout":line,"last_events":nav[-14:]}
    elif attempt is not None and "VALIDATION_RESULT" in line:
        attempt=None
print(json.dumps(failures,ensure_ascii=False,indent=2))
