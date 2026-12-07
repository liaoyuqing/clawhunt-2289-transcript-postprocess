"""规则公共类型。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RuleChange:
    """一条规则改动：before / after 是改动前后的片段。"""

    before: str
    after: str
    detail: str = ""
