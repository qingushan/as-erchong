"""Freeze v17 sources and create a robust validation entry."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[2]
folder = Path(__file__).resolve().parent
out_dir = folder / "v17"
out_dir.mkdir(exist_ok=True)
entry_source = (folder / "formal-validation-entry.py").read_text(encoding="utf-8")
archive_path = folder / "formal-validation-sources.zip"
with zipfile.ZipFile(archive_path) as archive:
    task_bytes = archive.read("task/AutoAnhei4Task.py")
task_hash = hashlib.sha256(task_bytes).hexdigest()
entry_source = entry_source.replace("import builtins\n", "import builtins\nimport hashlib\n", 1)
old_unpack = '''with zipfile.ZipFile(os.path.join(ROOT, "formal-validation-sources.zip")) as archive:
    archive.extractall(os.path.join(ROOT, "res"))
'''
new_unpack = '''EXPECTED_TASK_SHA256 = "''' + task_hash + '''"
with zipfile.ZipFile(os.path.join(ROOT, "formal-validation-sources.zip")) as archive:
    task_bytes = archive.read("task/AutoAnhei4Task.py")
    if hashlib.sha256(task_bytes).hexdigest() != EXPECTED_TASK_SHA256:
        raise RuntimeError("Frozen validation source archive hash mismatch")
    archive.extractall(os.path.join(ROOT, "res"))
task_path = os.path.join(ROOT, "res", "task", "AutoAnhei4Task.py")
with open(task_path, "rb") as source_file:
    if hashlib.sha256(source_file.read()).hexdigest() != EXPECTED_TASK_SHA256:
        raise RuntimeError("Extracted validation source hash mismatch")
print("DEVICE_SOURCE_SHA256", EXPECTED_TASK_SHA256)
with open(os.path.join(ROOT, "hybrid.log"), "a", encoding="utf-8") as source_log:
    source_log.write(time.strftime("%H:%M:%S") + " | DEVICE_SOURCE_SHA256 " + EXPECTED_TASK_SHA256 + chr(10))
'''
if old_unpack not in entry_source:
    raise RuntimeError("Could not locate source extraction block")
entry_source = entry_source.replace(old_unpack, new_unpack, 1)
old = '''        screen.cache(False)
        words = [r.text for r in task.ocr(rect=[0, 0, 1280, 720]) or []]
        settled = task.get_lxmj_result()
        if settled is True:
            # 成功页左侧回环图标重开本层；绝不点“前往”跳117层。
            task.click(300, 632, after_sleep=.5)
        elif settled is False:
            task.click(794, 632, after_sleep=.5)
        elif task.is_lxmj_selection() or any("开始探索" in word for word in words):
'''
new = '''        screen.cache(False)
        settled = None
        words = []
        success_page = False
        failure_page = False
        probe_until = time.time() + 18
        while time.time() < probe_until:
            screen.cache(False)
            settled = task.get_lxmj_result()
            words = [r.text for r in task.ocr(rect=[0, 0, 1280, 720]) or []]
            normalized = "".join(" ".join(words).split())
            success_page = "挑战成功" in normalized and "100层" in normalized
            failure_page = "挑战失败" in normalized and "再次挑战" in normalized
            if settled is not None or success_page or failure_page:
                break
            time.sleep(.5)
        print("VALIDATION_ENTRY_PROBE", json.dumps({"settled": settled,
              "success_page": success_page, "failure_page": failure_page,
              "text": words}, ensure_ascii=False))
        if settled is True or success_page:
            task.click(300, 632, after_sleep=.5)
        elif settled is False or failure_page:
            task.click(794, 632, after_sleep=.5)
        elif task.is_lxmj_selection() or any("开始探索" in word for word in words):
'''
if old not in entry_source:
    raise RuntimeError("Could not locate validation entry preflight")
entry = entry_source.replace(old, new, 1)
(out_dir / "__init__.py").write_text(entry, encoding="utf-8")
task_snapshot = out_dir / "AutoAnhei4Task.py"
task_snapshot.write_bytes((root / "res/task/AutoAnhei4Task.py").read_bytes())
archive_path = folder / "formal-validation-sources.zip"
with zipfile.ZipFile(archive_path) as archive:
    source_members = {name: hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()}
task_hash = hashlib.sha256(task_snapshot.read_bytes()).hexdigest()
assert source_members.get("task/AutoAnhei4Task.py") == task_hash
manifest = {
    "validation_id_prefix": "20261207T",
    "entry_sha256": hashlib.sha256((out_dir / "__init__.py").read_bytes()).hexdigest(),
    "sources_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
    "task_source_sha256": task_hash,
    "source_members": source_members,
}
(out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
ast.parse(entry, feature_version=(3, 8))
print(json.dumps({k: v for k, v in manifest.items() if k != "source_members"}, indent=2))
