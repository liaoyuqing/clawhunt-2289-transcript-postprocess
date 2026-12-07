"""规则级单元测试：口语词删减、数字规范、热词纠正、标点恢复的边界行为。"""
from __future__ import annotations

import pytest

from transcript_postprocess import PostProcessor, PostProcessConfig, Segment


def only(config: PostProcessConfig, rule: str) -> PostProcessConfig:
    """返回只开启某一类规则的配置。"""
    data = config.to_dict()
    for name in ("punctuation", "filler", "number", "hotword"):
        data[name]["enabled"] = (name == rule)
    return PostProcessConfig.from_dict(data)


def run(config: PostProcessConfig, text: str):
    return PostProcessor(config).process_segment(Segment("s1", text))


# ---------- 口语词删减 ----------

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("嗯这个方案我觉得可以", "这个方案我觉得可以"),
        ("啊我们先开始吧", "我们先开始吧"),
        ("呃这个我需要再想想", "这个我需要再想想"),
        ("哦对了记得带材料", "对了记得带材料"),
    ],
)
def test_pure_fillers_removed(raw, expected, full_config):
    """口语填充词被删减。"""
    config = only(full_config, "filler")
    assert run(config, raw).text == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("那个那个我觉得挺好的", "那个我觉得挺好的"),
        ("就是说就是说我们达成一致了", "就是说我们达成一致了"),
        ("然后然后我们进入下一环节", "然后我们进入下一环节"),
        ("这个这个方案我来跟进", "这个方案我来跟进"),
    ],
)
def test_consecutive_repeats_folded(raw, expected, full_config):
    """连续重复词折叠为一个。"""
    config = only(full_config, "filler")
    assert run(config, raw).text == expected


def test_filler_removal_keeps_timestamps(full_config):
    """删减口语词不改动时间戳。"""
    config = only(full_config, "filler")
    segment = Segment("s1", "嗯我们开始吧", 3.25, 9.75, "嘉宾")
    result = PostProcessor(config).process_segment(segment)
    assert result.start_time == 3.25
    assert result.end_time == 9.75
    assert result.speaker == "嘉宾"
    assert result.text == "我们开始吧"


def test_protected_term_not_removed(full_config):
    """保护词表中的固定词组不被删减。"""
    config = only(full_config, "filler")
    assert run(config, "啊哈这个产品不错").text == "啊哈这个产品不错"


def test_custom_filler_word_list(full_config):
    """口语词表可配置：新增词条后立即生效。"""
    data = full_config.to_dict()
    data["filler"]["pure_fillers"] = ["嗯", "唔"]
    config = only(PostProcessConfig.from_dict(data), "filler")
    assert run(config, "唔这个方案不错").text == "这个方案不错"
    assert run(config, "啊这个方案不错").text == "啊这个方案不错"


# ---------- 数字规范 ----------

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("我们在二零二五年交付", "我们在2025 年交付"),
        ("占比大约百分之十二点五", "占比大约12.5%"),
        ("会议定在三月五日", "会议定在3 月5 日"),
        ("预算是三万元", "预算是3 万元"),
        ("成本是两千五百元", "成本是2,500 元"),
    ],
)
def test_number_normalization(raw, expected, full_config):
    """数字规范化结果正确。"""
    config = only(full_config, "number")
    assert run(config, raw).text == expected


def test_amount_unit_is_not_converted(full_config):
    """金额只做格式化：单位保持原样，绝不换算成另一种单位。"""
    config = only(full_config, "number")
    result = run(config, "预算是三万元")
    assert result.text == "预算是3 万元"
    assert "30,000" not in result.text
    assert "万元" in result.text


def test_amount_with_wan_keeps_unit(full_config):
    """带量级词的金额保留原单位（万），只阿拉伯化，不做换算。"""
    config = only(full_config, "number")
    result = run(config, "预算三百五十万元")
    assert result.text == "预算350 万元"
    assert "万元" in result.text
    assert "350,000" not in result.text
    assert "亿元" not in result.text


def test_compound_amount_is_not_rewritten(full_config):
    """复合金额（万 嵌在数字中间）整串不改写，避免隐含换算。"""
    config = only(full_config, "number")
    assert run(config, "两万五千元").text == "两万五千元"
    assert run(config, "一亿两千万").text == "一亿两千万"


def test_math_expression_not_treated_as_amount(full_config):
    """数学表达式不会被误判为金额。"""
    config = only(full_config, "number")
    assert run(config, "求解二元一次方程").text == "求解二元一次方程"


def test_percent_already_normalized_unchanged(full_config):
    """已经是百分号的写法保持不变。"""
    config = only(full_config, "number")
    assert run(config, "占比 45%").text == "占比 45%"


# ---------- 热词纠正 ----------

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("刚才示例科级的同事来了", "刚才示例科技的同事来了"),
        ("会员空间平抬正在升级", "会员空间平台正在升级"),
        ("智汇云平抬上线了新版本", "智汇云平台上线了新版本"),
    ],
)
def test_hotword_correction(raw, expected, full_config):
    """同音误识被纠正为热词。"""
    config = only(full_config, "hotword")
    assert run(config, raw).text == expected


def test_alias_exact_replacement(full_config):
    """别名命中即精确替换。"""
    config = only(full_config, "hotword")
    result = run(config, "会员空间平抬正在升级")
    assert result.corrections
    assert result.corrections[0].detail == "热词别名纠正"


def test_empty_hotword_table_changes_nothing(full_config):
    """热词表为空时不产生任何纠正。"""
    data = full_config.to_dict()
    data["hotword"]["terms"] = []
    data["hotword"]["aliases"] = {}
    config = only(PostProcessConfig.from_dict(data), "hotword")
    assert run(config, "刚才示例科级的同事来了").text == "刚才示例科级的同事来了"


# ---------- 标点恢复 ----------

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("今天我们开会讨论明年的计划", "今天我们开会讨论明年的计划。"),
        ("这个方案怎么落地", "这个方案怎么落地？"),
        ("首先看数据其次看结论", "首先看数据，其次看结论。"),
        ("<break>这里是停顿标记", "，这里是停顿标记。"),
    ],
)
def test_punctuation_restoration(raw, expected, full_config):
    """标点恢复结果正确。"""
    config = only(full_config, "punctuation")
    assert run(config, raw).text == expected


def test_existing_punctuation_not_duplicated(full_config):
    """已有终止标点的句子不会重复补标点。"""
    config = only(full_config, "punctuation")
    assert run(config, "今天我们开会。").text == "今天我们开会。"
