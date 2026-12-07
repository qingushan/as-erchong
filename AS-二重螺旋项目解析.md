# AS-二重螺旋项目解析

> 本文档用于跨会话快速了解本项目。**后续代码有更新时，请同步更新本文档**（尤其是「任务清单」「架构」两节）。
>
> 最后同步时间：2026-10-08（版本号由维护者发布时手动调整）

## 一、项目概述

- **项目名**：`erchong`（工作区 `d:\code\Ascript\erchong`）
- **平台**：AScript（安卓自动化脚本框架，Python 语法，包名 `ascript.android.*`）
- **平台官网**：https://www.ascript.cn/
- **目标游戏**：**二重螺旋**（包名 `com.hero.dna.gf`），支持**本地游戏**与**云游戏**两套坐标/流程
- **功能**：全自动日常/刷本挂机脚本。通过 WebWindow 表单配置任务队列，按队列依次执行迷津、委托、突破、钓鱼等任务，并带掉线重连、定时下线、整点密函插队等调度逻辑
- **分辨率强依赖**：脚本只在 **1280x720（横屏）** 下工作，所有坐标、找色、OCR 区域均以此为基准（`AppGame.check_screen` 启动时校验）

## 二、目录结构

```
erchong/
├── __init__.py            # 稳定入口：只调用 remote_loader.start()
├── remote_loader.py       # 运行模式选择、远程运行时检查、下载、校验、缓存及回退
├── runtime_entry.py       # 业务入口：配置窗体 + submit 后调 test1.test11(uiconfig)
├── mode.json              # 可提交的运行模式配置：remote/local/cache
├── build.as               # AS 打包配置：工程名 + pip 依赖(opencv 4.1.2.30/requests/numpy 等)
├── tools/
│   └── build_runtime_release.py # 生成内容寻址运行时 ZIP 与 dist/latest.json
├── dist/
│   ├── latest.json        # 当前远程运行时发布清单
│   └── releases/          # 按 release_id 保存的运行时 ZIP 发布包
└── res/
    ├── config.py          # 全局配置：VERSION、屏幕尺寸、本地/云游戏按键坐标、技能CD
    ├── font.t             # 点阵字库（OcrX 用）
    ├── img/               # 图片资源（code.png / logo.png；config.image_resource 目前无调用方）
    ├── assets/
    │   ├── color.py       # 本地游戏全部找色字典（按任务分组，见下）
    │   └── cloud_color.py # 云游戏找色字典
    ├── task/              # 本地游戏任务（核心目录）
    │   ├── BaseGame.py    # 最底层基类：坐标/技能CD状态、方位判断
    │   ├── BaseAction.py  # 动作层：点击/走位/视角/技能/闪避/多指手势
    │   ├── BaseFind.py    # 识别层：找色/OCR(mlkitocr_v2)/OcrX点阵/等待
    │   ├── BaseTask.py    # 任务基类(继承 Action+Find)：点击跳转、旋转视角寻色、
    │   │                  #   boss识别、密函KeyValue状态、角色复位/回家/前往历练
    │   ├── LogUi.py       # 单例悬浮日志条(log.html) + 打码窗口 MosaicUI(mosaic.html)
    │   ├── AppGame.py     # 总调度器：任务映射、任务线程、看门狗(掉线重连/签到/月卡/定时下线)
    │   └── Auto*Task.py   # 各任务实现（见任务清单）
    ├── cloud_task/        # 云游戏任务（独立的 CloudBaseAction/CloudBaseTask 体系）
    ├── combat/            # 战斗技能控制器（按本地/云游戏隔离）
    │   ├── local/
    │   │   ├── CombatSkillController.py # 普通副本技能 + 共享动作委托/计时/角色展示
    │   │   ├── CJSXJCombatController.py # 沉浸式戏剧技能策略
    │   │   ├── LMYYCombatController.py  # 联袂演绎技能策略
    │   │   └── ActivityCombatController.py # 活动技能策略
    │   └── cloud/         # 云游戏技能控制器预留包，当前尚未迁移
    ├── util/
    │   ├── CloudRoleSkillUtil.py # 云游戏版连招库（暂未迁入 combat/cloud）
    │   └── BackendClient.py      # 后台上报：install_id/run_id、注册/心跳/停止（独立线程）
    ├── certs/
    │   └── backend-ca.crt        # 后台自签证书（客户端固定校验用，随运行时 ZIP 更新）
    ├── test/
    │   ├── test1.py       # test11(uiconfig)：真实入口，末尾 AppGame(uiconfig).run()
    │   │                  #   （前面大量注释掉的单任务调试代码，调试时取消注释单跑）
    │   └── cloud_test.py  # 云游戏调试入口
    └── ui/                # WebWindow 前端（layui + jQuery）
        ├── form.html      # 主配置窗体（约115KB，所有任务的参数页签都在这里）
        ├── form.py        # 开发期单独调试窗体的临时入口，未接入主流程
        ├── log.html / mosaic.html / updateLogs.json（版本更新日志数据）
        ├── css/form.css
        ├── layui/         # layui 框架（layui.js + css + iconfont 字体）
        └── js/
            ├── jquery.min.js    # jQuery 运行时
            ├── form-options.js  # 常量：DEFAULT_FORM_DATA、CHECKBOX_FIELDS、TASK_TYPE_NAME_MAP
            ├── form-cache.js    # KeyValue 缓存读写（key: 'asdata'）
            ├── form-main.js     # 表单初始化/提交
            ├── task-list.js     # 任务队列增删/排序，JSON 存隐藏域 #input_task_list
            ├── mod-config.js    # 夜航手册(mod)专用配置
            ├── anhei4-config.js # 暗黑四任务配置列表（任务名称、次数、轮次、主控角色）
            └── update-log.js    # 更新日志渲染及自动更新日志弹窗
```

