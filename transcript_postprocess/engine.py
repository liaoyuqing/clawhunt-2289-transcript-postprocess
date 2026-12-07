"""后处理引擎：按规则顺序处理分段，产出 text / corrections / 改动摘要。

关键约束：
- Segment.raw_text 永不被修改，结果写入 SegmentResult.text；
- 每类规则有独立开关，关闭后该类规则不产生任何改动；
- 规则顺序：口语词删减 → 数字规范 → 热词纠正 → 标点恢复
  （先做删减与替换，最后补标点，保证句末标点落在最终文本上）；
- 处理结果仍是草稿，review_state 固定为 pending_review，不直接对外发送。
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Sequence

from .config import PostProcessConfig
from .models import Correction, ProcessResult, Segment, SegmentResult, SegmentSummary
from .rules import FillerRule, HotwordRule, NumberRule, PunctuationRule


def build_summary(corrections: Sequence[Correction], config: PostProcessConfig) -> SegmentSummary:
    """根据纠正记录生成每段的改动摘要。"""
    counts: Dict[str, int] = {}
    items: List[str] = []
    for correction in corrections:
        counts[correction.rule] = counts.get(correction.rule, 0) + 1
        if len(items) < 20:
            items.append("%s: %s → %s" % (correction.rule, correction.before, correction.after))
    changed = bool(corrections)
    return SegmentSummary(
        changed=changed,
        label=config.summary_label_changed if changed else config.summary_label_unchanged,
        total_changes=len(corrections),
        counts=counts,
        items=items,
    )


class PostProcessor:
    """转写稿后处理器。"""

    def __init__(self, config: Optional[PostProcessConfig] = None) -> None:
        self.config = config or PostProcessConfig()
        self.rules = [
            FillerRule(self.config.filler),
            NumberRule(self.config.number),
            HotwordRule(self.config.hotword),
            PunctuationRule(self.config.punctuation),
        ]

    def process_segment(self, segment: Segment) -> SegmentResult:
        """处理单个分段；raw_text 原样返回，text 为处理结果。"""
        working = segment.raw_text
        corrections: List[Correction] = []
        for rule in self.rules:
            new_text, changes = rule.apply(working)
            for change in changes:
                corrections.append(
                    Correction(
                        segment_id=segment.segment_id,
                        before=change.before,
                        after=change.after,
                        rule=rule.name,
                        detail=change.detail,
                    )
                )
            working = new_text
        return SegmentResult(
            segment_id=segment.segment_id,
            raw_text=segment.raw_text,
            text=working,
            start_time=segment.start_time,
            end_time=segment.end_time,
            speaker=segment.speaker,
            corrections=corrections,
            summary=build_summary(corrections, self.config),
            review_state="pending_review",
        )

    def process(self, segments: Iterable[Segment]) -> ProcessResult:
        """批量处理分段。"""
        results = [self.process_segment(segment) for segment in segments]
        all_corrections: List[Correction] = []
        counts: Dict[str, int] = {}
        changed_segments = 0
        for result in results:
            all_corrections.extend(result.corrections)
            for rule, count in result.summary.counts.items():
                counts[rule] = counts.get(rule, 0) + count
            if result.summary.changed:
                changed_segments += 1
        summary = {
            "segment_count": len(results),
            "changed_segment_count": changed_segments,
            "correction_count": len(all_corrections),
            "corrections_by_rule": counts,
        }
        return ProcessResult(
            segments=results,
            corrections=all_corrections,
            summary=summary,
            review_state="pending_review",
        )


def postprocess_text(text: str, config: Optional[PostProcessConfig] = None) -> str:
    """便捷函数：只处理一段纯文本。"""
    processor = PostProcessor(config)
    return processor.process_segment(Segment(segment_id="s0", raw_text=text)).text
