"""改动摘要与草稿状态测试。

对应需求：每段输出改动摘要，供校对编辑器显示「已自动修改」；
结果仍是草稿，进入复核队列，不得直接对外发送。
"""
from __future__ import annotations

import json

import pytest

from transcript_postprocess import PostProcessor, Segment

from .conftest import CASES_PATH

CASES = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]


def test_summary_label_for_changed_segment(full_config):
    """有改动的段落摘要标签为「已自动修改」。"""
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment("s1", "嗯我们开始吧"))
    assert result.summary.changed is True
    assert result.summary.label == "已自动修改"
    assert result.summary.total_changes >= 1


def test_summary_counts_by_rule(full_config):
    """摘要按规则统计改动条数。"""
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment("s1", "嗯我们在二零二五年交付"))
    assert result.summary.counts.get("filler", 0) >= 1
    assert result.summary.counts.get("number", 0) >= 1
    assert sum(result.summary.counts.values()) == result.summary.total_changes


def test_summary_items_are_human_readable(full_config):
    """摘要条目为「规则: 改前 → 改后」形式，供界面直接展示。"""
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment("s1", "刚才示例科级的同事来了"))
    assert result.summary.items
    assert any("→" in item for item in result.summary.items)


def test_summary_for_unchanged_segment(full_config):
    """没有改动的段落摘要标记为「未修改」。"""
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment("s1", "会员空间平台的新功能已经上线了。"))
    assert result.summary.changed is False
    assert result.summary.label == "未修改"
    assert result.summary.total_changes == 0


def test_result_is_draft_pending_review(full_config):
    """处理结果始终是草稿，状态为待复核，不对外发送。"""
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment("s1", "嗯我们开始吧"))
    assert result.review_state == "pending_review"
    batch = processor.process([Segment("s1", "嗯我们开始吧")])
    assert batch.review_state == "pending_review"


def test_batch_summary_counts(full_config):
    """整批处理结果给出改动段数与按规则的改动条数。"""
    processor = PostProcessor(full_config)
    segments = [Segment(c["id"], c["raw_text"]) for c in CASES]
    result = processor.process(segments)
    assert result.summary["segment_count"] == len(CASES)
    assert result.summary["correction_count"] == len(result.corrections)
    assert result.summary["changed_segment_count"] > 0
    assert sum(result.summary["corrections_by_rule"].values()) == len(result.corrections)