## 三、启动与数据流

1. `__init__.py`（稳定入口）只调用 `remote_loader.start()`，不直接导入业务任务，确保用户首次导入的启动器可以长期保留。
2. 加载器读取项目根目录 `mode.json` 的 `mode`：缺失或非法时默认为 `remote`；`local` 直接加载工程内置代码，`cache` 只加载活动缓存。
3. `remote` 模式检查 `dist/latest.json`：云手机优先访问阿里云 OSS 直链，GitHub Raw 作为备用；查询参数用于区分设备请求，OSS 直链不依赖缓存清理。
4. 新发布包下载到 `/storage/emulated/0/AScript/erchong_runtime`，必须同时通过清单大小限制和 SHA-256 校验，随后解压到独立 `release_id` 目录并动态导入 `erchong_runtime.runtime_entry`。
5. `remote` 模式在线更新失败时先加载 `active.json` 指向的上一次成功缓存；没有有效缓存时加载工程内置的 `runtime_entry`，所以首次断网也能打开脚本。
6. `runtime_entry.py` 使用运行时包自己的 `res/ui/form.html` 弹出配置界面（80vw x 70vh），并 `setVersion` 显示版本。资源不再依赖原工程的 `R.ui/R.res`，远程包中的 UI、字库和图片可随 Python 同步更新。
7. 用户在表单里配置全局项 + 任务队列，点击提交 → JS 把整个表单（含 `task_list` JSON 字符串）传给 Python `tunnel("submit", v)`。
8. `tunnel` → `json.loads(v)` 得到 `uiconfig` 字典 → `test1.test11(uiconfig)` → `AppGame(uiconfig).run()` 进入正式调度。
9. 表单配置通过 `KeyValue.save('asdata', ...)` 持久化，下次启动自动回填（form-cache.js）。
10. 点击「运行」时 `tunnel("submit")` 先调 `start_reporting(uiconfig, release_id)` 上后台登记会话（注册 → 开始会话 → 独立线程定时心跳），失败只打印日志不影响任务；`test11` 返回后 `finally` 里尽力而为地发一次停止请求（详见「十一、后台上报」）。

### uiconfig 关键字段
- `task_list`：JSON 字符串，`[{"type": "mijin"}, ...]`，按顺序执行
- `task_loop`：on/off 是否无限循环整个队列
- `anhei4_config_list`：暗黑四配置的 JSON 字符串，每项为 `{name, num, boci, role}`；当前 UI 开放委托-探险、委托-扼守、委托-驱离及梦魇迷境，委托-避险暂未开放。次数和轮次为正整数，轮次默认 1。主控顺序为自定义 `0`、艾达 `9`、止流 `2`、赛琪 `1`、芙洛拉 `8`（保存为字符串）。自定义、止流、赛琪使用普通技能模组 `0`、`2-1`、`1-1`；艾达在委托-扼守中使用 `9-1`，其他任务使用 `9-1-1`。芙洛拉复用 `LMYYCombatController` 的 `8-3`，魔灵沿用其默认 10 秒、1 次，不应用暗黑四页面参数。任务持有两个控制器，由 `active_combat` 选择，进本通过 `reset_combat_skill()` 重置，委托及梦魇迷境均通过 `combat_tick()` 分发动作。前端支持添加、删除、保存和回填，旧缓存缺少 role 时由前端继承原全局主控。执行入口为 `AutoAnhei4Task`；轮次仅对探险、扼守生效。技能/大招自定义参数及其他主控的魔灵参数仍为页面共享配置。
- `global_check_game_is_offline`：掉线检测开关
- `global_check_month_card` / `global_do_mosaic` / `global_timed_offline`(+`_value` HH:MM:SS) / `global_time_5_offline`
- `refresh_time_is_execute_mihan`：整点插队执行委托密函
- `backend_display_name`：排行榜显示昵称，最多 20 字符；留空表示不修改后台昵称
- 配置校验：任务列表包含 `mihan`（委托密函）时，不允许同时开启 `refresh_time_is_execute_mihan=on`；前端提交和 Python 入口均会拦截。
- 其余为各任务专属参数（前缀区分：`mijin_*`、`fish_map_*`、`mihan_*`、`lmyy_*` 等，见 form-options.js 的 CHECKBOX_FIELDS）；夜航手册每条配置为 `{grade, num, boci, level}`，其中 `boci` 仅对扼守生效

## 四、类继承体系

```
本地游戏：
BaseGame ──► BaseAction ─┐
BaseGame ──► BaseFind  ──┴─► BaseTask ──► Auto*Task（各任务）
CombatSkillController      普通任务组合持有（self.combat_skill）
                         ├─► CJSXJCombatController     AutoCJSXJTask 持有 self.cjsxj_combat
                         ├─► LMYYCombatController      AutoLMYYTask 持有 self.lmyy_combat
                         └─► ActivityCombatController  AutoGameActivityTask 持有 self.activity_combat
LogUi / MosaicUI           单例悬浮窗，BaseTask 持有 self.logui

云游戏：
BaseGame ──► CloudBaseAction ─┐
BaseGame ──► BaseFind       ──┴─► CloudBaseTask ──► CloudAuto*Task
CloudRoleSkillUtil(CloudBaseAction)
```

