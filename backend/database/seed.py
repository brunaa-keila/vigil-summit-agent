"""
Seed script — populates the database with realistic demo data.
Includes the Vigil Summit event, sessions, and synthetic leads.
"""
import logging
from datetime import datetime, timezone, timedelta

from backend.database.connection import SessionLocal
from backend.database.models import (
    CompanySize, Event, EventSession, FunnelStage, Lead,
    LeadEnrichment, Registration, Communication,
    CommunicationChannel, CommunicationPhase, CommunicationStatus,
    Meeting,
)

logger = logging.getLogger(__name__)

EVENT_DATE = datetime(2026, 7, 15, 9, 0, 0, tzinfo=timezone.utc)

SYNTHETIC_LEADS = [
    {
        "name": "Carlos Mendonça",
        "email": "carlos.mendonca@bancotrust.com.br",
        "phone": "+5511991234567",
        "job_title": "CISO",
        "company": "Banco Trust",
        "industry": "financeiro",
        "company_size": CompanySize.ENTERPRISE,
        "city": "São Paulo",
        "state": "SP",
        "linkedin_url": "https://linkedin.com/in/carlosmendonca",
        "funnel_stage": FunnelStage.CONFIRMED,
        "interests": ["compliance", "ai-security", "risk-management"],
        "how_heard": "linkedin",
        "enrichment": {
            "seniority_level": "C-level",
            "department": "Security",
            "security_maturity_score": 8.5,
            "compliance_concerns": ["ISO27001", "PCI-DSS", "LGPD", "SOC2"],
            "pain_points": [
                "Conformidade com BACEN em ambiente multi-cloud",
                "Detecção de fraudes internas com acesso privilegiado",
                "Gestão de 3.000+ identidades digitais",
            ],
            "recommended_topics": ["IA para Detecção de Ameaças", "LGPD + ISO 27001 em 2026"],
            "personalization_summary": (
                "Carlos é CISO de um banco de médio porte com 3.000+ funcionários. "
                "Seu principal desafio é equilibrar conformidade regulatória (BACEN, LGPD) "
                "com uma superfície de ataque crescente em ambiente cloud. "
                "Abordagem recomendada: foco em ROI de segurança e métricas para o board."
            ),
            "company_tech_stack": ["AWS", "Palo Alto", "Splunk", "CyberArk"],
            "security_certifications": ["CISSP", "CISM"],
        },
    },
    {
        "name": "Ana Paula Rodrigues",
        "email": "apaula.rodrigues@healthtech.com.br",
        "phone": "+5521988765432",
        "job_title": "Diretora de TI",
        "company": "HealthTech Brasil",
        "industry": "saúde",
        "company_size": CompanySize.LARGE,
        "city": "Rio de Janeiro",
        "state": "RJ",
        "funnel_stage": FunnelStage.ATTENDED,
        "interests": ["compliance", "cloud-security"],
        "how_heard": "email",
        "enrichment": {
            "seniority_level": "Director",
            "department": "IT",
            "security_maturity_score": 6.0,
            "compliance_concerns": ["LGPD", "ISO27001", "ANS"],
            "pain_points": [
                "Proteção de dados de 500k+ pacientes sob LGPD",
                "Segurança de dispositivos médicos IoT conectados à rede",
                "Ransomware em sistemas legados hospitalares",
            ],
            "recommended_topics": ["Zero Trust em Ambientes Híbridos", "LGPD + ISO 27001 em 2026"],
            "personalization_summary": (
                "Ana Paula lidera a TI de uma rede de saúde com 800 funcionários. "
                "Enfrenta o desafio de proteger dados de pacientes (LGPD) e sistemas médicos críticos. "
                "Abordagem: cases de segurança em saúde, conformidade regulatória ANS."
            ),
            "company_tech_stack": ["Azure", "Microsoft 365", "Fortinet"],
            "security_certifications": [],
        },
    },
    {
        "name": "Roberto Yamamoto",
        "email": "roberto.yamamoto@automação-max.com.br",
        "phone": "+5511977654321",
        "job_title": "CTO",
        "company": "AutomaçãoMax",
        "industry": "manufatura",
        "company_size": CompanySize.LARGE,
        "city": "Campinas",
        "state": "SP",
        "funnel_stage": FunnelStage.FOLLOW_UP,
        "interests": ["zero-trust", "threat-detection"],
        "how_heard": "indicacao",
        "enrichment": {
            "seniority_level": "C-level",
            "department": "Technology",
            "security_maturity_score": 5.5,
            "compliance_concerns": ["ISO27001", "LGPD"],
            "pain_points": [
                "Convergência IT/OT: PLCs e sensores industriais expostos à internet",
                "Ransomware em linhas de produção — parada custou R$ 2M em 2024",
                "Falta de visibilidade da rede OT/ICS",
            ],
            "recommended_topics": ["IA para Detecção de Ameaças", "Zero Trust em Ambientes Híbridos"],
            "personalization_summary": (
                "Roberto é CTO de uma manufatureira de médio porte com redes OT/IT convergidas. "
                "Já sofreu um incidente de ransomware. Alta motivação para soluções de monitoramento contínuo. "
                "Abordagem: demo focada em visibilidade OT/IT e ROI de prevenção de paradas."
            ),
            "company_tech_stack": ["Siemens SCADA", "VMware", "Checkpoint"],
            "security_certifications": [],
        },
    },
    {
        "name": "Fernanda Souza",
        "email": "fernanda.souza@govsp.sp.gov.br",
        "phone": None,
        "job_title": "Gestora de Risco Cibernético",
        "company": "Secretaria de Tecnologia — Governo SP",
        "industry": "governo",
        "company_size": CompanySize.ENTERPRISE,
        "city": "São Paulo",
        "state": "SP",
        "funnel_stage": FunnelStage.ENRICHED,
        "interests": ["compliance", "risk-management"],
        "how_heard": "linkedin",
        "enrichment": {
            "seniority_level": "Manager",
            "department": "Risk",
            "security_maturity_score": 6.5,
            "compliance_concerns": ["LGPD", "ISO27001", "NIST"],
            "pain_points": [
                "Conformidade com LGPD em sistemas legados de governo",
                "Proteção contra APTs patrocinados por estados",
                "Orçamento restrito para modernização de segurança",
            ],
            "recommended_topics": ["Gestão de Risco para Boards", "LGPD + ISO 27001 em 2026"],
            "personalization_summary": (
                "Fernanda gerencia risco cibernético em uma secretaria estadual. "
                "Desafios: orçamento limitado, sistemas legados, LGPD no setor público. "
                "Abordagem: conformidade, frameworks NIST/ISO, cases do setor público."
            ),
            "company_tech_stack": ["Windows Server", "Cisco"],
            "security_certifications": ["CRISC"],
        },
    },
    {
        "name": "Marcos Teixeira",
        "email": "marcos.teixeira@retail360.com.br",
        "phone": "+5511966543210",
        "job_title": "Diretor de Segurança da Informação",
        "company": "Retail360",
        "industry": "varejo",
        "company_size": CompanySize.LARGE,
        "city": "São Paulo",
        "state": "SP",
        "funnel_stage": FunnelStage.MEETING_SCHEDULED,
        "interests": ["ai-security", "threat-detection", "compliance"],
        "how_heard": "email",
        "enrichment": {
            "seniority_level": "Director",
            "department": "Security",
            "security_maturity_score": 7.0,
            "compliance_concerns": ["PCI-DSS", "LGPD", "ISO27001"],
            "pain_points": [
                "Proteção de dados de cartão em ambiente e-commerce (PCI-DSS)",
                "Fraude em pagamentos digitais crescendo 40% ao ano",
                "Segurança de APIs de parceiros e marketplace",
            ],
            "recommended_topics": ["IA para Detecção de Ameaças", "Live Demo Vigil.AI"],
            "personalization_summary": (
                "Marcos é CISO de um grande varejista com e-commerce e 500 lojas físicas. "
                "Alta exposição a fraude e PCI-DSS. Já viu a demo e pediu reunião. "
                "Abordagem: ROI, integração com stack existente, casos de uso de fraud detection."
            ),
            "company_tech_stack": ["GCP", "Cloudflare", "Datadog"],
            "security_certifications": ["CISM"],
        },
    },
    {
        "name": "Juliana Ferreira",
        "email": "juliana.ferreira@startupai.io",
        "phone": "+5511955432109",
        "job_title": "Head of Security",
        "company": "StartupAI",
        "industry": "tecnologia",
        "company_size": CompanySize.MEDIUM,
        "city": "São Paulo",
        "state": "SP",
        "funnel_stage": FunnelStage.CAPTURED,
        "interests": ["ai-security", "cloud-security"],
        "how_heard": "google",
        "enrichment": None,
    },
    {
        "name": "Pedro Alves",
        "email": "pedro.alves@energyco.com.br",
        "phone": "+5571944321098",
        "job_title": "Gerente de Cibersegurança",
        "company": "EnergyCo Brasil",
        "industry": "energia",
        "company_size": CompanySize.ENTERPRISE,
        "city": "Salvador",
        "state": "BA",
        "funnel_stage": FunnelStage.NO_SHOW,
        "interests": ["threat-detection", "compliance"],
        "how_heard": "email",
        "enrichment": {
            "seniority_level": "Manager",
            "department": "Security",
            "security_maturity_score": 6.0,
            "compliance_concerns": ["ISO27001", "IEC62443", "LGPD"],
            "pain_points": [
                "Segurança de infraestrutura crítica (usinas, subestações)",
                "Conformidade com IEC 62443 para sistemas industriais",
                "Detecção de intrusão em redes SCADA",
            ],
            "recommended_topics": ["Zero Trust em Ambientes Híbridos"],
            "personalization_summary": "Pedro gerencia segurança em infraestrutura crítica de energia.",
            "company_tech_stack": ["OSIsoft PI", "GE SCADA", "Fortinet"],
            "security_certifications": ["CISSP"],
        },
    },
]


