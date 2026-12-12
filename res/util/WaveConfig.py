"""每局轮次限制：避开游戏第99轮的特殊结算，不处理副本执行次数。"""
from decimal import Decimal, InvalidOperation


MIN_WAVES = 1
MAX_WAVES = 98


def normalize_wave_count(value, label="轮次"):
    """返回1～98的整数；异常配置按1轮，超限整数按98轮，并打印修正。"""
    try:
        number = Decimal(str(value).strip())
        if isinstance(value, bool) or not number.is_finite() or number != number.to_integral_value():
            raise ValueError("轮次必须为整数")
        count = int(max(Decimal(MIN_WAVES), min(Decimal(MAX_WAVES), number)))
    except (InvalidOperation, ValueError, TypeError):
        print(f"{label}配置无效：{value!r}，按{MIN_WAVES}轮执行（允许1～98轮）")
        return MIN_WAVES
    if number != count:
        print(f"{label}配置为{value}轮，已调整为{count}轮（允许1～98轮）")
    return count
