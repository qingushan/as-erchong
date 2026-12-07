import base64, hashlib, json, requests, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
name="invalid-v15-device-evidence.zip"
remote="/storage/emulated/0/airscript/model/erchong_hybrid_debug/"+name
target=Path(__file__).resolve().parent/name
s=requests.Session(); s.trust_env=False
url="http://172.16.3.150:9096/api/gp/eval"
def evaluate(code):
    r=s.post(url,data={"code":code,"image":""},timeout=60); r.raise_for_status(); p=r.json()
    if p.get("code")!=1: raise RuntimeError(str(p)[:200])
    return p["data"]
size=int(evaluate("import os\n_result=str(os.path.getsize("+repr(remote)+"))"))
with target.open("wb") as out:
    for offset in range(0,size,384*1024):
        code="import base64\nf=open("+repr(remote)+",'rb')\nf.seek("+str(offset)+")\n_result=base64.b64encode(f.read(393216)).decode()\nf.close()"
        out.write(base64.b64decode(evaluate(code)))
        print(offset,size,flush=True)
print(json.dumps({"file":str(target),"bytes":size,"sha256":hashlib.sha256(target.read_bytes()).hexdigest()}))
