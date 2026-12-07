"""规则四：热词纠正（项目级热词表 + 拼音同音判定）。

- 热词表来自项目配置（嘉宾企业名、产品名、术语），可按项目增删；
- 候选窗口与热词**字数必须相同**，逐位比较拼音音节：
  每一位音节相同即视为同音误识（例：级 jí 与 技 jì 同音），
  逐位命中率 >= min_similarity 即纠正（阈值 0.85 时 4 字词需 4 位全中）；
- 完全等于热词本身的窗口不做改动；
- 别名（aliases）命中即精确替换，不经过相似度判定；
- 每次纠正产出一条 RuleChange，由引擎转写为 corrections 记录
  （segment_id / before / after / rule）；
- 拼音后端：本地 pypinyin 优先，缺失时回退内置常用字表（见 pinyin.py）。

已知缺口：
1. 同音不同词（同音的另一家企业名）无法区分，需要用 aliases 精确映射兜底；
2. 只在热词表覆盖的长度上比对，词表外的同音词不会被纠正；
3. 多音字按 pypinyin 默认读音判定，个别专有名词可能需要人工确认。
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..config import HotwordConfig
from ..pinyin import make_pinyin_provider
from .base import RuleChange


class HotwordRule:
    """热词纠正规则。"""

    name = "hotword"

    def __init__(self, config: HotwordConfig) -> None:
        self.config = config
        self.provider = make_pinyin_provider(config.pinyin_backend)
        self._entries = self._build_entries()
        self._by_length: Dict[int, List[Tuple[str, str]]] = {}
        for surface, canonical in self._entries:
            self._by_length.setdefault(len(surface), []).append((surface, canonical))
        self._lengths = sorted(self._by_length.keys(), reverse=True)

    def _build_entries(self) -> List[Tuple[str, str]]:
        """构造 (匹配表面形式, 规范热词) 列表：热词本体 + 别名。"""
        entries: List[Tuple[str, str]] = []
        for term in self.config.terms:
            if term and len(term) <= self.config.max_candidate_len:
                entries.append((term, term))
        for term, aliases in (self.config.aliases or {}).items():
            for alias in aliases or []:
                if alias and alias != term and len(alias) <= self.config.max_candidate_len:
                    entries.append((alias, term))
        return entries

    def apply(self, text: str) -> Tuple[str, List[RuleChange]]:
        if not self.config.enabled:
            return text, []
        changes: List[RuleChange] = []
        working = self._apply_exact_aliases(text, changes)
        working = self._apply_similarity(working, changes)
        return working, changes

    def _apply_exact_aliases(self, text: str, changes: List[RuleChange]) -> str:
        """别名精确替换：命中即替换，不看相似度。"""
        working = text
        pairs: List[Tuple[str, str]] = []
        for term, aliases in (self.config.aliases or {}).items():
            for alias in aliases or []:
                if alias and alias != term:
                    pairs.append((alias, term))
        for alias, term in sorted(pairs, key=lambda item: len(item[0]), reverse=True):
            while alias in working:
                idx = working.index(alias)
                working = working[:idx] + term + working[idx + len(alias):]
                changes.append(RuleChange(alias, term, "热词别名纠正"))
        return working

    def _apply_similarity(self, text: str, changes: List[RuleChange]) -> str:
        if not self._lengths:
            return text
        out: List[str] = []
        i = 0
        n = len(text)
        while i < n:
            if not _is_cjk(text[i]):
                out.append(text[i])
                i += 1
                continue
            hit = self._match_at(text, i)
            if hit is None:
                out.append(text[i])
                i += 1
                continue
            window, canonical, similarity = hit
            out.append(canonical)
            changes.append(
                RuleChange(
                    window,
                    canonical,
                    "拼音同音纠正（命中率 %.2f，热词 %s）" % (similarity, canonical),
                )
            )
            i += len(window)
        return "".join(out)

    def _match_at(self, text: str, index: int) -> Optional[Tuple[str, str, float]]:
        """在 index 处寻找可纠正的同音窗口。"""
        for length in self._lengths:
            if index + length > len(text):
                continue
            window = text[index:index + length]
            if not all(_is_cjk(ch) for ch in window):
                continue
            best: Optional[Tuple[str, str, float]] = None
            for surface, canonical in self._by_length[length]:
                if window == surface:
                    continue
                if canonical == window:
                    # 改写后文本与原文一致（例：别名已被精确替换成规范词），不记空改动
                    continue
                if not self.provider.covers(window) or not self.provider.covers(surface):
                    continue
                score = self.similarity(window, surface)
                if score < self.config.min_similarity:
                    continue
                if best is None or score > best[2]:
                    best = (window, canonical, score)
            if best is not None:
                return best
        return None

    def similarity(self, candidate: str, term: str) -> float:
        """逐位拼音命中率：candidate 与 term 逐字比较音节，相同位占比。"""
        if len(candidate) != len(term):
            return 0.0
        a = self.provider.to_syllables(candidate)
        b = self.provider.to_syllables(term)
        if len(a) != len(candidate) or len(b) != len(term):
            return 0.0
        matched = sum(1 for x, y in zip(a, b) if x == y)
        return matched / len(term)


def _is_cjk(ch: str) -> bool:
    return "\u4e00" <= ch <= "\u9fff"
