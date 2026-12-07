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
        # if self.level == "螺旋迷境" and self.active_combat.skill_type == "8-1":
        #     if not self.find_my_color(common_color, "角色血条-绿色"):
        #         return False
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
        return Non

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
        self.lxmj_distance_checked_at = Non

    def get_lxmj_result(self):
        # 三态返回：None未结算、True成功、False失败。调用方必须用is not None，
        # 不能写if result，否则失败结算False会被当成“还没结束”。
        # 使用螺旋迷境专用取色再复核文字，避免沿用普通副本按钮误判。
        # 本方法只识别，不点击前往/再次挑战，具体离开或重试仍由任务流程负责。
        if self.find_my_color(anhei_color, "螺旋迷境-战斗成功"):
            if self.is_text_re_in_ocr(rect=[629, 594, 958, 673], pattern="[前往]+"):
                return True
        if self.find_my_color(anhei_color, "螺旋迷境-战斗失败"):
            if self.is_text_re_in_ocr(rect=[301, 557, 1065, 718], pattern="[再次挑战]+"):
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

    def lxmj_get_level_map(self):
        """获取螺旋迷境当前地图"""
        """山地:0  初始距离小于20米"""
        """宫殿:1  初始距离大于20米"""
        level_map = -1
        dis = self.read_next_map_dis()
        if dis is None:
            return level_map

        if dis < 20:
            print("当前地图：山地")
            level_map = 0
        else:
            level_map = 1
            print("当前地图：宫殿")

        return level_map

    def lxmj_walk_to_rwdd(self):
        """
        螺旋迷境走往任务地点
        """
        print("开始直走前往任务地点")
        for i in range(20):
            if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="[解锁进度]+"):
                print("直走激活成功")
                return True
            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(0.5)
            self.walk_to_w(walk_time=1000)
            self.sleep(1)

        return False


    def lxmj_go_to_next_map_sd(self,now_level_map):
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
            if not self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="[解锁进度]+"):
                self.action_jump_fly(after_sleep=2)

        elif now_level_map == 2:
            for i in range(2):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(0.5)
            for i in range(5):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(0.5)
            for i in range(3):
                self.action_jump_fly(after_sleep=2)
        elif now_level_map == 3:
            for i in range(3):
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
            self.walk_to_s(walk_time=1000*1)
            self.sleep(0.5)
            self.walk_to_a(walk_time=1000 * 3)
            self.sleep(0.5)
            self.action_jump_fly(after_sleep=2)

            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(0.5)

            self.action_jump_fly(after_sleep=3)
            self.walk_to_d(walk_time=1000)
            self.sleep(0.5)

            for i in range(3):
                if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="[解锁进度]+"):
                    break
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                self.action_jump_fly(after_sleep=2)
            self.sleep(1)
        elif now_level_map == 4:
            # 这里会有两条线，先判断,右-前或者左-右-前
            map_label = self.await_until_color(common_color, "任务黄色图标")
            if map_label is None:
                print("第四任务地点判断异常")
                return False,now_level_map

            if map_label.x > 750:
                # 右边
                # self.walk_to_s(walk_time=1000*5)
                # self.sleep(0.5)
                # self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                # self.sleep(0.5)
                # for i in range(3):
                #     self.action_jump_fly(after_sleep=2)
                # self.sleep(1)
                # self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                # self.sleep(0.5)
                # for i in range(5):
                #     if self.is_text_re_in_ocr(rect=[157, 148, 392, 205], pattern="[解锁进度]+"):
                #         break
                #     self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                #     self.sleep(0.5)
                #     self.action_jump_fly(after_sleep=2)

                self.walk_to_w(walk_time=1000 * 3)
                self.sleep(0.5)
                self.walk_to_d(walk_time=1000 * 7)
                self.sleep(0.5)
                self.walk_to_s(walk_time=1000 * 8)
                self.sleep(0.5)
            else:
                # 左边
                for i in range(2):
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(5):
                    self.action_jump_fly(after_sleep=2)
                self.sleep(1)
                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(0.5)
                for i in range(3):
                    self.action_jump_fly(after_sleep=2)


        # 防止没有激活
        if not self.is_text_re_in_ocr(rect=[157,148,392,205], pattern="[解锁进度]+"):
            print("未到达任务地点")
            if not self.lxmj_walk_to_rwdd():
                # 前往任务地点失败，直接返回原始第几个任务
                return False,now_level_map

        now_level_map += 1
        return True,now_level_map

    def commbat_lxmj(self):
        # 螺旋迷境一共只有两个地图
        # 山地：2条路线
        # (1)前 左 前 右 前
        # (2)前 左  前  左  右  前
        # 宫殿

        now_level_map = 0               # 当前第几个地点
        combat_started = self.time()    # 战斗开始时间
        is_boss_combat = False          # boss战斗

        # 识别当前地图
        level_map = self.lxmj_get_level_map()
        if level_map == -1:
            print("未知地图，退出")
            return False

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

            # # 首领入口优先于普通转场；进入首领阶段后不再重复传送或跳跃。
            # if not boss_entered and (boss_entry_checked_at is None or self.time() - boss_entry_checked_at >= 1):
            #     boss_entry_checked_at = self.time()
            #     confirmation = self.is_text_re_in_ocr(rect=[480, 310, 830, 370], pattern="[快速移动]+")
            #     banner = confirmation or self.is_text_re_in_ocr(rect=[460, 185, 830, 235],
            #                                                     pattern="(首领出现|前往击杀)")
            #     if banner:
            #         if not self.go_to_lxmj_boss(confirmation_open=bool(confirmation)):
            #             return False
            #         boss_entered = True
            #         travelling = False
            #         travel_end_checks = 0
            #         continue
            #
            # # 进入首领战后跳过普通导航和入口检测，仍在每轮最前面优先检查成功/失败结算。
            # if boss_entered:
            #     self.combat_tick()
            #     self.sleep(0.1)
            #     continue

            # 前往下一地图
            if self.is_text_re_in_ocr(rect=[144, 141, 350, 218], pattern="[前往]+"):
                self.sleep(2)
                if level_map == 0:
                    status_,now_level_map = self.lxmj_go_to_next_map_sd(now_level_map)
                    if not status_:
                        print("寻路失败，结束")
                        return False
                elif level_map == 1:
                    pass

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
