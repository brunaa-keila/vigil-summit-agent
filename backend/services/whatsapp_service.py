"""
WhatsApp service — sends personalized WhatsApp messages using Claude for content generation.
In production, integrates with Twilio WhatsApp API or Meta Cloud API.
In demo mode, logs to a local file.
"""
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from groq import Groq
from sqlalchemy.orm import Session

from backend.agent.prompts import WHATSAPP_GENERATION_PROMPT
from backend.database.models import (
    Communication, CommunicationChannel, CommunicationPhase,
    CommunicationStatus, Lead, LeadEnrichment, Event,
)

logger = logging.getLogger(__name__)
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

DEMO_MODE = os.getenv("WHATSAPP_DEMO_MODE", "true").lower() == "true"
WHATSAPP_LOG_PATH = Path(os.getenv("WHATSAPP_LOG_PATH", "whatsapp_log.jsonl"))

WHATSAPP_STEP_OBJECTIVES = {
    "confirmation_urgent": "Solicitar confirmação de presença urgente. O evento é em breve. Tom direto e humano.",
    "event_day_morning": "Boas-vindas no dia do evento. Criar entusiasmo e informar horário/local.",
    "commercial_nudge": "Dar um nudge amigável para agendar demo da Vigil.AI. Lead não abriu o email.",
    "final_attempt": "Última tentativa de contato. Tom de preocupação genuína. Oferecer alternativas.",
    "no_show_check": "Lead não compareceu. Verificar se está bem. Oferecer conteúdo alternativo.",
}


class WhatsAppService:
    def __init__(self, db: Session):
        self.db = db
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def send_message(
        self,
        lead_id: int,
        step_name: str,
        phase: str,
        custom_objective: str | None = None,
    ) -> dict:
        """
        Generate and send (or log) a personalized WhatsApp message.
        Returns dict with status and communication ID.
        """
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}

        if not lead.phone:
            return {"error": f"Lead {lead_id} has no phone number registered."}

        enrichment = self.db.query(LeadEnrichment).filter(
            LeadEnrichment.lead_id == lead_id
        ).first()
        event = self.db.query(Event).filter(Event.is_active == True).first()  # noqa: E712

        objective = custom_objective or WHATSAPP_STEP_OBJECTIVES.get(
            step_name, "Engajar o lead e incentivar uma ação."
        )

        body = self._generate_whatsapp_content(lead, enrichment, event, step_name, objective)

        comm = Communication(
            lead_id=lead_id,
            channel=CommunicationChannel.WHATSAPP,
            phase=CommunicationPhase(phase),
            step_name=step_name,
            body=body,
            status=CommunicationStatus.PENDING,
            scheduled_at=datetime.now(timezone.utc),
            llm_model_used=MODEL,
        )
        self.db.add(comm)
        self.db.commit()
        self.db.refresh(comm)

        success = self._dispatch_whatsapp(lead.phone, body, comm.id)
        comm.status = CommunicationStatus.SENT if success else CommunicationStatus.FAILED
        if success:
            comm.sent_at = datetime.now(timezone.utc)
        self.db.commit()

        logger.info(f"WhatsApp '{step_name}' {'sent' if success else 'failed'} to lead {lead_id}")
        return {
            "communication_id": comm.id,
            "lead_id": lead_id,
            "step_name": step_name,
            "channel": "whatsapp",
            "phone": lead.phone,
            "status": comm.status.value,
            "demo_mode": DEMO_MODE,
        }

    def _generate_whatsapp_content(self, lead, enrichment, event, step_name, objective) -> str:
        lead_data = {
            "name": lead.name,
            "first_name": lead.name.split()[0],
            "job_title": lead.job_title or "Executivo(a)",
            "company": lead.company or "sua empresa",
        }
        event_date = event.event_date.strftime("%d/%m/%Y") if event else "15/07/2026"

        prompt = WHATSAPP_GENERATION_PROMPT.format(
            event_date=event_date,
            message_objective=objective,
            step_name=step_name,
            lead_data=json.dumps(lead_data, ensure_ascii=False, indent=2),
        )

        try:
            response = self.client.chat.completions.create(
                model=MODEL,
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = response.choices[0].message.content.strip()
            if "```json" in raw:
                raw = raw.split("```json")[1].split("```")[0].strip()
            elif "```" in raw:
                raw = raw.split("```")[1].split("```")[0].strip()
            data = json.loads(raw)
            return data.get("body", f"Olá {lead.name.split()[0]}! Até breve no Vigil Summit.")
        except Exception as e:
            logger.warning(f"WhatsApp LLM generation failed: {e}")
            return f"Olá {lead.name.split()[0]}! Não perca o Vigil Summit. 🔒"

    def _dispatch_whatsapp(self, phone: str, body: str, comm_id: int) -> bool:
        """Dispatch WhatsApp. In demo mode, logs to file. In production, uses Twilio/Meta API."""
        if DEMO_MODE:
            log_entry = {
                "communication_id": comm_id,
                "to": phone,
                "body": body,
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "demo": True,
            }
            try:
                with open(WHATSAPP_LOG_PATH, "a", encoding="utf-8") as f:
                    f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
                logger.info(f"[DEMO] WhatsApp logged to {phone}")
            except Exception as e:
                logger.error(f"Failed to write WhatsApp log: {e}")
            return True

        # Production: Twilio WhatsApp
        account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
        from_number = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
        to_number = f"whatsapp:{phone}"

        try:
            from twilio.rest import Client  # type: ignore
            client = Client(account_sid, auth_token)
            message = client.messages.create(
                body=body,
                from_=from_number,
                to=to_number,
            )
            logger.info(f"WhatsApp sent via Twilio: {message.sid}")
            return True
        except ImportError:
            logger.error("Twilio package not installed. Set WHATSAPP_DEMO_MODE=true for demo.")
            return False
        except Exception as e:
            logger.error(f"Twilio error: {e}")
            return False