- **BaseGame**：屏幕/按键坐标（区分本地与云）、`skill_time` CD 表、`position_is_left_or_right`（目标在屏幕左/中/右/后）、技能就绪判断（区域颜色计数）。
- **BaseAction**：`click`（带随机偏移）、`walk_to_w/s/a/d`、`rotate_view_to_*`（滑动转视角）、`skill_e/q/z`、闪避/跳跃/锁敌/下蹲，多指手势（`action.gesture + Path`）实现"边走边闪避/跳跃释放技能"以及角色专属连招（赛琪/苏已/煜明）。
- **BaseFind**：`FindColors.find` 找色、`Ocr.mlkitocr_v2` OCR、`OcrX`+font.t 点阵识别；`find_my_color(color_dict, name)` 统一按字典取 colors/rect/diff。
- **BaseTask**：组合动作+识别的通用套路：`click_color_to_color`（点击直到下个界面出现）、`click_until_ocr`、`rotate_view_to_middle_by_color`（转视角把目标转到屏幕中央）、`walk_to_color_disapper`、`ocr_boss`（识别7个boss）、开锁、委托密函执行状态（KeyValue `is_execute_mihan`）、`role_restoration` 角色复位、`go_home`、`go_to_lilian`。

### 任务类通用结构（Auto*Task）
每个任务类基本都有：`init_task`（读 uiconfig 参数）→ `go_to_level`（导航到副本入口）→ `select_level_grade`（选难度）→ `go_in_level` → `go_to_activate_level_XX`（按等级分路线走图，XX=等级，A/B/C 为分支路线）→ `combat`（战斗循环，普通任务调 `CombatSkillController`，沉浸式戏剧/联袂演绎/活动调各自专用控制器）→ `quit_level`/`level_exit` → `refresh_log`（更新悬浮日志）→ `run`（主循环）。

## 五、AppGame 调度器（res/task/AppGame.py）

- **任务映射** `task_mapping`：type 字符串 → 任务类。`"mijin"` 映射到 **AutoMijinTask**（原 `AutoTestTask` 的新逻辑已整体并入该类并删除原文件，不再有"运行旧版本"兜底开关）。
- **执行模型**：每个任务在独立 Thread 中 `task.run()`；主线程 join 等待。
- **看门狗线程** `watchdog_logic`（每2秒）：
  - 掉线检测：前台应用不是"二重螺旋"或 OCR 到"连接失败"→ `ctypes.PyThreadState_SetAsyncExc` 强杀任务线程 → `close_game`（系统设置页停止应用）→ 等5分钟 → `open_game`（重启并处理更新弹窗/公告/签到）→ 重跑被中断任务。
  - 每日签到/小月卡弹窗处理（5点前后）、定时下线（到点 close_game + system.exit()）、每日5:10回桌面。
- **整点密函插队**：`refresh_time_is_execute_mihan=on` 时，整点先跑 AutoWeituomihanTask 再继续原任务。

## 六、任务清单（type → 名称 → 实现类）

| type | 名称 | 类 |
|---|---|---|
| daily_task | 日常任务 | AutoDailyTaskTask |
| mijin | 迷津 | AutoMijinTask |
| mod | 夜航手册 | AutoModTask |
| jiaojiaobi | 皎皎币 | AutoJjbTask |
| role_tupo | 角色突破 | AutoRoleBreakthroughTask |
| role_exp | 角色经验 | AutoRoleExpTask |
| mozhixie | 魔之楔 | AutoMozhixieTask |
| wuqi_tupo | 武器突破 | AutoWeaponBreakTask |
| wuqi_exp | 武器经验 | AutoWeaponExpTask |
| husong | 护送 | AutoHusongTask |
| mihan | 委托密函 | AutoWeituomihanTask |
| fish | 钓鱼 | AutoFishTask |
| cjsxj | 沉浸式戏剧 | AutoCJSXJTask |
| ze_weapon | 灾厄武器 | AutoZEWeaponTask |
| lmyy | 联袂演绎 | AutoLMYYTask |
| anhei4 | 暗黑四 | AutoAnhei4Task |
| game_activity | 活动 | AutoGameActivityTask |
| cloud_wuqi_tupo | 云-武器突破 | CloudAutoWeaponBreakTask |
| cloud_role_tupo | 云-角色突破 | CloudAutoRoleBreakthroughTask |
| cloud_wuqi_exp | 云-武器经验 | CloudAutoWeaponExpTask |
| cloud_game_activity | 云-活动 | CloudAutoGameActivityTask |
| （未接入调度） | 云-锄大地 | CloudAutoFindPropWorldTask |

> 新增任务的固定改动点：① 写 `res/task/AutoXxxTask.py`（继承 BaseTask）② `AppGame.py` import + `task_mapping` 注册 ③ `form-options.js` 的 `TASK_TYPE_NAME_MAP`（及 CHECKBOX_FIELDS）④ `form.html` 加参数页签 + 任务下拉选项 ⑤ `color.py` 加该任务的找色字典 ⑥ 调试期在 `test1.py` 单跑。

