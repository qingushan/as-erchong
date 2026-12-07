import os, zipfile
root="/storage/emulated/0/airscript/model/erchong_hybrid_debug"
prefix="20261207T113512_"
target=os.path.join(root,"invalid-v15-device-evidence.zip")
names=sorted(name for name in os.listdir(root) if name.startswith(prefix))
names += [name for name in ("hybrid.log","validation.jsonl","formal-validation-entry.py",
                            "formal-validation-sources.zip","_sources.zip")
          if os.path.isfile(os.path.join(root,name))]
with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as archive:
    for name in names: archive.write(os.path.join(root,name),name)
_result=str({"files":len(names),"bytes":os.path.getsize(target)})
