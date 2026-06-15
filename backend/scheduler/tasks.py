"""
Scheduler — automated communication sequences for Vigil Summit.

Pre-event régua:
  T+0   → confirmation email        (triggered at registration)
  T+2   → what_to_expect email
  E-7   → reminder_7d email
  E-3   → confirmation_request email + WhatsApp (if not confirmed)
  E-2   → follow-up WhatsApp (if still not confirmed after E-3)
  E-1   → eve_reminder email
  E-0   → event_day_morning WhatsApp (8:00 AM)

Post-event régua:
  P+1   → thank_you email
  P+3   → commercial_pitch email
  P+5   → commercial_nudge WhatsApp (if email not opened)
  P+7   → value_add email
  P+10  → final_follow_up email + WhatsApp
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session

from backend.database.connection import SessionLocal
from backend.database.models import (
    Communication, CommunicationStatus, Event, FunnelStage, Lead, Registration,
)
from backend.services.email_service import EmailService
from backend.services.whatsapp_service import WhatsAppService

logger = logging.getLogger(__name__)

_scheduler = BackgroundScheduler(timezone="America/Sao_Paulo")


def _get_active_event(db: Session) -> Optional[Event]:
    return db.query(Event).filter(Event.is_active == True).first()  # noqa: E712


def _days_until_event(event: Event) -> int:
    now = datetime.now(timezone.utc)
    delta = event.event_date.replace(tzinfo=timezone.utc) - now
    return delta.days


def _days_since_event(event: Event) -> int:
    now = datetime.now(timezone.utc)
    delta = now - event.event_date.replace(tzinfo=timezone.utc)
    return delta.days


def _has_comm(db: Session, lead_id: int, step_name: str) -> bool:
    """Check if a communication step was already sent to this lead."""
    existing = (
        db.query(Communication)
        .filter(
            Communication.lead_id == lead_id,
            Communication.step_name == step_name,
            Communication.status.in_([
                CommunicationStatus.SENT,
                CommunicationStatus.DELIVERED,
                CommunicationStatus.OPENED,
            ]),
        )
        .first()
    )
    return existing is not None


def _days_since_registration(reg: Registration) -> int:
    if not reg or not reg.registered_at:
        return 0
    now = datetime.now(timezone.utc)
    delta = now - reg.registered_at.replace(tzinfo=timezone.utc)
    return delta.days


def run_pre_event_sequence(db: Session, lead_id: Optional[int] = None) -> dict:
    """
    Determine and send the next pre-event communication for eligible leads.
    Called by the scheduler (hourly) and can be triggered manually via API.
    """
    event = _get_active_event(db)
    if not event:
        return {"message": "No active event found.", "processed": 0}

    days_to_event = _days_until_event(event)
    processed = []
    skipped = []

    # Query leads
    q = db.query(Lead).filter(
        Lead.funnel_stage.in_([
            FunnelStage.CAPTURED,
            FunnelStage.ENRICHED,
            FunnelStage.CONFIRMED,
        ])
    )
    if lead_id:
        q = q.filter(Lead.id == lead_id)
    leads = q.all()

    email_svc = EmailService(db)
    wa_svc = WhatsAppService(db)

    for lead in leads:
        reg = db.query(Registration).filter(Registration.lead_id == lead.id).first()
        days_registered = _days_since_registration(reg)
        actions_taken = []

        # T+2: what_to_expect (2 days after registration)
        if days_registered >= 2 and not _has_comm(db, lead.id, "what_to_expect"):
            email_svc.send_email(lead.id, "what_to_expect", "pre_event")
            actions_taken.append("what_to_expect")

        # E-7: reminder_7d (7 days before event)
        if days_to_event <= 7 and not _has_comm(db, lead.id, "reminder_7d"):
            email_svc.send_email(lead.id, "reminder_7d", "pre_event")
            actions_taken.append("reminder_7d")

        # E-3: confirmation_request
        if days_to_event <= 3 and not _has_comm(db, lead.id, "confirmation_request"):
            email_svc.send_email(lead.id, "confirmation_request", "pre_event")
            if lead.phone:
                wa_svc.send_message(lead.id, "confirmation_urgent", "pre_event")
            actions_taken.append("confirmation_request")

        # E-2: follow-up WhatsApp if still not confirmed
        if (
            days_to_event <= 2
            and lead.funnel_stage not in [FunnelStage.CONFIRMED]
            and not _has_comm(db, lead.id, "confirmation_follow_up_wa")
            and lead.phone
        ):
            wa_svc.send_message(lead.id, "confirmation_urgent", "pre_event",
                                custom_objective=(
                                    "Segunda tentativa de confirmação. Lead ainda não confirmou presença. "
                                    "Criar urgência — o evento é amanhã e as vagas são limitadas."
                                ))
            # Log with a distinct step name to avoid re-sending
            actions_taken.append("confirmation_follow_up_wa")

        # E-1: eve_reminder
        if days_to_event <= 1 and not _has_comm(db, lead.id, "eve_reminder"):
            email_svc.send_email(lead.id, "eve_reminder", "pre_event")
            actions_taken.append("eve_reminder")

        # E-0: event day WhatsApp (morning)
        if days_to_event == 0 and not _has_comm(db, lead.id, "event_day_morning") and lead.phone:
            wa_svc.send_message(lead.id, "event_day_morning", "pre_event")
            actions_taken.append("event_day_morning")

        if actions_taken:
            processed.append({"lead_id": lead.id, "name": lead.name, "actions": actions_taken})
        else:
            skipped.append(lead.id)

    return {
        "event": event.name,
        "days_to_event": days_to_event,
        "leads_processed": len(processed),
        "leads_skipped": len(skipped),
        "details": processed,
    }


def run_post_event_sequence(db: Session, lead_id: Optional[int] = None) -> dict:
    """
    Determine and send the next post-event follow-up for attended leads.
    """
    event = _get_active_event(db)
    if not event:
        return {"message": "No active event found.", "processed": 0}

    days_since = _days_since_event(event)
    if days_since < 0:
        return {"message": "Event has not occurred yet.", "processed": 0}

    q = db.query(Lead).filter(
        Lead.funnel_stage.in_([
            FunnelStage.ATTENDED,
            FunnelStage.FOLLOW_UP,
        ])
    )
    if lead_id:
        q = q.filter(Lead.id == lead_id)
    leads = q.all()

    email_svc = EmailService(db)
    wa_svc = WhatsAppService(db)
    processed = []
    skipped = []

    for lead in leads:
        actions_taken = []

        # P+1: thank_you
        if days_since >= 1 and not _has_comm(db, lead.id, "thank_you"):
            email_svc.send_email(lead.id, "thank_you", "post_event")
            lead.funnel_stage = FunnelStage.FOLLOW_UP
            actions_taken.append("thank_you")

        # P+3: commercial_pitch
        if days_since >= 3 and not _has_comm(db, lead.id, "commercial_pitch"):
            email_svc.send_email(lead.id, "commercial_pitch", "post_event")
            actions_taken.append("commercial_pitch")

        # P+5: WhatsApp if commercial_pitch not opened
        if days_since >= 5 and not _has_comm(db, lead.id, "commercial_nudge_wa") and lead.phone:
            # Check if email was opened
            pitch_email = (
                db.query(Communication)
                .filter(
                    Communication.lead_id == lead.id,
                    Communication.step_name == "commercial_pitch",
                )
                .first()
            )
            if pitch_email and pitch_email.status not in [
                CommunicationStatus.OPENED, CommunicationStatus.CLICKED
            ]:
                wa_svc.send_message(lead.id, "commercial_nudge", "post_event")
                actions_taken.append("commercial_nudge_wa")

        # P+7: value_add email
        if days_since >= 7 and not _has_comm(db, lead.id, "value_add"):
            email_svc.send_email(lead.id, "value_add", "post_event")
            actions_taken.append("value_add")

        # P+10: final_follow_up
        if days_since >= 10 and not _has_comm(db, lead.id, "final_follow_up"):
            email_svc.send_email(lead.id, "final_follow_up", "post_event")
            if lead.phone:
                wa_svc.send_message(lead.id, "final_attempt", "post_event")
            actions_taken.append("final_follow_up")

        if actions_taken:
            db.commit()
            processed.append({"lead_id": lead.id, "name": lead.name, "actions": actions_taken})
        else:
            skipped.append(lead.id)

    return {
        "event": event.name,
        "days_since_event": days_since,
        "leads_processed": len(processed),
        "leads_skipped": len(skipped),
        "details": processed,
    }


def run_no_show_sequence(db: Session) -> dict:
    """
    Special sequence for leads who were confirmed but didn't attend.
    Triggered the day after the event.
    """
    event = _get_active_event(db)
    if not event:
        return {"message": "No active event found."}

    days_since = _days_since_event(event)
    if days_since < 1:
        return {"message": "Event has not occurred yet."}

    no_shows = db.query(Lead).filter(Lead.funnel_stage == FunnelStage.NO_SHOW).all()
    email_svc = EmailService(db)
    processed = []

    for lead in no_shows:
        if not _has_comm(db, lead.id, "no_show_recovery"):
            email_svc.send_email(
                lead.id, "no_show_recovery", "post_event",
                custom_objective=(
                    "O lead estava confirmado mas não compareceu ao evento. "
                    "Expressar compreensão, não constrangimento. Oferecer acesso ao conteúdo gravado "
                    "e abrir caminho para uma reunião individual para ver a demo da plataforma."
                )
            )
            processed.append(lead.id)

    return {"no_show_leads_contacted": len(processed)}


# ─── Scheduler job wrappers ───────────────────────────────────────────

def _hourly_pre_event_job():
    db = SessionLocal()
    try:
        result = run_pre_event_sequence(db)
        logger.info(f"[Scheduler] Pre-event sequence: {result}")
    except Exception as e:
        logger.error(f"[Scheduler] Pre-event error: {e}")
    finally:
        db.close()


def _hourly_post_event_job():
    db = SessionLocal()
    try:
        result = run_post_event_sequence(db)
        logger.info(f"[Scheduler] Post-event sequence: {result}")
    except Exception as e:
        logger.error(f"[Scheduler] Post-event error: {e}")
    finally:
        db.close()


def _daily_no_show_job():
    db = SessionLocal()
    try:
        result = run_no_show_sequence(db)
        logger.info(f"[Scheduler] No-show sequence: {result}")
    except Exception as e:
        logger.error(f"[Scheduler] No-show error: {e}")
    finally:
        db.close()


def start_scheduler():
    """Start background scheduler for automated communication sequences."""
    if not _scheduler.running:
        # Run pre-event checks every hour
        _scheduler.add_job(
            _hourly_pre_event_job,
            trigger=CronTrigger(minute=0),  # every hour on the hour
            id="pre_event_sequence",
            replace_existing=True,
        )
        # Run post-event checks every 6 hours
        _scheduler.add_job(
            _hourly_post_event_job,
            trigger=CronTrigger(hour="*/6", minute=30),
            id="post_event_sequence",
            replace_existing=True,
        )
        # Run no-show check daily at 10am
        _scheduler.add_job(
            _daily_no_show_job,
            trigger=CronTrigger(hour=10, minute=0),
            id="no_show_sequence",
            replace_existing=True,
        )
        _scheduler.start()
        logger.info("Background scheduler started.")
