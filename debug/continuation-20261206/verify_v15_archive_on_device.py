import hashlib, json, zipfile
path="/storage/emulated/0/airscript/model/erchong_hybrid_debug/formal-validation-sources.zip"
with zipfile.ZipFile(path) as archive:
    task_hash=hashlib.sha256(archive.read("task/AutoAnhei4Task.py")).hexdigest()
_result=json.dumps({"task_sha256":task_hash,"archive_sha256":hashlib.sha256(open(path,"rb").read()).hexdigest()})
