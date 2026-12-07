"""AC3：热词表含「示例科技」时，同音误识「示例科级」被纠正并写入 corrections。

对应验收标准第 3 条：
    热词表含「示例科技」时，同音误识「示例科级」被纠正并写入 corrections
"""
from __future__ import annotations

import pytest

from transcript_postprocess import PostProcessor, PostProcessConfig, Segment


@pytest.fixture()
def hotword_config() -> PostProcessConfig:
    """只开启热词纠正，热词表含「示例科技」。"""
    return PostProcessConfig.from_dict(
        {
            "punctuation": {"enabled": False},
            "filler": {"enabled": False},
            "number": {"enabled": False},
            "hotword": {"enabled": True, "terms": ["示例科技"]},
        }
    )


def test_homophone_misrecognition_is_corrected(hotword_config):
    """AC3 主断言：「示例科级」被纠正为「示例科技」。"""
    processor = PostProcessor(hotword_config)
    result = processor.process_segment(Segment("s1", "刚才示例科级的同事来了"))
    assert "示例科级" not in result.text
    assert "示例科技" in result.text
    assert result.text == "刚才示例科技的同事来了"


def test_correction_record_fields(hotword_config):
    """AC3 主断言：写入 corrections 的字段为 segment_id / before / after / rule。"""
    processor = PostProcessor(hotword_config)
    result = processor.process_segment(Segment("seg-42", "刚才示例科级的同事来了"))
    assert len(result.corrections) == 1
    correction = result.corrections[0]
    assert correction.segment_id == "seg-42"
    assert correction.before == "示例科级"
    assert correction.after == "示例科技"
    assert correction.rule == "hotword"


def test_correction_serializes_to_dict(hotword_config):
    """AC3 副断言：corrections 可直接序列化为接口所需的字段集合。"""
    processor = PostProcessor(hotword_config)
    result = processor.process_segment(Segment("seg-7", "示例科级的问题"))
    payload = result.to_dict()
    assert payload["corrections"]
    entry = payload["corrections"][0]
    for key in ("segment_id", "before", "after", "rule"):
        assert key in entry, "corrections 缺少字段 %s" % key
    assert entry["segment_id"] == "seg-7"
    assert entry["before"] == "示例科级"
    assert entry["after"] == "示例科技"
    assert entry["rule"] == "hotword"


def test_batch_corrections_carry_segment_id(hotword_config):
    """AC3 副断言：批量处理时每条 correction 都带正确的 segment_id。"""
    segments = [
        Segment("a1", "示例科级在这里"),
        Segment("b2", "没有问题"),
        Segment("c3", "还有一处示例科级"),
    ]
    processor = PostProcessor(hotword_config)
    result = processor.process(segments)
    assert len(result.corrections) == 2
    assert {c.segment_id for c in result.corrections} == {"a1", "c3"}
    for correction in result.corrections:
        assert correction.before == "示例科级"
        assert correction.after == "示例科技"
        assert correction.rule == "hotword"


def test_correct_hotword_is_not_changed_again(hotword_config):
    """AC3 副断言：已经是热词的文本不再产生纠正记录。"""
    processor = PostProcessor(hotword_config)
    result = processor.process_segment(Segment("s1", "刚才示例科技的同事来了"))
    assert result.text == "刚才示例科技的同事来了"
    assert not result.corrections


def test_similar_but_different_word_is_not_corrected(hotword_config):
    """AC3 反向对照：不同音的词不会被误纠正（阈值 0.85 生效）。"""
    processor = PostProcessor(hotword_config)
    result = processor.process_segment(Segment("s1", "这块示例看板要改一下"))
    assert result.text == "这块示例看板要改一下"
    assert not result.corrections
