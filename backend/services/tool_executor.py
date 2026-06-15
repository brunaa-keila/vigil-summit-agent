"""
Tool executor — routes agent tool calls to the appropriate service methods.
"""
import logging
from typing import Any

from sqlalchemy.orm import Session

from backend.services.enrichment_service import EnrichmentService
from backend.services.email_service import EmailService
from backend.services.whatsapp_service import WhatsAppService
from backend.services.funnel_service import FunnelService

logger = logging.getLogger(__name__)


class ToolExecutor:
    """Central dispatcher for all agent tool calls."""

    def __init__(self, db: Session):
        self.db = db
        self.funnel_svc = FunnelService(db)
        self.enrichment_svc = EnrichmentService(db)
        self.email_svc = EmailService(db)
        self.whatsapp_svc = WhatsAppService(db)

    def execute(self, tool_name: str, tool_input: dict[str, Any]) -> Any:
        handlers = {
            "get_lead_info": self._get_lead_info,
            "search_leads": self._search_leads,
            "enrich_lead": self._enrich_lead,
            "send_communication": self._send_communication,
            "update_lead_stage": self._update_lead_stage,
            "schedule_meeting": self._schedule_meeting,
            "get_funnel_stats": self._get_funnel_stats,
            "run_pre_event_sequence": self._run_pre_event_sequence,
            "run_post_event_sequence": self._run_post_event_sequence,
            "confirm_lead_presence": self._confirm_lead_presence,
            "mark_lead_attended": self._mark_lead_attended,
            "get_communications_history": self._get_communications_history,
        }
        handler = handlers.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}
        return handler(**tool_input)

    def _get_lead_info(self, lead_id: int) -> dict:
        return self.funnel_svc.get_lead_info(lead_id)

    def _search_leads(
        self,
        query: str | None = None,
        funnel_stage: str | None = None,
        limit: int = 10,
    ) -> list:
        return self.funnel_svc.search_leads(query, funnel_stage, limit)

    def _enrich_lead(self, lead_id: int) -> dict:
        return self.enrichment_svc.enrich_lead(lead_id)

    def _send_communication(
        self,
        lead_id: int,
        channel: str,
        step_name: str,
        phase: str,
        custom_objective: str | None = None,
    ) -> dict:
        if channel == "email":
            return self.email_svc.send_email(lead_id, step_name, phase, custom_objective)
        elif channel == "whatsapp":
            return self.whatsapp_svc.send_message(lead_id, step_name, phase, custom_objective)
        return {"error": f"Unknown channel: {channel}"}

    def _update_lead_stage(self, lead_id: int, new_stage: str, reason: str | None = None) -> dict:
        return self.funnel_svc.update_lead_stage(lead_id, new_stage, reason)

    def _schedule_meeting(
        self,
        lead_id: int,
        scheduled_at: str,
        meeting_type: str = "demo",
        notes: str | None = None,
    ) -> dict:
        return self.funnel_svc.schedule_meeting(lead_id, scheduled_at, meeting_type, notes)

    def _get_funnel_stats(self) -> dict:
        return self.funnel_svc.get_funnel_stats()

    def _confirm_lead_presence(self, lead_id: int) -> dict:
        return self.funnel_svc.confirm_lead_presence(lead_id)

    def _mark_lead_attended(
        self,
        lead_id: int,
        session_ids: list[int] | None = None,
    ) -> dict:
        return self.funnel_svc.mark_lead_attended(lead_id, session_ids)

    def _get_communications_history(self, lead_id: int) -> list:
        return self.funnel_svc.get_communications_history(lead_id)

    def _run_pre_event_sequence(self, lead_id: int | None = None) -> dict:
        from backend.scheduler.tasks import run_pre_event_sequence
        return run_pre_event_sequence(self.db, lead_id)

    def _run_post_event_sequence(self, lead_id: int | None = None) -> dict:
        from backend.scheduler.tasks import run_post_event_sequence
        return run_post_event_sequence(self.db, lead_id)
