from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, Float,
    ForeignKey, Enum as SAEnum, JSON
)
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import enum

from backend.database.connection import Base


# ─────────────────────────── Enums ───────────────────────────

class FunnelStage(str, enum.Enum):
    CAPTURED = "captured"
    ENRICHED = "enriched"
    CONFIRMED = "confirmed"
    NO_SHOW = "no_show"
    ATTENDED = "attended"
    FOLLOW_UP = "follow_up"
    MEETING_SCHEDULED = "meeting_scheduled"
    CONVERTED = "converted"
    DISQUALIFIED = "disqualified"


class CommunicationChannel(str, enum.Enum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    PHONE = "phone"


class CommunicationStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    CLICKED = "clicked"
    REPLIED = "replied"
    FAILED = "failed"
    SKIPPED = "skipped"


class CommunicationPhase(str, enum.Enum):
    PRE_EVENT = "pre_event"
    POST_EVENT = "post_event"


class CompanySize(str, enum.Enum):
    SMALL = "small"          # < 50
    MEDIUM = "medium"        # 50–200
    LARGE = "large"          # 200–1000
    ENTERPRISE = "enterprise"  # 1000+


# ─────────────────────────── Lead ───────────────────────────

class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    email = Column(String(200), unique=True, nullable=False, index=True)
    phone = Column(String(30), nullable=True)
    linkedin_url = Column(String(500), nullable=True)
    job_title = Column(String(200), nullable=True)
    company = Column(String(200), nullable=True)
    company_size = Column(SAEnum(CompanySize), nullable=True)
    industry = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(50), nullable=True)

    # Companion info
    has_companion = Column(Boolean, default=False)
    companion_name = Column(String(200), nullable=True)
    companion_email = Column(String(200), nullable=True)

    # Funnel tracking
    funnel_stage = Column(SAEnum(FunnelStage), default=FunnelStage.CAPTURED, nullable=False)
    source = Column(String(100), default="landing_page")

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    enrichment = relationship("LeadEnrichment", back_populates="lead", uselist=False)
    registration = relationship("Registration", back_populates="lead", uselist=False)
    communications = relationship("Communication", back_populates="lead", order_by="Communication.scheduled_at")
    meetings = relationship("Meeting", back_populates="lead")
    session_interests = relationship("SessionInterest", back_populates="lead")

    def __repr__(self):
        return f"<Lead id={self.id} name={self.name} email={self.email} stage={self.funnel_stage}>"


# ─────────────────────────── Enrichment ───────────────────────────

class LeadEnrichment(Base):
    __tablename__ = "lead_enrichments"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), unique=True, nullable=False)

    # Professional data (scraped / inferred)
    seniority_level = Column(String(50), nullable=True)   # C-level, Director, Manager, etc.
    department = Column(String(100), nullable=True)        # Security, IT, Risk, etc.
    years_in_role = Column(Integer, nullable=True)
    company_revenue_range = Column(String(50), nullable=True)
    company_employee_count = Column(Integer, nullable=True)
    company_website = Column(String(300), nullable=True)
    company_tech_stack = Column(JSON, nullable=True)       # list of known technologies

    # Security signals
    security_certifications = Column(JSON, nullable=True)  # CISSP, CISM, etc.
    compliance_concerns = Column(JSON, nullable=True)      # ISO27001, LGPD, SOC2
    recent_security_events = Column(Text, nullable=True)   # recent breaches/news at company
    security_maturity_score = Column(Float, nullable=True) # 0.0 - 10.0

    # Engagement signals
    linkedin_followers = Column(Integer, nullable=True)
    linkedin_posts_on_security = Column(Integer, nullable=True)
    engaged_with_vigil_content = Column(Boolean, default=False)

    # AI-generated summary for personalization
    personalization_summary = Column(Text, nullable=True)
    pain_points = Column(JSON, nullable=True)              # list of identified pain points
    recommended_topics = Column(JSON, nullable=True)       # list of event topics to highlight

    enriched_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    enrichment_source = Column(String(100), default="automated")

    lead = relationship("Lead", back_populates="enrichment")


