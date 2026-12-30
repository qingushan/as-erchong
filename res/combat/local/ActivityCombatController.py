from .CombatSkillController import CombatSkillController
from ...assets.color import common_color


class ActivityCombatController(CombatSkillController):
    """狩月人之阶活动的本地技能策略。

    类型后缀 ``-1`` 表示分组赛（凹分），``-2`` 表示常规赛（纪念币）。
    活动的开场连招、锁敌时机和分数模式与普通副本不同，因此统一放在
    本控制器中；活动页面仍只负责选择角色、模式和魔灵参数。
    """

    CONFIGS = {
        "7-4-1": {"index_": 0, "skill_z_max_time": 9999, "skill_z_max_count": 1},
        "7-4-2": {"skill_q_max_time": 30, "skill_z_max_time": 9999, "skill_z_max_count": 1},
        "2-4-1": {"skill_z_max_time": 9999, "skill_z_max_count": 1},
        "2-4-2": {"skill_z_max_time": 9999, "skill_z_max_count": 1},
        "3-4-1": {
            "max_time": 15, "skill_last_time": 0, "skill_e_time": 24,
            "skill_z_max_time": 9999, "skill_z_max_count": 1
        },
        "3-4-2": {
            "max_time": 15, "skill_last_time": 0, "skill_e_time": 40,
            "skill_z_max_time": 9999, "skill_z_max_count": 1
        },
        "8-4-1": {
            # 全程单一阶段：每 1 秒同时释放 E 技能与重击
            "max_time": 1, "skill_z_max_time": 9999, "skill_z_max_count": 1,
        },
        "8-4-2": {
            # 全程单一阶段：每 1 秒同时释放 E 技能与重击
            "max_time": 1, "skill_z_max_time": 9999, "skill_z_max_count": 1,
        },
        "9-4-2": {
            "skill_z_max_time": 10, "skill_z_max_count": 1,
            "skill_e_max_time": 0.5, "skill_e_max_count": 1,
        },
        "10-4-1": {
            "skill_z_max_time": 10, "skill_z_max_count": 1,
            "skill_q_max_time": 99999, "skill_q_max_count": 1,
            "skill_e_max_time": 1, "skill_e_max_count": 1,
        },
        "10-4-2": {
            "skill_z_max_time": 10, "skill_z_max_count": 1,
            "skill_q_max_time": 99999, "skill_q_max_count": 1,
            "skill_e_max_time": 1, "skill_e_max_count": 1,
        },
        "11-4-1": {
            "skill_z_max_time": 10, "skill_z_max_count": 1,
            "skill_e_max_time": 0, "skill_e_max_count": 1
        },
        "11-4-2": {
            "skill_z_max_time": 10, "skill_z_max_count": 1,
            "skill_e_max_time": 0, "skill_e_max_count": 1
        }
    }

    def configure(self, skill_type, skill_z_max_time=9999, skill_z_max_count=1, skill_positions=None):
        """加载活动模组、魔灵参数及可选Q/E/Z坐标；未传坐标清空旧覆盖。"""
        self.set_skill_positions(skill_positions)
        self.skill_type = skill_type
        self.role = self.get_role_name(skill_type)
        self.skill_config = dict(self.CONFIGS.get(skill_type, {}))
        self.apply_skill_z(skill_z_max_time, skill_z_max_count)
        self.reset()
        self.print_skill_info()

    def reset(self):
        """重置进入副本后的计时器和分组赛连招索引。"""
        now = self.time()
        for key in list(self.skill_config):
            if key.endswith("_last_time"):
                if key == "skill_z_last_time":
                    self.skill_config[key] = now
                else:
                    self.skill_config[key] = 0
        if "index_" in self.skill_config:
            self.skill_config["index_"] = 0

    def before(self):
        """执行进入副本后、寻敌前的活动开场连招。"""
        if self.skill_type in ("7-4-1", "7-4-2"):
            self.skill_q(after_sleep=3)
        elif self.skill_type in ("2-4-1", "2-4-2"):
            for _ in range(2):
                self.action_jump_fly()
                self.sleep(0.5)
            self.walk_to_w(walk_time=500)
            self.skill_e(dur=1000, after_sleep=1.5)
            self.skill_e(after_sleep=1)
            self.skill_q(after_sleep=4)
            self.skill_e(after_sleep=1.5)
            self.walk_to_w(walk_time=1000)
        elif self.skill_type in ("3-4-1", "3-4-2"):
            self.walk_to_w(walk_time=6000)
            self.sleep(1)
            self.skill_q(after_sleep=4)
            self.combat_left_click()
            self.sleep(2)
            self.combat_left_click()
            self.sleep(1)
            self.walk_to_w(walk_time=2000)
        elif self.skill_type in ("8-4-1", "8-4-2"):
            # 新版狩月人之阶，地图可能会不一样
            # 四张地图
            # 直线上坡：619-647  633,216     61米
            # 正前方：624-650   637,271     46米
            # 上楼梯：>700                  45米
            # 下方：<605                   54米
            map_type = -1

            # 月阶地图识别：读取任务黄色图标下方的距离（米）
            dis = self.read_next_map_dis()
            print(f"月阶地图距离:{dis}")

            # 开启大招
            for i in range(3):
                self.skill_q(after_sleep=0.2)
            self.sleep(12)

            # 四张地图的任务图标距离各不相同，按距离判定地图类型
            map_type_by_dis = {
                0: 61,  # 直线上坡
                1: 46,  # 正前方
                2: 45,  # 上楼梯
                3: 54,  # 下方
            }
            map_type = -1
            if dis is not None:
                map_type = min(map_type_by_dis, key=lambda k: abs(map_type_by_dis[k] - dis))
                # 与期望距离偏差超过 3 米视为识别异常
                if abs(map_type_by_dis[map_type] - dis) > 3:
                    print(f"月阶地图距离异常：{dis}米")
                    map_type = -1

            print(f"当前地图:{map_type}")
            if map_type == -1:
                print("月阶地图异常！")
                return False

            if map_type == 0:
                self.action_jump_fly(after_sleep=2)
                self.combat_left_click()
                self.sleep(0.5)
                self.skill_e(after_sleep=0.3)
                self.skill_e(after_sleep=0.3)

            elif map_type == 1:
                for _ in range(3):
                    self.action_jump_fly()
                    self.sleep(0.5)
                self.skill_e(after_sleep=0.3)
                self.skill_e(after_sleep=0.3)
            elif map_type == 2:
                for _ in range(2):
                    self.action_jump_fly()
                    self.sleep(0.5)
                self.sleep(1)

                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(1)

                for i in range(8):
                    self.skill_e(after_sleep=0.3)

            elif map_type == 3:
                for _ in range(3):
                    self.action_jump_fly()
                    self.sleep(0.5)
                self.skill_e(after_sleep=0.3)
                self.skill_e(after_sleep=0.3)

            return True

        elif self.skill_type in ("9-4-2",):
            for _ in range(2):
                self.action_jump_fly()
                self.sleep(0.5)
            self.sleep(1)

            self.skill_q(after_sleep=4)

            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(1)

            for _ in range(2):
                self.action_jump_fly()
        elif self.skill_type in ("10-4-1","10-4-2"):
            for _ in range(2):
                self.action_jump_fly()
                self.sleep(0.5)
            self.sleep(1)

            if self.skill_type == "10-4-1":
                self.skill_q(after_sleep=15)
            elif self.skill_type == "10-4-2":
                self.skill_q(after_sleep=10)

            self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
            self.sleep(1)

            self.walk_to_w(walk_time=1000*2)
            self.sleep(1)

            self.combat_left_click(dur=500)

            for i in range(10):
                self.combat_left_click()
            self.lock_enemy()

            for i in range(10):
                self.combat_left_click()

            for i in range(3):
                self.skill_q(after_sleep=0.1)

            self.skill_z(after_sleep=0.1)

            for i in range(20):
                self.combat_left_click()

            self.skill_e(after_sleep=0.5)

            for i in range(35):
                self.combat_left_click()

            if self.skill_type == "10-4-1":
                for i in range(10):
                    self.skill_e(after_sleep=0.5)
        elif self.skill_type in ("11-4-1", "11-4-2"):
            # 新版狩月人之阶，地图可能会不一样
            # 四张地图
            # 直线上坡：619-647  633,216
            # 正前方：624-650   637,271
            # 上楼梯：>700
            # 下方：<605
            map_type = -1

            res = None
            for i in range(10):
                res = self.find_my_color(common_color, "任务黄色图标")
                if res:
                    break
                self.sleep(1)

            if not res:
                print("未识别到月阶地图！")
                return False

            if 632 < res.x < 634:
                # 直线上坡
                map_type = 0
            elif 636 < res.x < 638:
                # 正前方
                map_type = 1
            elif res.x > 700:
                # 上楼梯
                map_type = 2
            elif res.x < 605:
                # 下方
                map_type = 3

            print(f"当前地图:{map_type}")
            if map_type == -1:
                print("月阶地图异常！")
                return False

            if map_type == 0:
                self.walk_to_d(walk_time=350)
                self.sleep(1)
                for _ in range(4):
                    self.action_jump_fly()
                    self.sleep(0.5)

                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(1)

                self.walk_to_w(walk_time=500)
                self.sleep(1)

                self.rotate_view_to_top(slide_distance=70)
                self.sleep(0.5)

                self.action_jump_fly()
                # self.sleep(2)
            elif map_type == 1:
                for _ in range(3):
                    self.action_jump_fly()
                    self.sleep(0.5)
                self.sleep(1)
            elif map_type == 2:
                for _ in range(2):
                    self.action_jump_fly()
                    self.sleep(0.5)
                self.sleep(1)

                self.rotate_view_to_middle_by_color(common_color, "任务黄色图标")
                self.sleep(1)

                for _ in range(1):
                    self.action_jump_fly()
                    self.sleep(1)

                self.rotate_view_to_top(slide_distance=70)
                self.sleep(0.5)

                self.action_jump_fly()
                # self.sleep(1)

            elif map_type == 3:
                for _ in range(3):
                    self.action_jump_fly()
                    self.sleep(0.5)
                self.sleep(1)

            # 开启大招
            for i in range(3):
                self.skill_q(after_sleep=0.2)
            self.sleep(2.5)

        return True



    def start(self):
        """执行寻敌后的首次准备，并建立活动技能的计时基准。"""
        if self.skill_type == "7-4-2":
            self.lock_enemy()
        elif self.skill_type == "2-4-2":
            self.lock_enemy()
            self.action_dodge_to_w()
            self.sleep(1)
        elif self.skill_type == "3-4-2":
            self.lock_enemy()
        now = self.time()
        if self.skill_type in ("3-4-1", "3-4-2"):
            self.skill_config["last_time"] = now
            self.skill_config["skill_last_time"] = now
        elif self.skill_type in ("8-4-1", "8-4-2"):
            self.skill_config["last_time"] = 0
        elif self.skill_type == "9-4-2":
            self.lock_enemy()
        elif self.skill_type == "10-4-1":
            self.lock_enemy()
        self.skill_config["skill_z_last_time"] = 0

    def tick(self):
        """执行一次活动战斗循环；副本完成判断由活动任务外层完成。"""
        if self.skill_type == "7-4-1":
            if self.skill_config["index_"] >= 3:
                self.skill_e(after_sleep=0.1)
                self.rotate_view_to_right(250, dur=100, after_sleep=0.1)
                self.rotate_view_to_right(250, dur=100, after_sleep=0.1)
                self.skill_config["index_"] = 0
            else:
                self.skill_e(after_sleep=0.3)
            self.combat_left_click()
            self._cast_z()
            self.skill_config["index_"] += 1
            self.sleep(0.2)
        elif self.skill_type == "7-4-2":
            self._cast("skill_q", self.skill_q)
            self.skill_e(after_sleep=0.4)
            self.combat_left_click()
            self._cast_z()
            self.sleep(0.1)
        elif self.skill_type in ("2-4-1", "2-4-2"):
            self.skill_q(after_sleep=1 if self.skill_type == "2-4-1" else 0.5)
            self._cast_z()
            self.sleep(0.1)
        elif self.skill_type in ("3-4-1", "3-4-2"):
            if self.time() - self.skill_config["skill_last_time"] > self.skill_config["skill_e_time"]:
                for _ in range(3):
                    self.skill_q(after_sleep=0.5)
                if self.skill_type == "3-4-1":
                    self.skill_config["skill_e_time"] = 9999
                    self.sleep(2)
                    self.skill_q(after_sleep=4)
                else:
                    self.sleep(2)
                    for _ in range(3):
                        self.skill_q(after_sleep=0.5)
                    self.sleep(2)
                self.skill_config["skill_last_time"] = self.time()
            if self.time() - self.skill_config["last_time"] > self.skill_config["max_time"]:
                self.skill_e(after_sleep=0.2)
                self.skill_config["last_time"] = self.time()
                for _ in range(3):
                    self.combat_left_click()
                    self.sleep(0.3)
            elif self.skill_type == "3-4-1":
                self.combat_left_click()
                self.sleep(0.5)
            else:
                self.skill_e_suyi_0()
            self._cast_z()
            self.sleep(0.1)
        elif self.skill_type in ("8-4-1", "8-4-2"):
            # 全程单一阶段：每 1 秒同时释放 E 技能与重击。
            if self.time() - self.skill_config["last_time"] >= self.skill_config["max_time"]:
                # self.skill_e(after_sleep=0.1)
                self.combat_left_click(dur=500)
                self.skill_config["last_time"] = self.time()
            self._cast_z()
            self.sleep(0.1)
        elif self.skill_type == "9-4-2":
            self._cast("skill_e", self.skill_e, after_sleep=0.5)
            self._cast_z()
            self.sleep(0.1)
        elif self.skill_type == "10-4-1":
            self._cast("skill_q", self.skill_q, after_sleep=0.5)
            self._cast("skill_e", self.skill_e, after_sleep=0.5)
            self._cast_z()
            self.combat_left_click()
            self.sleep(0.1)
        elif self.skill_type == "10-4-2":
            self._cast("skill_q", self.skill_q, after_sleep=0.5)
            self._cast("skill_e", self.skill_e, after_sleep=0.5)
            self._cast_z()
            self.lock_enemy()
            self.combat_left_click()
            self.sleep(0.1)
        elif self.skill_type in ("11-4-1","11-4-2"):
            # self._cast("skill_q", self.skill_q, after_sleep=3)
            if self._ready("skill_e"):
                self.skill_e(dur=1000, after_sleep=0.1)
                self.combat_left_click()
                self.skill_config["skill_e_last_time"] = self.time()
            self._cast_z()
            self.sleep(0.1)
