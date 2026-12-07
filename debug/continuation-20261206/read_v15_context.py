import os,json
root="/storage/emulated/0/airscript/model/erchong_hybrid_debug"
lines=open(os.path.join(root,"hybrid.log"),encoding="utf-8").read().splitlines()
idx=max(i for i,line in enumerate(lines) if "VALIDATION_ATTEMPT 20261207T113512" in line)
current=lines[idx:]
selected=[line for line in current if any(t in line for t in ("有限抬镜头","有限压镜头","螺旋迷境前进","扩大绕障","HYBRID_TRANSFER_START","VALIDATION_RESULT"))]
_result=json.dumps(selected[-80:],ensure_ascii=False)
