"""
Lead enrichment service.
Uses Claude to generate a personalization profile based on available lead data.
In production, this would also call LinkedIn API, Clearbit, Apollo, etc.
"""
import json
import logging
import os
from datetime import datetime, timezone

from groq import Groq
from sqlalchemy.orm import Session

from backend.agent.prompts import ENRICHMENT_PROMPT
from backend.database.models import Lead, LeadEnrichment, FunnelStage

logger = logging.getLogger(__name__)
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


# Sector-based heuristics for enrichment when external APIs are unavailable
INDUSTRY_COMPLIANCE_MAP = {
    "financeiro": ["ISO27001", "PCI-DSS", "LGPD", "SOC2"],
    "saúde": ["LGPD", "ISO27001", "ANS"],
    "governo": ["LGPD", "ISO27001", "NIST"],
    "manufatura": ["ISO27001", "LGPD"],
    "tecnologia": ["ISO27001", "SOC2", "LGPD"],
    "varejo": ["PCI-DSS", "LGPD"],
    "educação": ["LGPD"],
    "energia": ["ISO27001", "IEC62443", "LGPD"],
    "telecomunicações": ["ISO27001", "LGPD", "SOC2"],
}

ROLE_SENIORITY_MAP = {
    "ciso": ("C-level", "Security"),
    "cto": ("C-level", "Technology"),
    "ceo": ("C-level", "Executive"),
    "diretor": ("Director", "Security"),
    "director": ("Director", "Security"),
    "gerente": ("Manager", "Security"),
    "manager": ("Manager", "Security"),
    "coordenador": ("Manager", "IT"),
    "analista": ("Individual Contributor", "Security"),
}

INDUSTRY_PAIN_POINTS = {
    "financeiro": [
        "Conformidade com regulatórias (BACEN, CVM) em ambiente cloud",
        "Detecção de fraudes e ameaças internas em tempo real",
        "Gestão de terceiros e supply chain risk",
    ],
    "saúde": [
        "Proteção de dados de pacientes (LGPD + HIPAA)",
        "Segurança de dispositivos médicos IoT",
        "Ransomware em sistemas hospitalares críticos",
    ],
    "governo": [
        "Conformidade com LGPD e frameworks do governo federal",
        "Proteção contra APTs (Advanced Persistent Threats)",
        "Gestão de identidade e acesso em ambientes híbridos",
    ],
    "manufatura": [
        "Segurança OT/ICS e convergência IT/OT",
        "Proteção da propriedade intelectual",
        "Ransomware em linhas de produção",
    ],
    "tecnologia": [
        "Segurança de APIs e desenvolvimento seguro (DevSecOps)",
        "Gestão de vulnerabilidades em ambiente cloud-native",
        "Proteção contra supply chain attacks",
    ],
}

DEFAULT_PAIN_POINTS = [
    "Visibilidade limitada da postura de segurança em tempo real",
    "Dificuldade em priorizar vulnerabilidades por risco de negócio",
    "Pressão por conformidade com múltiplos frameworks regulatórios",
]


def _get_seniority_and_department(job_title: str) -> tuple[str, str]:
    title_lower = (job_title or "").lower()
    for keyword, (seniority, department) in ROLE_SENIORITY_MAP.items():
        if keyword in title_lower:
            return seniority, department
    return "Manager", "IT"


def _get_security_maturity_score(company_size, seniority: str) -> float:
    """Heuristic: larger companies + senior security roles = higher maturity."""
    from backend.database.models import CompanySize
    size_scores = {
        CompanySize.SMALL: 3.0,
        CompanySize.MEDIUM: 5.0,
        CompanySize.LARGE: 6.5,
        CompanySize.ENTERPRISE: 8.0,
        None: 5.0,
    }
    base = size_scores.get(company_size, 5.0)
    if seniority == "C-level":
        base += 1.0
    elif seniority == "Director":
        base += 0.5
    return min(base, 10.0)


