"""配置对象：四类规则各自一个独立开关，全部可从 JSON 载入。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional


@dataclass
class PunctuationConfig:
    """标点恢复配置（规则桩实现，见 README「已知缺口」）。"""

    enabled: bool = True
    pause_markers: Dict[str, str] = field(
        default_factory=lambda: {
            "<break>": "，",
            "<pause>": "，",
            "<silence>": "，",
            "[pause]": "，",
        }
    )
    clause_markers: List[str] = field(
        default_factory=lambda: [
            "然后呢", "所以说呢", "也就是说", "然后", "所以", "因此", "不过", "另外",
            "接下来", "首先", "其次", "最后", "总之", "就是说",
        ]
    )
    question_words: List[str] = field(
        default_factory=lambda: [
            "吗", "为什么", "怎么", "怎样", "如何", "多少", "哪些", "哪个", "什么",
            "是不是", "有没有", "能不能", "可不可以", "行不行", "好不好", "对不对", "哪儿", "哪里",
        ]
    )
    question_blockers: List[str] = field(
        default_factory=lambda: ["没有", "没什么", "不用", "不要", "不会", "已经"]
    )
    question_tail_words: List[str] = field(default_factory=lambda: ["吗", "呢"])
    question_modal_words: List[str] = field(
        default_factory=lambda: [
            "能不能", "有没有", "是不是", "可不可以", "行不行", "好不好",
            "对不对", "会不会", "要不要", "好不好", "行吗",
        ]
    )
    add_terminal_period: bool = True
    terminal_period: str = "。"


@dataclass
class FillerConfig:
    """口语词删减配置：词表可配置，删减不改动时间戳。"""

    enabled: bool = True
    pure_fillers: List[str] = field(default_factory=lambda: ["嗯", "啊", "呃", "哦"])
    dedupe_targets: List[str] = field(
        default_factory=lambda: ["就是说", "那个", "这个", "就是", "然后"]
    )
    protected_terms: List[str] = field(default_factory=lambda: ["啊哈", "啊咪"])
    trim_leading_punctuation: bool = True
    remove_between_cjk: bool = True


@dataclass
class NumberConfig:
    """数字规范配置：金额只做格式化，模块不提供单位换算。"""

    enabled: bool = True
    normalize_year: bool = True
    normalize_month: bool = True
    normalize_day: bool = True
    normalize_percent: bool = True
    format_amount: bool = True
    space_before_unit: bool = True


@dataclass
class HotwordConfig:
    """热词纠正配置：项目级热词表 + 拼音相似度阈值。"""

    enabled: bool = True
    terms: List[str] = field(default_factory=list)
    aliases: Dict[str, List[str]] = field(default_factory=dict)
    min_similarity: float = 0.85
    pinyin_backend: str = "auto"
    max_candidate_len: int = 12


@dataclass
class PostProcessConfig:
    """后处理总配置。"""

    punctuation: PunctuationConfig = field(default_factory=PunctuationConfig)
    filler: FillerConfig = field(default_factory=FillerConfig)
    number: NumberConfig = field(default_factory=NumberConfig)
    hotword: HotwordConfig = field(default_factory=HotwordConfig)
    summary_label_changed: str = "已自动修改"
    summary_label_unchanged: str = "未修改"

    @classmethod
    def from_dict(cls, data: Optional[Mapping[str, Any]]) -> "PostProcessConfig":
        data = data or {}
        return cls(
            punctuation=_build(PunctuationConfig, data.get("punctuation")),
            filler=_build(FillerConfig, data.get("filler")),
            number=_build(NumberConfig, data.get("number")),
            hotword=_build(HotwordConfig, data.get("hotword")),
            summary_label_changed=data.get("summary_label_changed", "已自动修改"),
            summary_label_unchanged=data.get("summary_label_unchanged", "未修改"),
        )

    @classmethod
    def from_json(cls, path) -> "PostProcessConfig":
        raw = Path(path).read_text(encoding="utf-8")
        return cls.from_dict(json.loads(raw))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "punctuation": _asdict(self.punctuation),
            "filler": _asdict(self.filler),
            "number": _asdict(self.number),
            "hotword": _asdict(self.hotword),
            "summary_label_changed": self.summary_label_changed,
            "summary_label_unchanged": self.summary_label_unchanged,
        }


def _build(cls, data: Optional[Mapping[str, Any]]):
    """按 dataclass 字段过滤输入，忽略未知键。"""
    known = {f.name for f in fields(cls)}
    kwargs = {k: v for k, v in (data or {}).items() if k in known}
    return cls(**kwargs)


def _asdict(obj) -> Dict[str, Any]:
    return {f.name: getattr(obj, f.name) for f in fields(obj)}
