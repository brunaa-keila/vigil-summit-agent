"""
Lead registration and management routes.
"""
import secrets
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import (
    CompanySize, Event, FunnelStage, Lead, Registration,
)
from backend.services.enrichment_service import EnrichmentService
from backend.services.email_service import EmailService
from backend.services.funnel_service import FunnelService

router = APIRouter(prefix="/leads", tags=["Leads"])


# ─── Schemas ─────────────────────────────────────────────────────────

class LeadCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    job_title: Optional[str] = None
    company: Optional[str] = None
    company_size: Optional[CompanySize] = None
    industry: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    has_companion: bool = False
    companion_name: Optional[str] = None
    companion_email: Optional[EmailStr] = None
    interests_at_registration: Optional[list[str]] = None
    how_heard_about: Optional[str] = None
    lgpd_consent: bool = Field(..., description="LGPD consent — must be true to register.")


class LeadResponse(BaseModel):
    id: int
    name: str
    email: str
    job_title: Optional[str]
    company: Optional[str]
    industry: Optional[str]
    funnel_stage: str
    created_at: Optional[str]

    model_config = {"from_attributes": True}


class ConfirmPresenceRequest(BaseModel):
    token: str


# ─── Routes ──────────────────────────────────────────────────────────

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_lead(payload: LeadCreate, db: Session = Depends(get_db)):
    """
    Public endpoint for lead registration (landing page form submission).
    Phase 1 — Lead Capture.
    """
    if not payload.lgpd_consent:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Consentimento LGPD é obrigatório para realizar a inscrição.",
        )

    # Check for duplicate
    existing = db.query(Lead).filter(Lead.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este email já está cadastrado. Verifique sua caixa de entrada.",
        )

    # Create lead
    lead = Lead(
        name=payload.name,
        email=str(payload.email),
        phone=payload.phone,
        linkedin_url=payload.linkedin_url,
        job_title=payload.job_title,
        company=payload.company,
        company_size=payload.company_size,
        industry=payload.industry,
        city=payload.city,
        state=payload.state,
        has_companion=payload.has_companion,
        companion_name=payload.companion_name,
        companion_email=str(payload.companion_email) if payload.companion_email else None,
        funnel_stage=FunnelStage.CAPTURED,
        source="landing_page",
    )
    db.add(lead)
    db.flush()  # get lead.id

    # Register for the active event
    event = db.query(Event).filter(Event.is_active == True).first()  # noqa: E712
    if event:
        # Check capacity
        current_count = db.query(Registration).filter(
            Registration.event_id == event.id
        ).count()
        if current_count >= event.max_capacity:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Infelizmente as vagas para o evento estão esgotadas.",
            )

        reg = Registration(
            lead_id=lead.id,
            event_id=event.id,
            confirmation_token=secrets.token_urlsafe(32),
            interests_at_registration=payload.interests_at_registration or [],
            how_heard_about=payload.how_heard_about,
        )
        db.add(reg)

    db.commit()
    db.refresh(lead)

    # Trigger async enrichment + confirmation email
    try:
        enr_svc = EnrichmentService(db)
        enr_svc.enrich_lead(lead.id)

        email_svc = EmailService(db)
        email_svc.send_email(lead.id, "confirmation", "pre_event")
    except Exception:
        pass  # Don't fail registration if post-processing fails

    return {
        "message": "Inscrição realizada com sucesso! Verifique seu email.",
        "lead_id": lead.id,
        "name": lead.name,
        "email": lead.email,
        "event": event.name if event else None,
    }


@router.get("/", response_model=list[LeadResponse])
async def list_leads(
    stage: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """List all leads with optional filter by stage or search term."""
    svc = FunnelService(db)
    return svc.search_leads(query=search, funnel_stage=stage, limit=limit)


@router.get("/{lead_id}")
async def get_lead(lead_id: int, db: Session = Depends(get_db)):
    """Get full lead profile including enrichment and registration data."""
    svc = FunnelService(db)
    result = svc.get_lead_info(lead_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.get("/{lead_id}/communications")
async def get_communications(lead_id: int, db: Session = Depends(get_db)):
    """Get full communication history for a lead."""
    svc = FunnelService(db)
    return svc.get_communications_history(lead_id)


@router.post("/{lead_id}/confirm")
async def confirm_presence(lead_id: int, db: Session = Depends(get_db)):
    """Manually confirm a lead's presence at the event."""
    svc = FunnelService(db)
    result = svc.confirm_lead_presence(lead_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.post("/{lead_id}/attended")
async def mark_attended(
    lead_id: int,
    session_ids: Optional[list[int]] = None,
    db: Session = Depends(get_db),
):
    """Mark a lead as having attended the event."""
    svc = FunnelService(db)
    result = svc.mark_lead_attended(lead_id, session_ids)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.get("/confirm/{token}")
async def confirm_by_token(token: str, db: Session = Depends(get_db)):
    """
    Endpoint triggered when lead clicks confirmation link in email.
    Marks registration as confirmed.
    """
    reg = db.query(Registration).filter(
        Registration.confirmation_token == token
    ).first()
    if not reg:
        raise HTTPException(status_code=404, detail="Token de confirmação inválido.")

    reg.is_confirmed = True
    reg.confirmed_at = datetime.now(timezone.utc)
    lead = db.query(Lead).filter(Lead.id == reg.lead_id).first()
    if lead and lead.funnel_stage == FunnelStage.ENRICHED:
        lead.funnel_stage = FunnelStage.CONFIRMED
    db.commit()

    return {
        "message": "Presença confirmada com sucesso! Nos vemos no Vigil Summit. 🔒",
        "lead_name": lead.name if lead else None,
    }
