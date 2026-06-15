"""
Email service — sends personalized emails using Claude for content generation.
In production, integrates with SendGrid / AWS SES / Mailgun.
In development/demo mode, saves to a local log file and prints to console.
"""
import json
import logging
import os
import smtplib
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from groq import Groq
from sqlalchemy.orm import Session

from backend.agent.prompts import EMAIL_GENERATION_PROMPT
from backend.database.models import (
    Communication, CommunicationChannel, CommunicationPhase,
    CommunicationStatus, Lead, LeadEnrichment, Event,
)

logger = logging.getLogger(__name__)
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Demo mode: log emails to file instead of actually sending
DEMO_MODE = os.getenv("EMAIL_DEMO_MODE", "true").lower() == "true"
EMAIL_LOG_PATH = Path(os.getenv("EMAIL_LOG_PATH", "email_log.jsonl"))

STEP_OBJECTIVES = {
    "confirmation": "Confirmar a inscrição do lead e fornecer detalhes do evento. Gerar entusiasmo.",
    "what_to_expect": "Apresentar a agenda personalizada do evento com base no perfil do lead. Mostrar que o conteúdo foi feito para ele.",
    "reminder_7d": "Lembrar sobre o evento e pedir confirmação de presença. Usar dados de enriquecimento para personalizar.",
    "confirmation_request": "Solicitar confirmação urgente de presença. Tom mais direto. Criar senso de urgência.",
    "eve_reminder": "Última lembrança antes do evento. Logística + teaser personalizado baseado nos interesses do lead.",
    "thank_you": "Agradecer pela participação. Personalizar com base nas sessões que o lead assistiu. Soft CTA para demo.",
    "commercial_pitch": "Apresentar a plataforma Vigil.AI como solução para os desafios específicos do lead. CTA direto para agendar demo.",
    "value_add": "Compartilhar insight de compliance/segurança relevante ao setor do lead. CTA suave.",
    "final_follow_up": "Última tentativa de contato. Tom de urgência leve. Oferta exclusiva para participantes do Summit.",
    "no_show_recovery": "Lead não compareceu ao evento. Expressar compreensão e oferecer conteúdo alternativo. Recuperar o lead.",
}


class EmailService:
    def __init__(self, db: Session):
        self.db = db
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def send_email(
        self,
        lead_id: int,
        step_name: str,
        phase: str,
        custom_objective: str | None = None,
    ) -> dict:
        """
        Generate and send (or log) a personalized email for a lead.
        Returns a dict with status and communication ID.
        """
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}

        enrichment = self.db.query(LeadEnrichment).filter(
            LeadEnrichment.lead_id == lead_id
        ).first()

        event = self.db.query(Event).filter(Event.is_active == True).first()  # noqa: E712

        objective = custom_objective or STEP_OBJECTIVES.get(
            step_name, "Engajar o lead com conteúdo relevante."
        )

        # Generate content with LLM
        subject, body = self._generate_email_content(
            lead, enrichment, event, step_name, phase, objective
        )

        # Create communication record
        comm = Communication(
            lead_id=lead_id,
            channel=CommunicationChannel.EMAIL,
            phase=CommunicationPhase(phase),
            step_name=step_name,
            subject=subject,
            body=body,
            template_used=step_name,
            status=CommunicationStatus.PENDING,
            scheduled_at=datetime.now(timezone.utc),
            llm_model_used=MODEL,
            personalization_data={
                "seniority": enrichment.seniority_level if enrichment else None,
                "pain_points": enrichment.pain_points[:2] if enrichment else [],
            },
        )
        self.db.add(comm)
        self.db.commit()
        self.db.refresh(comm)

        # Send
        success = self._dispatch_email(lead.email, subject, body, comm.id)
        comm.status = CommunicationStatus.SENT if success else CommunicationStatus.FAILED
        if success:
            comm.sent_at = datetime.now(timezone.utc)
        self.db.commit()

        logger.info(f"Email '{step_name}' {'sent' if success else 'failed'} to lead {lead_id}")
        return {
            "communication_id": comm.id,
            "lead_id": lead_id,
            "step_name": step_name,
            "channel": "email",
            "subject": subject,
            "status": comm.status.value,
            "demo_mode": DEMO_MODE,
        }

    def _generate_email_content(
        self, lead, enrichment, event, step_name, phase, objective
    ) -> tuple[str, str]:
        """Use Claude to generate personalized email subject and body."""
        lead_data = {
            "name": lead.name,
            "first_name": lead.name.split()[0],
            "job_title": lead.job_title or "Executivo(a)",
            "company": lead.company or "sua empresa",
            "industry": lead.industry or "seu setor",
        }
        enrichment_data = {}
        if enrichment:
            enrichment_data = {
                "seniority_level": enrichment.seniority_level,
                "compliance_concerns": enrichment.compliance_concerns or [],
                "pain_points": enrichment.pain_points or [],
                "recommended_topics": enrichment.recommended_topics or [],
                "personalization_summary": enrichment.personalization_summary or "",
            }

        event_date = event.event_date.strftime("%d/%m/%Y") if event else "15/07/2026"
        event_location = event.location if event else "São Paulo, SP"

        prompt = EMAIL_GENERATION_PROMPT.format(
            event_date=event_date,
            event_location=event_location,
            message_objective=objective,
            phase=phase,
            step_name=step_name,
            lead_data=json.dumps(lead_data, ensure_ascii=False, indent=2),
            enrichment_data=json.dumps(enrichment_data, ensure_ascii=False, indent=2),
        )

        try:
            response = self.client.chat.completions.create(
                model=MODEL,
                max_tokens=1500,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = response.choices[0].message.content.strip()
            if "```json" in raw:
                raw = raw.split("```json")[1].split("```")[0].strip()
            elif "```" in raw:
                raw = raw.split("```")[1].split("```")[0].strip()
            data = json.loads(raw)
            return data.get("subject", f"Vigil Summit — {step_name}"), data.get("body", "")
        except Exception as e:
            logger.warning(f"Email LLM generation failed: {e}")
            return (
                f"Vigil Summit — {step_name}",
                f"Olá {lead.name},\n\nEm breve enviaremos mais detalhes.\n\nEquipe Vigil.AI",
            )

    def _dispatch_email(self, to_email: str, subject: str, body: str, comm_id: int) -> bool:
        """Dispatch the email. In demo mode, logs to file. In production, uses SMTP/SendGrid."""
        if DEMO_MODE:
            log_entry = {
                "communication_id": comm_id,
                "to": to_email,
                "subject": subject,
                "body": body,
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "demo": True,
            }
            try:
                with open(EMAIL_LOG_PATH, "a", encoding="utf-8") as f:
                    f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
                logger.info(f"[DEMO] Email logged: {subject} → {to_email}")
            except Exception as e:
                logger.error(f"Failed to write email log: {e}")
            return True

        # Production SMTP
        smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_user = os.getenv("SMTP_USER", "")
        smtp_pass = os.getenv("SMTP_PASS", "")
        from_email = os.getenv("FROM_EMAIL", smtp_user)

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = from_email
            msg["To"] = to_email
            msg.attach(MIMEText(body, "plain", "utf-8"))

            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.ehlo()
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.sendmail(from_email, to_email, msg.as_string())
            return True
        except Exception as e:
            logger.error(f"SMTP error sending to {to_email}: {e}")
            return False