# ─────────────────────────── Event ───────────────────────────

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    event_date = Column(DateTime(timezone=True), nullable=False)
    location = Column(String(300), nullable=True)
    address = Column(String(500), nullable=True)
    max_capacity = Column(Integer, default=120)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    registrations = relationship("Registration", back_populates="event")
    sessions = relationship("EventSession", back_populates="event")


class EventSession(Base):
    """Individual sessions/talks within the event."""
    __tablename__ = "event_sessions"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(300), nullable=False)
    speaker = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)
    target_audience = Column(JSON, nullable=True)  # ["CISO", "CTO", "Risk Manager"]
    track = Column(String(100), nullable=True)      # "Governance", "Technical", "Compliance"
    starts_at = Column(DateTime(timezone=True), nullable=True)
    duration_minutes = Column(Integer, default=45)

    event = relationship("Event", back_populates="sessions")
    interests = relationship("SessionInterest", back_populates="session")


class SessionInterest(Base):
    """Tracks which sessions a lead is interested in / attended."""
    __tablename__ = "session_interests"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(Integer, ForeignKey("event_sessions.id", ondelete="CASCADE"), nullable=False)
    interested = Column(Boolean, default=True)
    attended = Column(Boolean, default=False)
    rating = Column(Integer, nullable=True)  # 1-5

    lead = relationship("Lead", back_populates="session_interests")
    session = relationship("EventSession", back_populates="interests")


# ─────────────────────────── Registration ───────────────────────────

class Registration(Base):
    __tablename__ = "registrations"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), unique=True, nullable=False)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)

    registered_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    checked_in_at = Column(DateTime(timezone=True), nullable=True)

    confirmation_token = Column(String(100), nullable=True, unique=True)
    is_confirmed = Column(Boolean, default=False)
    is_present = Column(Boolean, default=False)

    # What they expressed interest in during registration
    interests_at_registration = Column(JSON, nullable=True)  # ["compliance", "zero-trust", "ai-security"]
    how_heard_about = Column(String(200), nullable=True)

    lead = relationship("Lead", back_populates="registration")
    event = relationship("Event", back_populates="registrations")


# ─────────────────────────── Communication ───────────────────────────

class Communication(Base):
    __tablename__ = "communications"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)

    channel = Column(SAEnum(CommunicationChannel), nullable=False)
    phase = Column(SAEnum(CommunicationPhase), nullable=False)
    step_name = Column(String(100), nullable=False)   # e.g. "confirmation", "reminder_7d", "follow_up_3d"
    subject = Column(String(300), nullable=True)      # email subject
    body = Column(Text, nullable=False)
    template_used = Column(String(100), nullable=True)

    status = Column(SAEnum(CommunicationStatus), default=CommunicationStatus.PENDING)

    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    opened_at = Column(DateTime(timezone=True), nullable=True)
    clicked_at = Column(DateTime(timezone=True), nullable=True)
    replied_at = Column(DateTime(timezone=True), nullable=True)

    # LLM metadata
    llm_model_used = Column(String(100), nullable=True)
    personalization_data = Column(JSON, nullable=True)

    lead = relationship("Lead", back_populates="communications")


# ─────────────────────────── Meeting ───────────────────────────

class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)

    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    duration_minutes = Column(Integer, default=30)
    meeting_type = Column(String(50), default="demo")   # demo, discovery, proposal
    status = Column(String(50), default="scheduled")    # scheduled, completed, cancelled, no_show
    notes = Column(Text, nullable=True)
    meet_link = Column(String(300), nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    lead = relationship("Lead", back_populates="meetings")


# ─────────────────────────── Agent Memory ───────────────────────────

class AgentConversation(Base):
    """Stores agent conversation history for context memory."""
    __tablename__ = "agent_conversations"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(100), nullable=False, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="SET NULL"), nullable=True)
    role = Column(String(20), nullable=False)   # "user" | "assistant"
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
