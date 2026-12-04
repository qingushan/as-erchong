from ...res.task.BaseTask import BaseTask
from ...res.combat.local.CombatSkillController import CombatSkillController
from ...res.combat.local.LMYYCombatController import LMYYCombatController
from ...res.assets.color import *

import json
import math
import re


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

        self.open_box = 0   # 开启宝箱次数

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
        # 每条任务独立选择技能模组；旧配置继承原全局主控。
        skill_type = None
        role = item["role"]
        if role == "8":
            # 芙洛拉完整复用联袂 8-3，魔灵也沿用该模组默认参数。
            self.active_combat = self.lmyy_combat
            self.lmyy_combat.configure("8-3")
            return True

        self.active_combat = self.combat_skill
        if role in ["0","2","1"]:
            skill_type = {'0': '0','2': '2-1', '1': '1-1'}.get(role, '0')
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
        # 委托和梦魇迷境共用角色分发。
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

        self.click_until_ocr(x=x, y=y, rect=[905,71,1273,635], pattern="(步入梦乡|旅程任务|升华天赋|背包)")
        self.sleep(1)

        print(f"成功进入---{self.task_name}")
        return True

    def go_to_level_name(self):
        # 前往副本类型
        if self.level == '委托-探险':
            self.click_until_ocr(331,357,rect=[823,514,1144,565],pattern="[开始挑战]+")
            self.sleep(1)
            self.sleep(2)
        elif self.level == '委托-扼守':
            self.click_until_ocr(331, 357, rect=[823, 514, 1144, 565], pattern="[开始挑战]+")
            self.sleep(1)
            self.click(321,644,after_sleep=2)
        elif self.level == '委托-驱离':
            self.click_until_ocr(331, 357, rect=[823, 514, 1144, 565], pattern="[开始挑战]+")
            self.sleep(1)
            self.click(514,643,after_sleep=2)
        elif self.level.startswith("梦魇迷境"):
            self.click_until_ocr(395, 476, rect=[969,469,1271,571], pattern="[打开宝箱前往挑战]+")
            self.sleep(1)
            if self.level == "梦魇迷境-西比尔":
                self.sleep(1)
            elif self.level == "梦魇迷境-神秘怪物":
                self.click(315,645, after_sleep=2)
            elif self.level == "梦魇迷境-羽化者":
                self.click(511,644, after_sleep=2)
            elif self.level == "梦魇迷境-雪国的野兽":
                self.click(709,643, after_sleep=2)
            elif self.level == "梦魇迷境-典狱长":
                self.click(908,647, after_sleep=2)
            elif self.level == "梦魇迷境-兔妈妈":
                self.click(1110,644, after_sleep=2)


        self.sleep(1)

    def go_in_level(self):
        # 进入副本
        self.now_level_boci = 1
        print(f"开始进入副本---{self.level}")
        if self.level.startswith("委托"):
            if self.is_text_re_in_ocr(rect=[823, 514, 1144, 565], pattern="[开始挑战]+"):
                print("开始挑战")
                self.click_until_color(common_color,"角色血条-绿色",964,538,out_time=60)
            elif self.is_text_re_in_ocr(rect=[661,630,1272,699], pattern="(再次进行|退出委托)"):
                print("继续挑战")
                self.click_until_color(common_color, "角色血条-绿色", 812,660, out_time=60)
        elif self.level.startswith("梦魇迷境"):
            if self.is_text_re_in_ocr(rect=[969,469,1271,571], pattern="[打开宝箱前往挑战]+"):
                print("开始挑战")
                self.click_until_color(common_color,"角色血条-绿色",1116,539,out_time=60)
            elif self.is_text_re_in_ocr(rect=[661,630,1272,699], pattern="(再次进行|退出委托)"):
                print("继续挑战")
                self.click_until_color(common_color, "角色血条-绿色", 812,660, out_time=60)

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
            rect = [12,214,285,399]
        elif self.level_type == '探险':
            pattern="(轮次|血清)"
            rect=[4,166,159,316]
        res = self.await_until_ocr(rect=rect,pattern=pattern,time_out=5)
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
            rect = [1059,545,1146,606]
        res = self.click_until_ocr(796,360,rect=rect,pattern="快")
        if not res:
            print("开锁失败")
            self.click(1227,44)
            self.sleep(2)
            return False
        self.sleep(1)
        self.click(1172,580)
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
                self.click_color_to_color(common_color, "副本退出-再次进行", common_color, "左上角红色退出", x=1141, y=672,out_time=60)
                self.sleep(1)

            self.click_until_ocr(x=44, y=32, rect=[82, 13, 155, 64], pattern="活动")
            self.sleep(1)
        elif self.level.startswith("梦魇迷境"):
            res = self.find_my_color(common_color, "副本退出-再次进行")
            if res:
                self.click_color_to_color(common_color, "副本退出-再次进行", common_color, "左上角红色退出", x=1113,y=663, out_time=60)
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
            interaction = self.is_text_re_in_ocr(rect=self.interaction_text_rect["单行"],pattern="(打开宝箱|开启宝箱|消耗)")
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
        find_box = False    # 宝箱出现
        start_time = self.time()
        while 1:
            # 典狱长只通过宝箱图标判断结束，跳过血条及 BOSS 名称检测。
            if (self.level != "梦魇迷境-典狱长" and self.time()-start_time > 6 and not end_combat):
                if not self.find_my_color(anhei_color,"BOSS-红色血条"):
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
                if self.find_my_color(anhei_color,"梦魇迷境-宝箱图标"):
                    # 校验
                    print("校验宝箱")
                    status_ = True
                    for i in range(3):
                        if find_box:
                            break
                        res = self.find_my_color(anhei_color,"梦魇迷境-宝箱图标")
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
                if self.is_text_re_in_ocr(rect=[659,623,1267,702], pattern="(再次进行|退出委托)"):
                    print("战斗完成")
                    self.sleep(1)
                    return True

            # 释放技能
            if find_box or end_combat:
                pass
            else:
                self.combat_tick()

            self.sleep(0.1)

    def combat(self):
        # 战斗
        print("开始战斗")

        # 判断是否梦魇迷境,boss战斗
        if self.level.startswith("梦魇迷境"):
            return self.commbat_mymj()

        start_time = self.time()

        if self.level_type in ['探险','扼守']:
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
            if self.level_type in ['探险','扼守']:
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
                            self.click_color_to_color(common_color, "波次结束界面", common_color, "副本退出-再次进行",x=359, y=520, out_time=60)
                            self.sleep(3)
                            return True

                    if now_boci >= self.level_boci:
                        self.await_until_ocr(rect=[323, 501, 454, 546], pattern="离")
                        self.click_color_to_color(common_color, "波次结束界面", common_color, "副本退出-再次进行",x=359, y=520, out_time=60)
                        self.sleep(3)
                        print("战斗完成")
                        return True

                    self.click_color_to_color(common_color, "波次结束界面", common_color, "副本内选择掉落加成", x=889,y=521)
                    self.sleep(1)

                    self.click(640, 496)
                    self.sleep(3)
                    start_time = self.time()
                    now_boci += 1

            res = self.find_my_color(common_color, "副本退出-再次进行")
            if res:
                if self.is_text_re_in_ocr(rect=[659,623,1267,702], pattern="(再次进行|退出委托)"):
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
        else:
            self.level_type = '驱离'
        print(f"当前任务类型---{self.level_type}")

    def run(self):
        for item in self.anhei4_config_list:
            print(f"开始执行----{item}")
            self.set_skill_config(item)
            self.open_box = 0  # 开启宝箱次数
            self.level = item["name"]
            self.level_max_count = int(item["num"])

            self.level_finish_count = 0  # 探索完成次数，不论成功失败
            self.level_ok_count = 0  # 探索成功次数
            self.level_faile_count = 0  # 探索失败次数

            self.get_level_type()
            # 轮次仅对扼守、探险生效；旧配置缺少 boci 时按单轮执行
            if self.level_type in ['探险','扼守']:
                self.level_boci = max(int(item.get("boci", 1)), 1)
            else:
                self.level_boci = 1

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

                self.go_in_level()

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
                    print("战斗超时")
                    self.level_finish_count += 1
                    self.level_faile_count += 1
                    self.quit_level()