class EnrichmentService:
    def __init__(self, db: Session):
        self.db = db
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def enrich_lead(self, lead_id: int) -> dict:
        """
        Enrich a lead's profile using AI + heuristics.
        Returns the enrichment dict and persists it to the DB.
        """
        lead = self.db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"error": f"Lead {lead_id} not found."}

        # Build lead info string for the LLM
        lead_info = self._build_lead_info_string(lead)

        # Call Claude for AI-generated enrichment
        ai_enrichment = self._call_llm_enrichment(lead_info)

        # Merge with heuristic data
        seniority, department = _get_seniority_and_department(lead.job_title or "")
        industry_lower = (lead.industry or "").lower()
        compliance_concerns = ai_enrichment.get(
            "compliance_concerns",
            INDUSTRY_COMPLIANCE_MAP.get(industry_lower, ["ISO27001", "LGPD"])
        )
        pain_points = ai_enrichment.get(
            "pain_points",
            INDUSTRY_PAIN_POINTS.get(industry_lower, DEFAULT_PAIN_POINTS)
        )
        security_maturity = ai_enrichment.get(
            "security_maturity_score",
            _get_security_maturity_score(lead.company_size, seniority)
        )

        # Persist enrichment
        existing = self.db.query(LeadEnrichment).filter(
            LeadEnrichment.lead_id == lead_id
        ).first()

        if existing:
            enrichment = existing
        else:
            enrichment = LeadEnrichment(lead_id=lead_id)
            self.db.add(enrichment)

        enrichment.seniority_level = ai_enrichment.get("seniority_level", seniority)
        enrichment.department = ai_enrichment.get("department", department)
        enrichment.security_maturity_score = security_maturity
        enrichment.compliance_concerns = compliance_concerns
        enrichment.pain_points = pain_points
        enrichment.recommended_topics = ai_enrichment.get("recommended_topics", [])
        enrichment.personalization_summary = ai_enrichment.get("personalization_summary", "")
        enrichment.company_tech_stack = ai_enrichment.get("company_tech_stack", [])
        enrichment.security_certifications = ai_enrichment.get("security_certifications", [])
        enrichment.enrichment_source = "claude_ai"
        enrichment.enriched_at = datetime.now(timezone.utc)

        # Update lead stage
        if lead.funnel_stage == FunnelStage.CAPTURED:
            lead.funnel_stage = FunnelStage.ENRICHED

        self.db.commit()
        self.db.refresh(enrichment)

        logger.info(f"Lead {lead_id} enriched successfully.")
        return {
            "lead_id": lead_id,
            "seniority_level": enrichment.seniority_level,
            "department": enrichment.department,
            "security_maturity_score": enrichment.security_maturity_score,
            "compliance_concerns": enrichment.compliance_concerns,
            "pain_points": enrichment.pain_points,
            "recommended_topics": enrichment.recommended_topics,
            "personalization_summary": enrichment.personalization_summary,
            "funnel_stage": lead.funnel_stage.value,
        }

    def _build_lead_info_string(self, lead: Lead) -> str:
        lines = [
            f"Nome: {lead.name}",
            f"Cargo: {lead.job_title or 'não informado'}",
            f"Empresa: {lead.company or 'não informada'}",
            f"Setor: {lead.industry or 'não informado'}",
            f"Tamanho da empresa: {lead.company_size.value if lead.company_size else 'não informado'}",
            f"Cidade/Estado: {lead.city or ''}/{lead.state or ''}",
            f"LinkedIn: {lead.linkedin_url or 'não informado'}",
        ]
        return "\n".join(lines)

    def _call_llm_enrichment(self, lead_info: str) -> dict:
        """Call Claude to generate enrichment data."""
        prompt = ENRICHMENT_PROMPT.format(lead_info=lead_info)
        try:
            response = self.client.chat.completions.create(
                model=MODEL,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = response.choices[0].message.content.strip()
            # Extract JSON from markdown code block if present
            if "```json" in raw:
                raw = raw.split("```json")[1].split("```")[0].strip()
            elif "```" in raw:
                raw = raw.split("```")[1].split("```")[0].strip()
            return json.loads(raw)
        except Exception as e:
            logger.warning(f"LLM enrichment failed, using heuristics: {e}")
            return {}
