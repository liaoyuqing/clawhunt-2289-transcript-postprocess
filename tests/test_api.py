"""API 层测试：接口返回 raw_text 原样、corrections 字段齐全、结果为草稿。"""
from __future__ import annotations

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")

from transcript_postprocess.api import app


@pytest.fixture()
def client():
    return fastapi_testclient.TestClient(app)


def test_healthz(client):
    """健康检查返回 ok。"""
    assert client.get("/healthz").json()["status"] == "ok"


def test_postprocess_text_endpoint(client):
    """单段接口返回 raw_text、text、corrections 与草稿状态。"""
    raw = "嗯刚才示例科级的同事说二零二五年要完成百分之三十"
    response = client.post("/postprocess/text", json={"segments": [{"segment_id": "s1", "raw_text": raw}]})
    assert response.status_code == 200
    payload = response.json()
    assert payload["raw_text"] == raw
    assert payload["text"] != raw
    assert payload["review_state"] == "pending_review"
    assert payload["summary"]["changed"] is True
    rules = {c["rule"] for c in payload["corrections"]}
    assert {"filler", "number", "hotword", "punctuation"} <= rules


def test_corrections_entry_fields(client):
    """corrections 每条都含 segment_id / before / after / rule。"""
    response = client.post(
        "/postprocess/text",
        json={"segments": [{"segment_id": "seg-9", "raw_text": "刚才示例科级的同事来了"}]},
    )
    payload = response.json()
    entry = [c for c in payload["corrections"] if c["rule"] == "hotword"][0]
    assert entry["segment_id"] == "seg-9"
    assert entry["before"] == "示例科级"
    assert entry["after"] == "示例科技"
    assert entry["rule"] == "hotword"


def test_batch_endpoint_keeps_raw_text(client):
    """批量接口逐段保持 raw_text 不变。"""
    segments = [
        {"segment_id": "a", "raw_text": "嗯我们开始吧", "start_time": 1.0, "end_time": 2.0},
        {"segment_id": "b", "raw_text": "这个方案怎么落地", "start_time": 3.0, "end_time": 4.0},
    ]
    response = client.post("/postprocess", json={"segments": segments})
    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["segment_count"] == 2
    for item in payload["segments"]:
        source = [s for s in segments if s["segment_id"] == item["segment_id"]][0]
        assert item["raw_text"] == source["raw_text"]
        assert item["start_time"] == source["start_time"]
        assert item["end_time"] == source["end_time"]


def test_missing_config_returns_400(client):
    """配置路径不存在时返回 400，而不是 500。"""
    response = client.post(
        "/postprocess",
        json={"segments": [{"segment_id": "a", "raw_text": "你好"}], "config_path": "no-such-file.json"},
    )
    assert response.status_code == 400
