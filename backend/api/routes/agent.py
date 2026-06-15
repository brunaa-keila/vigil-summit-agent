"""
Agent interaction routes — chat interface and autonomous task trigger.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.agent.vigil_agent import VigilAgent
from backend.services.tool_executor import ToolExecutor
from backend.services.funnel_service import FunnelService

router = APIRouter(prefix="/agent", tags=["Agent"])


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    lead_id: Optional[int] = None


class ChatResponse(BaseModel):
    session_id: str
    response: str


def _build_agent(db: Session) -> VigilAgent:
    agent = VigilAgent(db)
    executor = ToolExecutor(db)
    agent.set_tool_executor(executor)
    return agent


@router.post("/chat", response_model=ChatResponse)
async def chat_with_agent(payload: ChatRequest, db: Session = Depends(get_db)):
    """
    Send a message to the Vigil Agent and get a response.
    Maintains conversation context per session_id.
    """
    session_id = payload.session_id or f"session_{uuid.uuid4().hex[:12]}"
    agent = _build_agent(db)
    response = agent.chat(
        user_message=payload.message,
        session_id=session_id,
        lead_id=payload.lead_id,
    )
    return ChatResponse(session_id=session_id, response=response)


@router.post("/run-pre-event-sequence")
async def trigger_pre_event_sequence(
    lead_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Manually trigger the pre-event communication sequence.
    If lead_id is provided, runs only for that lead.
    Otherwise processes all eligible leads.
    """
    from backend.scheduler.tasks import run_pre_event_sequence
    result = run_pre_event_sequence(db, lead_id)
    return result


@router.post("/run-post-event-sequence")
async def trigger_post_event_sequence(
    lead_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Manually trigger the post-event follow-up sequence.
    """
    from backend.scheduler.tasks import run_post_event_sequence
    result = run_post_event_sequence(db, lead_id)
    return result


@router.get("/stats")
async def get_funnel_stats(db: Session = Depends(get_db)):
    """Get real-time funnel statistics."""
    svc = FunnelService(db)
    return svc.get_funnel_stats()
