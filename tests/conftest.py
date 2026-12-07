"""pytest 公共夹具：加载配置与虚构测试句集。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from transcript_postprocess import PostProcessConfig

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "postprocess.example.json"
CASES_PATH = ROOT / "tests" / "fixtures" / "cases.json"


@pytest.fixture(scope="session")
def full_config() -> PostProcessConfig:
    """完整开启四类规则的默认配置。"""
    return PostProcessConfig.from_json(CONFIG_PATH)


@pytest.fixture(scope="session")
def cases() -> List[Dict[str, Any]]:
    """虚构测试句集（30 条以上，覆盖 4 类规则）。"""
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    return data["cases"]


def disable_rule(config: PostProcessConfig, rule: str) -> PostProcessConfig:
    """返回一份关闭指定规则开关的新配置（不修改原配置）。"""
    data = config.to_dict()
    assert rule in data, "未知规则名: %s" % rule
    data[rule]["enabled"] = False
    return PostProcessConfig.from_dict(data)


def enable_only(config: PostProcessConfig, rule: str) -> PostProcessConfig:
    """返回一份只开启指定规则开关的新配置。"""
    data = config.to_dict()
    for name in ("punctuation", "filler", "number", "hotword"):
        data[name]["enabled"] = (name == rule)
    return PostProcessConfig.from_dict(data)
