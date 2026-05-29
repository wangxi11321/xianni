#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
《仙逆》认知天道 - FastAPI 后端（V2: 四模式路由系统）
"""
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Optional

os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

from dotenv import load_dotenv
load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _engine
    print("《仙逆》认知天道引擎启动中...")
    from src.world_engine import WorldRuntimeEngine
    _engine = WorldRuntimeEngine()
    print("引擎初始化完成，准备就绪。")

    # Register engine with API routes
    from api.routes import set_engine
    set_engine(_engine)

    yield
    print("引擎已关闭。")


app = FastAPI(
    title="仙逆 · 认知天道",
    description="《仙逆》跨次元认知 Agent 平台 API（四模式路由系统）",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ========== Global engine reference ==========
_engine = None


# ========== Backward-compatible Pydantic models ==========

class ChatRequest(BaseModel):
    user_id: str = Field(default="player_001")
    message: str
    session_id: Optional[str] = None
    force_mode: Optional[int] = Field(default=None, ge=0, le=3)


class ChatResponse(BaseModel):
    answer: str
    metadata: dict = {}
    planner_info: dict = {}
    mode_info: Optional[dict] = None


# ========== Routes ==========

@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = Path(__file__).parent / "static" / "index.html"
    if html_path.exists():
        return html_path.read_text(encoding="utf-8")
    return "<h1>仙逆 · 认知天道</h1><p>static/index.html 未找到</p>"


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """
    Chat endpoint with mode routing.

    Routes query through: complexity_router -> mode_router -> pipeline.
    """
    global _engine
    if _engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    from core.complexity_router import classify_complexity
    from core.config import Mode, MODE_NAMES

    start_time = time.time()

    # Classify complexity (or use forced mode for testing)
    if req.force_mode is not None:
        mode = Mode(req.force_mode)
        score = 50
        mode_name = MODE_NAMES.get(req.force_mode, "未知模式")
    else:
        score, mode_name, mode = classify_complexity(req.message)

    # Process with mode
    result = _engine.process_with_mode(mode, req.user_id, req.message, req.session_id)

    if isinstance(result, dict):
        answer = result.get("answer", "")
        planner_info = result.get("planner_info", {})
        agents_invoked = result.get("agents_invoked", [])
        depth_used = result.get("depth_used", 0)
    else:
        answer = str(result)
        planner_info = {}
        agents_invoked = []
        depth_used = 0

    processing_ms = int((time.time() - start_time) * 1000)

    return ChatResponse(
        answer=answer,
        metadata={
            "processing_time_ms": processing_ms,
            "user_id": req.user_id,
        },
        planner_info=planner_info,
        mode_info={
            "mode": mode.value,
            "mode_name": mode_name,
            "complexity_score": float(score),
            "agents_invoked": agents_invoked,
            "depth_used": depth_used,
            "max_depth": mode.value + 1,
        },
    )


@app.get("/api/mode/status")
async def mode_status():
    """Current mode routing configuration."""
    from core.config import MODE_BEHAVIOR, MODE_NAMES, MODE_MAX_DEPTHS

    return {
        "modes": {
            str(m.value): {
                "name": MODE_NAMES[m.value],
                "pipeline": MODE_BEHAVIOR[m.value]["pipeline"],
                "enabled_agents": MODE_BEHAVIOR[m.value]["enabled_agents"],
                "max_depth": MODE_BEHAVIOR[m.value]["max_depth"],
                "use_sandbox": MODE_BEHAVIOR[m.value]["use_sandbox"],
                "firewall_layers": MODE_BEHAVIOR[m.value]["firewall_layers"],
            }
            for m in MODE_BEHAVIOR
        },
        "max_reasoning_depth": MODE_MAX_DEPTHS[3],
    }


@app.get("/api/health")
async def health():
    """Health check for all services."""
    global _engine
    status = {
        "milvus": "unknown",
        "neo4j": "unknown",
        "memory": "unknown",
        "persona": "unknown",
        "engine": "unknown",
        "mode_router": "ok",
    }

    if _engine is not None:
        status["engine"] = "ok"

        try:
            if _engine.orchestrator:
                status["milvus"] = "ok"
            else:
                status["milvus"] = "not_available"
        except Exception:
            status["milvus"] = "error"

        try:
            if _engine.graph_store and _engine.graph_store.driver:
                status["neo4j"] = "ok"
            else:
                status["neo4j"] = "not_available"
        except Exception:
            status["neo4j"] = "error"

        try:
            if _engine.memory:
                status["memory"] = "ok"
            else:
                status["memory"] = "not_available"
        except Exception:
            status["memory"] = "error"

        try:
            if _engine.persona_core:
                status["persona"] = "ok"
            else:
                status["persona"] = "not_available"
        except Exception:
            status["persona"] = "error"
    else:
        status["engine"] = "not_initialized"

    return status


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000, reload=False)
