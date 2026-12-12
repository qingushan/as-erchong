"""Q/E/Z的可选坐标与控制器实例配置，不修改任务或全局按钮字典。"""
import math
from numbers import Real


SKILL_POSITION_NAMES = frozenset(("skill_q", "skill_e", "skill_z"))


def validate_skill_position(position, screen_width, screen_height):
    """接受屏幕内的两个整数像素坐标，错误配置在触摸前显式报错。"""
    if not isinstance(position, (tuple, list)) or len(position) != 2:
        raise ValueError("技能坐标必须是(x, y)或[x, y]")
    for value, bound in zip(position, (screen_width, screen_height)):
        try:
            valid = (isinstance(value, Real) and not isinstance(value, bool)
                     and math.isfinite(value) and value == int(value) and 0 <= value < bound)
        except (ValueError, OverflowError):
            valid = False
        if not valid:
            raise ValueError(f"技能坐标{position!r}无效，须为屏幕{screen_width}×{screen_height}内的整数像素")
    return tuple(int(value) for value in position)


class SkillPositionConfig:
    """控制器共用坐标配置；具体动作转发由本地/云端控制器实现。"""

    def set_skill_positions(self, positions=None):
        """替换当前坐标覆盖，未指定技能恢复默认；None或空字典清空配置。"""
        if positions is None:
            positions = {}
        if not isinstance(positions, dict):
            raise ValueError("技能坐标配置必须是字典")
        if not positions:
            self.clear_skill_positions()
            return
        unknown = set(positions) - SKILL_POSITION_NAMES
        if unknown:
            raise ValueError(f"不支持的技能坐标项：{unknown!r}")
        width, height = self._skill_position_screen_size()
        # 全部通过校验才替换；复制成tuple，外部修改输入不会污染控制器。
        validated = {name: validate_skill_position(value, width, height)
                     for name, value in positions.items()}
        self.skill_positions = validated

    def clear_skill_positions(self):
        """恢复默认坐标，不修改技能冷却或模组。"""
        self.skill_positions = {}

    def _resolve_skill_position(self, name, position):
        if position is None:
            position = self.skill_positions.get(name)
        if position is None:
            return None
        return validate_skill_position(position, *self._skill_position_screen_size())
