import base64
import hashlib
import json
from pathlib import Path
import requests
import sys

sys.stdout.reconfigure(encoding="utf-8")
name = "v16b-20261207T171216-device-evidence.zip"
remote = "/storage/emulated/0/airscript/model/erchong_hybrid_debug/" + name
destination = Path(__file__).resolve().parent / "v16b" / name
session = requests.Session()
session.trust_env = False
url = "http://172.16.3.150:9096/api/gp/eval"


def evaluate(code):
    response = session.post(url, data={"code": code, "image": ""}, timeout=60)
    response.raise_for_status()
    body = response.json()
    if body.get("code") != 1:
        raise RuntimeError(str(body)[:300])
    return body["data"]


size = int(evaluate("import os\n_result=str(os.path.getsize(" + repr(remote) + "))"))
with destination.open("wb") as stream:
    for offset in range(0, size, 384 * 1024):
        code = ("import base64\nf=open(" + repr(remote) + ",'rb')\nf.seek(" + str(offset) + ")\n"
                "_result=base64.b64encode(f.read(393216)).decode()\nf.close()")
        stream.write(base64.b64decode(evaluate(code)))
        print(offset, size, flush=True)
digest = hashlib.sha256(destination.read_bytes()).hexdigest()
print(json.dumps({"file": str(destination), "bytes": size, "sha256": digest}, ensure_ascii=False))