暗黑四梦魇迷境确认 BOSS 消失或宝箱图标连续出现后，调用 `find_and_open_box(time_out=60)`：两次压低镜头，以屏幕中心为参考点，将宝箱图标方向归一化映射为摇杆100像素偏移，`walk_to_box(point, walk_time=1000)` 每次移动一秒。每次移动后重新找图标、检查开箱交互；图标丢失时沿上次识别方向继续走，重新识别后更新方向，首次识别前原地等待。出现交互后点击并停止移动，确认结算界面后才累计宝箱数量。找箱及等待结算共用60秒超时，超时返回失败交给原任务流程处理；找色范围由 `anhei_color` 配置。

暗黑四的 `get_boss()` 通过顶部名称区域 OCR 识别 BOSS，命中正则后返回名称，未命中返回 `None`。梦魇迷境战斗开始6秒后，红色血条消失且连续两次未识别到 BOSS 名称时，转入找宝箱流程。例外：`梦魇迷境-典狱长` 跳过血条和 BOSS 名称检测，仅在宝箱图标通过连续识别校验后转入找宝箱流程。

暗黑四螺旋迷境采用短段移动纠偏：`commbat_lxmj()` 先检查结算，再根据左侧“前往”提示进入寻路；每次调用 `combat_lxmj_go_to_next_map(dis=None, map_label=None)` 最多修正镜头3次并重新找图标，粗略对准后前进一小段。仰角以图标y=370为目标，允许260～440范围内先移动，取消每轮固定压镜头及精确居中等待。距离最多每2秒读取一次，只OCR图标下方一个小区域，失败仍可飞跃一小段；20米内改为250毫秒短步；距离严格大于50米时所有主控均使用抬视角40像素、螺旋跳（等待0.35秒）、长按E两秒（等待2秒）、攻击并等待2秒赶路，完成后清空距离缓存并重新识别；20～50米保持短段飞跃，芙洛拉8-1追加350毫秒技能，距离未知时仅短段飞跃。转场中不执行战斗连招，连续4次且持续至少2秒未识别到“前往”再恢复战斗；短暂漏读恢复时保留脱困进度，持续战斗5秒后再次前往才清空卡墙/试飞状态。图标丢失或方向未对准时不移动。已在云手机实测多个小怪转场；多层平台、试飞及完整通关仍需更多验证。

`get_next_map_dis()` 保留为独立距离/精确调镜头调试入口，正式螺旋迷境寻路不再调用。`read_next_map_dis()` 支持限定OCR区域数并记录原始文字及范围；2026-12-06云手机实测发现MLKit漏数字、倒序和将百米读成403米，故距离小字改为Paddle优先，失败后才用MLKit复核。只接受带米/m/M单位的整数；超过200米是触发交叉复核的阈值，并非地图距离上限。两引擎的大读数相差不超过3米才接受，无法确认时返回None。任务阶段等其他OCR不变。

`find_lxmj_marker()` 用于正式螺旋迷境寻路、俯视复核及首领场景就绪检测。金色立柱纹理实测会命中通用六点取色，模板匹配又会受背景/光效影响漏读，最终采用黄色连通区域轮廓检查：BGR阈值R≥210、G≥180、B≤240、G-B≥18；包围框宽高18～32、宽高比0.8～1.2、面积占比0.3～0.7；轮廓近似为4顶点，四角到包围框各边中点的总误差≤12像素，再用中心±5像素内的原黄色特征复核。轮廓与颜色使用同一张截图，无额外图片资源；`cv2`已在云手机及工程依赖中具备。参数来自1280×720实拍菱形（约24×24、面积287像素），其他分辨率尚未验证；其他任务的通用图标取色不变。

极端仰角恢复：当vertical阶段连续至少2轮无进展且图标y≤200时，`align_lxmj_marker()`每次纠偏最多补一次完整俯视复位（4次向下400像素、每次500毫秒），再用连续两帧图标判断前后，保留25秒纠偏总时限。普通低位图标仍用2次压镜头（每次500毫秒）。`pitch_recovered`记录本次纠偏是否已使用该补救，防止反复复位。真机发现图标可能夹在y≈182投影边缘，两次压镜头不能保证从极端仰角恢复到俯视。

2026-12-06真机调试：复用已安装的AScript插件，连接云手机172.16.3.150:9096（AScript 4.0.12、1280×720、无障碍模式），使用独立工程`erchong_lxmj_debug`测试当前源码及8-1主控，未改手机原工程及持久化配置。已实测多次小怪转场、低位图标俯视复核、距离备用识别及失败结算返回False；最终轮廓识别已从漏读场景找回图标并完成下一转场。按用户要求退出重开后，进入过绿底平台及灰色岩石两类地图。尚未验证完整首领流程/成功结算；实测还有到达平台外缘后8-1原地攻击覆盖不到剩余敌人的战斗站位问题，不能据此宣称全自动通关。调试已停止，未自动重试或发布。

螺旋迷境结束检测统一由 `get_lxmj_result()` 处理：使用 `anhei_color` 的“螺旋迷境-战斗成功”并复核“前往”返回True，使用“螺旋迷境-战斗失败”并复核“再次挑战”返回False，其余返回None。主战斗循环、首领传送等待及激活等待共用该判断；失败结算不再调用副本内退出操作。其他副本的结束取色不变。

