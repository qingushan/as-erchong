# AS-二重螺旋项目解析

> 本文档用于跨会话快速了解本项目。**后续代码有更新时，请同步更新本文档**（尤其是「任务清单」「架构」两节）。
>
> 最后同步时间：2026-12-12（版本号由维护者发布时手动调整）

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

**每局轮次统一限制为1～98（2026-12-11）：** 游戏第99轮使用特殊结算界面，当前任务识别尚未适配，因此在98轮前撤离。夜航手册、暗黑四列表的 `boci`，皎皎币 `jjb_boci_num`、角色突破（含云端）`role_tupo_boci_num`、委托密函 `mihan_boci_num` 均受此限制。UI 的 `wave-config.js` 在缓存回填时修正旧值并汇总提示；添加计划、点击运行时要求1～98的整数，输入框同时声明min/max/step。Python由 `res/util/WaveConfig.py` 的 `normalize_wave_count()` 统一兜底：超限整数按98执行，低于1按1执行，空值、小数、非数字按1执行，发生修正时打印原值和实际值，不写回持久化配置。旧缓存的修正随用户正常提交保存。副本执行次数 `num`/`*_max_num` 保持原有行为，不新增上限或校验；委托手册使用轮次及 `-1` 含义保持不变，指定在实际执行范围之外的使用轮次不会触发。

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
- **BaseTask**：组合动作+识别的通用套路：`click_color_to_color`（点击直到下个界面出现）、`click_until_ocr`、`rotate_view_to_middle_by_color`（转视角把目标转到屏幕中央）、`walk_to_color_disapper`、`ocr_boss`（识别7个boss）、`read_next_map_dis`（读取「任务黄色图标」下方距离，供螺旋迷境/活动月阶地图判定复用）、开锁、委托密函执行状态（KeyValue `is_execute_mihan`）、`role_restoration` 角色复位、`go_home`、`go_to_lilian`。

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

### 暗黑四螺旋迷境（2026-12-10同步）

当前只实现山地地图两条固定路线。`lxmj_get_level_map()` 用 MLKit 读取初始距离，采样5次，至少3票一致才判定：小于20米为山地，否则为宫殿；不足或不一致返回未知。不使用 Paddle。宫殿确认退出后返回 `PALACE_REROLL`，重开当前层；未知地图确认退出返回 `UNKNOWN_REROLL`。宫殿退出未确认时返回 `PALACE_EXIT_FAILED`，停止本任务，不把字符串当成成功，也不盲目继续刷本。

`set_skill_config()` 对螺旋迷境固定使用芙洛拉普通 `8-1`，忽略UI传入的角色，不修改UI任务条目。`lxmj_enter_level()` 只从选择页或结算页进入，成功页点击左侧回环重开当前层，避免右侧“前往”切换层数；确认新副本HUD后清空本局结算、首领状态，并重新初始化 `8-1`。进入时若出现临时背包导致部分奖励无法获取的确认框，确认继续，不整理或删除物品。

山地沿用外置测试最终版本：`_lxmj_run_fixed_route()` 负责固定动作，`lxmj_go_to_next_map_sd()` 包装转场前清怪和动作分组确认；每3个完整动作重新检查任务进度，内部嵌套镜头动作不重复计数，连续进度确认后跳过剩余动作。紫色地标采样5次，以至少3票相同类别选择互斥分支（bridge≥120000、near≥22000、其余far）；两条路线在图标x≥720时判断右侧，x≤560时判断左侧，连续3帧一致才锁定，模糊或丢失清空候选。固定动作未到达时调用 `lxmj_walk_to_rwdd()` 按新图标坐标短走，并进行有限的小幅退步、侧移、飞跃与长按E恢复。末段单独补充飞跃恢复；仍保留整局9分钟上限。

`find_lxmj_marker()` 只在螺旋迷境替换通用“任务黄色图标”的识别：黄色连通域需满足18～32像素宽高、宽高比0.8～1.2、面积占比0.3～0.7、四顶点菱形轮廓，排除金色场景纹理；首领加载时优先选择前方图标，避免脚边第二图标干扰。阶段OCR使用完整短语“前往”“解锁.*进度”“快速\s*移动”，避免字符集合匹配普通敌人名称。

任务地完成后，`lxmj_wait_for_minimap_enemies(timeout=75)` 检查小地图残怪：圆形区域内筛红色连通域，排除玩家中心以及金色任务图标色相；有红点继续调用战斗模组，连续3次新截图无红点才允许前往下一地点，未知截图重置连续计数。超时返回本局失败。清怪后再次检查结算、首领提示或新一波进度，不提前消耗下一段固定路线序号。

首领提示优先于普通转场。`go_to_lxmj_boss()` 点击前往并确认传送，最多30秒等待弹窗、首领提示消失，HUD与前方图标连续两次就绪后，沿用芙洛拉 `8-1` 战斗，不额外按Q，也不重置普通8-1冷却。`self.lxmj_start_boss_combat()` 调用暂时注释，联袂 `8-3` 切换方法和代码完整保留，供后续恢复。首领入口提示、传送确认按钮以及顶部BOSS名称都按短语模糊匹配，容忍漏字、多字、繁简差异或一个错字，以适应不同设备的OCR差异；入口短语使用各自固定的小区域限制误识别。传送后执行两次螺旋跳激活首领，最多10秒确认BOSS。首领战继续调用普通 `8-1` 控制器，下一局确认进入后重新初始化8-1。

