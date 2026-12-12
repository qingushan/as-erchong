from ...res.task.BaseTask import BaseTask
from ...res.util.WaveConfig import normalize_wave_count
from ...res.combat.local.CombatSkillController import CombatSkillController
from ...res.combat.local.LMYYCombatController import LMYYCombatController
from ...res.assets.color import *

import json
import math
import re
from ascript.android import action, screen
from ascript.android.action import Path
from ascript.android.screen import Ocr, FindColors, capture, bitmap_to_cvimage
from ascript.android.system import KeyValue
from types import SimpleNamespace
import cv2
import numpy as np

from ascript.android.screen import Colors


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

        self.anhei4_config_list = []  # 需要执行的任务
        self.level = '委托-探险'  # 当前任务
        self.level_type = '探险'  # 当前任务类型

        self.level_max_count = 2  # 最大探索次数
        self.level_finish_count = 0  # 探索完成次数，不论成功失败
        self.level_ok_count = 0  # 探索成功次数
        self.level_faile_count = 0  # 探索失败次数

        # 螺旋迷境辅助变量
        self.lxmj_map_0_lx = "0-0"  # 山地地图路线    0-0:前 左 前 右 前   0-1:前 左  前  左  右  前

        self.lxmj_palace_skip_count = 0  # 宫殿退出重开，不消耗计划次数
        self.lxmj_unknown_skip_count = 0  # 地图未识别时的重开次数
        self.lxmj_result = None  # 本局已确认结算，进入新副本后清空
        self.lxmj_boss_combat_started = False
        self.boss_entry_active = False
        self.lxmj_transfers = 0
        self.checkpoint_mode = "group"
        self.route_active = False
        self.route_reached = False
        self.route_action_count = 0
        self.route_check_count = 0
        self.route_action_depth = 0
        self.route_initial_progress = False
        self.route_saw_progress_clear = False
        self.route_progress_streak = 0

        self.init_level()

    def set_skill_config(self, item=None):
        # 调用方先设置level并调用get_level_type()，这里再根据当前任务类型选技能模组。
        # 螺旋迷境忽略UI主控；其他任务沿用item中的role和name。
        if self.level == "螺旋迷境":
            # 山地路线固定依赖芙洛拉8-1，不修改UI任务条目，避免影响后续任务。
            self.active_combat = self.combat_skill
            self.combat_skill.init_config("8-1")
            print("螺旋迷境强制使用芙洛拉，山地模组8-1")
            return True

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

        print(f"当前任务主控模组:{skill_type}")
        self.combat_skill.init_config(skill_type)

    def reset_combat_skill(self):
        # 联袂模组有自己的冷却重置和重击延迟，不能用普通模组重建配置。
        if self.active_combat is self.lmyy_combat:
            self.lmyy_combat.reset()
        else:
            self.combat_skill.set_role_skill_config()

    def combat_tick(self):
        # 各类暗黑四战斗共用的单轮动作入口：普通模组调用combat()，联袂模组调用tick()。
        if self.active_combat is self.lmyy_combat:
            return self.lmyy_combat.tick()
        return self.combat_skill.combat()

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

    def _rotate_view_to_middle_by_color(self, color_dict, color_name, behind=False):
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

    def go_in_level(self):
        if self.level == "螺旋迷境":
            return self.lxmj_enter_level()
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
            if self.is_text_re_in_ocr(rect=[975,601,1269,672], pattern="[开始探索]+"):
                print("开始挑战")
                self.click_until_color(common_color, "角色血条-绿色", 1118,635, out_time=60)
            elif self.is_text_re_in_ocr(rect=[112,577,1195,701], pattern="[前往]+"):
                print("挑战成功，继续挑战")
                self.click_until_color(common_color, "角色血条-绿色", 300,630, out_time=60)
            elif self.is_text_re_in_ocr(rect=[112,577,1195,701], pattern="[再次挑战]+"):
                print("挑战失败，继续挑战")
                self.click_until_color(common_color, "角色血条-绿色", 791,632, out_time=60)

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
        elif self.level == "螺旋迷境":
            if not self.is_lxmj_selection():
                if self.get_lxmj_result() is None and not self.quit_level():
                    return False
                if not self.is_lxmj_selection():
                    # 成功/失败结算共用左侧退出按钮，不点击右侧前往其他层。
                    self.click(480, 632, after_sleep=0.5)
                    started = self.time()
                    while self.time() - started < 30:
                        screen.cache(False)
                        if self.is_lxmj_selection():
                            break
                        self.sleep(0.5)
                    else:
                        print("螺旋迷境结算退出未确认")
                        return False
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
            (("雪国的野兽", "雪国野兽"), "雪国的野兽"),
            (("炼火的典狱长", "炼火典狱长"), "炼火的典狱长"),
            (("历战者",), "历战者"),
            (("蒙恩的审判官", "审判官"), "蒙恩的审判官"),
            (("欺惑者哈洛吉", "哈洛吉"), "欺惑者哈洛吉"),
            (("西比尔",), "西比尔"),
            (("巨噬者",), "巨噬者"),
            (("蒙恩的苦修士", "苦修士"), "蒙恩的苦修士"),
            (("蜕生者",), "蜕生者"),
            (("羽化者",), "羽化者"),
            (("兔妈妈",), "兔妈妈"),
            (("神秘怪物",), "神秘怪物"),
        )
        for keywords, boss_name in boss_names:
            if self.lxmj_text_matches_phrase(text, keywords):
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

    def read_next_map_dis(self, max_regions=2):
        """用MLKit读取当前任务图标下方距离，返回整数米数；未识别到返回None。

        map_label为当前截图的图标坐标（含x/y）。最多识别两个裁剪区域，
        不转镜头、不移动、不复用旧距离；超过200米需扩大区域重读一致才接受。
        """
        map_label = self.await_until_color(common_color, "任务黄色图标")
        if map_label is None:
            return None
        x, y = round(map_label.x), round(map_label.y)
        large_distance = None
        for half_width, top, bottom in [(50, 10, 55), (70, 5, 70)][:max(0, min(2, max_regions))]:
            rect = [max(0, x - half_width), max(0, y + top),
                    min(self.screen_width, x + half_width), min(self.screen_height, y + bottom)]
            if rect[0] >= rect[2] or rect[1] >= rect[3]:
                continue
            try:
                texts = [item.text for item in self.ocr(rect=rect) or []]
            except Exception as error:
                print(f"下一地点距离MLKit识别异常：{error}")
                continue
            print(f"下一地点距离MLKit：范围={rect}，原文={texts}")
            distances = set()
            for text in texts:
                # 必须带单位，拒绝裸数字伤害、小数和负数；不倒序或补猜漏掉的数字。
                for match in re.finditer(r"(?<![\d.,A-Za-z+\-])(\d{1,4})\s*(?:米|[mM])(?![A-Za-z\d])", text):
                    distances.add(int(match.group(1)))
            if len(distances) != 1:
                continue
            distance = distances.pop()
            if large_distance is not None:
                if abs(distance - large_distance) <= 3:
                    return distance
                print(f"下一地点距离重读不一致：{large_distance}米/{distance}米")
                return None
            if distance <= 200:
                return distance
            # 200米仅是重读阈值，不是地图距离上限；单区域模式下不接受未复核的大读数。
            large_distance = distance
        return None

    def get_lxmj_result(self):
        # 三态返回：None未结算、True成功、False失败。调用方必须用is not None，
        # 不能写if result，否则失败结算False会被当成“还没结束”。
        # 使用螺旋迷境专用取色再复核文字，避免沿用普通副本按钮误判。
        # 本方法只识别，不点击前往/再次挑战，具体离开或重试仍由任务流程负责。
        if self.lxmj_result is not None:
            return self.lxmj_result
        if self.find_my_color(anhei_color, "螺旋迷境-战斗成功"):
            if self.is_text_re_in_ocr(rect=[629, 594, 958, 673], pattern="前往"):
                self.lxmj_result = True
                return True
        if self.find_my_color(anhei_color, "螺旋迷境-战斗失败"):
            if self.is_text_re_in_ocr(rect=[301, 557, 1065, 718], pattern="再次挑战"):
                self.lxmj_result = False
                return False
        return None

    def go_to_lxmj_boss(self, confirmation_open=False):
        self.boss_entry_active = True
        try:
            return self._enter_lxmj_boss(confirmation_open=confirmation_open)
        finally:
            self.boss_entry_active = False

    def lxmj_get_level_map(self):
        """获取螺旋迷境当前地图"""
        """山地:0  初始距离小于20米"""
        """宫殿:1  初始距离大于20米"""
        samples = []
        for sample_index in range(5):
            dis = self.read_next_map_dis()
            if dis is not None:
                kind = "mountain" if dis < 20 else "palace"
                samples.append((kind, dis))
                print("LXMJ_MAP_SAMPLE", sample_index + 1, kind, dis)
            if sample_index < 4:
                self.sleep(0.35)
        kinds = [item[0] for item in samples]
        if len(kinds) < 3:
            print("地图类型采样不足，停止本局", samples)
            self.lxmj_map_class = "unknown"
            return -1
        selected = max(("mountain", "palace"), key=kinds.count)
        if kinds.count(selected) < 3:
            print("地图类型采样不一致，停止本局", samples)
            self.lxmj_map_class = "unknown"
            return -1
        print("LXMJ_MAP_CLASSIFIED", selected, samples)
        self.lxmj_map_class = selected
        if selected == "mountain":
            self.lxmj_map_0_lx = "0-0"
            return 0
        return 1

    def lxmj_walk_to_rwdd(self):
        """固定路线未到达时，按新图标坐标短走并进行有限次数的小幅脱困。"""
        print("开始自适应直走前往任务地点")
        down_recovery_used = False
        last_point = None
        stagnant = 0
        recovery_count = 0
        missing_count = 0
        for index in range(20):
            if self.lxmj_find_ocr_phrase(
                    rect=[460, 185, 830, 235], phrases=("首领出现", "前往击杀", "前往首领")):
                print("LXMJ_RECOVERY_PORTAL_READY")
                return True
            if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="解锁.*进度"):
                print("自适应直走激活成功", index)
                return True
            screen.cache(False)
            point = self.find_my_color(common_color, "任务黄色图标")
            if point is None:
                # Short fresh-frame reads before changing the view; never walk blind.
                for _ in range(3):
                    self.sleep(0.3)
                    screen.cache(False)
                    point = self.find_lxmj_marker()
                    if point:
                        break
                if point is None:
                    missing_count += 1
                    if missing_count == 3:
                        print("LXMJ_RECOVERY_OCCLUDED_RETREAT", self.lxmj_transfers)
                        self.walk_to_s(walk_time=700)
                        self.rotate_view_to_top(40, dur=200, after_sleep=0.2)
                        self.action_jump_fly(after_sleep=0.5)
                    if index % 3 == 0:
                        self.rotate_view_to_down(150, dur=350, after_sleep=0.3)
                    elif index % 3 == 1:
                        self.rotate_view_to_right(120, dur=350, after_sleep=0.3)
                    else:
                        self.rotate_view_to_left(240, dur=500, after_sleep=0.3)
                    continue
            if point:
                missing_count = 0
                if point.y >= 470:
                    print("LXMJ_RECOVERY_REAR_MARKER", point.x, point.y)
                    self.rotate_view_to_middle_by_color(common_color, "任务黄色图标", behind=True)
                else:
                    self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                point = self.find_lxmj_marker()
                if point is None:
                    continue
                if last_point and abs(point.x-last_point.x) < 12 and abs(point.y-last_point.y) < 12:
                    stagnant += 1
                else:
                    stagnant = 0
                last_point = point
                if stagnant >= 2 and recovery_count < 3:
                    print("LXMJ_STUCK_RECOVERY", self.lxmj_transfers, recovery_count, point.x, point.y)
                    if recovery_count == 1:
                        self.walk_to_s(walk_time=800)
                        self.walk_to_a(walk_time=700)
                    elif recovery_count == 2:
                        self.walk_to_s(walk_time=800)
                        self.walk_to_d(walk_time=1400)
                    self.rotate_view_to_top(40, dur=200, after_sleep=0.2)
                    self.action_jump_fly(after_sleep=0.35)
                    self.skill_e(dur=2000, after_sleep=1.5)
                    self.combat_left_click()
                    self.sleep(0.8)
                    recovery_count += 1
                    stagnant = 0
                    last_point = None
                    continue
                if index >= 2 and point.y <= 220 and not down_recovery_used:
                    print("LXMJ_ADAPTIVE_PITCH_RECOVERY", index, point.x, point.y)
                    self.rotate_view_to_down(350, dur=500, after_sleep=0.4)
                    down_recovery_used = True
            self.sleep(0.3)
            self.walk_to_w(walk_time=1000)
            self.sleep(0.5)
            if index % 3 == 2:
                self.route_checkpoint("adaptive_walk_%02d" % (index + 1))
        self.sleep(0.4)
        return bool(self.is_text_re_in_ocr(rect=[157,148,392,205], pattern="解锁.*进度") or
                    self.lxmj_find_ocr_phrase(
                        rect=[460, 185, 830, 235],
                        phrases=("首领出现", "前往击杀", "前往首领")))


    def lxmj_go_to_next_map_sd(self, now_level_map):
        self.lxmj_transfers += 1
        print("LXMJ_TRANSFER_START", self.lxmj_transfers)
        if now_level_map > 0:
            print("LXMJ_WAIT_FOR_REMAINING_ENEMIES", now_level_map)
            if not self.lxmj_wait_for_minimap_enemies(timeout=75):
                return False, now_level_map
            # 清掉残怪可能触发首领或下一波，先重新判断阶段再消耗路线序号。
            if (self.get_lxmj_result() is not None or self.lxmj_find_ocr_phrase(
                    rect=[460, 185, 830, 235], phrases=("首领出现", "前往击杀", "前往首领")) or
                    self.is_text_re_in_ocr(rect=[157,148,392,205], pattern='解锁.*进度')):
                print('LXMJ_PHASE_CHANGED_DURING_ENEMY_WAIT', now_level_map)
                return True, now_level_map
        self.route_active = True
        self.route_reached = False
        self.route_action_count = 0
        self.route_check_count = 0
        self.route_progress_streak = 0
        self.route_saw_progress_clear = False
        self.route_initial_progress = bool(self.is_text_re_in_ocr(
            rect=[157, 148, 392, 205], pattern="解锁.*进度"))
        print("LXMJ_ROUTE_MODE", self.checkpoint_mode, "step", now_level_map,
              "initial_progress", self.route_initial_progress)
        try:
            if now_level_map >= 6:
                for index in range(12):
                    if self.is_text_re_in_ocr(rect=[157,148,392,205], pattern="解锁.*进度") or self.lxmj_find_ocr_phrase(
                        rect=[460, 185, 830, 235], phrases=("首领出现", "前往击杀", "前往首领")):
                        return True, now_level_map+1
                    if self.find_lxmj_marker() is None:
                        self.sleep(0.3)
                        continue
                    self.rotate_view_to_middle_by_color(common_color,"任务黄色图标",behind=True)
                    self.action_jump_fly(after_sleep=1.2)
                    if index in (3,7):
                        self.rotate_view_to_top(40,dur=200,after_sleep=0.2)
                        self.action_jump_fly(after_sleep=0.35)
                        self.skill_e(dur=2000,after_sleep=1)
                        self.combat_left_click()
                ok=self.lxmj_walk_to_rwdd()
                result=(ok, now_level_map+1 if ok else now_level_map)
            else:
                result = self._lxmj_run_fixed_route(now_level_map)
        finally:
            self.route_active = False
            print("LXMJ_ROUTE_MODE_RESULT", self.checkpoint_mode, "step", now_level_map,
                  "actions", self.route_action_count, "checks", self.route_check_count,
                  "stopped_for_progress", self.route_reached)
        return result

    def commbat_lxmj(self):
        # 当前只实现山地两条路线，宫殿识别后直接退出重开。
        # 山地：2条路线
        # (1)前 左 前 右 前
        # (2)前 左  前  左  右  前
        # 宫殿

        now_level_map = 0               # 当前第几个地点
        combat_started = self.time()    # 战斗开始时间
        boss_entered = False
        boss_entry_checked_at = None

        # 识别当前地图
        level_map = self.lxmj_get_level_map()
        if level_map == -1:
            print("未知地图，退出")
            if self.quit_level():
                print("LXMJ_UNKNOWN_MAP_REROLL_DONE")
                return "UNKNOWN_REROLL"
            return False
        if level_map == 1:
            print("LXMJ_PALACE_REROLL_START")
            if self.quit_level():
                print("LXMJ_PALACE_REROLL_DONE")
                return "PALACE_REROLL"
            print("LXMJ_PALACE_REROLL_FAILED")
            return "PALACE_EXIT_FAILED"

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

            # The boss portal takes precedence over ordinary route markers.
            if not boss_entered and (boss_entry_checked_at is None or self.time() - boss_entry_checked_at >= 1):
                boss_entry_checked_at = self.time()
                confirmation = self.lxmj_find_ocr_phrase(
                    rect=[480, 310, 830, 370], phrases=("快速移动", "快速移动确认"))
                banner = confirmation or self.lxmj_find_ocr_phrase(
                    rect=[460, 185, 830, 235], phrases=("首领出现", "前往击杀", "前往首领"))
                if banner:
                    if not self.go_to_lxmj_boss(confirmation_open=bool(confirmation)):
                        return False
                    boss_entered = True
                    continue

            if boss_entered:
                self.combat_tick()
                self.sleep(0.1)
                continue

            # 前往下一地图
            if self.is_text_re_in_ocr(rect=[144, 141, 350, 218], pattern="前往"):
                self.sleep(2)
                if level_map == 0:
                    status_,now_level_map = self.lxmj_go_to_next_map_sd(now_level_map)
                    if not status_:
                        print("寻路失败，结束")
                        return False
                elif level_map == 1:
                    print("宫殿地图退出重开，忽略该局")
                    return "PALACE_REROLL"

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
        if self.level == "螺旋迷境":
            text = (f"当前任务：{self.task_name}-螺旋迷境  "
                    f"次数：{self.level_finish_count}/{self.level_max_count}  "
                    f"成功：{self.level_ok_count}  失败：{self.level_faile_count}  "
                    f"宫殿跳过：{self.lxmj_palace_skip_count}  识别重开：{self.lxmj_unknown_skip_count}")
        elif self.level.startswith("梦魇迷境"):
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

            self.lxmj_palace_skip_count = 0
            self.lxmj_unknown_skip_count = 0
            self.get_level_type()
            # 轮次仅对扼守、探险生效；旧配置缺少 boci 时按单轮执行
            if self.level_type in ['探险', '扼守']:
                self.level_boci = normalize_wave_count(item.get("boci", 1), "暗黑四轮次")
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
                if self.level == "螺旋迷境":
                    if not self.lxmj_record_result(res):
                        return False
                    continue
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

    def find_lxmj_marker(self):
        """用黄色菱形轮廓识别任务图标，排除金色场景纹理。"""
        frame = screen.capture_cv()
        if frame is None:
            return None
        left, top, right, bottom = 197, 90, 1195, 651
        blue, green, red = cv2.split(frame[top:bottom, left:right])
        mask = ((red >= 210) & (green >= 180) & (blue <= 240)
                & (green.astype("int16") - blue >= 18)).astype("uint8") * 255
        candidates = []
        for contour in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]:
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
            tips = [(cx, y), (cx, y + height - 1), (x, cy), (x + width - 1, cy)]
            error = sum(min(abs(float(px) - tx) + abs(float(py) - ty) for tx, ty in tips)
                        for px, py in vertices[:, 0, :])
            if error <= 12:
                candidates.append((error, round(cx + left), round(cy + top)))
        if not candidates:
            return None
        if getattr(self, 'boss_entry_active', False):
            forward = [value for value in candidates
                       if abs(value[1] - self.center_x) <= 120 and 180 <= value[2] <= 460]
            if forward:
                candidates = forward
        _, x, y = min(candidates)
        return SimpleNamespace(x=x, y=y)

    def is_lxmj_selection(self):
        local = self.ocr(rect=[976, 600, 1275, 671]) or []
        full = self.ocr(rect=[0, 0, 1280, 720]) or []
        texts = [item.text for item in local + full]
        if any(re.search(r"开始.{0,2}(探索|採索|採素)", value) for value in texts):
            return True
        combined = " ".join(texts)
        selection_anchors = ("100层" in combined and "挑战详情" in combined and
                             "生存挑战" in combined and
                             ("敏捷挑战" in combined or "开始" in combined))
        return selection_anchors

    def route_checkpoint(self, label):
        """分组动作后重新检查进度，短暂等帧，避免卡顿时重复移动。"""
        self.sleep(0.18)
        progress_seen = False
        marker = None
        for index in range(3):
            screen.cache(False)
            progress = bool(self.is_text_re_in_ocr(
                rect=[157, 148, 392, 205], pattern="解锁.*进度"))
            marker = self.find_my_color(common_color, "任务黄色图标")
            if self.route_initial_progress and not progress:
                self.route_saw_progress_clear = True
            valid_new_progress = progress and (not self.route_initial_progress or self.route_saw_progress_clear)
            self.route_progress_streak = self.route_progress_streak + 1 if valid_new_progress else 0
            progress_seen = progress_seen or valid_new_progress
            print("LXMJ_ROUTE_CHECKPOINT", self.checkpoint_mode, label, index + 1,
                  "progress", progress, "marker", (marker.x, marker.y) if marker else None)
            if self.route_progress_streak >= 2:
                self.route_reached = True
                break
            if marker:
                break
            self.sleep(0.35)
        self.route_check_count += 1
        return progress_seen

    def route_action(self, label, callback, *args, **kwargs):
        if self.route_action_depth:
            return callback(*args, **kwargs)
        if self.route_reached:
            print("LXMJ_ROUTE_ACTION_SKIPPED_AFTER_PROGRESS", label)
            return None
        self.route_action_depth += 1
        try:
            result = callback(*args, **kwargs)
        finally:
            self.route_action_depth -= 1
        self.route_action_count += 1
        should_check = (self.checkpoint_mode == "step" or self.route_action_count % 3 == 0)
        if should_check:
            self.route_checkpoint(label)
        return result

    def action_jump_fly(self, *args, **kwargs):
        if not self.route_active:
            return super().action_jump_fly(*args, **kwargs)
        return self.route_action("jump_fly", super().action_jump_fly, *args, **kwargs)

    def walk_to_w(self, *args, **kwargs):
        if not self.route_active:
            return super().walk_to_w(*args, **kwargs)
        return self.route_action("walk_w", super().walk_to_w, *args, **kwargs)

    def walk_to_s(self, *args, **kwargs):
        if not self.route_active:
            return super().walk_to_s(*args, **kwargs)
        return self.route_action("walk_s", super().walk_to_s, *args, **kwargs)

    def walk_to_a(self, *args, **kwargs):
        if not self.route_active:
            return super().walk_to_a(*args, **kwargs)
        return self.route_action("walk_a", super().walk_to_a, *args, **kwargs)

    def walk_to_d(self, *args, **kwargs):
        if not self.route_active:
            return super().walk_to_d(*args, **kwargs)
        return self.route_action("walk_d", super().walk_to_d, *args, **kwargs)

    def rotate_view_to_middle_by_color(self, *args, **kwargs):
        if not self.route_active:
            return self._rotate_view_to_middle_by_color(*args, **kwargs)
        return self.route_action("align_marker", self._rotate_view_to_middle_by_color,
                                 *args, **kwargs)

    def rotate_view_to_right(self, *args, **kwargs):
        if not self.route_active:
            return super().rotate_view_to_right(*args, **kwargs)
        return self.route_action("rotate_right", super().rotate_view_to_right,
                                 *args, **kwargs)

    def lxmj_minimap_enemy_state(self, frame=None):
        """识别小地图圆域内红色敌人标记，排除玩家中心和金色任务图标。"""
        if frame is None:
            screen.cache(False)
            frame = screen.capture_cv()
        if frame is None or frame.shape[0] < 190 or frame.shape[1] < 200:
            return None
        crop = frame[40:190, 49:199]
        blue, green, red = cv2.split(crop)
        hue = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)[:, :, 0]
        red_mask = ((red > 145) & (red.astype("int16") - green > 60)
                    & (red.astype("int16") - blue > 35)
                    & ((hue <= 13) | (hue >= 170))).astype("uint8") * 255
        circular_mask = np.zeros(red_mask.shape, dtype="uint8")
        cv2.circle(circular_mask, (124 - 49, 113 - 40), 75, 255, -1)
        cv2.circle(circular_mask, (124 - 49, 113 - 40), 9, 0, -1)
        minimap_red = cv2.bitwise_and(red_mask, circular_mask)
        count, labels, stats, centers = cv2.connectedComponentsWithStats(minimap_red, 8)
        dots = 0
        pixels = 0
        points = []
        for index in range(1, count):
            left, top, width, height, area = [int(value) for value in stats[index]]
            cx, cy = centers[index]
            radius = math.hypot(cx + 49 - 124, cy + 40 - 113)
            if area >= 5 and width <= 24 and height <= 24 and 9 < radius < 75:
                dots += 1
                pixels += area
                points.append([round(float(cx + 49),1),round(float(cy + 40),1),area])
        return {"dots": dots, "pixels": pixels, "enemy_present": dots > 0, "points": points}

    def lxmj_wait_for_minimap_enemies(self, timeout=75):
        """有残怪继续攻击，连续三次新截图无红点后才允许前往下一地点。"""
        deadline = self.time() + timeout
        clear_streak = 0
        sample = 0
        while self.time() < deadline:
            result = self.get_lxmj_result()
            if result is not None:
                print("LXMJ_ENEMY_WAIT_RESULT_VISIBLE", result)
                return True
            state = self.lxmj_minimap_enemy_state()
            sample += 1
            if state is None:
                clear_streak = 0
                print("LXMJ_MINIMAP_ENEMY_UNKNOWN", sample)
            elif state["enemy_present"]:
                clear_streak = 0
                print("LXMJ_MINIMAP_ENEMIES_REMAIN", sample, state["dots"], state["pixels"], state["points"])
                self.combat_tick()
            else:
                clear_streak += 1
                print("LXMJ_MINIMAP_CLEAR_SAMPLE", sample, clear_streak)
                if clear_streak >= 3:
                    print("LXMJ_MINIMAP_ENEMIES_CLEARED", sample)
                    return True
            self.sleep(0.8)
        print("LXMJ_MINIMAP_CLEAR_TIMEOUT", timeout)
        return False

    def lxmj_choose_mountain_branch(self, timeout=12):
        """连续三帧确认同一侧路线，图标丢失或模糊时清空候选。"""
        started=self.time()
        votes=[]
        while self.time()-started<timeout:
            point=self.find_lxmj_marker()
            if point:
                side='right' if point.x>=720 else 'left' if point.x<=560 else None
                print('LXMJ_BRANCH_VOTE',point.x,point.y,side)
                if side:
                    votes=(votes+[side])[-5:]
                    if len(votes) >= 3 and votes[-3:] == [side] * 3:
                        return side
                else:
                    votes = []
            else:
                votes = []
            self.sleep(0.25)
        return None

    def find_my_color(self, color_dict, color_name):
        if self.level == "螺旋迷境" and color_dict is common_color and color_name == "任务黄色图标":
            return self.find_lxmj_marker()
        return super().find_my_color(color_dict, color_name)

    def lxmj_read_stable_purple_class(self):
        """多次采样紫色地标，以至少三票相同的类别选择互斥动作。"""
        samples = []
        for sample_index in range(5):
            try:
                value = Colors.count("#9B85CE", sim=0.9)
                if isinstance(value, (int, float)):
                    samples.append(int(value))
                    print("山地紫色采样", sample_index + 1, int(value))
            except Exception as error:
                print("山地紫色采样异常", sample_index + 1, error)
            if sample_index < 4:
                self.sleep(0.25)
        if len(samples) < 3:
            print("山地紫色采样不足，停止本段路线")
            return None
        classes = ["bridge" if value >= 120000 else "near" if value >= 22000 else "far"
                   for value in samples]
        selected = max(("bridge", "near", "far"), key=classes.count)
        if classes.count(selected) < 3:
            print("山地紫色采样不稳定", samples, classes)
            return None
        stable_values = sorted(value for value, kind in zip(samples, classes) if kind == selected)
        result = stable_values[len(stable_values) // 2]
        print("山地紫色分类", selected, "中位数", result, "样本", samples)
        return selected, result

    def _lxmj_run_fixed_route(self,now_level_map):
        """
        螺旋迷境 山地 前往下一任务地点
        now_level_map:当前是第几个任务
        """
        print(f"开始前往下一任务地点，当前任务地点:{now_level_map}")
        if now_level_map == 0:
            self.action_jump_fly(after_sleep=1.5)
            self.action_jump_fly(after_sleep=1.5)
        elif now_level_map == 1:
            for i in range(2):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)

            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(0.5)

            for i in range(4):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
            if not self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="解锁.*进度"):
                self.walk_to_s(walk_time=1000)
                self.sleep(1)
                self.walk_to_d(walk_time=1000*1.5)
                self.sleep(0.5)
                self.walk_to_w(walk_time=1000*2)
                self.sleep(0.5)
                self.walk_to_a(walk_time=1000)
                self.sleep(0.5)

        elif now_level_map == 2:
            for i in range(2):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(0.5)
            for i in range(5):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
            self.walk_to_d(walk_time=1000)
            self.sleep(0.5)
            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(0.5)
            for i in range(3):
                if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="解锁.*进度"):
                    break
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                self.action_jump_fly(after_sleep=2)
            self.sleep(0.5)
        elif now_level_map == 3:
            for i in range(3):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)

            #
            purple_sample = self.lxmj_read_stable_purple_class()
            if purple_sample is None:
                return False, now_level_map
            purple_class, res = purple_sample
            if purple_class == "bridge":
                status_ = 0
                self.walk_to_a(walk_time=1000)
                self.sleep(0.5)
                self.walk_to_d(walk_time=1000)
                self.sleep(0.5)
            elif purple_class == "near":
                status_ = 1
                self.walk_to_s(walk_time=1000)
                self.sleep(0.5)
                self.walk_to_a(walk_time=1000)
                self.sleep(0.5)
            else:
                status_ = 2
                self.walk_to_s(walk_time=1000)
                self.sleep(0.5)
                self.walk_to_a(walk_time=2000)
                self.sleep(0.5)

            if status_ in [1,2]:
                self.action_jump_fly(after_sleep=2)
                self.action_jump_fly(after_sleep=2)
                self.action_jump_fly(after_sleep=3)
                self.walk_to_d(walk_time=1000)
                self.sleep(0.5)
                # self.action_jump_fly(after_sleep=2)
                # self.action_jump_fly(after_sleep=2)

            for i in range(4):
                if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="解锁.*进度"):
                    break
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
        elif now_level_map == 4:
            # 这里会有两条线，先判断,右-前或者左-右-前
            route_side = self.lxmj_choose_mountain_branch()
            if route_side is None:
                print("第四任务地点路线不确定，结束本局并保留现场")
                return False, now_level_map

            if route_side == "right":
                # 右边，连续多帧确认后锁定路线
                self.lxmj_map_0_lx = "0-0"
                self.walk_to_s(walk_time=1000 * 3)
                self.sleep(0.5)
                self.walk_to_s(walk_time=1000 * 2)
                self.sleep(0.5)
                self.walk_to_d(walk_time=1000 * 3)
                self.sleep(0.5)
                for i in range(2):
                    self.rotate_view_to_right(200, after_sleep=1)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(3):
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(5):
                    if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="解锁.*进度"):
                        break
                    self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                    self.sleep(0.5)
                    self.action_jump_fly(after_sleep=2)
            else:
                # 左边
                self.lxmj_map_0_lx = "0-1"
                for i in range(2):
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(5):
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)
                self.walk_to_d(walk_time=1000)
                self.sleep(0.5)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(4):
                    self.action_jump_fly(after_sleep=2)
        elif now_level_map == 5:
            if self.lxmj_map_0_lx == "0-0":
                for i in range(3):
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)

                #
                purple_sample = self.lxmj_read_stable_purple_class()
                if purple_sample is None:
                    return False, now_level_map
                purple_class, res = purple_sample
                if purple_class == "bridge":
                    status_ = 0
                    self.walk_to_a(walk_time=1000)
                    self.sleep(0.5)
                elif purple_class == "near":
                    status_ = 1
                    self.walk_to_s(walk_time=1000)
                    self.sleep(0.5)
                    self.walk_to_a(walk_time=1000)
                    self.sleep(0.5)
                else:
                    status_ = 2
                    self.walk_to_s(walk_time=1000)
                    self.sleep(0.5)
                    self.walk_to_a(walk_time=2000)
                    self.sleep(0.5)

                self.action_jump_fly(after_sleep=2)

                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)

                self.action_jump_fly(after_sleep=3)

                if status_ in [1, 2]:
                    self.walk_to_d(walk_time=1000)
                    self.sleep(0.5)

                for i in range(3):
                    if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="解锁.*进度"):
                        break
                    self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                    self.sleep(0.5)
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)
            elif self.lxmj_map_0_lx == "0-1":
                # 右
                self.walk_to_s(walk_time=1000 * 2)
                self.sleep(0.5)
                self.walk_to_s(walk_time=1000 * 2)
                self.sleep(0.5)
                self.walk_to_d(walk_time=1000 * 2)
                self.sleep(0.5)
                for i in range(2):
                    self.rotate_view_to_right(200, after_sleep=1)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(3):
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(5):
                    if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="解锁.*进度"):
                        break
                    self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                    self.sleep(0.5)
                    self.action_jump_fly(after_sleep=2)




        # 防止没有激活
        if not self.is_text_re_in_ocr(rect=[157,148,392,205], pattern="解锁.*进度"):
            print("未到达任务地点")
            if not self.lxmj_walk_to_rwdd():
                # 前往任务地点失败，直接返回原始第几个任务
                return False,now_level_map

        now_level_map += 1
        return True,now_level_map

    def _enter_lxmj_boss(self, confirmation_open=False):
        # 首领入口完整流程：前往→确认快速移动→等待场景就绪→激活→确认BOSS。
        # confirmation_open=True兼容用户已手动点前往的情况，避免再次点穿弹窗。
        # 游戏自绘界面：按钮位置和文字区域来自提供的1280x720截图。
        # True表示首领已激活或已成功结算；False表示失败结算或流程超时。
        if not confirmation_open:
            print("首领出现，点击前往")
            if not self.lxmj_click_until_ocr_phrase(
                    640, 255, rect=[480, 310, 830, 370],
                    phrases=("快速移动", "快速移动确认"), time_out=8):
                print("未出现快速移动确认框")
                return False

        buttons = self.lxmj_find_ocr_phrase(
            rect=[650, 400, 945, 460], phrases=("确定", "确认"))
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
            if self.lxmj_find_ocr_phrase(
                    rect=[480, 310, 830, 370], phrases=("快速移动", "快速移动确认")):
                stable_checks = 0
                self.sleep(0.3)
                continue
            if self.lxmj_find_ocr_phrase(
                    rect=[460, 185, 830, 235], phrases=("首领出现", "前往击杀", "前往首领")):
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

        # 暂时沿用芙洛拉8-1，不额外按Q；保留联袂模组切换入口供后续恢复。
        # self.lxmj_start_boss_combat()
        print("首领场景已就绪，执行两次螺旋跳")
        self.sleep(3)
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

    def lxmj_start_boss_combat(self):
        """每局只切换一次到联袂芙洛拉8-3首领连招。"""
        if self.lxmj_boss_combat_started:
            return
        self.lmyy_combat.configure("8-3")
        self.active_combat = self.lmyy_combat
        self.lxmj_boss_combat_started = True
        print("螺旋迷境首领阶段：切换芙洛拉联袂8-3")

    @staticmethod
    def lxmj_ocr_edit_distance(first, second, limit=1):
        """计算短OCR短语的编辑距离，并在超出容错时提前结束。"""
        if abs(len(first) - len(second)) > limit:
            return limit + 1
        previous = list(range(len(second) + 1))
        for row, first_char in enumerate(first, 1):
            current = [row]
            row_min = row
            for column, second_char in enumerate(second, 1):
                value = min(
                    current[column - 1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (first_char != second_char),
                )
                current.append(value)
                row_min = min(row_min, value)
            if row_min > limit:
                return limit + 1
            previous = current
        return previous[-1]

    def lxmj_text_matches_phrase(self, text, phrases):
        """对已识别文本做短语容错匹配，忽略空白和常见繁简字差异。"""
        character_map = {"動": "动", "確": "确", "認": "认", "領": "领", "現": "现"}
        text = "".join(str(text).split()).translate(str.maketrans(character_map))
        if not text:
            return False
        for phrase in phrases:
            target = "".join(str(phrase).split()).translate(str.maketrans(character_map))
            if not target:
                continue
            limit = 1
            min_length = max(1, len(target) - limit)
            max_length = len(target) + limit
            for start in range(len(text)):
                for length in range(min_length, max_length + 1):
                    candidate = text[start:start + length]
                    if self.lxmj_ocr_edit_distance(target, candidate, limit) <= limit:
                        return True
        return False

    def lxmj_find_ocr_phrase(self, rect, phrases):
        """在指定UI区域宽松识别短语，允许漏字、多字或一个错字。"""
        results = self.ocr(rect=rect) or []
        text = "".join("".join(str(item.text).split()) for item in results)
        return results if self.lxmj_text_matches_phrase(text, phrases) else []

    def lxmj_click_until_ocr_phrase(self, x, y, rect, phrases, time_out=8):
        """每三秒点击一次入口，并以宽松短语识别确认弹窗已打开。"""
        started = self.time()
        last_click = started - 3
        while self.time() - started < time_out:
            if self.lxmj_find_ocr_phrase(rect=rect, phrases=phrases):
                return True
            if self.time() - last_click >= 3:
                self.click(x, y)
                last_click = self.time()
            self.sleep(0.1)
        return False

    def lxmj_enter_level(self):
        """从选择页或结算页重开当前层；确认新副本HUD后重置本局状态。"""
        self.now_level_boci = 1
        started = self.time()
        clicked = False
        while self.time() - started < 12:
            screen.cache(False)
            if self.is_lxmj_selection():
                self.click(1118, 635, after_sleep=0.4)
                clicked = True
                break
            result = self.get_lxmj_result()
            if result is True:
                # 左侧回环只重开当前层，右侧“前往”会进入其他层。
                self.click(300, 632, after_sleep=0.4)
                clicked = True
                break
            if result is False:
                self.click(791, 632, after_sleep=0.4)
                clicked = True
                break
            self.sleep(0.4)
        if not clicked:
            print("螺旋迷境未确认选择页或结算页，进入失败")
            return False
        started = self.time()
        while self.time() - started < 60:
            screen.cache(False)
            if self.find_my_color(common_color, "角色血条-绿色"):
                self.sleep(2)
                self.lxmj_result = None
                self.lxmj_boss_combat_started = False
                self.boss_entry_active = False
                self.lxmj_transfers = 0
                self.route_active = False
                self.route_action_depth = 0
                self.set_skill_config()
                print("成功进入螺旋迷境，本局使用芙洛拉8-1")
                return True
            self.lxmj_dismiss_reward_warning()
            self.sleep(0.4)
        print("螺旋迷境进入副本后等待HUD超时")
        return False

    def lxmj_dismiss_reward_warning(self):
        texts = ' '.join(item.text for item in self.ocr(rect=[240, 290, 1040, 405]) or [])
        if '部分奖励' in texts and ('临时背包' in texts or '无法获取' in texts):
            print("螺旋迷境部分奖励无法获取，确认继续挑战")
            self.click(795, 437, after_sleep=0.5)
            return True
        return False

    def lxmj_record_result(self, result):
        """仅处理螺旋迷境统计；跳过地图不消耗次数，退出失败则停止任务。"""
        if result in ("PALACE_REROLL", "PALACE_EXIT_FAILED"):
            self.lxmj_palace_skip_count += 1
            self.refresh_log()
            if result == "PALACE_EXIT_FAILED":
                print("宫殿退出未确认，停止本任务；本次不计成功、失败或计划次数")
                return False
            print("宫殿已退出重开，不计成功、失败或计划次数")
            return True
        if result == "UNKNOWN_REROLL":
            self.lxmj_unknown_skip_count += 1
            self.refresh_log()
            print("地图未识别，退出重开，不计山地次数")
            return True
        self.level_finish_count += 1
        if result is True:
            self.level_ok_count += 1
        else:
            self.level_faile_count += 1
            if self.get_lxmj_result() is None:
                self.quit_level()
        self.refresh_log()
        return True