螺旋迷境由 `align_lxmj_marker()` 分段纠偏：水平中心±60且y≥470只作为后方候选，先由 `verify_lxmj_rear()` 两次压低镜头至俯视角，连续两次重新找图标；都在center_y+60以下才进入转身，都在center_y-20以上则取消后方判断，中间区域或丢失则暂停并重新识别。一次纠偏只压镜头复核一次，25秒总超时仍生效。俯视确认后方时每次转60像素并固定转向，直到图标进入前侧（y<center_y-20）才恢复普通纠偏，不再按y<450提前退出。不修改通用方位判断；转身、水平、俯仰分别记录进展，误差改善清零停滞计数，8轮无改善或总耗时25秒失败。以上俯视前后阈值为初始参数，须真机验证，尤其多层地形下不能保证仅凭屏幕坐标准确判方向。距离OCR只接受带米/m单位的数字。

螺旋迷境寻路连续3轮丢失黄色任务图标时，两次压低镜头至俯视角（冷却8秒），不清零连续丢失计数；连续5次丢失则向右转镜头30像素（200毫秒、等待0.2秒），使用独立2秒冷却，避免受俯视恢复冷却阻挡。右转后清零丢失计数、距离缓存及纠偏状态，本轮不位移，下一轮重新找图标；保留卡墙/试飞记录。找回图标也清零计数，新转场重置恢复冷却。

螺旋迷境卡墙检测只累计新的有效距离读数：至少4次、跨度至少6秒，距离波动不超过3米时视为疑似卡墙；相对窗口起点减少至少3米、距离突变超过15米、有效读数间隔超过20秒时重建观测窗口。取消后退、横移、回撤绕行；首次停滞先直向抬视角40像素、螺旋跳（等待0.35秒）、长按E两秒（等待2秒）、攻击并等待2秒，避免近处台阶直接侧飞偏离平台。`lxmj_forward_escape_tried`记录是否已直向越障，仍无进展时才在同组飞行动作前向左/右转镜头100像素；首次侧飞按图标偏向选侧，后续卡住交替换侧。距上次脱困结束至少8秒才可再次尝试，飞完清空距离、卡墙观测和纠偏状态。距离确有至少3米改善、新转场或进入首领阶段时重置直向越障资格；新转场及首领阶段同时清空试飞方向。普通距离>50米使用相同飞行动作，不额外左右转镜头。test1固定使用8-1，正式任务沿用UI主控。近处直向越障与侧向脱困仍需更多地形样本验证。

螺旋迷境首领阶段优先于普通转场：每秒检查中央“首领出现/前往击杀”或已打开的“快速移动”确认框，`go_to_lxmj_boss()` 点击前往并通过OCR定位确定按钮。确认后最多等待30秒，确认框和首领提示消失、角色HUD及前方目标连续两次就绪后，重置战斗冷却并执行两次螺旋跳（等待1.5秒、1秒）。随后最多10秒用现有 `get_boss()` 检查首领激活，成功后沿用当前主控战斗，不再寻路或重复传送/跳跃；任一步超时返回失败，交由原任务退出流程处理。等待中优先检测结算，避免队友已结束战斗后继续激活。该流程按提供截图接入，尚待真机验证。

### 2026-12-06 小地图混合导航测试交接

最新实机结果、测试入口、日志见[换机续测记录](debug/continuation-20261206/续测记录.md)。第100层已于实例002252完成首次全自动成功结算，之后基线验证2/2完整成功。早期第5层导航实验不计入100层成功率，transfer次数也不能代替结算证据。

**芙洛拉8-1当前导航：** `combat_lxmj_go_to_next_map()` 转调 `navigate_lxmj_flora()`，其他主控仍用旧导航。每段先建立统一视角；中心外水平纠偏最多6轮，之后按图标方向实际移动。距离≤15米先摇杆短走，3秒无进展则螺旋跳，12秒停滞切换逐步扩大横移。普通飞跃手势从摇杆中心接管并在满幅附近短程保持（约290毫秒推足），跳延迟500毫秒、E延迟900毫秒。扩展绕障使用侧移+跳+E；目标图标贴近屏幕上下沿时按冷却调整仰角。单段140秒、整局9分钟设上限；只有HUD和“解锁”或BOSS确认才恢复战斗。结果页回环重开当前层，避开“前往”跳117层。正式代码的整局实测与版本哈希见续测记录；v8固定10局7/10，未达到目标，v10继续独立测试。

**芙洛拉8-1的Q按副本单独保护（2026-12-06续测已修复）：** `begin_lxmj_run()` 只在确认点击进入新螺旋迷境并出现角色HUD后初始化 `KeyValue` 独立键 `anhei4_lxmj_q_state`（`run_id`、`opened`）；`skill_q()` 首次使用时恢复状态，确认HUD与“解锁”或首领名称后才按一次，按键前保存 `opened=True`，技能重置、首领传送和同副本热重启不清零。状态未知时不盲目补按；若中途死亡或技能状态改变，需明确新副本/实际状态依据。首领传送的8-1无条件Q已移除；其他主控仍沿用原动作。`CombatSkillController._cast()` 遇到动作显式返回False时不更新冷却，以便HUD就绪后再次尝试。独立测试已观察到同副本热重启后保持原Q标志且不重复按Q；没有用该记录宣称已完成首领通关。