`get_lxmj_result()` 仍返回三态：True成功、False失败、None未结算，通过专用取色与按钮文字复核；已确认的结果缓存到 `lxmj_result`，新副本HUD出现后才清空，避免成功后一次漏读覆盖统计。`lxmj_record_result()` 仅处理螺旋迷境计数：山地完成或失败累计计划次数；宫殿只增加 `lxmj_palace_skip_count`，未知重开只增加 `lxmj_unknown_skip_count`，都不计成功失败、不消耗计划次数。`refresh_log()` 独立显示“当前任务：暗黑四-螺旋迷境 次数：完成/计划 成功：… 失败：… 宫殿跳过：… 识别重开：…”。计数每个任务条目清零，其他任务保留原统计与日志。任务完成时 `level_exit()` 从结算页点击左侧退出、确认回到选择页，再返回活动页和大厅；已在选择页时跳过结算按钮。

同步依据是外置独立工程最终批次 `20261210T145611`：100层山地20局，自动统计15/20；第14局结算截图明确显示100层挑战成功，经单独截图复核后为16/20（80%），宫殿重开24次不计分母。左分支10/12，右分支6/8；4次实际失败均在寻路阶段，末段石柱、高台和落点偏移仍有风险。这个结果对应当时全程8-1的冻结版本，不能当作本次新增首领8-3策略已取得80%的证据。

测试代码、迁移前源码备份、日志、截图、离线回归脚本与证据包都放在外置目录 `D:\code\as\二重螺旋螺旋迷境测试\mountain-route-test-20261209`；原项目只合入业务代码与本文档，不复制测试入口、自动批次循环或截图落盘逻辑。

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
- 活动芙洛拉（`8-4-1`/`8-4-2`）开场先用 `read_next_map_dis()` 读取任务图标下方距离判定月阶地图（直线上坡 61 米 / 正前方 46 米 / 上楼梯 45 米 / 下方 54 米，取最接近值、偏差 >3 米判异常），再连放 3 次大招并等待 10 秒，随后按地图类型执行对应的跳跃/转视角/走位。
- 活动芙洛拉（`8-4-1`/`8-4-2`）全程单一阶段：每 1 秒同时释放 E 技能与重击（`combat_left_click(dur=500)`），无阶段切换；战斗循环中不自动右转。
- 活动法露茜（`10-4-1`/`10-4-2`）：`before()` 先连续两次跳飞，再连放大招，随后 `rotate_view_to_middle_by_color(common_color, "任务黄色图标")` 把任务图标对到视野中央，最后跳飞 + 平A + 两次锁敌；`tick()` 按 Q→E→Z 冷却循环（`skill_q_max_time` 为 99999，大招仅在开场释放）。
- `res/combat/cloud/` 已预留云游戏控制器包，但本次仅重构本地游戏；云任务仍使用 `res/util/CloudRoleSkillUtil.py`，调用路径和行为均未改变。
- 支持各任务从 UI 注入自定义连招 `set_role_skill_config_custom`；该方法同时登记魔灵覆盖配置。控制器提供统一的 `apply_skill_z(max_time, max_count)`，并在每次技能模组重建或重置后自动恢复，因此任务层不再保留重复的 `add_moling_skill()` 中转方法。
- Q/E/Z可选坐标（2026-12-12）：`BaseAction` 与 `CloudBaseAction` 的 `skill_q(after_sleep=1, position=None)`、`skill_e(dur=20, after_sleep=1, position=None)`、`skill_z(after_sleep=1, position=None)` 支持单次指定 `(x, y)`；不传则使用本地/云端各自原按钮字典，原位置参数顺序及计时逻辑保持不变。自定义点必须是屏幕内两个整数像素值（接受tuple/list），否则在触摸前抛出 `ValueError`；点击仍沿用原来的随机偏移，应预留边缘余量。
- 普通、联袂、活动、沉浸式戏剧控制器以及 `CloudRoleSkillUtil` 支持 `set_skill_positions({"skill_e": (896, 675)})`，也可在 `init_config(..., skill_positions=...)` / `configure(..., skill_positions=...)` 尾部传入。配置按控制器实例独立保存，与技能冷却字典分离：单次显式坐标 > 控制器覆盖 > 原按钮字典。`set_skill_positions()` 替换整份覆盖（未包含技能恢复默认），`clear_skill_positions()` 或 `set_skill_positions(None)` 清空；冷却 `reset()` / 配置重建保留坐标，重新选择模组 `init_config()` / `configure()` 默认清空，除非同时传入新坐标。
- 本地控制器显式转发Q/E/Z，所以 `_cast()` 和连招直接调用都支持覆盖；控制器不会改任务或全局按钮字典。任务自己调用 `self.skill_e()` 赶路时仍用原坐标，需单独传 `position=` 才覆盖。多指组合技能（如 `skill_e_and_w()`、赛琪组合手势）直接读取按钮字典，暂不接入本次覆盖；攻击、锁敌等其他动作也保持原样。当前只提供能力，不为任何副本自动设置新坐标，螺旋迷境首领仍沿用8-1，联袂8-3切换调用保持注释。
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
- 螺旋迷境山地入口为 `commbat_lxmj()`，转场入口为 `lxmj_go_to_next_map_sd(now_level_map)`；距离识别可单独调用 `read_next_map_dis()`，只使用MLKit。外置回归脚本不放入原项目。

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
