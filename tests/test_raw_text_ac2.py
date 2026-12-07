"""AC2：处理前后 raw_text 完全一致（断言）。

对应验收标准第 2 条：
    处理前后 raw_text 完全一致（断言）
"""
from __future__ import annotations

import json

import pytest

from transcript_postprocess import PostProcessor, Segment

from .conftest import CASES_PATH

CASES = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_raw_text_unchanged_after_processing(case, full_config):
    """AC2 主断言：处理后 raw_text 与处理前逐字节一致。"""
    original = case["raw_text"]
    processor = PostProcessor(full_config)
    result = processor.process_segment(Segment(case["id"], original))
    assert result.raw_text == original
    assert result.raw_text == case["raw_text"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_input_segment_object_not_mutated(case, full_config):
    """AC2 副断言：传入的 Segment 对象本身不被修改。"""
    segment = Segment(case["id"], case["raw_text"], 12.5, 15.0, "主持人")
    snapshot = (segment.raw_text, segment.start_time, segment.end_time, segment.speaker)
    processor = PostProcessor(full_config)
    processor.process_segment(segment)
    assert (segment.raw_text, segment.start_time, segment.end_time, segment.speaker) == snapshot


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_timestamps_preserved(case, full_config):
    """AC2 副断言：时间戳字段在处理前后完全不变。"""
    segment = Segment(case["id"], case["raw_text"], 12.5, 15.0, "主持人")
    processor = PostProcessor(full_config)
    result = processor.process_segment(segment)
    assert result.start_time == 12.5
    assert result.end_time == 15.0
    assert result.speaker == "主持人"


def test_batch_processing_keeps_raw_text(cases, full_config):
    """AC2 批量断言：整批处理后每段 raw_text 都不变。"""
    segments = [
        Segment(case["id"], case["raw_text"], index * 1.5, index * 1.5 + 1.0)
        for index, case in enumerate(cases)
    ]
    processor = PostProcessor(full_config)
    result = processor.process(segments)
    assert len(result.segments) == len(segments)
    for segment, processed in zip(segments, result.segments):
        assert processed.raw_text == segment.raw_text
        assert processed.start_time == segment.start_time
        assert processed.end_time == segment.end_time


def test_result_text_differs_from_raw_only_when_changed(cases, full_config):
    """AC2 副断言：text 与 raw_text 不同时，必然存在对应的 corrections 记录。"""
    processor = PostProcessor(full_config)
    for case in cases:
        result = processor.process_segment(Segment(case["id"], case["raw_text"]))
        if result.text != result.raw_text:
            assert result.corrections, "用例 %s 文本变了却没有 corrections" % case["id"]
        else:
            assert not result.corrections, "用例 %s 没有改动却有 corrections" % case["id"]
