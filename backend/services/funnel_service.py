"""
Funnel service — handles lead lifecycle, funnel transitions, and statistics.
"""
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database.models import (
    Communication, CommunicationStatus, Event, FunnelStage,
    Lead, LeadEnrichment, Meeting, Registration, SessionInterest,
)

logger = logging.getLogger(__name__)


class FunnelService:
    def __init__(self, db: Session):
        self.db = db

    # ─── Lead retrieval ───────────────────────────────────────────────

    def get_lead_info(self, lead_id: int) -> dict:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}
        return self._serialize_lead(lead, full=True)

    def search_leads(
        self,
        query: str | None = None,
        funnel_stage: str | None = None,
        limit: int = 10,
    ) -> list[dict]:
        q = self.db.query(Lead)
        if query:
            pattern = f"%{query}%"
            q = q.filter(
                Lead.name.ilike(pattern)
                | Lead.email.ilike(pattern)
                | Lead.company.ilike(pattern)
            )
        if funnel_stage:
            q = q.filter(Lead.funnel_stage == FunnelStage(funnel_stage))
        leads = q.limit(limit).all()
        return [self._serialize_lead(l) for l in leads]

    def get_communications_history(self, lead_id: int) -> list[dict]:
        comms = (
            self.db.query(Communication)
            .filter(Communication.lead_id == lead_id)
            .order_by(Communication.scheduled_at.desc())
            .all()
        )
        return [
            {
                "id": c.id,
                "channel": c.channel.value,
                "phase": c.phase.value,
                "step_name": c.step_name,
                "subject": c.subject,
                "body": c.body,
                "status": c.status.value,
                "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
                "sent_at": c.sent_at.isoformat() if c.sent_at else None,
                "opened_at": c.opened_at.isoformat() if c.opened_at else None,
            }
            for c in comms
        ]

    # ─── Stage transitions ────────────────────────────────────────────

    def update_lead_stage(self, lead_id: int, new_stage: str, reason: str | None = None) -> dict:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}
        old_stage = lead.funnel_stage.value
        lead.funnel_stage = FunnelStage(new_stage)
        lead.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        logger.info(f"Lead {lead_id} stage: {old_stage} → {new_stage}. Reason: {reason}")
        return {"lead_id": lead_id, "old_stage": old_stage, "new_stage": new_stage}

    def confirm_lead_presence(self, lead_id: int) -> dict:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}
        reg = self.db.query(Registration).filter(Registration.lead_id == lead_id).first()
        if reg:
            reg.is_confirmed = True
            reg.confirmed_at = datetime.now(timezone.utc)
        lead.funnel_stage = FunnelStage.CONFIRMED
        lead.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return {"lead_id": lead_id, "confirmed": True, "funnel_stage": "confirmed"}

    def mark_lead_attended(self, lead_id: int, session_ids: list[int] | None = None) -> dict:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}
        reg = self.db.query(Registration).filter(Registration.lead_id == lead_id).first()
        if reg:
            reg.is_present = True
            reg.checked_in_at = datetime.now(timezone.utc)
        if session_ids:
            for sid in session_ids:
                interest = self.db.query(SessionInterest).filter(
                    SessionInterest.lead_id == lead_id,
                    SessionInterest.session_id == sid,
                ).first()
                if interest:
                    interest.attended = True
                else:
                    self.db.add(SessionInterest(lead_id=lead_id, session_id=sid, attended=True))
        lead.funnel_stage = FunnelStage.ATTENDED
        lead.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        return {"lead_id": lead_id, "attended": True, "sessions_recorded": len(session_ids or [])}

    # ─── Meeting scheduling ───────────────────────────────────────────

    def schedule_meeting(
        self,
        lead_id: int,
        scheduled_at: str,
        meeting_type: str = "demo",
        notes: str | None = None,
    ) -> dict:
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}

        dt = datetime.fromisoformat(scheduled_at)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        meeting = Meeting(
            lead_id=lead_id,
            scheduled_at=dt,
            meeting_type=meeting_type,
            notes=notes,
            status="scheduled",
            meet_link=f"https://meet.vigil.ai/demo/{lead_id}",
        )
        self.db.add(meeting)
        lead.funnel_stage = FunnelStage.MEETING_SCHEDULED
        lead.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(meeting)

        return {
            "meeting_id": meeting.id,
            "lead_id": lead_id,
            "scheduled_at": dt.isoformat(),
            "meeting_type": meeting_type,
            "meet_link": meeting.meet_link,
            "funnel_stage": "meeting_scheduled",
        }

    # ─── Funnel statistics ────────────────────────────────────────────

    def get_funnel_stats(self) -> dict[str, Any]:
        total = self.db.query(func.count(Lead.id)).scalar() or 0
        event = self.db.query(Event).filter(Event.is_active == True).first()  # noqa: E712
        max_capacity = event.max_capacity if event else 120

        stage_counts: dict[str, int] = {}
        for stage in FunnelStage:
            count = (
                self.db.query(func.count(Lead.id))
                .filter(Lead.funnel_stage == stage)
                .scalar()
                or 0
            )
            stage_counts[stage.value] = count

        confirmed = stage_counts.get("confirmed", 0)
        attended = stage_counts.get("attended", 0) + stage_counts.get("follow_up", 0) + \
                   stage_counts.get("meeting_scheduled", 0) + stage_counts.get("converted", 0)
        meetings = self.db.query(func.count(Meeting.id)).scalar() or 0

        # Communication metrics
        total_comms = self.db.query(func.count(Communication.id)).scalar() or 0
        sent_comms = (
            self.db.query(func.count(Communication.id))
            .filter(Communication.status.in_([
                CommunicationStatus.SENT,
                CommunicationStatus.DELIVERED,
                CommunicationStatus.OPENED,
                CommunicationStatus.CLICKED,
            ]))
            .scalar() or 0
        )
        opened_comms = (
            self.db.query(func.count(Communication.id))
            .filter(Communication.status.in_([
                CommunicationStatus.OPENED,
                CommunicationStatus.CLICKED,
            ]))
            .scalar() or 0
        )

        return {
            "total_leads": total,
            "event_capacity": max_capacity,
            "capacity_fill_rate": round(total / max_capacity * 100, 1) if max_capacity else 0,
            "funnel_stages": stage_counts,
            "confirmation_rate": round(confirmed / total * 100, 1) if total else 0,
            "attendance_rate": round(attended / confirmed * 100, 1) if confirmed else 0,
            "meetings_scheduled": meetings,
            "meeting_conversion_rate": round(meetings / attended * 100, 1) if attended else 0,
            "communications": {
                "total": total_comms,
                "sent": sent_comms,
                "opened": opened_comms,
                "open_rate": round(opened_comms / sent_comms * 100, 1) if sent_comms else 0,
            },
        }

    # ─── Serialization ────────────────────────────────────────────────

    def _serialize_lead(self, lead: Lead, full: bool = False) -> dict:
        data: dict[str, Any] = {
            "id": lead.id,
            "name": lead.name,
            "email": lead.email,
            "phone": lead.phone,
            "job_title": lead.job_title,
            "company": lead.company,
            "industry": lead.industry,
            "company_size": lead.company_size.value if lead.company_size else None,
            "funnel_stage": lead.funnel_stage.value,
            "source": lead.source,
            "created_at": lead.created_at.isoformat() if lead.created_at else None,
        }
        if full:
            enr = lead.enrichment
            data["enrichment"] = {
                "seniority_level": enr.seniority_level,
                "department": enr.department,
                "security_maturity_score": enr.security_maturity_score,
                "compliance_concerns": enr.compliance_concerns,
                "pain_points": enr.pain_points,
                "recommended_topics": enr.recommended_topics,
                "personalization_summary": enr.personalization_summary,
            } if enr else None
            reg = lead.registration
            data["registration"] = {
                "registered_at": reg.registered_at.isoformat() if reg and reg.registered_at else None,
                "is_confirmed": reg.is_confirmed if reg else False,
                "is_present": reg.is_present if reg else False,
                "interests": reg.interests_at_registration if reg else [],
            } if reg else None
            data["meetings_count"] = len(lead.meetings)
            data["communications_count"] = len(lead.communications)
        return data