换机后的续测记录及证据位于[续测记录](debug/continuation-20261206/续测记录.md)。测试通过AScript官方HTTP设备接口连接 `172.16.3.150:9096`，仅更新独立工程 `erchong_hybrid_debug`；保留原工程和表单缓存。混合导航实验补充暗色边缘金色目标识别、圆形范围过滤、连续扇形候选、近处像素停滞越障、长期距离不变兜底及真实战斗文字确认，仍未合入正式导航。实验中螺旋跳后同时前推摇杆和长按E两秒，一轮不中断连续完成三段转场并清怪，第四段高低平台从89米改善到约60米后仍卡住；首领及成功结算未验证。设备已停止测试并退出失败页。换机时必须带走未提交代码和debug证据。

## 七、找色/识别资产（res/assets/color.py）

- 按任务分组的字典：`common_color`（血条/锁敌/BOSS血条/签到界面/退出按钮等公共UI）、`mijin_color`、`mod_color`、`husong_color`、`jjb_color`、`role_tupo_color`、`role_exp_color`、`weapon_tupo`、`mozhixie_color`、`weituomihan_color`、`fish_color`、`cjsxj_color`、`game_activity_color`、`ze_weapon_color`、`lmyy_color`、`test_color`、`daily_task_color`、`app_color`。
- 每项格式：`{"colors": "x,y,#RRGGBB|x,y,#RRGGBB|...", "rect": [x1,y1,x2,y2]|None, "diff": 0.9}`，多点比色（首点+偏移点）。
- 云游戏对应 `cloud_color.py`：`cloud_common_color` 等 6 组。
- **注意**：文件为 UTF-8，键名全是中文；改动时保持 UTF-8 编码。

## 八、本地战斗技能控制器

- 本地技能代码统一位于 `res/combat/local/`。旧 `RoleSkillUtil` 已删除；`BaseTask` 不再无条件创建技能对象，只有实际需要普通技能循环的任务才组合持有 `CombatSkillController(self)`。
- `CombatSkillController` 同时承担普通副本技能策略和四个控制器共享的基础能力：通过 `__getattr__` 将动作/识别委托给任务对象，统一提供 `_ready`、`_cast`、`_cast_z`、`reset` 等计时方法。
- 普通控制器保留自定义技能以及赛琪、止流、灾厄武器角色等普通副本模组；沉浸式戏剧、联袂演绎、活动技能分别位于 `CJSXJCombatController`、`LMYYCombatController`、`ActivityCombatController`，不再混入普通控制器。
- 四个控制器根据 `skill_type` 第一段统一映射并打印角色展示名称（`ROLE_NAME_MAP`：0 自定义 / 1 赛琪 / 2 止流 / 3 苏乙 / 4 扶疏 / 5 猪妹 / 6 菲娜 / 7 煜明 / 8 芙洛拉 / 9 艾达 / 10 法露茜），例如 `8-1`、`8-2-2`、`8-4-1` 均显示“芙洛拉”，`10-4-1`/`10-4-2` 显示“法露茜”；该名称只用于日志展示，不参与战斗分支判断。
- 三个专用控制器继承 `CombatSkillController` 的公共能力并各自维护技能状态；活动任务调用 `before()`、`start()`、`tick()`，沉浸式戏剧和联袂演绎调用各自的 `tick()`。
- 活动芙洛拉（`8-4-1`/`8-4-2`）开场跳跃后，会在释放大招前调用 `rotate_view_to_middle_by_color(common_color, "任务黄色图标")`，把任务目标调整到视野中央。
- 活动芙洛拉分组赛（`8-4-1`）以正式战斗循环开始时间计时，15 秒后切换第二阶段，重击间隔由 2 秒缩短为 0.8 秒、E 技能间隔改为 99999 秒；当前战斗循环中的自动右转处于关闭状态，进入下一局时恢复第一阶段参数。
- 活动法露茜（`10-4-1`/`10-4-2`）：`before()` 先连续两次跳飞，再连放大招，随后 `rotate_view_to_middle_by_color(common_color, "任务黄色图标")` 把任务图标对到视野中央，最后跳飞 + 平A + 两次锁敌；`tick()` 按 Q→E→Z 冷却循环（`skill_q_max_time` 为 99999，大招仅在开场释放）。
- `res/combat/cloud/` 已预留云游戏控制器包，但本次仅重构本地游戏；云任务仍使用 `res/util/CloudRoleSkillUtil.py`，调用路径和行为均未改变。
- 支持各任务从 UI 注入自定义连招 `set_role_skill_config_custom`；该方法同时登记魔灵覆盖配置。控制器提供统一的 `apply_skill_z(max_time, max_count)`，并在每次技能模组重建或重置后自动恢复，因此任务层不再保留重复的 `add_moling_skill()` 中转方法。
- 发布工具会把 `res/combat`、`res/combat/local`、`res/combat/cloud` 作为标准 Python 包写入运行时 ZIP；已有 `__init__.py` 使用源码文件，缺失时才补空文件，避免 ZIP 出现重复成员。

## 九、本地 vs 云游戏差异

