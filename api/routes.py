"""
API Routes - Chat, mode status, health check endpoints.
"""
import time
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pathlib import Path

from api.schemas import ChatRequest, ChatResponse, ModeInfo

router = APIRouter()
_engine_instance = None


def set_engine(engine):
    """Set the global engine instance (called during app startup)."""
    global _engine_instance
    _engine_instance = engine


def get_engine():
    """Get the global engine instance."""
    return _engine_instance


@router.get("/", response_class=HTMLResponse)
async def index():
    """Serve frontend HTML."""
    html_path = Path(__file__).resolve().parent.parent / "static" / "index.html"
    if html_path.exists():
        return html_path.read_text(encoding="utf-8")
    return "<h1>仙逆 · 认知天道</h1><p>static/index.html 未找到</p>"


@router.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """
    Chat endpoint with mode routing.

    Routes query through complexity router -> mode router -> appropriate pipeline.
    """
    from core.complexity_router import classify_complexity
    from core.config import Mode, MODE_NAMES

    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="引擎未初始化")

    start_time = time.time()

    # Classify complexity (or use forced mode)
    if req.force_mode is not None:
        mode = Mode(req.force_mode)
        score = 50
        mode_name = MODE_NAMES.get(req.force_mode, "未知模式")
    else:
        score, mode_name, mode = classify_complexity(req.message)

    # Process with mode
    result = engine.process_with_mode(mode, req.user_id, req.message, req.session_id)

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

    mode_info = ModeInfo(
        mode=mode.value,
        mode_name=mode_name,
        complexity_score=float(score),
        agents_invoked=agents_invoked,
        depth_used=depth_used,
        max_depth=mode.value + 1,
    )

    return ChatResponse(
        answer=answer,
        metadata={
            "processing_time_ms": processing_ms,
            "user_id": req.user_id,
        },
        planner_info=planner_info,
        mode_info=mode_info,
    )


@router.get("/api/mode/status")
async def mode_status():
    """Current mode routing configuration."""
    from core.config import MODE_BEHAVIOR, MODE_NAMES, MODE_MAX_DEPTHS

    return {
        "modes": {
            str(m.value): {
                "name": MODE_NAMES[m.value],
                "threshold": MODE_BEHAVIOR[m.value],
                "max_depth": MODE_MAX_DEPTHS[m.value],
            }
            for m in MODE_BEHAVIOR
        },
        "max_reasoning_depth": MODE_MAX_DEPTHS[3],
    }


@router.get("/api/health")
async def health():
    """Health check for all services."""
    engine = get_engine()
    status = {
        "milvus": "unknown",
        "neo4j": "unknown",
        "memory": "unknown",
        "persona": "unknown",
        "engine": "unknown",
        "mode_router": "unknown",
    }

    if engine is not None:
        status["engine"] = "ok"
        status["mode_router"] = "ok"

        try:
            if engine.orchestrator:
                status["milvus"] = "ok"
            else:
                status["milvus"] = "not_available"
        except Exception:
            status["milvus"] = "error"

        try:
            if engine.graph_store and engine.graph_store.driver:
                status["neo4j"] = "ok"
            else:
                status["neo4j"] = "not_available"
        except Exception:
            status["neo4j"] = "error"

        try:
            if engine.memory:
                status["memory"] = "ok"
            else:
                status["memory"] = "not_available"
        except Exception:
            status["memory"] = "error"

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


# ========== Phase 2 Endpoints ==========

@router.get("/api/sandbox/beliefs")
async def sandbox_beliefs(status: str = None):
    """List sandbox beliefs, optionally filtered by status."""
    from sandbox.sandbox_manager import SandboxManager
    sm = SandboxManager()
    beliefs = sm.get_beliefs(status)
    stats = sm.get_stats()
    return {"beliefs": beliefs, "stats": stats}


@router.post("/api/sandbox/{belief_id}/promote")
async def promote_belief(belief_id: str, reason: str = ""):
    """Manually promote a sandbox belief."""
    from sandbox.sandbox_manager import SandboxManager
    sm = SandboxManager()
    belief = sm.get_belief(belief_id)
    if not belief:
        raise HTTPException(status_code=404, detail=f"Belief {belief_id} not found")
    sm.promote(belief_id, reason or "手动晋升")
    return {"belief_id": belief_id, "action": "promoted"}


@router.post("/api/sandbox/{belief_id}/reject")
async def reject_belief(belief_id: str, reason: str = ""):
    """Reject a sandbox belief."""
    from sandbox.sandbox_manager import SandboxManager
    sm = SandboxManager()
    belief = sm.get_belief(belief_id)
    if not belief:
        raise HTTPException(status_code=404, detail=f"Belief {belief_id} not found")
    sm.reject(belief_id, reason or "手动拒绝")
    return {"belief_id": belief_id, "action": "rejected"}


@router.get("/api/firewall/stats")
async def firewall_stats():
    """Firewall system statistics."""
    from sandbox.sandbox_manager import SandboxManager
    sm = SandboxManager()
    return {
        "sandbox_stats": sm.get_stats(),
        "pending_beliefs": sm.get_pending_count(),
        "layers": [
            "Layer1-输入质量过滤",
            "Layer2-世界观一致性",
            "Layer3-人格一致性",
            "Layer4-逻辑一致性",
            "Layer5-长期价值评估",
            "Layer6-时间稳定性检测",
        ],
    }


@router.get("/api/mapping/worlds")
async def mapping_worlds():
    """List registered world pairs and mapping stats."""
    from mapping.reality_cultivation_mapper import RealityCultivationMapper
    from mapping.multi_world_registry import MultiWorldRegistry
    from databases.mapping_db import MappingDB

    registry = MultiWorldRegistry()
    registry.register(RealityCultivationMapper())

    mapping_db = MappingDB()

    return {
        "registered_worlds": list(registry.get_worlds()),
        "registered_pairs": [{"source": s, "target": t} for s, t in registry.get_registered_pairs()],
        "db_stats": mapping_db.get_stats(),
    }


@router.post("/api/mapping/register")
async def register_mapping(source_concept: str, target_concept: str,
                           source_world: str, target_world: str,
                           explanation: str = "", is_manual: bool = True):
    """Register a new concept mapping."""
    from databases.mapping_db import MappingDB
    mapping_db = MappingDB()
    success = mapping_db.add_mapping(
        source_concept, target_concept, source_world, target_world,
        explanation=explanation, is_manual=is_manual
    )
    if success:
        return {"status": "ok", "mapping": {
            "source": source_concept, "target": target_concept,
            "source_world": source_world, "target_world": target_world,
        }}
    raise HTTPException(status_code=500, detail="Failed to register mapping")
