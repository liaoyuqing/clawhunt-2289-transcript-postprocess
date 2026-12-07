"""四类规则实现。

每个规则暴露 ``name`` 与 ``apply(text) -> (新文本, 变更列表)``，
规则之间相互独立，各自受配置开关控制。
"""
from .filler import FillerRule
from .hotword import HotwordRule
from .number import NumberRule
from .punctuation import PunctuationRule

__all__ = ["PunctuationRule", "FillerRule", "NumberRule", "HotwordRule"]
