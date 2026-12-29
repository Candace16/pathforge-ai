"""
PathForge AI — Domain Insights.

Provides industry context and inspiration for the learner's chosen domain:
  1. Famous personalities / leaders currently working in the domain.
  2. Adjacent domains and industries where the learner's skills transfer.

Powered by Gemini structured output with a deterministic fallback so the
endpoint never fails.
"""

import json
import logging
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models.goal import Goal
from app.db.models.profile import Profile
from app.db.models.role import RoleSkill
from app.db.models.skill import Skill

logger = logging.getLogger(__name__)


class FamousPerson(BaseModel):
    name: str = Field(description="Full name of a real, well-known person")
    title: str = Field(description="Current role and organization, e.g. 'Chief AI Scientist at Meta'")
    known_for: str = Field(description="One sentence on why they matter in this domain")


class AdjacentDomain(BaseModel):
    name: str = Field(description="Name of the adjacent domain or industry")
    why_relevant: str = Field(description="One sentence: how the learner's skills apply there")
    transferable_skills: List[str] = Field(description="2-4 of the learner's skills that transfer directly")


class DomainInsights(BaseModel):
    domain_name: str = Field(description="Short name of the learner's domain, e.g. 'Machine Learning'")
    domain_summary: str = Field(description="Two inspiring sentences about the state and future of this domain")
    famous_people: List[FamousPerson] = Field(description="4-6 real, currently notable leaders in this domain")
    adjacent_domains: List[AdjacentDomain] = Field(description="3-5 adjacent industries where these skills apply")


def _fallback_insights(domain: str, skills: List[str]) -> DomainInsights:
    """Deterministic fallback when the LLM is unavailable."""
    top_skills = skills[:3] if skills else ["problem solving", "analytical thinking"]
    return DomainInsights(
        domain_name=domain,
        domain_summary=(
            f"{domain} is a fast-evolving field with growing demand for skilled "
            "practitioners. The fundamentals you're building open doors across "
            "many industries."
        ),
        famous_people=[
            FamousPerson(
                name="Industry leaders",
                title=f"Explore leading voices in {domain}",
                known_for=(
                    "Search talks, podcasts, and publications from top "
                    f"practitioners in {domain} — following real experts "
                    "accelerates learning."
                ),
            ),
        ],
        adjacent_domains=[
            AdjacentDomain(
                name="Consulting & Advisory",
                why_relevant=f"Organizations pay for expert {domain} guidance.",
                transferable_skills=top_skills,
            ),
            AdjacentDomain(
                name="Education & Training",
                why_relevant=f"Teaching {domain} is a proven path to mastery and income.",
                transferable_skills=top_skills,
            ),
            AdjacentDomain(
                name="Product & Startups",
                why_relevant=f"Domain expertise in {domain} powers new products and ventures.",
                transferable_skills=top_skills,
            ),
        ],
    )


def get_domain_insights(db: Session, learner_id: UUID) -> DomainInsights:
    """Generate domain insights for the learner's active goal. Never raises."""
    profile = db.execute(
        select(Profile).where(Profile.id == learner_id)
    ).scalar_one_or_none()
    if not profile:
        raise ValueError(f"Learner {learner_id} not found.")

    goal = db.execute(
        select(Goal)
        .where(Goal.learner_id == learner_id, Goal.status == "active")
        .order_by(Goal.updated_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if not goal:
        raise ValueError("No active goal found for learner.")

    role_name = goal.target_role.name if goal.target_role else None
    domain = role_name or goal.title

    # Skills tied to the goal's role
    skill_names: List[str] = []
    if goal.target_role_id:
        rows = db.execute(
            select(Skill.name)
            .join(RoleSkill, RoleSkill.skill_id == Skill.id)
            .where(RoleSkill.role_id == goal.target_role_id)
        ).scalars().all()
        skill_names = list(rows)

    if not settings.GEMINI_API_KEY:
        return _fallback_insights(domain, skill_names)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        prompt = f"""
You are a career industry analyst. The learner's goal: "{goal.title}"
Target role/domain: {domain}
Skills they are building: {', '.join(skill_names) if skill_names else 'core domain skills'}

Provide:
1. A short domain name and a two-sentence inspiring summary of the field today.
2. 4-6 REAL, currently notable and widely recognized leaders/personalities
   working in this domain (researchers, founders, executives, creators).
   Use only real people you are confident about; include their current role.
3. 3-5 adjacent domains/industries where these exact skills transfer directly,
   each with a one-sentence reason and 2-4 transferable skills drawn from the
   learner's skill list where possible.
"""

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DomainInsights,
            temperature=0.3,
        )

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=config,
        )
        return DomainInsights.model_validate(json.loads(response.text))
    except Exception as e:  # noqa: BLE001 — insights must degrade gracefully
        logger.warning(f"Domain insights LLM failed, using fallback: {e}")
        return _fallback_insights(domain, skill_names)
