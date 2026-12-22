"""API-key-protected endpoints for external AI agents (e.g. Muse.ai)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.agent import (
    AgentBriefingResponse,
    AgentCreativeBriefResponse,
    AgentIngestRequest,
    AgentIngestResponse,
)
from app.services import agent_service
from app.utils.auth import require_agent_api_key

router = APIRouter(
    prefix="/api/agent",
    tags=["agent"],
    dependencies=[Depends(require_agent_api_key)],
)


@router.get("/briefing", response_model=AgentBriefingResponse)
def get_briefing(
    limit: int = Query(5, ge=1, le=20),
    category: str | None = Query(None, max_length=150),
    platform_id: int | None = Query(None, gt=0),
    db: Session = Depends(get_db),
):
    return agent_service.get_briefing(
        db, limit=limit, category=category, platform_id=platform_id
    )


@router.post("/ingest", response_model=AgentIngestResponse)
def ingest_products(
    payload: AgentIngestRequest,
    db: Session = Depends(get_db),
):
    return agent_service.ingest_items(db, payload)


@router.get(
    "/products/{product_id}/creative-brief",
    response_model=AgentCreativeBriefResponse,
)
def get_creative_brief(
    product_id: int,
    db: Session = Depends(get_db),
):
    return agent_service.get_creative_brief(db, product_id)
