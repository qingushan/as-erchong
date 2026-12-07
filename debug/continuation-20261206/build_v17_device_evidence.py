import os
import zipfile

root = "/storage/emulated/0/airscript/model/erchong_hybrid_debug"
prefix = "20261207T183759_"
destination = os.path.join(root, "v17-20261207T183759-device-evidence.zip")
names = sorted(name for name in os.listdir(root) if name.startswith(prefix))
names += [name for name in ("hybrid.log", "validation.jsonl", "__init__.py",
                            "formal-validation-sources.zip")
          if os.path.isfile(os.path.join(root, name))]
with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in names:
        archive.write(os.path.join(root, name), name)
_result = str({"files": len(names), "bytes": os.path.getsize(destination), "archive": destination})
