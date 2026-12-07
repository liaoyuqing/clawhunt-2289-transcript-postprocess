"""规则三：数字规范。

- 「二零二五年」→「2025 年」：年份按**逐位读法**转换（四位数字逐字映射）；
- 「百分之三十」→「30%」：百分号前的中文数字按**位值读法**转换；
- 金额表述**只做格式化**：中文数字写成阿拉伯数字 + 千分位，**单位字样原样保留**
  （三万元 → 3 万元；绝不写成 30,000 元）；
- 本模块**不提供任何单位换算，也不做金额计算**（无汇率、无折扣、无合计、无比例换算）。

已知缺口：
- 「两万五千元」这类**带量级词的复合金额**不做改写（宁可漏改，不可错改），
- 金额后紧跟中文词时（除左右/上下/整等固定后缀）不做改写，避免把「二元一次方程」误判为金额。
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from ..config import NumberConfig
from .base import RuleChange

DIGIT_MAP = {
    "零": 0, "〇": 0, "○": 0,
    "一": 1, "壹": 1, "二": 2, "贰": 2, "两": 2, "三": 3, "叁": 3, "四": 4, "肆": 4,
    "五": 5, "伍": 5, "六": 6, "陆": 6, "七": 7, "柒": 7, "八": 8, "捌": 8, "九": 9, "玖": 9,
}
UNIT_MAP = {
    "十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000,
}

CN_DIGIT_CHARS = "".join(DIGIT_MAP.keys())
CN_UNIT_CHARS = "".join(UNIT_MAP.keys())
CN_NUM = CN_DIGIT_CHARS + CN_UNIT_CHARS
CN_SIMPLE_NUM = CN_DIGIT_CHARS + "".join(UNIT_MAP.keys())
CN_BOUNDARY_CHARS = CN_DIGIT_CHARS + "".join(UNIT_MAP.keys()) + "万亿"

YEAR_RE = re.compile(r"(?P<num>[" + CN_DIGIT_CHARS + r"]{4})(?P<unit>年)")
UNIT_NUM_RE = re.compile(r"(?P<num>[" + CN_NUM + r"]{1,12}?)(?P<unit>年|月|日|号)")
PERCENT_CN_RE = re.compile(r"百分之(?P<num>[" + CN_NUM + r"]{1,12}(?:点[" + CN_DIGIT_CHARS + r"]{1,6})?)")
PERCENT_NUM_RE = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*%")
AMOUNT_CN_RE = re.compile(r"(?<![" + CN_BOUNDARY_CHARS + r"])(?P<num>[" + CN_SIMPLE_NUM + r"]{1,12}?)(?P<unit>万元|亿元|元|块钱|块|美元|美金|人民币)")
AMOUNT_NUM_RE = re.compile(r"(?<![\d,.])(?P<num>\d{1,14})\s*(?P<unit>万元|亿元|元|块钱|块|美元|美金|人民币)")
# 金额后允许出现的后缀（这类后缀说明金额已经说完）。
AMOUNT_SAFE_FOLLOW = ("整", "左右", "以上", "以下", "以内", "以外", "余", "多", "出头", "起")
# 金额后紧跟这些词时说明它其实是数学/技术表达，不是金额（宁可漏改，不可错改）。
AMOUNT_FOLLOW_BLOCK = (
    "方程", "数组", "数据", "进制", "矩阵", "元素", "元组", "元数据",
    "次数", "公元", "单元", "元宇宙", "字节", "次", "素", "组",
)


class NumberRule:
    """数字规范规则（只做规范化与格式化，不做换算与金额计算）。"""

    name = "number"

    def __init__(self, config: NumberConfig) -> None:
        self.config = config

    def apply(self, text: str) -> Tuple[str, List[RuleChange]]:
        if not self.config.enabled:
            return text, []
        changes: List[RuleChange] = []
        working = text
        if self.config.normalize_year:
            working = self._apply_years(working, changes)
        if self.config.normalize_month or self.config.normalize_day:
            working = self._apply_other_units(working, changes)
        if self.config.normalize_percent:
            working = self._apply_percent(working, changes)
        if self.config.format_amount:
            working = self._apply_amount(working, changes)
        return working, changes

    def _apply_years(self, text: str, changes: List[RuleChange]) -> str:
        def repl(match) -> str:
            num = match.group("num")
            digits = "".join(str(DIGIT_MAP[ch]) for ch in num)
            before = match.group(0)
            after = digits + (" 年" if self.config.space_before_unit else "年")
            changes.append(RuleChange(before, after, "年份逐位规范化"))
            return after

        return YEAR_RE.sub(repl, text)

    def _apply_other_units(self, text: str, changes: List[RuleChange]) -> str:
        def repl(match) -> str:
            unit = match.group("unit")
            if unit == "年":
                return match.group(0)
            if unit == "月" and not self.config.normalize_month:
                return match.group(0)
            if unit in ("日", "号") and not self.config.normalize_day:
                return match.group(0)
            num = match.group("num")
            if not any(ch in DIGIT_MAP for ch in num):
                return match.group(0)
            value = cn_to_int(num)
            if value is None:
                return match.group(0)
            before = match.group(0)
            after = str(value) + (" " if self.config.space_before_unit else "") + unit
            changes.append(RuleChange(before, after, "年月日规范化"))
            return after

        return UNIT_NUM_RE.sub(repl, text)

    def _apply_percent(self, text: str, changes: List[RuleChange]) -> str:
        def repl_cn(match) -> str:
            raw = match.group("num")
            if "点" in raw:
                head, _, tail = raw.partition("点")
                if not head or not tail or not all(ch in DIGIT_MAP for ch in tail):
                    return match.group(0)
                value = cn_to_int(head)
                if value is None:
                    return match.group(0)
                frac = "".join(str(DIGIT_MAP[ch]) for ch in tail)
                after = str(value) + "." + frac + "%"
            else:
                value = cn_to_int(raw)
                if value is None:
                    return match.group(0)
                after = str(value) + "%"
            before = "百分之" + raw
            changes.append(RuleChange(before, after, "百分号规范化"))
            return after

        def repl_num(match) -> str:
            before = match.group(0)
            after = match.group("num") + "%"
            if before != after:
                changes.append(RuleChange(before, after, "百分号规范化"))
            return after

        working = PERCENT_CN_RE.sub(repl_cn, text)
        return PERCENT_NUM_RE.sub(repl_num, working)

    def _apply_amount(self, text: str, changes: List[RuleChange]) -> str:
        def allowed_following(match) -> bool:
            """金额后面必须能收尾，否则不当作金额（避免把二元一次方程当成金额）。"""
            tail = text[match.end():match.end() + 4]
            if not tail:
                return True
            if tail[0].isspace() or tail[0] in "，。；！？、,.!?;:：":
                return True
            if any(tail.startswith(word) for word in AMOUNT_SAFE_FOLLOW):
                return True
            for word in AMOUNT_FOLLOW_BLOCK:
                if word in tail:
                    return False
            return False

        def is_compound(match) -> bool:
            """中文数字里出现 万 / 亿 等量级词时不做改写：改写会隐含单位换算。"""
            return bool(set(match.group("num")) & set("万亿"))

        def repl_cn(match) -> str:
            if not allowed_following(match) or is_compound(match):
                return match.group(0)
            raw = match.group("num")
            unit = match.group("unit")
            value = cn_to_int(raw)
            if value is None:
                return match.group(0)
            before = match.group(0)
            after = format_amount(value) + (" " if self.config.space_before_unit else "") + unit
            if before == after:
                return before
            changes.append(RuleChange(before, after, "金额格式化（单位不变，不换算）"))
            return after

        def repl_num(match) -> str:
            if not allowed_following(match) or is_compound(match):
                return match.group(0)
            value = int(match.group("num"))
            before = match.group(0)
            after = format_amount(value) + (" " if self.config.space_before_unit else "") + match.group("unit")
            if before.replace(" ", "") == after.replace(" ", ""):
                return before
            if before == after:
                return before
            changes.append(RuleChange(before, after, "金额格式化（单位不变，不换算）"))
            return after

        working = AMOUNT_CN_RE.sub(repl_cn, text)
        return AMOUNT_NUM_RE.sub(repl_num, working)


def cn_to_int(text: str) -> Optional[int]:
    """中文数字按位值读法转整数；无法解析时返回 None。"""
    if not text:
        return None
    for ch in text:
        if ch not in DIGIT_MAP and ch not in UNIT_MAP:
            return None
    total = 0
    section = 0
    number = 0
    seen_digit = False
    for ch in text:
        if ch in DIGIT_MAP:
            number = DIGIT_MAP[ch]
            seen_digit = True
            continue
        unit = UNIT_MAP[ch]
        if number == 0:
            number = 1
        section += number * unit
        number = 0
    if not seen_digit:
        return None
    return total + section + number


def format_amount(value: int) -> str:
    """金额/大数字加千分位分隔符（仅格式化，不改变数值与单位）。"""
    return format(value, ",")