def seed_if_empty():
    """Only seed if the database has no data."""
    db = SessionLocal()
    try:
        count = db.query(Event).count()
        if count > 0:
            logger.info("Database already seeded, skipping.")
            return
        _seed(db)
    finally:
        db.close()


def _seed(db):
    logger.info("Seeding database with demo data...")

    # Create event
    event = Event(
        name="Vigil Summit: Segurança para a Era da IA",
        description=(
            "O principal evento da Vigil.AI para CISOs, CTOs e líderes de segurança. "
            "Um dia de palestras, workshops e demos ao vivo da plataforma Vigil.AI."
        ),
        event_date=EVENT_DATE,
        location="Centro de Convenções Frei Caneca — São Paulo, SP",
        address="Rua Frei Caneca, 569 — Consolação, São Paulo, SP 01307-001",
        max_capacity=120,
        is_active=True,
    )
    db.add(event)
    db.flush()

    # Create sessions
    sessions_data = [
        ("Abertura: O Estado da Cibersegurança na Era da IA Generativa", "Liderança Vigil.AI", "Governance", ["CISO", "CTO", "Director"], 9, 30),
        ("LGPD + ISO 27001 em 2026: O que mudou e como se preparar", "Painel CISOs", "Compliance", ["CISO", "Risk Manager"], 10, 45),
        ("Live Demo: Monitoramento Contínuo com IA", "Time Técnico Vigil.AI", "Technical", ["CTO", "Security Manager"], 11, 45),
        ("Zero Trust em Ambientes Híbridos: Da Teoria à Prática", "Workshop Técnico", "Technical", ["CTO", "Security Manager"], 14, 0),
        ("Gestão de Risco para Boards: Como Apresentar Segurança para o C-Level", "Trilha Executiva", "Governance", ["CISO", "Director"], 15, 15),
        ("IA para Detecção de Ameaças: Casos Reais de 2025-2026", "Pesquisadores de Segurança", "Technical", ["CISO", "CTO", "Security Manager"], 16, 15),
    ]
    session_objs = []
    for title, speaker, track, audience, hour, minute in sessions_data:
        s = EventSession(
            event_id=event.id,
            title=title,
            speaker=speaker,
            track=track,
            target_audience=audience,
            starts_at=EVENT_DATE.replace(hour=hour, minute=minute),
            duration_minutes=45,
        )
        db.add(s)
        session_objs.append(s)
    db.flush()

    # Create leads
    for lead_data in SYNTHETIC_LEADS:
        enrichment_data = lead_data.pop("enrichment", None)
        interests = lead_data.pop("interests", [])
        how_heard = lead_data.pop("how_heard", None)

        lead = Lead(
            name=lead_data["name"],
            email=lead_data["email"],
            phone=lead_data.get("phone"),
            job_title=lead_data.get("job_title"),
            company=lead_data.get("company"),
            company_size=lead_data.get("company_size"),
            industry=lead_data.get("industry"),
            city=lead_data.get("city"),
            state=lead_data.get("state"),
            linkedin_url=lead_data.get("linkedin_url"),
            funnel_stage=lead_data["funnel_stage"],
            source="landing_page",
        )
        db.add(lead)
        db.flush()

        # Registration
        reg = Registration(
            lead_id=lead.id,
            event_id=event.id,
            registered_at=datetime.now(timezone.utc) - timedelta(days=14),
            is_confirmed=lead.funnel_stage in [
                FunnelStage.CONFIRMED, FunnelStage.ATTENDED, FunnelStage.FOLLOW_UP,
                FunnelStage.MEETING_SCHEDULED, FunnelStage.NO_SHOW,
            ],
            confirmed_at=(
                datetime.now(timezone.utc) - timedelta(days=7)
                if lead.funnel_stage != FunnelStage.CAPTURED
                else None
            ),
            is_present=lead.funnel_stage in [
                FunnelStage.ATTENDED, FunnelStage.FOLLOW_UP, FunnelStage.MEETING_SCHEDULED,
            ],
            interests_at_registration=interests,
            how_heard_about=how_heard,
            confirmation_token=f"token_{lead.id}_{lead.email[:5]}",
        )
        db.add(reg)

        # Enrichment
        if enrichment_data:
            enr = LeadEnrichment(
                lead_id=lead.id,
                seniority_level=enrichment_data.get("seniority_level"),
                department=enrichment_data.get("department"),
                security_maturity_score=enrichment_data.get("security_maturity_score"),
                compliance_concerns=enrichment_data.get("compliance_concerns"),
                pain_points=enrichment_data.get("pain_points"),
                recommended_topics=enrichment_data.get("recommended_topics"),
                personalization_summary=enrichment_data.get("personalization_summary"),
                company_tech_stack=enrichment_data.get("company_tech_stack"),
                security_certifications=enrichment_data.get("security_certifications"),
                enrichment_source="seed_demo",
            )
            db.add(enr)

        # Demo communications
        if lead.funnel_stage not in [FunnelStage.CAPTURED]:
            comm1 = Communication(
                lead_id=lead.id,
                channel=CommunicationChannel.EMAIL,
                phase=CommunicationPhase.PRE_EVENT,
                step_name="confirmation",
                subject=f"Confirmação de Inscrição — Vigil Summit 2026",
                body=f"Olá {lead.name.split()[0]},\n\nSua inscrição foi confirmada! Aguardamos você no Vigil Summit.",
                status=CommunicationStatus.OPENED,
                scheduled_at=datetime.now(timezone.utc) - timedelta(days=14),
                sent_at=datetime.now(timezone.utc) - timedelta(days=14),
                opened_at=datetime.now(timezone.utc) - timedelta(days=13),
                llm_model_used="claude-sonnet-4-5",
            )
            db.add(comm1)

        # Meeting for MEETING_SCHEDULED leads
        if lead.funnel_stage == FunnelStage.MEETING_SCHEDULED:
            meeting = Meeting(
                lead_id=lead.id,
                scheduled_at=datetime.now(timezone.utc) + timedelta(days=3),
                duration_minutes=30,
                meeting_type="demo",
                status="scheduled",
                notes="Lead viu a demo ao vivo no evento e pediu reunião individual.",
                meet_link=f"https://meet.vigil.ai/demo/{lead.id}",
            )
            db.add(meeting)

    db.commit()
    logger.info(f"Seeded event, {len(session_objs)} sessions, {len(SYNTHETIC_LEADS)} leads.")
    print(f"✅ Database seeded with {len(SYNTHETIC_LEADS)} demo leads.")
