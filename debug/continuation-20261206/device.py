"""本机直连AScript设备的调试助手，协议来自官网AScript-AI接入指南。"""
import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

import requests

BASE = "http://172.16.3.150:9096"
PROJECT = "erchong_hybrid_debug"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["status", "capture", "eval", "upload", "run", "stop", "logs", "pull"])
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()
    session = requests.Session()
    session.trust_env = False
    if args.action == "pull":
        name, destination = args.files
        if Path(name).name != name or "/" in name or "\\" in name:
            raise ValueError("Only a test-project file name is allowed")
        remote = "/storage/emulated/0/airscript/model/" + PROJECT + "/" + name
        code = "import base64\n_result = base64.b64encode(open(" + repr(remote) + ", 'rb').read()).decode()"
        response = session.post(BASE + "/api/gp/eval", data={"code": code, "image": ""}, timeout=70)
        response.raise_for_status()
        Path(destination).write_bytes(base64.b64decode(response.json()["data"]))
        print(destination)
        return
    if args.action == "status":
        response = session.post(BASE + "/api/status", timeout=10)
        response.raise_for_status()
        data = response.json()
        device = data.get("data", {})
        print(json.dumps({key: device.get(key) for key in ["screen", "runtime", "run_mode"]}))
        return
    if args.action == "capture":
        response = session.get(BASE + "/api/tool/screen/capture", timeout=20)
        response.raise_for_status()
        if not (response.content.startswith(b"\x89PNG") or response.content.startswith(b"\xff\xd8")):
            raise RuntimeError("Not an image: " + response.text[:200])
        Path(args.files[0]).write_bytes(response.content)
        print(args.files[0])
        return
    if args.action == "logs":
        code = "_result = open('/storage/emulated/0/airscript/model/erchong_hybrid_debug/hybrid.log', encoding='utf-8').read()"
        response = session.post(BASE + "/api/gp/eval", data={"code": code, "image": ""}, timeout=70)
        response.raise_for_status()
        Path(args.files[0]).write_text(response.json()["data"], encoding="utf-8")
        print(args.files[0])
        return
    if args.action == "eval":
        code = Path(args.files[0]).read_text(encoding="utf-8-sig")
        response = session.post(BASE + "/api/gp/eval", data={"code": code, "image": ""}, timeout=70)
    elif args.action == "upload":
        # 此设备上传接口未落盘；使用官方即时Python接口原子写入独立测试工程并核验。
        for name in args.files:
            path = Path(name)
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            target = "/storage/emulated/0/airscript/model/" + PROJECT + "/" + path.name
            code = (
                "import base64, hashlib, os, shutil, json\n"
                + "path = " + repr(target) + "\n"
                + "data = base64.b64decode(" + repr(base64.b64encode(data).decode()) + ")\n"
                + "assert hashlib.sha256(data).hexdigest() == " + repr(digest) + "\n"
                + "if os.path.isfile(path) and not os.path.exists(path + '.handoff-backup'):\n"
                + "    shutil.copyfile(path, path + '.handoff-backup')\n"
                + "with open(path + '.tmp', 'wb') as stream:\n    stream.write(data)\n"
                + "os.replace(path + '.tmp', path)\n"
                + "_result = json.dumps({'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest()})\n"
            )
            response = session.post(BASE + "/api/gp/eval", data={"code": code, "image": ""}, timeout=70)
            response.raise_for_status()
            body = response.json()
            if body.get("code") != 1 or json.loads(body.get("data", "{}")).get("sha256") != digest:
                raise RuntimeError("Device write failed: " + response.text[:300])
            print(path.name, "verified", digest)
        return
    elif args.action == "run":
        response = session.post(BASE + "/api/model/run", data={"name": PROJECT}, timeout=20)
    else:
        response = session.post(BASE + "/api/model/stop", timeout=10)
    response.raise_for_status()
    response.encoding = "utf-8"
    body = response.json()
    data = body.get("data")
    if args.action == "eval" and isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            pass
        print(json.dumps({"code": body.get("code"), "data": data}, ensure_ascii=False))
    else:
        print(response.text)


if __name__ == "__main__":
    main()
