"""在设备独立工程中归档当前固定版本完整证据，原文件保留。"""
import hashlib
import json
import os
import zipfile

root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
batch = "20261207T031548"
destination = os.path.join(root, "floor100-" + batch + "-device-evidence.zip")
names = [name for name in os.listdir(root) if name.startswith(batch + "_") and name.endswith(".jpg")]
names += ["hybrid.log", "validation.jsonl", "__init__.py", "_sources.zip"]
manifest = {}
with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in sorted(names):
        path = os.path.join(root, name)
        manifest[name] = hashlib.sha256(open(path, "rb").read()).hexdigest()
        archive.write(path, name)
    archive.writestr("SHA256.json", json.dumps(manifest, indent=2))
_result = json.dumps({"file": os.path.basename(destination), "files": len(names), "bytes": os.path.getsize(destination), "sha256": hashlib.sha256(open(destination, "rb").read()).hexdigest()})
