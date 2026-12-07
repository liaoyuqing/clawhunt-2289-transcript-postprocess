"""规则二：口语填充词删减。

- 嗯 / 啊 / 呃 / 哦 等独立填充词：默认只在不夹在两个汉字之间时删除，
  以免破坏「他嗯了一声」这类真实用法；配置项 remove_between_cjk 可放开该限制；
- 那个那个 / 就是说就是说 这类连续重复：折叠为一个；
- 词表全部来自配置文件（config/fillers.json），可按项目调整；
- 只改文本，不触碰时间戳字段。
"""
from __future__ import annotations

import re
from typing import List, Tuple

from ..config import FillerConfig
from .base import RuleChange

LEAD_TRIM = "，,、；;：: \t"


class FillerRule:
    """口语词删减规则。"""

    name = "filler"

    def __init__(self, config: FillerConfig) -> None:
        self.config = config

    def apply(self, text: str) -> Tuple[str, List[RuleChange]]:
        if not self.config.enabled:
            return text, []
        changes: List[RuleChange] = []
        working = self._drop_pure_fillers(text, changes)
        working = self._fold_repeats(working, changes)
        working = self._tidy_punctuation(working, changes)
        return working, changes

    def _drop_pure_fillers(self, text: str, changes: List[RuleChange]) -> str:
        fillers = sorted({f for f in self.config.pure_fillers if f}, key=len, reverse=True)
        if not fillers:
            return text
        working = text
        for _ in range(6):
            before = working
            for filler in fillers:
                working = _remove_one(working, filler, self.config, changes)
            if working == before:
                break
        return working

    def _fold_repeats(self, text: str, changes: List[RuleChange]) -> str:
        working = text
        for target in sorted({t for t in self.config.dedupe_targets if t}, key=len, reverse=True):
            pattern = re.escape(target) + r"(?:\s*" + re.escape(target) + r")+"
            for _ in range(6):
                new_text, count = re.subn(pattern, target, working)
                if not count:
                    break
                working = new_text
                changes.append(RuleChange(target + target, target, "连续重复词折叠"))
        return working

    def _tidy_punctuation(self, text: str, changes: List[RuleChange]) -> str:
        """删减后清理：去掉句首遗留标点、合并重复标点。"""
        working = text
        if self.config.trim_leading_punctuation:
            stripped = working.lstrip(LEAD_TRIM)
            if stripped != working and working != "":
                changes.append(RuleChange(working[:len(working) - len(stripped)], "", "清理句首标点"))
                working = stripped
        for dup in ("，，", "、、", "；；", "：："):
            if dup in working:
                working = working.replace(dup, dup[0])
                changes.append(RuleChange(dup, dup[0], "合并重复标点"))
        return working


def _is_cjk(ch: str) -> bool:
    return "\u4e00" <= ch <= "\u9fff"


def _remove_one(text: str, filler: str, config: FillerConfig, changes: List[RuleChange]) -> str:
    """删除一次独立出现的填充词，返回新文本并记录变更。"""
    out: List[str] = []
    i = 0
    while True:
        idx = text.find(filler, i)
        if idx < 0:
            out.append(text[i:])
            break
        end = idx + len(filler)
        prev = text[idx - 1] if idx > 0 else ""
        nxt = text[end] if end < len(text) else ""
        window = text[max(0, idx - 2):end + 2]
        protected = any(p and p in window for p in config.protected_terms)
        if protected:
            out.append(text[i:end])
            i = end
            continue
        prev_cjk = bool(prev) and _is_cjk(prev)
        next_cjk = bool(nxt) and _is_cjk(nxt)
        removable = (not prev_cjk) or (not next_cjk) or config.remove_between_cjk
        if removable:
            out.append(text[i:idx])
            changes.append(RuleChange(filler, "", "口语填充词删减"))
        else:
            out.append(text[i:end])
        i = end
    return "".join(out)
