"""FastAPI 服务层：把后处理模块暴露成一个可被工作台调用的接口。

对接点说明（README 亦有同样说明）：
- 本服务只依赖本仓库内的 transcript_postprocess 包，不依赖任何其他工单的接口；
- 若工作台已有转写分段表，只需把 Segment 列表按同一字段名组装后调用本接口；
- 本接口不写库，结果以草稿形式返回（review_state=pending_review），
  由校对编辑器决定是否落库、是否对外发送；
- 配置从环境变量指向的 JSON 文件读取，代码内不写死任何密钥。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .config import PostProcessConfig
from .engine import PostProcessor
from .models import Segment

CONFIG_ENV = "TRANSCRIPT_POSTPROCESS_CONFIG"
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "postprocess.example.json"

app = FastAPI(
    title="转写稿后处理服务",
    version="1.0.0",
    description="标点恢复、口语词删减、数字规范与热词纠正；结果为草稿，需人工复核。",
)


class SegmentIn(BaseModel):
    """输入分段。raw_text 只读，接口不会修改它。"""

    segment_id: str
    raw_text: str
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    speaker: Optional[str] = None


class PostprocessRequest(BaseModel):
    """批量后处理请求。"""

    segments: List[SegmentIn] = Field(default_factory=list)
    config_path: Optional[str] = Field(
        default=None,
        description="可选：本次请求使用的配置文件路径（由部署方控制）。",
    )


def load_config(config_path: Optional[str] = None) -> PostProcessConfig:
    """读取配置：优先环境变量，其次请求参数，最后仓库内示例配置。"""
    path = config_path or os.environ.get(CONFIG_ENV) or str(DEFAULT_CONFIG)
    file_path = Path(path)
    if not file_path.is_file():
        raise HTTPException(status_code=400, detail="配置文件不存在: %s" % file_path.name)
    try:
        return PostProcessConfig.from_json(file_path)
    except Exception as exc:  # noqa: BLE001 - 配置错误统一转 400
        raise HTTPException(status_code=400, detail="配置解析失败: %s" % exc)


@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    """健康检查。"""
    return {"status": "ok"}


@app.post("/postprocess")
def postprocess(request: PostprocessRequest) -> Dict[str, Any]:
    """对转写分段做后处理，返回 text、corrections 与每段改动摘要。

    返回体中的 raw_text 与入参完全一致，便于调用方直接做回归断言。
    """
    config = load_config(request.config_path)
    processor = PostProcessor(config)
    segments = [
        Segment(
            segment_id=item.segment_id,
            raw_text=item.raw_text,
            start_time=item.start_time,
            end_time=item.end_time,
            speaker=item.speaker,
        )
        for item in request.segments
    ]
    result = processor.process(segments)
    return result.to_dict()


@app.post("/postprocess/text")
def postprocess_text(request: PostprocessRequest, config_path: Optional[str] = None) -> Dict[str, Any]:
    """单段快捷接口：只传一段 raw_text 即可。"""
    if not request.segments:
        raise HTTPException(status_code=400, detail="segments 不能为空")
    config = load_config(config_path)
    processor = PostProcessor(config)
    item = request.segments[0]
    segment = Segment(
        segment_id=item.segment_id,
        raw_text=item.raw_text,
        start_time=item.start_time,
        end_time=item.end_time,
        speaker=item.speaker,
    )
    return processor.process_segment(segment).to_dict()
