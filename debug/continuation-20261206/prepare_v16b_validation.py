"""Create a v16 test entry with a bounded result-screen settle check."""
import hashlib
import json
from pathlib import Path
import zipfile

folder = Path(__file__).resolve().parent
out_dir = folder / "v16b"
out_dir.mkdir(exist_ok=True)
source = (folder / "formal-v16-validation-entry.py").read_text(encoding="utf-8")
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
        # Result animation can take more than the 2-second inter-run gap.
        # Wait for a confirmed result/selection instead of rejecting a settled run.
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
            # The result screen's left loop icon reopens this floor; never tap the 117F forward button.
            task.click(300, 632, after_sleep=.5)
        elif settled is False or failure_page:
            task.click(794, 632, after_sleep=.5)
        elif task.is_lxmj_selection() or any("开始探索" in word for word in words):
'''
if old not in source:
    raise RuntimeError("Expected v16 entry block was not found")
source = source.replace(old, new, 1)
target = out_dir / "__init__.py"
target.write_text(source, encoding="utf-8")
manifest = {
    "entry_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    "sources_sha256": hashlib.sha256((folder / "formal-validation-sources.zip").read_bytes()).hexdigest(),
    "task_source_sha256": hashlib.sha256((folder / "formal-v16-AutoAnhei4Task.py").read_bytes()).hexdigest(),
    "source_entry_sha256": hashlib.sha256((folder / "formal-v16-validation-entry.py").read_bytes()).hexdigest(),
}
(out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
import ast
ast.parse(source, feature_version=(3, 8))
with zipfile.ZipFile(folder / "formal-validation-sources.zip") as archive:
    if not any(name.endswith("task/AutoAnhei4Task.py") for name in archive.namelist()):
        raise RuntimeError("Frozen v16 task source is missing")
print(json.dumps(manifest, indent=2))
