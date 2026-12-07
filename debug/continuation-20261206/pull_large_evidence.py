import base64
import hashlib
import json
from pathlib import Path
import requests
import sys

sys.stdout.reconfigure(encoding="utf-8")
name = "floor100-20261207T031548-device-evidence.zip"
remote = "/storage/emulated/0/airscript/model/erchong_hybrid_debug/" + name
destination = Path(__file__).resolve().parent / name
session = requests.Session()
session.trust_env = False
def evaluate(code):
    r = session.post("http://172.16.3.150:9096/api/gp/eval", data={"code": code,"image":""},timeout=40)
    r.raise_for_status()
    return r.json()["data"]
size = int(evaluate("import os\n_result=str(os.path.getsize(" + repr(remote) + "))"))
with destination.open("wb") as stream:
    for offset in range(0,size,1024*1024):
        code = "import base64\nf=open(" + repr(remote) + ",'rb')\nf.seek(" + str(offset) + ")\n_result=base64.b64encode(f.read(1048576)).decode()\nf.close()"
        stream.write(base64.b64decode(evaluate(code)))
digest = hashlib.sha256(destination.read_bytes()).hexdigest()
assert digest == "376447f1a7299c72361be3d65b0ef5042a9eba37cf3d9fe34c696bb8daf348ee"
print(json.dumps({"file":str(destination),"bytes":size,"sha256":digest}),flush=True)
