"""AC1：30 条以上虚构测试句覆盖 4 类规则，期望输出全部通过。

对应验收标准第 1 条：
    30 条虚构测试句覆盖 4 类规则，期望输出全部通过（pytest）
"""
from __future__ import annotations

import json

import pytest

from transcript_postprocess import PostProcessor, Segment

from .conftest import CASES_PATH, enable_only

RULE_NAMES = ("punctuation", "filler", "number", "hotword")
CASES = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]


def test_case_count_at_least_30():
    """AC1 前置：测试句不少于 30 条。"""
    assert len(CASES) >= 30, "测试句数量不足 30 条: %d" % len(CASES)


def test_all_four_rules_are_covered():
    """AC1 前置：4 类规则每一类都有测试句覆盖。"""
    covered = set()
    for case in CASES:
        covered.update(case["expected_rules"])
    for rule in RULE_NAMES:
        assert rule in covered, "规则 %s 没有测试句覆盖" % rule


def test_every_case_has_expected_text():
    """AC1 前置：每条测试句都写明了期望输出。"""
    for case in CASES:
        assert case.get("expected_text"), "用例 %s 缺少 expected_text" % case["id"]
        assert case["raw_text"], "用例 %s 缺少 raw_text" % case["id"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_expected_output(case, full_config):
    """AC1 主断言：逐条比对引擎输出与期望输出。"""
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment(case["id"], case["raw_text"]))
    assert result.text == case["expected_text"], (
        "用例 %s 期望 %r 实际 %r" % (case["id"], case["expected_text"], result.text)
    )


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_expected_rules_match(case, full_config):
    """AC1 副断言：实际触发的规则集合与期望一致。"""
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment(case["id"], case["raw_text"]))
    actual = sorted({c.rule for c in result.corrections})
    assert actual == sorted(case["expected_rules"]), (
        "用例 %s 期望规则 %s 实际 %s" % (case["id"], case["expected_rules"], actual)
    )


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_single_rule_only_produces_its_own_change(case, full_config):
    """AC1 副断言：单独开启某一类规则时，只有该类规则产生改动。"""
    for rule in RULE_NAMES:
        config = enable_only(full_config, rule)
        processor = PostProcessor(config)
        result = processor.process_segment(Segment(case["id"], case["raw_text"]))
        actual = sorted({c.rule for c in result.corrections})
        assert actual in ([], [rule]), (
            "用例 %s 只开启 %s 时却出现规则 %s" % (case["id"], rule, actual)
        )
