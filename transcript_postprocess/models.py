"""数据模型：转写分段、后处理结果、纠正记录与改动摘要。

设计约束（对应需求「raw_text 保持不变，结果写入 text」）：
- ``Segment`` 是不可变数据类，后处理过程中不会被修改；
- ``SegmentResult.raw_text`` 原样保留原始转写文本，``SegmentResult.text`` 是处理结果；
- 每一次规则改动都会产出一条 ``Correction``（segment_id / before / after / rule）；
- 每段附带 ``SegmentSummary``，供校对编辑器显示「已自动修改」。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Segment:
    """一个转写分段（输入）。"""

    segment_id: str
    raw_text: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    speaker: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "raw_text": self.raw_text,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "speaker": self.speaker,
        }


@dataclass(frozen=True)
class Correction:
    """一条纠正记录（写入 corrections 表的字段集合）。"""

    segment_id: str
    before: str
    after: str
    rule: str
    detail: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "before": self.before,
            "after": self.after,
            "rule": self.rule,
            "detail": self.detail,
        }


@dataclass
class SegmentSummary:
    """每段的改动摘要，供校对编辑器显示「已自动修改」。"""

    changed: bool = False
    label: str = "未修改"
    total_changes: int = 0
    counts: Dict[str, int] = field(default_factory=dict)
    items: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "changed": self.changed,
            "label": self.label,
            "total_changes": self.total_changes,
            "counts": dict(self.counts),
            "items": list(self.items),
        }


@dataclass
class SegmentResult:
    """一个分段的处理结果。"""

    segment_id: str
    raw_text: str
    text: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    speaker: Optional[str] = None
    corrections: List[Correction] = field(default_factory=list)
    summary: SegmentSummary = field(default_factory=SegmentSummary)
    review_state: str = "pending_review"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "raw_text": self.raw_text,
            "text": self.text,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "speaker": self.speaker,
            "corrections": [c.to_dict() for c in self.corrections],
            "summary": self.summary.to_dict(),
            "review_state": self.review_state,
        }


@dataclass
class ProcessResult:
    """整批分段的处理结果。"""

    segments: List[SegmentResult] = field(default_factory=list)
    corrections: List[Correction] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    review_state: str = "pending_review"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "segments": [s.to_dict() for s in self.segments],
            "corrections": [c.to_dict() for c in self.corrections],
            "summary": dict(self.summary),
            "review_state": self.review_state,
        }
