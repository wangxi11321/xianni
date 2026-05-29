"""
API Schemas - Pydantic request/response models.
"""
from pydantic import BaseModel, Field
from typing import Optional


class ChatRequest(BaseModel):
    user_id: str = Field(default="player_001")
    message: str
    session_id: Optional[str] = None
    force_mode: Optional[int] = Field(default=None, ge=0, le=3)


class ModeInfo(BaseModel):
    mode: int
    mode_name: str
    complexity_score: float
    agents_invoked: list[str] = []
    depth_used: int = 0
    max_depth: int = 0


class ChatResponse(BaseModel):
    answer: str
    metadata: dict = {}
    planner_info: dict = {}
    mode_info: Optional[ModeInfo] = None


class HealthStatus(BaseModel):
    engine: str = "unknown"
    milvus: str = "unknown"
    neo4j: str = "unknown"
    memory: str = "unknown"
    persona: str = "unknown"
    mode_router: str = "unknown"