- 坐标：`config.py` 中两套（`action_button_position` vs `cloud_action_button_position`，行走轮盘中心不同）。
- 动作层：云游戏 `CloudBaseAction` 独立实现（多了 `walk_to_w_new` 边走边OCR、`click_fly`、`action_click_walk` 等）。
- 找色：两套 color 字典；任务类也完全分开（`res/task/` vs `res/cloud_task/`）。
- 云-角色突破：新版主菜单与角色突破图标通过 OCR 定位，副本选择页使用云画面专属属性坐标；进入倍率书弹窗后以角色血条确认成功进本，避免依赖已失效的旧色样。

## 十、开发约定

- 入口只有 `__init__.py`；包内一律相对导入（`from ...res.task.X import X`），不写 `if __name__ == "__main__"`。
- 分辨率 1280x720，坐标写死；找色 diff 默认 0.9。
- 持久化用 `KeyValue`（表单缓存 key=`asdata`；密函状态 key=`is_execute_mihan`；后台身份 key=`backend_identity`）。
- 版本号在 `res/config.py` 的 `VERSION`，同时要更新 `res/ui/updateLogs.json`（界面"更新日志"页签数据源）。
- 调试：在 `res/test/test1.py` 的 `test11` 中注释掉 `AppGame` 两行、取消注释对应任务的单跑代码。
- 螺旋迷境短段移动调试可直接调用 `combat_lxmj_go_to_next_map()`，由方法内部找图标并按节流规则尝试读取距离；`get_next_map_dis(map_label)` 仅用于单独调试距离识别和精确调镜头。

### 远程运行时发布（OSS 主源）

- 仓库与分支：`main` 是日常开发和正式发布分支，`runtime` 仅用于在线更新测试及已验证版本备份。当前设备主更新源为 OSS；匿名备用下载要求 GitHub 仓库公开，脚本中禁止保存 GitHub Token 或 SSH 私钥。
- 下载顺序：清单和 ZIP 优先读取阿里云 OSS 直链 `https://as-erchong.oss-cn-beijing.aliyuncs.com/`，失败后尝试公开 GitHub Raw。OSS 对象名与仓库 `dist/` 目录保持一致，设备不保存阿里云访问密钥；GitHub 仓库必须公开才能作为匿名备用源。
- 缓存目录：`/storage/emulated/0/AScript/erchong_runtime`；调用时必须使用 `R.sd("AScript/erchong_runtime")` 单个相对路径，当前 Android AScript 实测 `R.sd("AScript", "erchong_runtime")` 会返回两个路径组成的列表而非拼接字符串。`active.json` 仅在远程包解压且 Python 导入成功后更新，因此坏包不会替换当前可用缓存。
- 完整性保护：清单限制 ZIP 不超过 20 MiB，并记录精确字节数和 SHA-256；加载器防止 ZIP 路径穿越。SHA-256 用于发现传输/缓存损坏，不等同于独立数字签名，GitHub 仓库写权限仍需严格保护并开启 2FA。
- 启动日志区分三种来源：`已下载并加载远程运行时` 表示本次首次下载该 `release_id`；`已加载已缓存的远程运行时` 表示在线清单正常但设备已有对应缓存，跳过 ZIP 下载；`已加载上次成功缓存的远程运行时` 表示在线检查失败后使用 `active.json` 回退。
- 资源边界：运行时 ZIP 包含 `runtime_entry.py` 与整个 `res/`（Python、HTML、JS、CSS、JSON、字库和图片）；稳定启动器 `__init__.py`、`remote_loader.py` 和 `build.as` 不放进远程包。
- 发布命令：`python tools/build_runtime_release.py`。工具读取当前 `VERSION` 但不修改它，生成 `dist/releases/erchong-runtime-v版本-内容哈希.zip` 和 `dist/latest.json`。
- 远程发布使用 OSS 直链，不需要执行缓存清理。`build_runtime_release.py --purge` 仅保留兼容提示并立即退出，不会发起网络请求；发布时应直接上传 ZIP，再上传 `dist/latest.json`。GitHub Raw 备用地址目前仍指向 `runtime`，如需改为 `main`，必须先修改 `remote_loader.py` 中的 `RELEASE_BRANCH` 并重新发布。
- 项目根目录的 `mode.json` 纳入 Git，仓库默认设置为 `{"mode": "remote"}`；本地开发时可改为 `local`。正式构建前必须恢复为 `remote`，否则构建工具会拒绝生成发布包。

#### 标准发布流程

1. 完成 Python、UI、找色资源或其他 `res/` 文件修改，同时更新本文档和 `res/ui/updateLogs.json`；不要在发布工具中自动修改 `res/config.py` 的版本号。
2. 在项目根目录执行构建：

   ```powershell
   python tools/build_runtime_release.py
   ```

   工具会生成内容寻址 ZIP 和 `dist/latest.json`。如果源码内容没有变化，发布包的 `release_id`、文件名和 SHA-256 应保持不变。

3. 检查 `dist/latest.json` 中的 `release_id`、ZIP 路径、文件大小和 SHA-256，并确认 ZIP 包含 `erchong_runtime/runtime_entry.py`、完整 `res/`，且没有 `__pycache__`、`.pyc` 或稳定加载器文件。
4. 本地验证通过后，使用以下 Git 命令提交构建产物、源码和文档，并推送到远程 `main` 分支。`runtime` 仅在需要单独测试在线更新时使用；禁止使用 `git push --force`。

   ```powershell
   # 查看待提交文件，确认没有混入密钥、缓存或无关改动
   git status --short

   # 暂存本次发布需要的文件；也可以按文件逐个 git add
   git add .

   # 提交本地发布版本，提交说明按实际改动调整
   git commit -m "feat: update runtime release"

   # 将当前提交推送到日常开发和正式发布使用的 main 分支
   git push origin HEAD:main

   # 核对远程 main 的提交是否与本地 HEAD 一致
   git ls-remote --heads origin main
   git rev-parse HEAD
   ```

   如果 `git status --short` 显示了不应发布的文件，不要直接执行 `git add .`，先使用 `git reset` 取消暂存，再按路径精确执行 `git add`。如果 `git commit` 提示没有变更，说明当前内容已经提交，不要为了触发更新重复生成发布包。
