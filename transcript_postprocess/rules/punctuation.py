"""规则一：标点恢复。

本单允许「本地标点模型或规则」。本实现是**规则桩**：
1. 停顿标记（<break> / <pause> / <silence> / [pause]）替换为逗号；
2. 句中话语标记（那么、然后、所以、总之……）前补逗号（单次扫描、最长匹配优先）；
3. 疑问句判定后补问号；
4. 句末补句号。

已知缺口（详见 README）：
- 规则桩无法像本地标点模型那样做语义级断句，长句内部的逗号只能靠标记词近似；
- 疑问句判定基于疑问词位置与尾部长度，无法理解反问、设问等语境；
- 不处理引号、括号、书名号等成对符号的配对恢复。
"""
from __future__ import annotations

import re
from typing import List, Tuple

from ..config import PunctuationConfig
from .base import RuleChange

TERMINALS = "。！？!?；;"
ARTICLE_TAIL = "呢吗吧啊呀嘛哦喔嗯呃"
TERMINAL_RE = re.compile(r"[。！？!?；;]+")
NO_COMMA_BEFORE = "，,。！？!?；;：:、 \t"


class PunctuationRule:
    """标点恢复规则。"""

    name = "punctuation"

    def __init__(self, config: PunctuationConfig) -> None:
        self.config = config
        self._markers = sorted(
            [m for m in (config.clause_markers or []) if m], key=len, reverse=True
        )

    def apply(self, text: str) -> Tuple[str, List[RuleChange]]:
        if not self.config.enabled:
            return text, []
        changes: List[RuleChange] = []
        working = text
        for marker, punct in (self.config.pause_markers or {}).items():
            if marker and marker in working:
                working = working.replace(marker, punct)
                changes.append(RuleChange(marker, punct, "停顿标记转标点"))
        out_lines = []
        for line in working.split("\n"):
            out_lines.append(self._process_line(line, changes))
        return "\n".join(out_lines), changes

    def _process_line(self, line: str, changes: List[RuleChange]) -> str:
        if not line.strip():
            return line
        pieces = []
        pos = 0
        for match in TERMINAL_RE.finditer(line):
            pieces.append(self._fix_chunk(line[pos:match.start()], match.group(0), changes))
            pos = match.end()
        tail = line[pos:]
        if tail:
            pieces.append(self._fix_chunk(tail, "", changes))
        return "".join(pieces)

    def _fix_chunk(self, chunk: str, terminal: str, changes: List[RuleChange]) -> str:
        lead = chunk[:len(chunk) - len(chunk.lstrip())]
        core = chunk.strip()
        if not core:
            return lead + terminal
        before = core
        core = self._insert_clause_commas(core)
        if core != before:
            changes.append(RuleChange(before, core, "话语标记前补逗号"))
        new_terminal = terminal
        if not terminal:
            if _looks_like_question(core, self.config):
                new_terminal = "？"
            elif self.config.add_terminal_period:
                new_terminal = self.config.terminal_period
        result = lead + core + new_terminal
        if result != chunk + terminal:
            changes.append(RuleChange(chunk + terminal, result, "标点恢复"))
        return result

    def _insert_clause_commas(self, core: str) -> str:
        """单次扫描找出话语标记（最长匹配优先），再从右往左插入逗号。"""
        if not self._markers:
            return core
        spans = []
        i = 0
        while i < len(core):
            hit = None
            for marker in self._markers:
                if core.startswith(marker, i):
                    hit = marker
                    break
            if hit:
                spans.append((i, i + len(hit)))
                i += len(hit)
            else:
                i += 1
        for start, _end in reversed(spans):
            if start == 0:
                continue
            if core[start - 1] in NO_COMMA_BEFORE:
                continue
            core = core[:start] + "，" + core[start:]
        return core


def _looks_like_question(core: str, config: PunctuationConfig) -> bool:
    """疑问句判定。

    - 句末语气词（吗/呢）出现在末尾 3 个字内 → 疑问句；
    - 情态疑问词（能不能、有没有、是不是……）出现在句中任意位置 → 疑问句；
    - 其他疑问词（为什么、怎么、多少……）必须靠近句末：其后最多再跟 2 个字；
    - 疑问词之前出现否定/陈述类词（没有、不用、已经……）→ 不判为疑问句。
    """
    stripped = core.rstrip(ARTICLE_TAIL)
    if not stripped:
        return False
    tail_words = getattr(config, "question_tail_words", None) or ["吗", "呢"]
    for word in tail_words:
        idx = core.rfind(word)
        if idx >= 0 and idx >= len(core) - 3:
            return not _has_blocker(core, idx, config)
    modal_words = getattr(config, "question_modal_words", None) or []
    for word in modal_words:
        idx = core.find(word)
        if idx >= 0:
            return not _has_blocker(core, idx, config)
    best = -1
    for word in config.question_words:
        idx = core.find(word)
        if idx < 0:
            continue
        if len(core) - (idx + len(word)) > 2:
            continue
        if best == -1 or idx < best:
            best = idx
    if best == -1:
        return False
    return not _has_blocker(core, best, config)


def _has_blocker(core: str, index: int, config: PunctuationConfig) -> bool:
    """疑问词之前是否出现否定/陈述类词。"""
    for blocker in config.question_blockers:
        idx = core.find(blocker)
        if idx >= 0 and idx < index:
            return True
    return False
