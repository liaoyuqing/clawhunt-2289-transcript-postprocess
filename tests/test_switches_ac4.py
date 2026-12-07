"""AC4：关闭某类规则的开关后，该类修改不再发生（有测试）。

对应验收标准第 4 条：
    关闭某类规则的开关后，该类修改不再发生（有测试）

测试策略：
- 每个规则开关都单独关一次，断言输出中不再出现该规则的 corrections；
- 全关时输出与输入逐字节相同（恒等变换）。
"""
from __future__ import annotations

import json

import pytest

from transcript_postprocess import PostProcessor, PostProcessConfig, Segment

from .conftest import CASES_PATH

CASES = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]

RULE_NAMES = ("punctuation", "filler", "number", "hotword")

# 每类规则各挑一条最能体现该类改动的测试句。
SAMPLE = {
    "punctuation": "这个方案怎么落地",
    "filler": "嗯那个那个我觉得挺好的",
    "number": "目标是完成百分之三十的增长",
    "hotword": "刚才示例科级的同事来了",
}


def config_with(full_config: PostProcessConfig, enabled: set) -> PostProcessConfig:
    """按 enabled 集合设置四类规则开关，返回新配置。"""
    data = full_config.to_dict()
    for name in RULE_NAMES:
        data[name]["enabled"] = name in enabled
    return PostProcessConfig.from_dict(data)


def cases_of(rule: str):
    """只涉及该规则（可能另有标点规则）的测试句。"""
    return [
        c for c in CASES
        if rule in c["expected_rules"] and set(c["expected_rules"]) <= {rule, "punctuation"}
    ]


@pytest.mark.parametrize("rule", RULE_NAMES)
def test_rule_changes_disappear_when_switch_off(rule, full_config):
    """AC4 主断言：关闭开关后，该类规则不再产生任何改动。"""
    text = SAMPLE[rule]
    on = PostProcessor(full_config).process_segment(Segment("s1", text))
    assert any(c.rule == rule for c in on.corrections), "样例 %s 未触发 %s 规则" % (text, rule)
    assert on.text != text

    off_config = config_with(full_config, set(RULE_NAMES) - {rule})
    off = PostProcessor(off_config).process_segment(Segment("s1", text))
    assert not [c for c in off.corrections if c.rule == rule], "关闭后仍出现 %s 规则改动" % rule


@pytest.mark.parametrize("rule", RULE_NAMES)
def test_disabled_rule_is_absent_from_every_case(rule, full_config):
    """AC4 主断言：关闭开关后，全部 38 条测试句都不再出现该类改动。"""
    off_config = config_with(full_config, set(RULE_NAMES) - {rule})
    processor = PostProcessor(off_config)
    for case in CASES:
        result = processor.process_segment(Segment(case["id"], case["raw_text"]))
        assert not [c for c in result.corrections if c.rule == rule], (
            "用例 %s 在关闭 %s 后仍出现该规则改动" % (case["id"], rule)
        )


@pytest.mark.parametrize("rule", RULE_NAMES)
def test_other_rules_still_work_when_one_is_off(rule, full_config):
    """AC4 副断言：关闭一类规则不影响其他规则生效。"""
    off_config = config_with(full_config, set(RULE_NAMES) - {rule})
    processor = PostProcessor(off_config)
    expected = set() if rule == "punctuation" else {"punctuation"}
    checked = 0
    for case in cases_of(rule):
        result = processor.process_segment(Segment(case["id"], case["raw_text"]))
        actual = {c.rule for c in result.corrections}
        assert actual == expected, (
            "用例 %s 关闭 %s 后剩余规则集为 %s，期望 %s" % (case["id"], rule, actual, expected)
        )
        checked += 1
    assert checked > 0, "规则 %s 没有可用于交叉验证的测试句" % rule


@pytest.mark.parametrize("rule", RULE_NAMES)
def test_switch_on_produces_the_change(rule, full_config):
    """AC4 反向对照：只开启该规则时，该规则的改动确实发生。"""
    only_config = config_with(full_config, {rule})
    processor = PostProcessor(only_config)
    for case in cases_of(rule):
        result = processor.process_segment(Segment(case["id"], case["raw_text"]))
        assert any(c.rule == rule for c in result.corrections), (
            "用例 %s 只开启 %s 时没有产生该规则改动" % (case["id"], rule)
        )


def test_all_rules_disabled_is_identity(full_config):
    """AC4 反向对照：四类规则全关时，text 与 raw_text 完全相同。"""
    off_config = config_with(full_config, set())
    processor = PostProcessor(off_config)
    for case in CASES:
        result = processor.process_segment(Segment(case["id"], case["raw_text"]))
        assert result.text == case["raw_text"], "用例 %s 全关后文本仍变化" % case["id"]
        assert result.summary.changed is False
        assert result.summary.total_changes == 0
