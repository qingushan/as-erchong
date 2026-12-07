from ...res.task.BaseTask import BaseTask
from ...res.combat.local.CombatSkillController import CombatSkillController
from ...res.combat.local.LMYYCombatController import LMYYCombatController
from ...res.assets.color import *

import json
import math
import re
from ascript.android import action
from ascript.android.action import Path
from ascript.android.screen import Ocr, FindColors, capture, bitmap_to_cvimage
from ascript.android.system import KeyValue
from types import SimpleNamespace
import cv2


class AutoAnhei4Task(BaseTask):
    # 暗黑四
    def __init__(self, uiconfig=None):
        super().__init__()
        self.combat_skill = CombatSkillController(self)
        self.lmyy_combat = LMYYCombatController(self)
        self.active_combat = self.combat_skill

        self.uiconfig = uiconfig

        self.task_name = '暗黑四'

        self.level_boci = 1  # 波次
        self.now_level_boci = 1  # 当前波次,默认1

        self.open_box = 0  # 开启宝箱次数
        # 螺旋迷境寻路状态。坐标/滑动幅度以1280×720为基准，移动时长单位为毫秒，冷却单位为秒。
        self.lxmj_distance = None  # 最近一次距离读数（米）；None表示本次未读到，不能当成0米。
        self.lxmj_distance_checked_at = None  # 最近一次OCR完成时间；普通寻路最多每2秒读取一次。
        self.lxmj_progress_samples = []  # 新鲜有效读数列表[(时间, 米数)]，用于判断距离是否长期不变。
        self.lxmj_last_escape_at = None  # 上次侧向试飞完成时间；8秒内不再次触发卡墙脱困。
        self.lxmj_marker_missing_count = 0  # 连续找不到图标的次数，找回或向右搜索后清零。
        self.lxmj_last_overhead_at = None  # 最近切俯视角时间，避免丢图标时每轮都压镜头。
        self.lxmj_last_search_turn_at = None  # 最近向右搜索时间；独立于俯视恢复的2秒冷却。
        self.lxmj_escape_side = None  # 上次脱困方向left/right；同一转场再次卡住时换侧。
        self.lxmj_forward_escape_tried = False  # 本段无进展时是否已直向抬头长飞；先越台阶，再考虑侧飞。
        self.lxmj_navigation_failed = False  # 纠偏超限后置True，由外层返回失败并交回任务退出流程。
        self.lxmj_alignment = None  # 本次跨轮纠偏状态字典；已对准、新转场或试飞后清空。
        self.lxmj_q_state = None  # 独立于技能冷却，首次使用时从持久化状态恢复。
        self.lxmj_q_unknown_logged = False
        self.lxmj_in_navigation = False
        self.lxmj_combat_confirmed = False

        self.anhei4_config_list = []  # 需要执行的任务
        self.level = '委托-探险'  # 当前任务
        self.level_type = '探险'  # 当前任务类型

        self.level_max_count = 2  # 最大探索次数
        self.level_finish_count = 0  # 探索完成次数，不论成功失败
        self.level_ok_count = 0  # 探索成功次数
        self.level_faile_count = 0  # 探索失败次数

        # self.set_skill_config()
        self.init_level()

    def set_skill_config(self, item=None):
        # 调用方先设置level并调用get_level_type()，这里再根据当前任务类型选技能模组。
        # item来自UI任务列表，role是字符串角色编号；当前实现要求item含role和name。
        skill_type = None
        role = item["role"]
        if role == "8" and self.level_type != '螺旋迷境':
            # 芙洛拉完整复用联袂 8-3，魔灵也沿用该模组默认参数。
            self.active_combat = self.lmyy_combat
            self.lmyy_combat.configure("8-3")
            return True

        self.active_combat = self.combat_skill
        if role in ["0", "2", "1"]:
            skill_type = {'0': '0', '2': '2-1', '1': '1-1'}.get(role, '0')
            print(f"当前任务主控模组:{skill_type}")
            self.combat_skill.init_config(skill_type)
            return True

        if item["name"] in ['委托-扼守']:
            if role == "9":
                skill_type = "9-1"
        else:
            if role == "9":
                skill_type = "9-1-1"

        if role == "8" and self.level_type == '螺旋迷境':
            skill_type = "8-1"

        print(f"当前任务主控模组:{skill_type}")
        self.combat_skill.init_config(skill_type)

    def reset_combat_skill(self):
        # 联袂模组有自己的冷却重置和重击延迟，不能用普通模组重建配置。
        if self.active_combat is self.lmyy_combat:
            self.lmyy_combat.reset()
        else:
            self.combat_skill.set_role_skill_config()

    def combat_tick(self):
        if self.level == "螺旋迷境" and self.active_combat.skill_type == "8-1":
            if not self.find_my_color(common_color, "角色血条-绿色"):
                return False
            if self.lxmj_in_navigation or not self.lxmj_combat_confirmed:
                if not (self.is_text_re_in_ocr(rect=[144, 141, 410, 218], pattern="解锁")
                        or self.get_boss()):
                    return False
            self.lxmj_in_navigation = False
            self.lxmj_combat_confirmed = True
        # 各类暗黑四战斗共用的单轮动作入口：普通模组调用combat()，联袂模组调用tick()。
        if self.active_combat is self.lmyy_combat:
            return self.lmyy_combat.tick()
        return self.combat_skill.combat()

    def begin_lxmj_run(self):
        """仅在确认进入新副本后调用；同一副本的重置/传送/热重启不得清零。"""
        state = {"run_id": str(self.time()), "opened": False}
        KeyValue.save("anhei4_lxmj_q_state", json.dumps(state))
        self.lxmj_q_state = state
        self.lxmj_q_unknown_logged = False
        self.lxmj_in_navigation = False
        self.lxmj_combat_confirmed = False
        print("LXMJ_Q_NEW_RUN", state["run_id"])

    def skill_q(self, after_sleep=1):
        if self.level != "螺旋迷境" or self.active_combat.skill_type != "8-1":
            return super().skill_q(after_sleep=after_sleep)

        if self.lxmj_q_state is None:
            try:
                raw = KeyValue.get("anhei4_lxmj_q_state", "{}")
                state = json.loads(raw) if isinstance(raw, str) else raw
                self.lxmj_q_state = state if isinstance(state, dict) else {}
            except Exception:
                self.lxmj_q_state = {}
        state = self.lxmj_q_state
        if not state.get("run_id") or type(state.get("opened")) is not bool:
            if not self.lxmj_q_unknown_logged:
                print("螺旋迷境Q状态未知，保留当前技能状态；确认进入新副本后才开启Q")
                self.lxmj_q_unknown_logged = True
            return False
        if state["opened"]:
            return False

        # OCR漏读转场或加载时不能盲按Q，先确认副本HUD与实际战斗阶段。
        if not self.find_my_color(common_color, "角色血条-绿色"):
            return False
        if not (self.is_text_re_in_ocr(rect=[144, 141, 410, 218], pattern="解锁")
                or self.get_boss()):
            return False

        # 按键前先保存，强停/重启发生在点击附近也不补按，避免取消持续技能。
        state["opened"] = True
        KeyValue.save("anhei4_lxmj_q_state", json.dumps(state))
        print("LXMJ_Q_OPEN_ONCE", state["run_id"])
        super().skill_q(after_sleep=after_sleep)
        return True

    def init_level(self):
        # 初始化
        self.anhei4_config_list = self.uiconfig["anhei4_config_list"]
        self.anhei4_config_list = json.loads(self.anhei4_config_list)

        # 构建自定义技能配置传入【角色技能搓招】
        skill_config = {
            "skill_q_max_time": float(self.uiconfig['anhei4_skill_q_time']),
            "skill_q_max_count": int(self.uiconfig['anhei4_skill_q_count']),
            "skill_e_max_time": float(self.uiconfig['anhei4_skill_e_time']),
            "skill_e_max_count": int(self.uiconfig['anhei4_skill_e_count']),
            "skill_z_max_time": float(self.uiconfig.get('anhei4_skill_z_time', 30)),
            "skill_z_max_count": int(self.uiconfig.get('anhei4_skill_z_count', 1)),
        }
        self.combat_skill.set_role_skill_config_custom(skill_config)
        print(f"暗黑四执行配置：{self.anhei4_config_list}")

    def rotate_view_to_middle_by_color(self, color_dict, color_name, behind=False):
        # 根据颜色旋转视角至中间
        # 宝箱启用后方检测，其他图标保持原来的对准方式。
        start_time = self.time()  # 开始时间，超时则退出
        max_time = 60  # 最大超时时间

        while 1:
            if self.time() - start_time > max_time:
                return False

            point = self.find_my_color(color_dict, color_name)
            if point:
                res = self.position_is_left_or_right(point.x, point.y)
                if res == 1 or (res == 3 and not behind):
                    return True
                if abs(point.x - self.center_x) > 100:
                    self.rotate_view_to_close_by_ori(res, rotate_x=100)
                else:
                    self.rotate_view_to_close_by_ori(res)
            else:
                return False

            self.sleep(0.1)

        return False

    def go_to_level(self):
        # 前往副本
        print(f"开始前往---{self.task_name}")
        self.click_until_ocr(x=38, y=30, rect=[119, 277, 344, 385], pattern="商店")
        self.sleep(1)
        self.click_until_ocr(x=463, y=324, rect=[82, 13, 155, 64], pattern="活动")
        self.sleep(1)
        res = None
        for i in range(5):
            for i in range(5):
                res = self.is_text_re_in_ocr(rect=[5, 77, 267, 638], pattern="([步入梦乡]).*?([步入梦乡])")  # 匹配任意两个字
                if res:
                    break
                self.sleep(0.5)
            if res:
                break
            else:
                self.slide(98, 533, 106, 250, dur=1000)
                self.sleep(4)
        if not res:
            print(f"没有找到--{self.task_name}，退出")
            self.click_until_ocr(x=38, y=30, rect=[119, 277, 344, 385], pattern="商店")
            self.sleep(1)
            for i in range(3):
                self.click(634, 666)

            res = self.find_my_color(common_color, "角色血条-绿色")
            if res:
                print("成功返回主界面")
            else:
                print("返回主界面失败")

            return False

        x = res[0].x
        y = res[0].y

        self.click_until_ocr(x=x, y=y, rect=[905, 71, 1273, 635], pattern="(步入梦乡|旅程任务|升华天赋|背包)")
        self.sleep(1)

        print(f"成功进入---{self.task_name}")
        return True

    def go_to_level_name(self):
        # 前往副本类型
        if self.level == '委托-探险':
            self.click_until_ocr(331, 357, rect=[823, 514, 1144, 565], pattern="[开始挑战]+")
            self.sleep(1)
            self.sleep(2)
        elif self.level == '委托-扼守':
            self.click_until_ocr(331, 357, rect=[823, 514, 1144, 565], pattern="[开始挑战]+")
            self.sleep(1)
            self.click(321, 644, after_sleep=2)
        elif self.level == '委托-驱离':
            self.click_until_ocr(331, 357, rect=[823, 514, 1144, 565], pattern="[开始挑战]+")
            self.sleep(1)
            self.click(514, 643, after_sleep=2)
        elif self.level.startswith("梦魇迷境"):
            self.click_until_ocr(395, 476, rect=[969, 469, 1271, 571], pattern="[打开宝箱前往挑战]+")
            self.sleep(1)
            if self.level == "梦魇迷境-西比尔":
                self.sleep(1)
            elif self.level == "梦魇迷境-神秘怪物":
                self.click(315, 645, after_sleep=2)
            elif self.level == "梦魇迷境-羽化者":
                self.click(511, 644, after_sleep=2)
            elif self.level == "梦魇迷境-雪国的野兽":
                self.click(709, 643, after_sleep=2)
            elif self.level == "梦魇迷境-典狱长":
                self.click(908, 647, after_sleep=2)
            elif self.level == "梦魇迷境-兔妈妈":
                self.click(1110, 644, after_sleep=2)
        elif self.level == '螺旋迷境':
            self.click_until_ocr(396, 237, rect=[976, 600, 1275, 671], pattern="[开始探索]+")
            self.sleep(1)

        self.sleep(1)

    def is_lxmj_selection(self):
        # 局部小字实测会读成“开始採素”，只在漏读时用全屏上下文复核。
        local = self.ocr(rect=[976, 600, 1275, 671]) or []
        full = self.ocr(rect=[0, 0, 1280, 720]) or []
        texts = [item.text for item in local + full]
        if any(re.search(r"开始.{0,2}(探索|採索|採素)", text) for text in texts):
            return True
        # 奖励背包提示会盖住“开始探索”，用同屏的100层选择页锚点确认。
        combined = " ".join(texts)
        return ("第100层" in combined and "挑战详信" in combined
                and "清理临时背包" in combined and "无法获取同类奖励" in combined)

    def enter_lxmj_from(self, x, y):
        started = self.time()
        clicked_at = 0
        stable = 0
        while self.time() - started < 60:
            hud = self.find_my_color(common_color, "角色血条-绿色")
            stable = stable + 1 if hud else 0
            if stable >= 2:
                return True
            if hud:
                self.sleep(0.3)
                continue
            if self.is_text_re_in_ocr(rect=[300, 300, 1000, 405], pattern="(无法获取部分奖励|临时背包)"):
                print("临时背包奖励提醒，继续挑战；保留已有物品")
                self.click(794, 437, after_sleep=0.5)
                clicked_at = self.time()
            elif self.time() - clicked_at >= 3:
                self.click(x, y, after_sleep=0.5)
                clicked_at = self.time()
            self.sleep(0.3)
        return False

    def go_in_level(self):
        # 进入副本
        self.now_level_boci = 1
        print(f"开始进入副本---{self.level}")
        if self.level.startswith("委托"):
            if self.is_text_re_in_ocr(rect=[823, 514, 1144, 565], pattern="[开始挑战]+"):
                print("开始挑战")
                self.click_until_color(common_color, "角色血条-绿色", 964, 538, out_time=60)
            elif self.is_text_re_in_ocr(rect=[661, 630, 1272, 699], pattern="(再次进行|退出委托)"):
                print("继续挑战")
                self.click_until_color(common_color, "角色血条-绿色", 812, 660, out_time=60)
        elif self.level.startswith("梦魇迷境"):
            if self.is_text_re_in_ocr(rect=[969, 469, 1271, 571], pattern="[打开宝箱前往挑战]+"):
                print("开始挑战")
                self.click_until_color(common_color, "角色血条-绿色", 1116, 539, out_time=60)
            elif self.is_text_re_in_ocr(rect=[661, 630, 1272, 699], pattern="(再次进行|退出委托)"):
                print("继续挑战")
                self.click_until_color(common_color, "角色血条-绿色", 812, 660, out_time=60)
        elif self.level == "螺旋迷境":
            entered = False
            if self.is_lxmj_selection():
                print("开始挑战")
                entered = self.enter_lxmj_from(1119, 635)
            elif self.is_text_re_in_ocr(rect=[650, 595, 1050, 699], pattern="(再次挑战|再次进行)"):
                print("继续挑战")
                entered = self.enter_lxmj_from(794, 632)
            elif self.get_lxmj_result() is True:
                print("重开当前层")
                entered = self.enter_lxmj_from(300, 632)
            elif self.is_text_re_in_ocr(rect=[300, 300, 1000, 405], pattern="(无法获取部分奖励|临时背包)"):
                entered = self.enter_lxmj_from(794, 437)
            if not entered:
                print("未确认进入新螺旋迷境，保留Q状态")
                return False
            self.begin_lxmj_run()

        if self.level.startswith("梦魇迷境"):
            self.sleep(0.5)
        else:
            self.sleep(2)

        # 重置技能时间
        self.reset_combat_skill()

        print("成功进入副本")

    def go_to_activate_level(self):
        # 前往激活任务
        if self.level_type == '驱离':
            self.go_to_activate_level_weituo_quli()
            return True
        elif self.level_type == '扼守':
            res = self.go_to_activate_level_weituo_esho()
            if res:
                return True
        elif self.level_type == '探险':
            res = self.go_to_activate_level_weituo_tanxian()
            if res:
                return True
        elif self.level_type == '梦魇迷境':
            self.action_jump_fly()
            return True
        elif self.level_type == '螺旋迷境':
            self.action_jump_fly(after_sleep=1.5)
            self.action_jump_fly(after_sleep=1)
            return True

        return False

    def go_to_activate_level_weituo_quli(self):
        # 驱离激活
        self.action_jump_fly()
        self.sleep(1)

    def check_esho_combat(self):
        # 检查扼守是否激活副本
        res = self.is_text_re_in_ocr(rect=[11, 199, 251, 364], pattern="(保护|波次|探险家)")
        if res:
            print("副本激活成功")
            return True
        return False

    def go_to_activate_level_weituo_esho(self):
        self.sleep(1)
        res = self.find_my_color(common_color, "任务黄色图标")
        if res:
            if res.x >= 800:
                for i in range(2):
                    self.action_jump_fly()
                    self.sleep(1)
                self.sleep(1)
                self.role_restoration()
                for i in range(20):
                    res = self.is_text_re_in_ocr(rect=[11, 199, 251, 364], pattern="(保护|波次|探险家)")
                    if res:
                        print("副本激活成功")
                        return True
                    self.sleep(1)
                print("激活副本失败")
                return False
        for i in range(10):
            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.action_jump_fly()
            self.sleep(1)
            res = self.is_text_re_in_ocr(rect=[11, 199, 251, 364], pattern="(保护|波次|探险家)")
            if res:
                print("副本激活成功")
                return True
        print("激活副本失败")
        return False

    def check_is_combat(self):
        # 判断是否成功进入战斗
        pattern = ""
        rect = None
        if self.level_type == '扼守':
            pattern = "(波次|保护|探险家)"
            rect = [12, 214, 285, 399]
        elif self.level_type == '探险':
            pattern = "(轮次|血清)"
            rect = [4, 166, 159, 316]
        res = self.await_until_ocr(rect=rect, pattern=pattern, time_out=5)
        if res:
            print("激活副本成功")
            return True
        else:
            print("激活副本失败")
            return False

    def unlocking(self):
        # 开锁
        rect = None
        if self.level_type == '探险':
            rect = [1059, 545, 1146, 606]
        res = self.click_until_ocr(796, 360, rect=rect, pattern="快")
        if not res:
            print("开锁失败")
            self.click(1227, 44)
            self.sleep(2)
            return False
        self.sleep(1)
        self.click(1172, 580)
        self.sleep(2)

        print("开锁成功")
        return True

    def go_to_activate_level_weituo_tanxian(self):
        # 探险激活
        map_type = -1

        res = None
        for i in range(10):
            res = self.find_my_color(common_color, "任务黄色图标")
            if res:
                break
            self.sleep(1)

        if not res:
            return False

        if 570 < res.x < 620:
            map_type = 0
        else:
            map_type = 1

        print(f"当前地图:{map_type}")

        if map_type == 0:
            res = self.go_to_activate_level_tanxian_A()
            if res:
                return True
        elif map_type == 1:
            res = self.go_to_activate_level_tanxian_B()
            if res:
                return True

        return False

    def go_to_activate_level_tanxian_A(self):
        # 探险A图
        for i in range(4):
            res = self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            if not res:
                return False
            self.action_jump_fly()
            # self.sleep(1)
            if i == 1:
                self.skill_z()
                self.sleep(1)

        res = self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
        self.w_and_jupm(walk_time=500)
        self.sleep(0.5)

        for i in range(10):
            res = self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            if not res:
                return False
            self.walk_to_w(500)
            self.sleep(0.5)
            res = self.is_text_re_in_ocr(rect=self.interaction_text_rect["单行"], pattern="操作")
            if res:
                break

        res = self.is_text_re_in_ocr(rect=self.interaction_text_rect["单行"], pattern="操作")
        if not res:
            print("激活副本失败")
            return False

        res = self.unlocking()
        if not res:
            return False

        res = self.check_is_combat()
        return res

    def go_to_activate_level_tanxian_B(self):
        # 探险B图
        self.rotate_view_to_left(20, dur=500)
        self.walk_to_w(1000 * 3)
        self.sleep(2)
        self.walk_to_w(1000 * 5)
        self.rotate_view_to_left(50, dur=500)

        for i in range(15):
            res = self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            if not res:
                return False
            self.walk_to_w(400)
            self.sleep(0.5)
            res = self.is_text_re_in_ocr(rect=self.interaction_text_rect["单行"], pattern="操作")
            if res:
                break

        res = self.is_text_re_in_ocr(rect=self.interaction_text_rect["单行"], pattern="操作")
        if not res:
            print("激活副本失败")
            return False

        res = self.unlocking()
        if not res:
            return False

        res = self.check_is_combat()
        return res

    def quit_level(self):
        if self.level == "螺旋迷境":
            if self.get_lxmj_result() is not None:
                return True
            if self.is_lxmj_selection():
                return True
            self.click(40, 29, after_sleep=1)
            self.click(1190, 650, after_sleep=1)
            self.click(794, 429, after_sleep=2)
            started = self.time()
            while self.time() - started < 30:
                if self.get_lxmj_result() is not None:
                    return True
                if self.is_lxmj_selection():
                    return True
                self.sleep(0.5)
            print("螺旋迷境退出未确认")
            return False
        # 退出当前副本
        print("退出当前副本")
        self.click_color_to_color(common_color, "角色血条-绿色", common_color, "地图esc界面", x=40, y=29)
        self.sleep(1)
        self.click_color_to_color(common_color, "地图esc界面", common_color, "退出委托-确定", x=1189, y=639)
        self.sleep(1)
        self.click_color_to_color(common_color, "退出委托-确定", common_color, "副本退出-再次进行", x=797, y=429,
                                  out_time=60)
        self.sleep(1)
        print("退出成功")

    def level_exit(self):
        # 副本结束，返回主界面
        if self.level in ['委托-探险', '委托-扼守', '委托-驱离']:
            res = self.find_my_color(common_color, "副本退出-再次进行")
            if res:
                self.click_color_to_color(common_color, "副本退出-再次进行", common_color, "左上角红色退出", x=1141,
                                          y=672, out_time=60)
                self.sleep(1)

            self.click_until_ocr(x=44, y=32, rect=[82, 13, 155, 64], pattern="活动")
            self.sleep(1)
        elif self.level.startswith("梦魇迷境"):
            res = self.find_my_color(common_color, "副本退出-再次进行")
            if res:
                self.click_color_to_color(common_color, "副本退出-再次进行", common_color, "左上角红色退出", x=1113,
                                          y=663, out_time=60)
                self.sleep(1)

            self.click_until_ocr(x=44, y=32, rect=[82, 13, 155, 64], pattern="活动")
            self.sleep(1)
        self.click_until_ocr(x=44, y=32, rect=[119, 277, 344, 385], pattern="商店")
        self.sleep(1)

        for i in range(3):
            self.click(778, 684)

        res = self.find_my_color(common_color, "角色血条-绿色")
        if res:
            print("成功返回主界面")
        else:
            print("返回主界面失败")

    def get_boss(self):
        """识别当前 BOSS，命中时更新 now_boss 并返回 True，否则返回 False。"""
        now_boss = None
        results = self.ocr(rect=[411, 10, 869, 71])
        text = "".join("".join(result.text.split()) for result in (results or []))
        boss_names = (
            (r"(雪国|野兽)", "雪国的野兽"),
            (r"(炼火|典狱长)", "炼火的典狱长"),
            (r"历战者", "历战者"),
            (r"审判官", "蒙恩的审判官"),
            (r"(欺惑者|哈洛吉)", "欺惑者哈洛吉"),
            (r"西比尔", "西比尔"),
            (r"巨噬者", "巨噬者"),
            (r"苦修士", "蒙恩的苦修士"),
            (r"生者", "蜕生者"),
            (r"羽化", "羽化者"),
            (r"[兔妈妈]+", "兔妈妈"),
            (r"[神秘]+", "神秘怪物"),
        )
        for keyword, boss_name in boss_names:
            if re.compile(keyword).search(text):
                print(f"当前BOSS：{boss_name}")
                return boss_name
        return now_boss

    def walk_to_box(self, point, walk_time=1000):
        """将屏幕中心到宝箱图标的方向映射到摇杆，移动后由调用方重新定位。"""
        dx = point.x - self.center_x
        dy = point.y - self.center_y
        distance = math.hypot(dx, dy)
        if distance < 1:
            return False

        # 只改变摇杆方向，保持俯视镜头不转动；沿用 walk_to_w 的100像素推杆距离。
        target_x = round(self.walk_button_center_x + dx / distance * 100)
        target_y = round(self.walk_button_center_y + dy / distance * 100)
        self.slide(
            self.walk_button_center_x, self.walk_button_center_y,
            target_x, target_y, dur=walk_time,
        )
        return True

    def find_and_open_box(self, time_out=60):
        """俯视寻找宝箱，每次定向移动一秒；确认进入结算后才返回成功。"""
        self.rotate_view_to_down(400, after_sleep=0.5)
        self.rotate_view_to_down(400, after_sleep=0.5)

        start_time = self.time()
        clicked_box = False
        last_point = None
        while self.time() - start_time < time_out:
            # 开箱后等待结算，不再执行移动；避免一次开箱重复计数。
            if self.find_my_color(common_color, "副本退出-再次进行"):
                if self.is_text_re_in_ocr(rect=[659, 623, 1267, 702], pattern="(再次进行|退出委托)"):
                    if clicked_box:
                        self.open_box += 1
                        self.refresh_log()
                    print("宝箱流程完成")
                    return True

            # 每步移动前优先检查交互，已经能够开箱时不再推杆。
            interaction = self.is_text_re_in_ocr(rect=self.interaction_text_rect["单行"],
                                                 pattern="(打开宝箱|开启宝箱|消耗)")
            if interaction:
                print("开启宝箱")
                for i in range(3):
                    self.click(777, 356, after_sleep=0.2)
                clicked_box = True
                self.sleep(0.5)
                continue

            if clicked_box:
                self.sleep(0.3)
                continue

            # 每轮更新方向；图标丢失时沿上次方向继续走，首次识别前原地等待。
            point = self.find_my_color(anhei_color, "梦魇迷境-宝箱图标")
            if point:
                last_point = point
            if last_point is not None:
                self.walk_to_box(last_point, walk_time=1000)
            self.sleep(0.3)

        print("寻找宝箱或等待开箱结算超时")
        return False

    def commbat_mymj(self):
        # 梦魇迷境战斗

        end_combat = False  # 战斗结束，识别不到BOSS|宝箱出现
        find_box = False  # 宝箱出现
        start_time = self.time()
        while 1:
            # 典狱长只通过宝箱图标判断结束，跳过血条及 BOSS 名称检测。
            if (self.level != "梦魇迷境-典狱长" and self.time() - start_time > 6 and not end_combat):
                if not self.find_my_color(anhei_color, "BOSS-红色血条"):
                    # 血条不见，识别BOSS是否还在
                    now_boss = None
                    for i in range(2):
                        now_boss = self.get_boss()
                        if now_boss:
                            break
                        self.sleep(0.1)

                    if not now_boss:
                        print("识别不到boss，boss站结束")
                        end_combat = True

            if not end_combat and not find_box:
                if self.find_my_color(anhei_color, "梦魇迷境-宝箱图标"):
                    # 校验
                    print("校验宝箱")
                    status_ = True
                    for i in range(3):
                        if find_box:
                            break
                        res = self.find_my_color(anhei_color, "梦魇迷境-宝箱图标")
                        if not res:
                            status_ = False
                            break
                        self.sleep(0.1)
                    if status_:
                        print("真宝箱")
                        find_box = True
                    else:
                        print("识别错误")

            if end_combat or find_box:
                return self.find_and_open_box()

            res = self.find_my_color(common_color, "副本退出-再次进行")
            if res:
                if self.is_text_re_in_ocr(rect=[659, 623, 1267, 702], pattern="(再次进行|退出委托)"):
                    print("战斗完成")
                    self.sleep(1)
                    return True

            # 释放技能
            if find_box or end_combat:
                pass
            else:
                self.combat_tick()

            self.sleep(0.1)

    def find_lxmj_marker(self):
        # 螺旋迷境金色立柱的纹理会命中通用的六点黄色取色，导致镜头追着柱子转。
        # 实拍图标的黄色菱形约24×24、面积287像素；模板匹配受亮暗背景/光效影响会漏读。
        # 因此先提取亮黄色连通区域，再检查尺寸、面积比例和四个顶点是否组成菱形。
        # 本地图为自绘画布，控件树没有任务图标，故使用找图；不改其他任务的通用取色。
        # 轮廓与中心黄色特征共用一张截图，避免动画移动造成两步来自不同帧。
        bitmap = capture()
        image = bitmap_to_cvimage(bitmap)
        if image is None:
            return None
        left, top, right, bottom = 197, 90, 1195, 651
        blue, green, red = cv2.split(image[top:bottom, left:right])
        mask = ((red >= 210) & (green >= 180) & (blue <= 240)
                & (green.astype("int16") - blue >= 18)).astype("uint8") * 255
        contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]
        candidates = []
        for contour in contours:
            x, y, width, height = cv2.boundingRect(contour)
            area = cv2.contourArea(contour)
            if not (18 <= width <= 32 and 18 <= height <= 32
                    and 0.8 <= width / float(height) <= 1.2
                    and 0.3 <= area / (width * height) <= 0.7):
                continue
            vertices = cv2.approxPolyDP(contour, 0.04 * cv2.arcLength(contour, True), True)
            if len(vertices) != 4:
                continue
            cx, cy = x + (width - 1) / 2.0, y + (height - 1) / 2.0
            # 菱形四角应分别靠近包围框的上、下、左、右中点；排除方块和柱子不规则纹理。
            tips = [(cx, y), (cx, y + height - 1), (x, cy), (x + width - 1, cy)]
            error = sum(min(abs(float(px) - tx) + abs(float(py) - ty) for tx, ty in tips)
                        for px, py in vertices[:, 0, :])
            if error <= 12:
                candidates.append((error, round(cx + left), round(cy + top)))
        for _, x, y in sorted(candidates):
            color = common_color["任务黄色图标"]
            yellow = FindColors.find(color["colors"], rect=[x - 5, y - 5, x + 5, y + 5],
                                     diff=color["diff"], space=1, image=bitmap)
            if yellow:
                return SimpleNamespace(x=x, y=y)
        return None

    def read_next_map_dis(self, map_label, max_regions=2):
        # 只读距离，不转镜头、不移动。map_label必须来自当前画面，返回int米数或None。
        # max_regions=1用于正式寻路以减少OCR次数；默认2允许小区域失败后扩大范围重试。
        # 裁剪范围跟随图标，每个元组为(横向半宽, 顶部向下偏移, 底部向下偏移)。
        # 文字在图标下方，因此优先排除图标本体；区域还需裁到屏幕边界内。
        x, y = map_label.x, map_label.y
        fallback_rect = None  # 保留当前图标区域，主引擎失败后换MLKit复核。
        large_distance = None  # 真机曾把百米目标读成403米；大读数必须由另一引擎交叉确认。
        for half_width, top_offset, bottom_offset in [(50, 10, 55), (70, 5, 70)][:max_regions]:
            label_rect = [max(0, x - half_width), max(0, y + top_offset),
                          min(self.screen_width, x + half_width), min(self.screen_height, y + bottom_offset)]
            if label_rect[0] >= label_rect[2] or label_rect[1] >= label_rect[3]:
                continue
            if fallback_rect is None:
                fallback_rect = label_rect
            try:
                # 实测MLKit会漏数字（109米读成2米）或倒序（米60L）；Paddle在这些小字上更稳定。
                # 暖机后该区域Paddle约0.03秒；仅更换距离识别，不影响任务阶段等其他OCR。
                texts = [res.text for res in Ocr.paddleocr_v2(rect=label_rect) or []]
            except Exception as error:
                print(f"下一地点距离Paddle不可用，改用MLKit：{error}")
                texts = []
            print(f"下一地点距离OCR(Paddle)：范围={label_rect}，原文={texts}")
            # search允许“、68米”“上80米”等前后杂字；必须带米/m/M，拒绝纯数字伤害文本。
            # 数字最多4位；前置断言避免从较长数字或小数（例如8.1米）中截出一个整数距离。
            # 这里只校验文字格式，不保证数值正确；日志保留原文供发现OCR误读。
            for text in texts:
                match = re.search(r"(?<![\d.A-Za-z])(\d{1,4})\s*(?:米|[mM])(?![A-Za-z])", text)
                if match:
                    distance = int(match.group(1))
                    if distance <= 200:
                        return distance
                    # 200米是触发复核的阈值，不是地图距离上限；真实远目标仍可经复核通过。
                    large_distance = distance
                    fallback_rect = label_rect
            if large_distance is not None:
                break
            # 裸数字可能来自伤害、人物标记等（实测曾误读343），不作为距离。
        # 主引擎读不到带单位的距离或得到>200米大读数时才补一次，不倒序猜数字。
        if fallback_rect is not None:
            try:
                texts = [res.text for res in self.ocr(rect=fallback_rect) or []]
                print(f"下一地点距离MLKit复核：范围={fallback_rect}，原文={texts}")
                for text in texts:
                    match = re.search(r"(?<![\d.A-Za-z])(\d{1,4})\s*(?:米|[mM])(?![A-Za-z])", text)
                    if match:
                        distance = int(match.group(1))
                        if distance <= 200 or (large_distance is not None and abs(distance - large_distance) <= 3):
                            return distance
                        print(f"距离大读数未获交叉确认：Paddle={large_distance}，MLKit={distance}，本轮按未知距离处理")
            except Exception as error:
                # 备用引擎不可用不能中断寻路；本轮仍按距离未知处理。
                print(f"下一地点距离备用OCR不可用：{error}")
        return None

    def get_next_map_dis(self, map_label):
        # 独立调试入口：精确调镜头并读距离；正式短段寻路不调用此方法，以免耗时过长。
        # 传入图标仅用于兼容现有调用；转镜头后必须重新找图标，不能沿用旧坐标。
        # 水平对准后最多再尝试12次/10秒，图标到y=350～390且有有效距离才返回整数。

        if not self.rotate_view_to_middle_by_color(common_color, "任务黄色图标"):
            return None
        self.sleep(0.5)

        start_time = self.time()
        # 以图标最终落在截图中部为准，按目标高度调整仰角。
        target_y_min, target_y_max = 350, 390
        probe_targets = [355, 385, 370]
        probe_index = 0
        # 日志中滑动20像素曾使图标移动约78像素，故初始换算取4。
        # 每次根据实际纵向位移修正换算值；这是经验比例，并非固定的摄像机角度。
        pixels_per_slide = 4.0
        previous_y = None
        previous_slide = None
        centered_retry = False
        for attempt in range(12):
            if self.time() - start_time >= 10:
                break
            map_label = self.find_my_color(common_color, "任务黄色图标")
            if not map_label:
                self.sleep(0.2)
                continue

            y = map_label.y
            if previous_y is not None and previous_slide:
                moved_y = abs(y - previous_y)
                if moved_y >= 2:
                    pixels_per_slide = max(1.0, min(10.0, moved_y / previous_slide))
            previous_y = None
            previous_slide = None
            dis = self.read_next_map_dis(map_label)
            # 距离出现也不提前结束：还需将图标调整到合适的纵向位置。
            if dis is not None and target_y_min <= y <= target_y_max:
                print(f"当前距离下一任务距离:{dis}米")
                return dis

            # 已在目标范围时先原地重读一次，避免 OCR 偶发失败导致镜头来回晃动。
            if target_y_min <= y <= target_y_max and not centered_retry:
                centered_retry = True
                self.sleep(0.3)
                continue

            if attempt == 11:
                break
            if y < target_y_min or y > target_y_max:
                target_y = 370
            else:
                target_y = probe_targets[probe_index % len(probe_targets)]
                if abs(y - target_y) <= 10:
                    probe_index += 1
                    target_y = probe_targets[probe_index % len(probe_targets)]

            # 沿用 BaseTask 中按图标纵坐标修正镜头的方向。
            slide_distance = max(2, min(40, round(abs(y - target_y) / pixels_per_slide * 0.7)))
            previous_y = y
            previous_slide = slide_distance
            print(f"调整下一地点镜头：图标y={y}，目标y={target_y}，距离={dis}")
            if y < target_y:
                self.rotate_view_to_top(slide_distance, dur=200, after_sleep=0.3)
            else:
                self.rotate_view_to_down(slide_distance, dur=200, after_sleep=0.3)

        print("下一地点图标未对准或距离未识别，等待下次重试")
        return None

    def check_lxmj_stuck(self, distance):
        # 调用方只在取得新有效读数后调用，复用缓存不能增加卡墙证据。
        # 仅表示“疑似受阻”，无法单凭距离区分空气墙、技能未触发和高低差。
        # 保留最近8个样本；至少4个样本、跨度至少6秒、波动不超3米才可能触发。
        # 再要求距上次脱困完成至少8秒，给飞行落地和重新观测留出时间。
        if distance is None:
            return False
        now = self.time()
        samples = self.lxmj_progress_samples
        if samples and samples[0][1] - distance >= 3:
            # 已有实际进展，下一处障碍重新从直向越障开始，不能继承上一处的侧飞资格。
            self.lxmj_forward_escape_tried = False
        if samples and (now - samples[-1][0] > 20
                        or abs(distance - samples[-1][1]) > 15
                        or samples[0][1] - distance >= 3):
            # 相对窗口起点已接近至少3米：有实际进展，重新建基准。
            # 相邻读数跳变超过15米：可能切目标或OCR异常；间隔超过20秒：旧证据失效。
            # 使用20秒而非很短的间隔，避免飞行、找回图标或调镜头打断整段卡墙观测。
            samples = []
        samples.append((now, distance))
        self.lxmj_progress_samples = samples[-8:]
        samples = self.lxmj_progress_samples
        return (len(samples) >= 4 and now - samples[0][0] >= 6
                and max(value for _, value in samples) - min(value for _, value in samples) <= 3
                and (self.lxmj_last_escape_at is None or now - self.lxmj_last_escape_at >= 8))

    def fly_lxmj_long_distance(self, side=None):
        # 共用的一次飞行动作，不负责判定是否已到达。所有主控都可走这条路径。
        # side=None为>50米正常赶路或首次直向越障；left/right为再次卡墙时的侧向试飞。
        # 顺序必须是抬镜头→可选左右转镜头→螺旋跳→长按E；不能中间重新朝图标转回。
        # 40/100是触屏滑动像素，不是角度；长按E的dur=2000毫秒，等待值为秒。
        self.rotate_view_to_top(40, dur=200, after_sleep=0.2)
        if side == "left":
            self.rotate_view_to_left(100, dur=200, after_sleep=0.15)
        elif side == "right":
            self.rotate_view_to_right(100, dur=200, after_sleep=0.15)
        # 转镜头后立即起飞，不在这里重新朝任务图标纠偏。
        self.action_jump_fly(after_sleep=0.35)
        self.skill_e(dur=1000 * 2, after_sleep=2)
        self.combat_left_click()
        self.sleep(2)
        self.lxmj_distance = None
        self.lxmj_distance_checked_at = None

    def escape_lxmj_wall(self, map_label=None):
        point = map_label or self.find_lxmj_marker()
        if not point:
            self.handle_lxmj_marker_missing()
            return False
        if not self.lxmj_forward_escape_tried:
            # 真机出现12米处短走不动，直接侧飞会偏离落脚平台。
            # 先按用户指定的抬头→螺旋跳→长按E两秒直向越障；后续仍无进展才侧飞。
            print("距离持续不变，先直向抬视角、螺旋跳和长按E两秒越障")
            self.fly_lxmj_long_distance()
            self.lxmj_forward_escape_tried = True
            self.lxmj_last_escape_at = self.time()
            self.lxmj_progress_samples = []
            self.lxmj_alignment = None
            return True
        # 首次只用图标偏向决定试哪边，不代表已经识别出通路；之后再次卡住换另一侧。
        # 这是转镜头后飞行，没有后退、横移或回撤；成功与否由后续新距离读数判断。
        if self.lxmj_escape_side is None:
            side = "right" if point.x >= self.center_x else "left"
        else:
            side = "left" if self.lxmj_escape_side == "right" else "right"
        print(f"疑似空气墙：抬视角后向{'右' if side == 'right' else '左'}转镜头，再螺旋跳并长按E两秒")
        self.fly_lxmj_long_distance(side=side)
        self.lxmj_escape_side = side
        # 冷却从整组动作完成后开始计算；飞前的卡墙证据不能用于立即再次触发。
        self.lxmj_last_escape_at = self.time()
        self.lxmj_progress_samples = []
        self.lxmj_alignment = None
        return True

    def handle_lxmj_marker_missing(self):
        # 图标可能被队友/特效遮住，先改变视角再找，不根据旧坐标盲目移动。
        # 连丢3次压成俯视（8秒冷却）；连丢5次向右微转（独立2秒冷却）。
        # 俯视恢复不清零次数，否则计数永远到不了5；向右转或重新找到图标才清零。
        # 返回False只是本轮没有位移，并不等于整个副本失败，外层仍可继续识别。
        self.lxmj_marker_missing_count += 1
        print(f"下一地点图标丢失，暂不移动（连续{self.lxmj_marker_missing_count}次）")
        # 与俯视恢复使用独立冷却，避免俯视冷却期间一直等待。
        if self.lxmj_marker_missing_count >= 5:
            if self.lxmj_last_search_turn_at is None or self.time() - self.lxmj_last_search_turn_at >= 2:
                print("任务图标连续丢失5次，向右微转视角避开遮挡")
                self.rotate_view_to_right(30, dur=200, after_sleep=0.2)
                self.lxmj_last_search_turn_at = self.time()
                self.lxmj_marker_missing_count = 0
                self.lxmj_distance = None
                self.lxmj_distance_checked_at = None
                # 改过水平视角，旧的转身方向/最佳误差已经不可靠，重新开始纠偏。
                # 卡墙样本和上次试飞方向保留，避免短暂遮挡抹掉脱困进展。
                self.lxmj_alignment = None
                return False
        if self.lxmj_marker_missing_count < 3:
            return False
        if self.lxmj_last_overhead_at is not None and self.time() - self.lxmj_last_overhead_at < 8:
            return False

        print("任务图标连续丢失，切换俯视角后重新寻找")
        self.rotate_view_to_down(400, after_sleep=0.3)
        self.rotate_view_to_down(400, after_sleep=0.3)
        self.lxmj_last_overhead_at = self.time()
        self.lxmj_distance = None
        self.lxmj_distance_checked_at = None
        # 本轮只恢复视角，下一轮用新画面重新找图标并纠偏。
        return False

    def verify_lxmj_rear(self, state):
        # 图标在屏幕下方可能是背后，也可能是下一地点在低楼层，不能直接转身。
        # 普通复核压成俯视一次；若高位图标持续不动，允许额外一次完整复位，再连续取两帧。
        # center_y=360时：两帧均y>420视为后侧；均y<340视为前侧；中间区域暂不决定。
        # 这些阈值是待真机校准的经验值，多层地图仍可能有投影歧义。
        # 返回最新图标或None；None时外层等待，不执行左右转身和角色位移。
        if not state["overhead_ready"]:
            print("先切俯视角复核目标方向（完整复位）" if state.get("pitch_recovered")
                  else "图标偏下，先切俯视角复核目标方向")
            # 从极端仰角恢复时，真机两次只回到平视，需四次才能可靠压到俯视限位。
            # 普通低位图标仍用两次；高位图标连续不动时由纠偏状态请求完整复位。
            for _ in range(4 if state.get("pitch_recovered") else 2):
                self.rotate_view_to_down(400, dur=500, after_sleep=0.3)
            # 标记已做俯视动作，后续方向不明时只复核图标，不重复两次大幅压镜头。
            state["overhead_ready"] = True
            self.lxmj_last_overhead_at = self.time()
            self.lxmj_distance = None
            self.lxmj_distance_checked_at = None

        points = []
        for _ in range(2):
            point = self.find_lxmj_marker()
            if not point:
                self.handle_lxmj_marker_missing()
                return None
            points.append(point)
            self.sleep(0.2)
        print(f"俯视方向复核：图标坐标={[(p.x, p.y) for p in points]}")
        if all(p.y > self.center_y + 60 for p in points):
            state["rear_turning"] = True
            print("俯视后图标连续位于角色后侧，开始分段转身")
        elif all(p.y < self.center_y - 20 for p in points):
            state["rear_turning"] = False
            print("俯视后图标位于角色前侧，取消后方判断")
        else:
            print("俯视后方向仍不明确，原地等待重新识别")
            return None
        state["rear_checked"] = True
        return points[-1]

    def align_lxmj_marker(self, point=None):
        # 正式寻路的镜头纠偏入口，返回当前可用于移动的图标；None表示本轮尚未就绪。
        # 一次调用最多处理3个动作，跨调用保留state，给外层机会检查结算和首领提示。
        # 水平误差≤60、纵坐标260～440即允许移动，不强求精确居中以减少原地等待。
        # rear/horizontal/vertical分别为转身、左右对准、俯仰微调，误差定义各不相同。
        # 状态切换和本阶段误差改善会重置停滞计数；总超时不随阶段切换延长。
        state = self.lxmj_alignment
        progressed = False
        for _ in range(3):
            if state is not None and self.time() - state["started_at"] >= 25:
                print("下一地点纠偏总耗时达到25秒，结束本次寻路")
                self.lxmj_navigation_failed = True
                return None
            if point is None:
                point = self.find_lxmj_marker()
            if not point:
                self.handle_lxmj_marker_missing()
                return None

            self.lxmj_marker_missing_count = 0
            verified_direction = (state is None or (not state["rear_turning"]
                                                    and (not state["overhead_ready"] or state["rear_checked"])))
            if verified_direction and abs(point.x - self.center_x) <= 60 and 260 <= point.y <= 440:
                self.lxmj_alignment = None
                return point
            if state is None:
                # started_at：整次纠偏计时起点；phase：当前动作阶段；best：本阶段最小误差。
                # stalls：无改善的调用轮数；turn_direction：确认后方后的固定转向。
                # overhead_ready：已切俯视；rear_checked：前后复核已有结论；rear_turning：正在转身。
                state = {"started_at": self.time(), "phase": None, "best": None,
                         "stalls": 0, "turn_direction": None,
                         "rear_checked": False, "overhead_ready": False, "rear_turning": False,
                         "pitch_recovered": False}  # 本次纠偏是否已从极端仰角完整压镜头，最多一次。
                self.lxmj_alignment = state

            if (state["phase"] == "vertical" and state["stalls"] >= 2 and point.y <= 200
                    and not state["pitch_recovered"]):
                # 图标在约y=182的屏幕投影边缘时，继续抬镜头可能永远不改变坐标。
                # 不把该位置直接视为前/后：完整压成俯视后，复用连续两帧方向确认。
                print("高位图标连续不动，完整压镜头后重新复核前后方向")
                state.update(pitch_recovered=True, overhead_ready=False, rear_checked=False,
                             rear_turning=False, phase=None, best=None, stalls=0)
                point = self.verify_lxmj_rear(state)
                if point is None:
                    return None
                continue

            # 未确认过的低位图标必须先复核；复核不明时即使坐标暂时在移动范围也先等待。
            if not state["rear_checked"] and (state["overhead_ready"] or
                                              (abs(point.x - self.center_x) <= 60 and point.y >= 470)):
                point = self.verify_lxmj_rear(state)
                if point is None:
                    return None
                # 俯视复核后坐标已变化，下一步使用新坐标重新决定动作。
                continue

            # 只对俯视确认的后方目标转身；持续同一转向至图标进入前侧。
            if state["rear_turning"] and point.y < self.center_y - 20:
                state["rear_turning"] = False
                if abs(point.x - self.center_x) <= 60 and 260 <= point.y <= 440:
                    self.lxmj_alignment = None
                    return point
            rear = state["rear_turning"]
            if rear:
                phase, error = "rear", max(0, point.y - (self.center_y - 20))
            elif abs(point.x - self.center_x) > 60:
                phase, error = "horizontal", abs(point.x - self.center_x) - 60
            else:
                phase, error = "vertical", max(260 - point.y, point.y - 440, 0)

            # 不把“还没完全对准”一律算失败：阶段不同需重建误差基准。
            # 同阶段至少改善5像素才算进展，避免图标轻微抖动无限刷新停滞计数。
            if phase != state["phase"]:
                state.update(phase=phase, best=error, stalls=0)
                progressed = True
                if phase == "rear":
                    state["turn_direction"] = "left" if point.x < self.center_x else "right"
            elif error <= state["best"] - 5:
                state["best"] = error
                state["stalls"] = 0
                progressed = True

            if phase == "rear":
                print(f"下一地点分段转身：图标=({point.x},{point.y})，方向={state['turn_direction']}")
                if state["turn_direction"] == "left":
                    self.rotate_view_to_left(60, dur=200, after_sleep=0.15)
                else:
                    self.rotate_view_to_right(60, dur=200, after_sleep=0.15)
            elif phase == "horizontal":
                # 按屏幕误差估算滑动量，0.7留余量减少转过头；每次最多滑50像素。
                amount = max(4, min(50, round(abs(point.x - self.center_x) / 4 * 0.7)))
                if point.x < self.center_x:
                    self.rotate_view_to_left(amount, dur=100, after_sleep=0.1)
                else:
                    self.rotate_view_to_right(amount, dur=100, after_sleep=0.1)
            else:
                amount = max(2, min(40, round(abs(point.y - 370) / 4 * 0.7)))
                if point.y < 370:
                    self.rotate_view_to_top(amount, dur=100, after_sleep=0.1)
                else:
                    self.rotate_view_to_down(amount, dur=100, after_sleep=0.1)
            # 每个短动作后重新定位，粗略对准即可移动。
            point = self.find_lxmj_marker()
            if point and not state["rear_turning"] and abs(point.x - self.center_x) <= 60 and 260 <= point.y <= 440:
                self.lxmj_alignment = None
                return point

        if not point:
            self.handle_lxmj_marker_missing()
            return None
        # stalls按本次最多3个动作之后的整体进展计数，不按每一帧未对准累加。
        # 阶段来回切换可能不断清零stalls，因此25秒总上限仍必须保留。
        if not progressed:
            state["stalls"] += 1
        print(f"下一地点继续纠偏：图标=({point.x},{point.y})，阶段={state['phase']}，停滞{state['stalls']}轮")
        if state["stalls"] >= 8 or self.time() - state["started_at"] >= 25:
            print("下一地点纠偏停滞8轮或总耗时达到25秒，结束本次寻路")
            self.lxmj_navigation_failed = True
        return None

    def combat_lxmj_go_to_next_map(self, dis=None, map_label=None):
        if self.active_combat.skill_type == "8-1":
            return self.navigate_lxmj_flora()
        # 正式转场的单步入口：先纠偏→低频读距离→检查卡墙→选择一次移动。
        # dis可由调试调用方传入；正式流程通常不传，map_label也应是当前画面的坐标。
        # True表示已执行动作，不表示到达；False表示本轮暂停或纠偏失败。
        # 整体是否失败看lxmj_navigation_failed，由外层决定退出；到达则看任务阶段变化。
        point = self.align_lxmj_marker(map_label)
        if point is None:
            return False

        # 距离最多每2秒读一次、每次只识别一个小区域，失败也允许短段前进。
        # fresh_distance区分“本次新读到/调用方传入”与“复用2秒内缓存”。
        # 仅新读数参与卡墙判断；OCR失败可短飞，但不能作为距离不变的证据。
        fresh_distance = dis is not None
        if dis is None:
            now = self.time()
            if self.lxmj_distance_checked_at is None or now - self.lxmj_distance_checked_at >= 2:
                self.lxmj_distance = self.read_next_map_dis(point, max_regions=1)
                self.lxmj_distance_checked_at = self.time()
                fresh_distance = self.lxmj_distance is not None
            dis = self.lxmj_distance

        if fresh_distance and self.check_lxmj_stuck(dis):
            return self.escape_lxmj_wall(point)

        print(f"螺旋迷境短段前进：图标=({point.x},{point.y})，距离={dis}")
        if dis is not None and dis <= 20:
            # 近处改成短步，避免连续飞跃冲过目标。
            self.walk_to_w(walk_time=250)
        elif dis is not None and dis > 50:
            print(f"距离{dis}米，使用抬视角、螺旋跳和长按E两秒赶路")
            self.fly_lxmj_long_distance()
        else:
            self.action_jump_fly(after_sleep=0.35)
            # 芙洛拉远处可用短按技能衔接，其他角色不执行这一移动技能。
            if dis is not None and self.active_combat.skill_type == "8-1":
                self.skill_e(dur=350, after_sleep=0.1)
        return True

    def make_lxmj_stick_path(self, x, y, duration):
        """先从中心接管摇杆，快速推足后保持，不把整段时间花在拖动上。"""
        path = Path(0, duration)
        path.moveTo(209, 553)
        path.lineTo(x, y)
        # Android按路径长度分配时间；满幅附近的微小往返使前100像素在约0.3秒走完。
        for _ in range(100):
            path.lineTo(x + 2, y)
            path.lineTo(x - 2, y)
        return path

    def navigate_lxmj_flora(self):
        """芙洛拉普通视角寻路；一次只纠偏或移动，阶段由任务文字确认。"""
        now = self.time()
        if not self.lxmj_in_navigation:
            self.lxmj_in_navigation = True
            self.lxmj_combat_confirmed = False
            self.lxmj_simple_started = now
            self.lxmj_simple_last_distance = None
            self.lxmj_simple_progress_at = now
            self.lxmj_simple_side = 0
            self.lxmj_simple_miss = 0
            self.lxmj_simple_alignment_steps = 0
            self.lxmj_simple_pitch_at = 0
            self.lxmj_simple_distance_at = now
            self.lxmj_simple_pitch_nudges = 0
            self.lxmj_simple_side_best_distance = None
            # 先压至固定下限再抬起，避免继承上一场战斗的镜头仰角。
            for _ in range(3):
                self.rotate_view_to_down(400, dur=300, after_sleep=0.2)
            self.rotate_view_to_top(300, dur=500, after_sleep=0.5)
        if now - self.lxmj_simple_started > 140:
            self.lxmj_navigation_failed = True
            print("螺旋迷境本段寻路超过140秒")
            return False
        point = self.find_lxmj_marker()
        if not point:
            self.lxmj_simple_miss += 1
            if self.lxmj_simple_miss >= 3:
                self.rotate_view_to_right(80, dur=200, after_sleep=0.25)
                self.lxmj_simple_miss = 0
            return False
        self.lxmj_simple_miss = 0
        if (self.lxmj_simple_pitch_nudges < 3
                and now - self.lxmj_simple_distance_at >= 6
                and now - self.lxmj_simple_pitch_at >= 8):
            if point.y <= 190:
                self.rotate_view_to_top(50, dur=250, after_sleep=0.3)
                self.lxmj_simple_pitch_at = self.time()
                self.lxmj_simple_pitch_nudges += 1
                print("目标在画面上沿，有限抬镜头一次", self.lxmj_simple_pitch_nudges)
                return False
            if point.y >= 470:
                self.rotate_view_to_down(40, dur=250, after_sleep=0.3)
                self.lxmj_simple_pitch_at = self.time()
                self.lxmj_simple_pitch_nudges += 1
                print("目标在画面下沿，有限压镜头一次", self.lxmj_simple_pitch_nudges)
                return False
        if now - self.lxmj_simple_progress_at > 12:
            # Add a side component while continuing toward the visible waypoint.
            # Pure lateral strafing can trace a wall without gaining forward distance.
            sweep_step = self.lxmj_simple_side % 8
            side = -1 if sweep_step < 4 else 1
            self.lxmj_simple_side += 1
            duration = 1200 * (sweep_step % 4 + 1)
            target_x, target_y = self.get_lxmj_sidestep_target(point, side)
            print("螺旋迷境斜向绕障", side, target_x, target_y, duration)
            action.gesture(self.make_lxmj_stick_path(target_x, target_y, duration))
            self.sleep(duration / 1000 + 0.1)
            self.lxmj_simple_progress_at = self.time()
            self.lxmj_simple_alignment_steps = 0
            return True
        forced = self.lxmj_simple_alignment_steps >= 6
        if abs(point.x - 640) > 35 and not forced:
            self.lxmj_simple_alignment_steps += 1
            amount = max(4, min(160, round(abs(point.x - 640) * 0.2)))
            if point.x > 640:
                self.rotate_view_to_right(amount, dur=200, after_sleep=0.3)
            else:
                self.rotate_view_to_left(amount, dur=200, after_sleep=0.3)
            return False
        if point.y >= 470 and not forced:
            self.lxmj_simple_alignment_steps += 1
            self.rotate_view_to_right(450, dur=500, after_sleep=0.5)
            return False
        distance = self.read_next_map_dis(point, max_regions=1)
        print("螺旋迷境前进", point.x, point.y, distance)
        if distance is not None:
            self.lxmj_simple_distance_at = now
            best_distance = self.lxmj_simple_side_best_distance
            if best_distance is None or best_distance - distance >= 15:
                if best_distance is not None:
                    self.lxmj_simple_side = 0
                    print("螺旋迷境距离改善至少15米，重置绕障搜索")
                self.lxmj_simple_side_best_distance = distance
            if (self.lxmj_simple_last_distance is None
                    or abs(distance - self.lxmj_simple_last_distance) >= 3):
                self.lxmj_simple_last_distance = distance
                self.lxmj_simple_progress_at = now
        target_x, target_y = 209, 453
        if forced:
            dx, dy = point.x - 640, point.y - 360
            length = max(1, math.hypot(dx, dy))
            target_x = round(209 + dx / length * 100)
            target_y = round(553 + dy / length * 100)
            print("螺旋迷境纠偏已达6轮，定向移动", point.x, point.y)
        self.lxmj_simple_alignment_steps = 0
        if (distance is not None and distance <= 15
                and now - self.lxmj_simple_progress_at < 3):
            action.gesture(self.make_lxmj_stick_path(target_x, target_y, 300))
            self.sleep(0.4)
            return True
        # 前推在起跳之前开始，覆盖螺旋跳与E，防止停在平台边缘原地升空。
        walk = self.make_lxmj_stick_path(target_x, target_y, 2600)
        jump = Path(500, 200)
        jump.moveTo(1013, 421)
        jump.lineTo(1013, 321)
        skill = Path(900, 1600)
        x, y = self.action_button_position["小技能"]
        skill.moveTo(x, y)
        skill.lineTo(x + 1, y + 1)
        action.gesture([walk, jump, skill])
        self.sleep(2.8)
        return True

    def get_lxmj_sidestep_target(self, point, side):
        """Blend forward motion toward the waypoint with a signed perpendicular detour."""
        dx, dy = point.x - self.center_x, point.y - self.center_y
        length = max(1, math.hypot(dx, dy))
        forward_x, forward_y = dx / length, dy / length
        # 30-degree side bias: enough to clear a wall while retaining most forward travel.
        direction_x = 0.866 * forward_x - side * 0.5 * forward_y
        direction_y = 0.866 * forward_y + side * 0.5 * forward_x
        return round(209 + direction_x * 100), round(553 + direction_y * 100)

    def get_lxmj_result(self):
        # 三态返回：None未结算、True成功、False失败。调用方必须用is not None，
        # 不能写if result，否则失败结算False会被当成“还没结束”。
        # 使用螺旋迷境专用取色再复核文字，避免沿用普通副本按钮误判。
        # 本方法只识别，不点击前往/再次挑战，具体离开或重试仍由任务流程负责。
        if self.find_my_color(anhei_color, "螺旋迷境-战斗成功"):
            if self.is_text_re_in_ocr(rect=[629, 594, 958, 673], pattern="前往"):
                return True
        if self.find_my_color(anhei_color, "螺旋迷境-战斗失败"):
            if self.is_text_re_in_ocr(rect=[301, 557, 1065, 718], pattern="再次挑战"):
                return False
        return None

    def go_to_lxmj_boss(self, confirmation_open=False):
        # 首领入口完整流程：前往→确认快速移动→等待场景就绪→激活→确认BOSS。
        # confirmation_open=True兼容用户已手动点前往的情况，避免再次点穿弹窗。
        # 游戏自绘界面：按钮位置和文字区域来自提供的1280x720截图。
        # True表示首领已激活或已成功结算；False表示失败结算或流程超时。
        if not confirmation_open:
            print("首领出现，点击前往")
            if not self.click_until_ocr(640, 255, rect=[480, 310, 830, 370],
                                        pattern="[快速移动]+", time_out=8):
                print("未出现快速移动确认框")
                return False

        buttons = self.is_text_re_in_ocr(rect=[650, 400, 945, 460], pattern="[确定]+")
        if not buttons:
            print("未识别到快速移动确定按钮")
            return False
        self.click(buttons[0].center_x, buttons[0].center_y, after_sleep=0.2)
        print("已确认快速移动，等待首领场景")

        start_time = self.time()
        stable_checks = 0
        while self.time() - start_time < 30:
            # 结算优先，避免队友已击杀首领时还尝试激活。
            result = self.get_lxmj_result()
            if result is not None:
                return result
            if self.is_text_re_in_ocr(rect=[480, 310, 830, 370], pattern="快速移动"):
                stable_checks = 0
                self.sleep(0.3)
                continue
            if self.is_text_re_in_ocr(rect=[460, 185, 830, 235], pattern="(首领出现|前往击杀)"):
                stable_checks = 0
                self.sleep(0.3)
                continue

            # 仅弹窗消失不代表加载完成：至少等2秒，再要求HUD和前方图标连续两次就绪。
            # 任一检查失败都清零连续次数，避免用场景切换中的单帧误触发跳跃。
            # 30秒为轮询超时，不是固定等待30秒；条件满足就立即继续。
            point = self.find_lxmj_marker()
            ready = (self.time() - start_time >= 2
                     and self.find_my_color(common_color, "角色血条-绿色")
                     and point and abs(point.x - self.center_x) <= 120
                     and 180 <= point.y <= 460)
            stable_checks = stable_checks + 1 if ready else 0
            if stable_checks >= 2:
                break
            self.sleep(0.3)
        else:
            print("等待首领场景超时，未执行跳跃")
            return False

        self.lxmj_distance = None
        self.lxmj_distance_checked_at = None
        self.lxmj_progress_samples = []
        self.lxmj_marker_missing_count = 0
        self.lxmj_escape_side = None
        self.lxmj_forward_escape_tried = False
        self.lxmj_alignment = None
        self.reset_combat_skill()
        print("首领场景已就绪，执行两次螺旋跳")
        # 芙洛拉8-1的Q沿用本副本状态，首领传送不能再次按Q取消技能。
        # 这里不循环补跳，防止未识别到BOSS时越跳越远；10秒内等不到则返回失败。
        self.sleep(3)
        if self.active_combat.skill_type != "8-1":
            self.skill_q(after_sleep=1)
        self.action_jump_fly(after_sleep=1.5)
        self.action_jump_fly(after_sleep=1)

        start_time = self.time()
        while self.time() - start_time < 10:
            result = self.get_lxmj_result()
            if result is not None:
                return result
            if self.get_boss():
                print("首领已激活，开始战斗")
                return True
            self.sleep(0.3)
        print("两次螺旋跳后未识别到首领，结束本次尝试")
        return False

    def commbat_lxmj(self):
        self.lxmj_in_navigation = False
        self.lxmj_combat_confirmed = False
        combat_started = self.time()
        # 螺旋迷境总循环，按优先级处理：结算→首领入口→首领战→前往小怪点→普通战斗。
        # 每次只走一个阶段；转场中continue，避免移动后又执行一轮战斗连招。
        # travelling及漏读计数用于防抖；boss_entered保证本轮不重复传送和激活。
        # 下列局部变量只在本次副本战斗循环内使用，重新调用本方法时从初始状态开始。
        travelling = False  # 是否处于前往下一小怪地点的阶段；True时执行寻路，不释放战斗连招。
        travel_end_checks = 0  # 连续未识别到“前往”的轮数；重新识别到就清零，至少4次才考虑结束转场。
        travel_missing_since = None  # 本轮连续漏读“前往”的起始时间；还需持续至少2秒，避免单次OCR漏读误切战斗。
        travel_ended_at = None  # 上次确认转场结束的时间；5秒内重新进入转场时，保留卡墙样本及试飞方向。
        boss_entered = False  # 是否已完成首领传送/激活流程；True时只执行首领战斗和结算检测，避免重复进入。
        boss_entry_checked_at = None  # 上次检查首领提示或快速移动弹窗的时间；用于把入口OCR限制为最多每秒一次。

        # 下列字段供寻路、图标恢复、卡墙脱困等成员方法共享；进入本次副本时清掉旧副本的记录。
        self.lxmj_progress_samples = []  # 卡墙观测窗口，保存最近的(时间, 距离米数)，只记录新鲜有效读数。
        self.lxmj_marker_missing_count = 0  # 连续找不到任务图标的次数；3次尝试俯视恢复，5次尝试向右微转。
        self.lxmj_last_overhead_at = None  # 上次切俯视角的完成时间；None表示未执行，可立即触发，之后冷却8秒。
        self.lxmj_last_search_turn_at = None  # 上次因图标丢失向右微转的完成时间；使用独立2秒冷却。
        self.lxmj_escape_side = None  # 上次卡墙试飞方向left/right；None时按图标偏向选侧，以后再次卡住则换侧。
        self.lxmj_forward_escape_tried = False  # 本段是否已完成一次直向越障；未完成时不直接侧飞。
        self.lxmj_navigation_failed = False  # 是否出现无法继续的纠偏失败；True时外层结束本次战斗流程并返回False。
        self.lxmj_alignment = None  # 跨轮保存的镜头纠偏状态（阶段、最佳误差、停滞数、前后复核等）；None表示未开始。
        while 1:
            # 先检查结算，转场失败或 OCR 缺失也不会跳过结束判断。
            result = self.get_lxmj_result()
            if result is not None:
                print("战斗成功" if result else "战斗失败")
                self.sleep(1)
                return result

            if self.time() - combat_started > 540:
                print("螺旋迷境整体流程超过9分钟")
                return False

            # 首领入口优先于普通转场；进入首领阶段后不再重复传送或跳跃。
            if not boss_entered and (boss_entry_checked_at is None or self.time() - boss_entry_checked_at >= 1):
                boss_entry_checked_at = self.time()
                confirmation = self.is_text_re_in_ocr(rect=[480, 310, 830, 370], pattern="快速移动")
                banner = confirmation or self.is_text_re_in_ocr(rect=[460, 185, 830, 235],
                                                                pattern="(首领出现|前往击杀)")
                if banner:
                    if not self.go_to_lxmj_boss(confirmation_open=bool(confirmation)):
                        return False
                    boss_entered = True
                    travelling = False
                    travel_end_checks = 0
                    continue

            # 进入首领战后跳过普通导航和入口检测，仍在每轮最前面优先检查成功/失败结算。
            if boss_entered:
                self.combat_tick()
                self.sleep(0.1)
                continue

            if self.is_text_re_in_ocr(rect=[144, 141, 350, 218], pattern="前往"):
                if not travelling:
                    print("开始前往下一区域（短段纠偏模式）")
                    self.lxmj_distance = None
                    self.lxmj_distance_checked_at = None
                    # 短暂OCR漏读不清掉卡墙/试飞进度；持续战斗5秒后视为新转场。
                    if travel_ended_at is None or self.time() - travel_ended_at >= 5:
                        self.lxmj_progress_samples = []
                        self.lxmj_escape_side = None
                        self.lxmj_forward_escape_tried = False
                        self.lxmj_alignment = None
                    self.lxmj_marker_missing_count = 0
                    self.lxmj_last_overhead_at = None
                    self.lxmj_last_search_turn_at = None
                travelling = True
                travel_end_checks = 0
                travel_missing_since = None
                self.combat_lxmj_go_to_next_map()
                if self.lxmj_navigation_failed:
                    return False
                self.sleep(0.1)
                continue

            if travelling:
                # 次数与时长必须同时满足：连续≥4次且持续≥2秒，减少OCR漏读误切战斗。
                # 确认离开转场后先清距离缓存；卡墙证据/试飞侧向暂留，短时恢复仍可续用。
                travel_end_checks += 1
                if travel_missing_since is None:
                    travel_missing_since = self.time()
                if travel_end_checks < 4 or self.time() - travel_missing_since < 2:
                    self.sleep(0.3)
                    continue
                travelling = False
                travel_ended_at = self.time()
                self.lxmj_distance = None
                self.lxmj_distance_checked_at = None
                self.lxmj_marker_missing_count = 0
                print("前往阶段结束，恢复战斗")

            # 释放技能
            self.combat_tick()

            self.sleep(0.1)

    def combat(self):
        # 战斗
        print("开始战斗")

        # 判断是否螺旋迷境
        if self.level == "螺旋迷境":
            return self.commbat_lxmj()

        # 判断是否梦魇迷境,boss战斗
        if self.level.startswith("梦魇迷境"):
            return self.commbat_mymj()

        start_time = self.time()

        if self.level_type in ['探险', '扼守']:
            max_time = 60 * 5
        elif self.level_type == '驱离':
            max_time = 60 * 5
        elif self.level_type == '梦魇迷境':
            max_time = 60 * 5
        else:
            max_time = 60 * 5

        now_boci = 1  # 当前波次

        while 1:
            if self.time() - start_time > max_time:
                return False

            # 扼守支持无尽轮次：每轮结束选择掉落加成后继续战斗
            if self.level_type in ['探险', '扼守']:
                res = self.find_my_color(common_color, "波次结束界面")
                if res:
                    print("波次结束界面,开始校验")
                    self.sleep(1)
                    if not self.is_text_re_in_ocr(rect=[222, 500, 1053, 543], pattern="[撒离继续桃战]+"):
                        print("校验失败,不是波次结束界面")
                        continue

                    print(f"波次完成，当前波次：{now_boci}/{self.level_boci}")
                    self.now_level_boci += 1

                    # 整点密函插队时先退出当前副本
                    if self.uiconfig['refresh_time_is_execute_mihan'] == 'on':
                        res = self.is_refresh_time_execute_mihan()
                        if res:
                            self.click_color_to_color(common_color, "波次结束界面", common_color, "副本退出-再次进行",
                                                      x=359, y=520, out_time=60)
                            self.sleep(3)
                            return True

                    if now_boci >= self.level_boci:
                        self.await_until_ocr(rect=[323, 501, 454, 546], pattern="离")
                        self.click_color_to_color(common_color, "波次结束界面", common_color, "副本退出-再次进行",
                                                  x=359, y=520, out_time=60)
                        self.sleep(3)
                        print("战斗完成")
                        return True

                    self.click_color_to_color(common_color, "波次结束界面", common_color, "副本内选择掉落加成", x=889,
                                              y=521)
                    self.sleep(1)

                    self.click(640, 496)
                    self.sleep(3)
                    start_time = self.time()
                    now_boci += 1

            res = self.find_my_color(common_color, "副本退出-再次进行")
            if res:
                if self.is_text_re_in_ocr(rect=[659, 623, 1267, 702], pattern="(再次进行|退出委托)"):
                    print("战斗完成")
                    self.sleep(1)
                    return True

            # 释放技能
            self.combat_tick()

            self.sleep(0.1)

    def refresh_log(self):
        # 刷新日志
        if self.level.startswith("梦魇迷境"):
            text = f"当前任务：{self.task_name}  次数：{self.level_finish_count}/{self.level_max_count}  成功：{self.level_ok_count}  失败：{self.level_faile_count}  宝箱：{self.open_box}"
        else:
            text = f"当前任务：{self.task_name}  次数：{self.level_finish_count}/{self.level_max_count}  成功：{self.level_ok_count}  失败：{self.level_faile_count}"
        self.logui.change_log_text(text)

    def get_level_type(self):
        # 判断当前任务类型
        print("判断任务类型")
        if self.level in ['委托-探险']:
            self.level_type = '探险'
        elif self.level in ['委托-驱离']:
            self.level_type = '驱离'
        elif self.level in ['委托-扼守']:
            self.level_type = '扼守'
        elif self.level.startswith("梦魇迷境"):
            self.level_type = '梦魇迷境'
        elif self.level == "螺旋迷境":
            self.level_type = '螺旋迷境'
        else:
            self.level_type = '驱离'
        print(f"当前任务类型---{self.level_type}")

    def run(self):
        for item in self.anhei4_config_list:
            print(f"开始执行----{item}")

            self.open_box = 0  # 开启宝箱次数
            self.level = item["name"]
            self.level_max_count = int(item["num"])

            self.level_finish_count = 0  # 探索完成次数，不论成功失败
            self.level_ok_count = 0  # 探索成功次数
            self.level_faile_count = 0  # 探索失败次数

            self.get_level_type()
            # 轮次仅对扼守、探险生效；旧配置缺少 boci 时按单轮执行
            if self.level_type in ['探险', '扼守']:
                self.level_boci = max(int(item.get("boci", 1)), 1)
            else:
                self.level_boci = 1

            self.set_skill_config(item)

            self.refresh_log()
            self.go_to_level()

            self.go_to_level_name()

            while 1:
                self.refresh_log()

                print(f"计划执行 {self.level_max_count} 次,当前已完成 {self.level_finish_count} 次")

                if self.level_finish_count >= self.level_max_count:
                    print(f"任务完成,计划执行 {self.level_max_count} 次,当前已完成 {self.level_finish_count} 次")
                    self.level_exit()
                    break

                # 判断是否需要整点去执行密函
                if self.uiconfig['refresh_time_is_execute_mihan'] == 'on':
                    res = self.is_refresh_time_execute_mihan()
                    if res:
                        self.level_exit()
                        return True

                if self.go_in_level() is False:
                    self.level_finish_count += 1
                    self.level_faile_count += 1
                    continue

                res = self.go_to_activate_level()
                if not res:
                    self.level_finish_count += 1
                    self.level_faile_count += 1
                    self.quit_level()
                    continue

                res = self.combat()
                if res:
                    self.level_finish_count += 1
                    self.level_ok_count += 1
                else:
                    settled_failure = self.level == "螺旋迷境" and self.get_lxmj_result() is False
                    print("战斗失败，已在结算界面" if settled_failure else "战斗超时或流程失败")
                    self.level_finish_count += 1
                    self.level_faile_count += 1
                    if not settled_failure:
                        self.quit_level()
