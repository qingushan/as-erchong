"""生成仅记录证据、不替换正式战斗/导航的设备验证入口。"""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[2]
folder = root / "debug/continuation-20261206"
baseline = (folder / "baseline-validation-entry.py").read_text(encoding="utf-8")
header = baseline[:baseline.index("class HybridTask")]
# The test project uploads this archive under its explicit name; do not fall back to
# a stale hidden _sources.zip left in the device workspace from an earlier run.
header = header.replace('zipfile.ZipFile(os.path.join(ROOT, "_sources.zip"))',
                        'zipfile.ZipFile(os.path.join(ROOT, "formal-validation-sources.zip"))')
header = header.replace("需要同目录的_sources.zip", "需要同目录的formal-validation-sources.zip")
tree = ast.parse((folder / "prepare_validation.py").read_text(encoding="utf-8"))
driver = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "driver" for t in n.targets))
# Keep the proven validation entry path: inspect selection/result UI, click its
# explicit button, wait for two stable HUD frames, then initialize this run.
driver = driver.replace(
    'elif any("开始探索" in word for word in words):',
    'elif task.is_lxmj_selection() or any("开始探索" in word for word in words):', 1)
driver = driver.replace(
    '            task.click(1119, 635, after_sleep=.5)',
    '            if not task.enter_lxmj_from(1119, 635):\n'
    '                raise RuntimeError("新副本HUD等待超时")', 1)
driver = driver.replace('    for attempt in range(1, 11):', '''    for attempt in range(1, 11):
        if os.path.exists(os.path.join(ROOT, "stop_after_run")):
            print("VALIDATION_REQUESTED_STOP")
            break''')
driver = driver.replace('        if task.get_lxmj_result() is not None:\n            return\n        time.sleep(.5)',
'''        if task.get_lxmj_result() is not None:
            return
        if task.is_text_re_in_ocr(rect=[976, 600, 1275, 671], pattern="开始探索"):
            return
        time.sleep(.5)''')
cls = '''class HybridTask(AutoAnhei4Task):
    # 只添加日志、截图和外部测试时限，游戏动作来自正式AutoAnhei4Task。
    def __init__(self, config):
        super().__init__(config)
        self.transfers = 0
        self.combat_since = None
        self.status_at = 0

    def sleep(self, seconds):
        if time.time() >= deadline:
            raise Deadline()
        time.sleep(seconds)
        if time.time() >= deadline:
            raise Deadline()

    def snapshot(self, label):
        screen.cache(False)
        cv2.imwrite(os.path.join(ROOT, run_id + "_" + label + ".jpg"),
                    screen.capture_cv(), [cv2.IMWRITE_JPEG_QUALITY, 85])

    def combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        if not self.lxmj_in_navigation:
            self.transfers += 1
            self.combat_since = None
            self.snapshot("transfer_%02d_start" % self.transfers)
            print("HYBRID_TRANSFER_START", self.transfers)
        previous_side = getattr(self, "lxmj_simple_side", 0)
        result = super().combat_lxmj_go_to_next_map(dis, map_label)
        if self.lxmj_simple_side != previous_side:
            self.snapshot("transfer_%02d_escape_%02d" % (self.transfers, self.lxmj_simple_side))
        return result

    def combat_tick(self):
        result = super().combat_tick()
        if not self.lxmj_combat_confirmed or self.lxmj_in_navigation:
            return result
        if self.combat_since is None:
            self.combat_since = time.time()
            self.snapshot("combat_%02d" % self.transfers)
            print("HYBRID_COMBAT_START", self.transfers)
        if time.time() - self.status_at >= 5:
            self.status_at = time.time()
            print("HYBRID_COMBAT_PROGRESS", self.transfers,
                  [r.text for r in self.ocr(rect=[145, 142, 410, 215]) or []])
        return result

'''
entry = folder / "formal-validation-entry.py"
entry.write_text(header + cls + driver, encoding="utf-8")
snapshot = folder / "formal-validation-sources.zip"
with zipfile.ZipFile(folder / "first-success-sources.zip") as old:
    names = old.namelist()
with zipfile.ZipFile(snapshot, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in names:
        archive.write(root / "res" / name, name)
manifest = {"entry_sha256": hashlib.sha256(entry.read_bytes()).hexdigest(),
            "sources_sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest(),
            "files": {name: hashlib.sha256((root / "res" / name).read_bytes()).hexdigest() for name in names}}
(folder / "formal-validation-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
ast.parse(entry.read_text(encoding="utf-8"), feature_version=(3, 8))
print(json.dumps({key: value for key, value in manifest.items() if key != "files"}))
