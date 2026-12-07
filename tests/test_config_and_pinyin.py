"""配置与拼音后端测试。"""
from __future__ import annotations

import json

import pytest

from transcript_postprocess import PostProcessConfig, make_pinyin_provider
from transcript_postprocess.pinyin import BuiltinPinyinProvider, PypinyinProvider

from .conftest import CONFIG_PATH


def test_example_config_loads():
    """示例配置文件可被解析。"""
    config = PostProcessConfig.from_json(CONFIG_PATH)
    assert config.punctuation.enabled is True
    assert config.filler.enabled is True
    assert config.number.enabled is True
    assert config.hotword.enabled is True
    assert config.hotword.terms


def test_config_roundtrip():
    """配置对象可序列化并还原。"""
    config = PostProcessConfig.from_json(CONFIG_PATH)
    again = PostProcessConfig.from_dict(config.to_dict())
    assert again.to_dict() == config.to_dict()


def test_unknown_config_keys_ignored():
    """未知配置键被忽略，不影响解析。"""
    config = PostProcessConfig.from_dict({"punctuation": {"enabled": False, "unknown_key": 1}})
    assert config.punctuation.enabled is False


def test_filler_and_hotword_example_files_are_valid():
    """口语词表与热词表示例文件为合法 JSON。"""
    root = CONFIG_PATH.parent
    fillers = json.loads((root / "fillers.example.json").read_text(encoding="utf-8"))
    hotwords = json.loads((root / "hotwords.example.json").read_text(encoding="utf-8"))
    assert fillers["pure_fillers"]
    assert fillers["dedupe_targets"]
    assert hotwords["terms"]


def test_builtin_pinyin_provider_basics():
    """内置兜底拼音表可用。"""
    provider = BuiltinPinyinProvider()
    assert provider.to_syllables("科技") == ["ke", "ji"]
    assert provider.covers("科技") is True
    assert provider.covers("示例") is True


def test_pypinyin_provider_same_syllables_for_homophones():
    """pypinyin 后端能识别同音字。"""
    provider = make_pinyin_provider("pypinyin")
    if not isinstance(provider, PypinyinProvider):
        pytest.skip("当前环境未安装 pypinyin")
    assert provider.to_syllables("科级") == provider.to_syllables("科技")


def test_auto_backend_returns_usable_provider():
    """auto 模式返回可用的拼音后端。"""
    provider = make_pinyin_provider("auto")
    assert provider.name in ("pypinyin", "builtin")
    assert provider.to_syllables("示例科技")
