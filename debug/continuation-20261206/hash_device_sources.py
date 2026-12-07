import hashlib, json
root="/storage/emulated/0/airscript/model/erchong_hybrid_debug/res/task/AutoAnhei4Task.py"
_result=json.dumps({"sha256":hashlib.sha256(open(root,"rb").read()).hexdigest(),"exists":__import__('os').path.exists(root)})
