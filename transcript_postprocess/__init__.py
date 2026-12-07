"""转写稿后处理模块（个人 IP 内容助手 · S5-IP-010）。

对转写分段做四类后处理：标点恢复、口语词删减、数字规范、热词纠正。
``raw_text`` 保持不变，处理结果写入 ``text``；每段输出改动摘要，
每次热词纠正写入 ``corrections``（segment_id / before / after / rule）。
"""

from .config import (
    FillerConfig,
    HotwordConfig,
    NumberConfig,
    PunctuationConfig,
    PostProcessConfig,
)
from .engine import PostProcessor, build_summary, postprocess_text
from .models import Correction, ProcessResult, Segment, SegmentResult, SegmentSummary
from .pinyin import BuiltinPinyinProvider, PypinyinProvider, make_pinyin_provider

__all__ = [
    "PostProcessor",
    "PostProcessConfig",
    "PunctuationConfig",
    "FillerConfig",
    "NumberConfig",
    "HotwordConfig",
    "Segment",
    "SegmentResult",
    "SegmentSummary",
    "Correction",
    "ProcessResult",
    "build_summary",
    "postprocess_text",
    "make_pinyin_provider",
    "PypinyinProvider",
    "BuiltinPinyinProvider",
]

__version__ = "1.0.0"
