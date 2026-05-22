#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
《仙逆》认知天道 - FastAPI 后端
"""
import os
import time
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Optional

# 禁用代理
os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 全局引擎单例
engine = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine
    print("《仙逆》认知天道引擎启动中...")
    from world_engine import WorldRuntimeEngine
    engine = WorldRuntimeEngine()
    print("引擎初始化完成，准备就绪。")
    yield
    print("引擎已关闭。")


app = FastAPI(
    title="仙逆 · 认知天道",
    description="《仙逆》跨次元认知 Agent 平台 API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 请求/响应模型 ====================

class ChatRequest(BaseModel):
    user_id: str = Field(default="player_001")
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    answer: str
    intent: str = ""
    entities: list = []
    is_reality: bool = False
    mapped_concepts: list = []
    emotion: dict = {}
    events: list = []
    metadata: dict = {}

class CultivationRequest(BaseModel):
    user_id: str = Field(default="player_001")
    hours: int = Field(default=1)

class FightRequest(BaseModel):
    user_id: str = Field(default="player_001")
    enemy_power: Optional[int] = None

# ==================== 静态页面 ====================

@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = Path(__file__).parent / "static" / "index.html"
    if html_path.exists():
        return html_path.read_text(encoding="utf-8")
    return "<h1>仙逆 · 认知天道</h1><p>static/index.html 未找到</p>"

# ==================== 聊天 API ====================

@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    start_time = time.time()
    user_id = req.user_id
    message = req.message

    # 调用引擎
    answer = engine.process_input(user_id, message)

    processing_ms = int((time.time() - start_time) * 1000)

    # 解析返回内容，提取意图和实体信息
    intent = ""
    entities = []
    is_reality = False
    mapped_concepts = []
    emotion = {}

    # 用 reality_parser 检查是否为现实问题
    if engine.reality_parser:
        parsed = engine.reality_parser.parse(message)
        is_reality = parsed.get("is_reality_question", False)
        if is_reality:
            for concept in parsed.get("reality_concepts", []):
                if engine.concept_mapper:
                    mapping = engine.concept_mapper.concept_map.get(concept, {})
                    mapped_concepts.append({
                        "reality": concept,
                        "cultivation": mapping.get("cultivation", ""),
                        "explanation": mapping.get("explanation", ""),
                    })
            entities = parsed.get("emotions", [])

    # 获取人格状态
    if engine.persona_core:
        state, _ = engine.persona_core.get_persona(user_id)
        emotion = {
            "mood": state.current_mood,
            "mood_intensity": state.mood_intensity,
            "favorability": state.user_favorability,
            "relationship": state.user_relationship,
        }

    # 获取活跃事件
    events = []
    if engine.active_events:
        events = [{"name": e.get("event", ""), "message": e.get("message", "")} for e in engine.active_events[-3:]]

    return ChatResponse(
        answer=answer,
        intent=intent,
        entities=entities,
        is_reality=is_reality,
        mapped_concepts=mapped_concepts,
        emotion=emotion,
        events=events,
        metadata={
            "processing_time_ms": processing_ms,
            "user_id": user_id,
        },
    )

# ==================== 状态 API ====================

@app.get("/api/status")
async def get_status(user_id: str = "player_001"):
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    world_state = engine.world_manager.get_world_state()
    profile = engine.world_manager.get_user_profile(user_id)

    return {
        "world_state": world_state,
        "user_profile": profile,
    }

@app.get("/api/persona")
async def get_persona(user_id: str = "player_001"):
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")
    if not engine.persona_core:
        raise HTTPException(status_code=503, detail="人格核心未初始化")

    state, personality = engine.persona_core.get_persona(user_id)

    return {
        "persona_state": {
            "current_mood": state.current_mood,
            "mood_intensity": state.mood_intensity,
            "user_relationship": state.user_relationship,
            "user_favorability": state.user_favorability,
            "user_trust": state.user_trust,
            "conversation_depth": state.conversation_depth,
            "memory_count": state.memory_count,
            "recent_memories": state.key_memories[-5:],
        },
        "traits": personality.get("traits", {}),
        "core_obsessions": personality.get("core_obsessions", []),
    }

# ==================== 修炼 API ====================

@app.post("/api/cultivation/meditate")
async def meditate(req: CultivationRequest):
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    result = engine.cultivation_engine.meditate(req.user_id, hours=req.hours)
    return result

@app.post("/api/cultivation/fight")
async def fight(req: FightRequest):
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    import random
    enemy_power = req.enemy_power or random.randint(50, 200)
    result = engine.cultivation_engine.fight(req.user_id, enemy_power)
    result["enemy_power"] = enemy_power
    return result

# ==================== 图谱 API ====================

@app.get("/api/graph/relationship")
async def graph_relationship(a: str, b: str):
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")
    if not engine.graph_store:
        raise HTTPException(status_code=503, detail="图谱未初始化")

    rel = engine.graph_store.get_relationship(a, b)
    if not rel:
        return {"a": a, "b": b, "found": False}
    return {"found": True, **rel}

@app.get("/api/graph/neighbors")
async def graph_neighbors(name: str, depth: int = 2):
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")
    if not engine.graph_store:
        raise HTTPException(status_code=503, detail="图谱未初始化")

    neighbors = engine.graph_store.get_neighbors(name, depth=depth)
    return {"character": name, "depth": depth, "neighbors": neighbors}

@app.get("/api/graph/stats")
async def graph_stats():
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")
    if not engine.graph_store:
        raise HTTPException(status_code=503, detail="图谱未初始化")

    return engine.graph_store.get_graph_stats()

# ==================== 健康检查 ====================

@app.get("/api/health")
async def health():
    status = {
        "milvus": "unknown",
        "neo4j": "unknown",
        "memory": "unknown",
        "persona": "unknown",
        "engine": "unknown",
    }

    if engine is not None:
        status["engine"] = "ok"

        # 检查 Milvus
        try:
            if engine.orchestrator:
                status["milvus"] = "ok"
            else:
                status["milvus"] = "not_available"
        except Exception:
            status["milvus"] = "error"

        # 检查 Neo4j
        try:
            if engine.graph_store and engine.graph_store.driver:
                status["neo4j"] = "ok"
            else:
                status["neo4j"] = "not_available"
        except Exception:
            status["neo4j"] = "error"

        # 检查 Memory
        try:
            if engine.memory:
                status["memory"] = "ok"
            else:
                status["memory"] = "not_available"
        except Exception:
            status["memory"] = "error"

        # 检查 Persona
        try:
            if engine.persona_core:
                status["persona"] = "ok"
            else:
                status["persona"] = "not_available"
        except Exception:
            status["persona"] = "error"
    else:
        status["engine"] = "not_initialized"

    return status

# ==================== 启动 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000, reload=False)
