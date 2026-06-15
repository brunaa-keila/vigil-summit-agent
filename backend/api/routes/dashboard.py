"""
Dashboard routes — protected by HTTP Basic Auth.
Returns funnel data for the monitoring panel.
"""
import os
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.services.funnel_service import FunnelService
from backend.database.models import Lead, Communication, Meeting, Registration

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
security = HTTPBasic()

DASHBOARD_USER = os.getenv("DASHBOARD_USER", "pareto")
DASHBOARD_PASS = os.getenv("DASHBOARD_PASS", "vigil2026")


def verify_credentials(credentials: Annotated[HTTPBasicCredentials, Depends(security)]):
    correct_user = secrets.compare_digest(
        credentials.username.encode("utf8"),
        DASHBOARD_USER.encode("utf8"),
    )
    correct_pass = secrets.compare_digest(
        credentials.password.encode("utf8"),
        DASHBOARD_PASS.encode("utf8"),
    )
    if not (correct_user and correct_pass):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas.",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


@router.get("/overview")
async def dashboard_overview(
    _=Depends(verify_credentials),
    db: Session = Depends(get_db),
):
    """Protected: full funnel overview for monitoring panel."""
    svc = FunnelService(db)
    stats = svc.get_funnel_stats()

    # Recent leads
    recent_leads = (
        db.query(Lead)
        .order_by(Lead.created_at.desc())
        .limit(10)
        .all()
    )

    # Recent communications
    recent_comms = (
        db.query(Communication)
        .order_by(Communication.sent_at.desc())
        .limit(10)
        .all()
    )

    # Upcoming meetings
    from datetime import datetime, timezone
    upcoming_meetings = (
        db.query(Meeting)
        .filter(
            Meeting.status == "scheduled",
            Meeting.scheduled_at >= datetime.now(timezone.utc),
        )
        .order_by(Meeting.scheduled_at.asc())
        .limit(5)
        .all()
    )

    return {
        "stats": stats,
        "recent_leads": [
            {
                "id": l.id,
                "name": l.name,
                "company": l.company,
                "job_title": l.job_title,
                "funnel_stage": l.funnel_stage.value,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in recent_leads
        ],
        "recent_communications": [
            {
                "id": c.id,
                "lead_id": c.lead_id,
                "channel": c.channel.value,
                "step_name": c.step_name,
                "status": c.status.value,
                "sent_at": c.sent_at.isoformat() if c.sent_at else None,
            }
            for c in recent_comms
        ],
        "upcoming_meetings": [
            {
                "id": m.id,
                "lead_id": m.lead_id,
                "scheduled_at": m.scheduled_at.isoformat() if m.scheduled_at else None,
                "meeting_type": m.meeting_type,
                "meet_link": m.meet_link,
            }
            for m in upcoming_meetings
        ],
    }