5. 确认推送成功后，将构建产物上传到 OSS Bucket：

   ```powershell
   # 先上传版本化 ZIP，路径必须保留 dist/releases/ 前缀
   # 再上传清单，覆盖 OSS 中的 dist/latest.json
   ```

   上传后请求 `https://as-erchong.oss-cn-beijing.aliyuncs.com/dist/latest.json`，确认返回新的 `release_id`；再检查清单中的 ZIP URL 为 HTTP 200 且大小一致。OSS 直链不依赖分支缓存传播。
6. 让设备重新启动脚本。检查日志出现“已加载远程运行时”，并读取 `/storage/emulated/0/AScript/erchong_runtime/active.json`，确认 `release_id` 和 `sha256` 与 `dist/latest.json` 一致；配置 UI 能正常显示后才算发布完成。
7. 如果清单下载、ZIP 校验或导入失败，加载器会自动使用设备上一次成功缓存；设备没有缓存时使用工程内置版本。回滚时将 OSS 中的 `dist/latest.json` 恢复为上一个已验证包的信息，并同步推送 GitHub `runtime` 分支作为备用源。

## 十一、后台上报（M6 脚本接入）

后台项目独立维护，目录 `D:\code\AI\AS-二重螺旋后台`（中文路径，compose 走 `scripts\compose.cmd` 的 ASCII 联接）；两个项目之间**唯一的接口契约**是同名文档《后台开发技术文档.md》（v2 契约修订版，脚本侧只读）。后台第一阶段定位为：运行时发布管理 + 安装实例 + 运行会话 + 运行时长排行榜。

**本轮只接入会话上报，不改运行时清单来源**（清单仍走 OSS → GitHub），所以本次改动不需要设备重新导入 AScript 工程——`remote_loader.py` / `runtime_entry.py` 之外的逻辑都在随运行时 ZIP 更新的 `res/` 里。

- 入口接线：`runtime_entry.tunnel("submit")` 通过互斥校验后先 `start_reporting(uiconfig, release_id)`，再执行 `test11(uiconfig)`；`finally` 里 `stop_reporting("task_finished")`（投递命令并最多等 8 秒把请求发出去）。
- 客户端模块：`res/util/BackendClient.py`，单例 + **独立守护线程** + 有界命令队列。看门狗用 `ctypes.PyThreadState_SetAsyncExc` 强杀任务线程，心跳不能搭在任务线程里，所以必须解耦。
- 身份：`install_id`（`ER-XXXX-XXXX-XXXX`）存 `KeyValue` 的 `backend_identity` 键——不能放 `asdata`（表单缓存会重置），也不能放 `releases/<release_id>/`（更新即换目录）；`run_id` 每次启动新生成（`<install_id>-<yyyyMMddTHHmmss>-<6位随机>`，全局唯一）。
- 会话流程：注册 → 开始会话 → 立即发一次心跳并按服务端下发的 180 秒间隔继续 → 停止。**时长与排行榜全部由服务端算**，客户端不提交任何时间戳；心跳失败按 30s → 2min → 10min 退避；收到 `RUN_ALREADY_STOPPED`(409) 时换新 `run_id` 重建；建立会话阶段最多重试 5 次（设备刚开机网络未就绪的自愈路径）。
- 注册节流：注册接口限同一 `install_id` 10 次/天，所以只在「当天还没注册」或「昵称变了」时才注册，其余启动直接开始会话。
- 昵称：表单「全局配置 → 排行榜昵称」→ `uiconfig.backend_display_name`，随注册上报，留空表示沿用后台当前值。JS（`maxlength=20`）与 Python 两侧做同样的规范化（≤20 码点、中文/字母/数字/空格 `_ - .`、保留名如 `admin`/`系统` 会被丢弃；昵称不合法不会中断会话）。
- TLS：后台是纯 IP + Caddy 自签证书（`https://123.57.172.142:8443`，ECS 未备案只有 8443 可用）。客户端用 `res/certs/backend-ca.crt` 固定校验，证书随运行时 ZIP 更新；固定校验失败或证书缺失时降级为不校验并打印告警。**降级是可接受的**：这条链路只承载统计上报，不承载可执行代码（清单与 ZIP 仍走 OSS/GitHub 的合法证书）。
- 失败策略：所有异常在线程内吞掉，只打印日志，绝不冒泡到 `AppGame.run()`；后台完全不可达时脚本照常启动与执行，`start()` 立即返回（后台不在启动路径上，不影响 21.2 的 ≤3 秒启动约束）。
- 排障关键字：`后台上报线程已启动` / `后台会话已开始` / `后台心跳失败` / `后台暂时不可达`；本机身份可用 `KeyValue.get('backend_identity')` 查看。
