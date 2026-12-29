"""
PathForge AI — LLM fallback learning path generation.

When the deterministic algorithmic planner cannot produce a path (e.g. the
learner's role has no skills seeded, no resources in the DB, or the
prerequisite graph is empty), this service asks Gemini to produce a
reasonable, structured learning path from the learner's goal, experience
level, and known skills. The result is returned as a normal
LearningPathResponse (not persisted) so the frontend renders it identically.
"""

import json
import logging
import uuid
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models.profile import Profile
from app.db.models.goal import Goal
from app.db.models.learner_skill import LearnerSkill
from app.db.models.skill import Skill
from app.schemas.path import LearningPathResponse, PathUnit, PathFeasibility

logger = logging.getLogger(__name__)


class LLMPathItem(BaseModel):
    title: str = Field(description="Title of the learning step (course, book, project, or assessment)")
    skill_name: str = Field(description="The primary skill this step teaches")
    item_type: str = Field(description="One of: resource, project, assessment")
    estimated_hours: float = Field(default=8.0, description="Estimated hours to complete")
    rationale: str = Field(default="", description="One sentence: why this step, and why now")
    url: Optional[str] = Field(default=None, description="A real, working URL to a free resource (YouTube search, freeCodeCamp, MDN, official docs, Coursera, etc.)")


class LLMPathPhase(BaseModel):
    phase_name: str = Field(description="Milestone phase name, e.g. 'Foundations', 'Core Skills', 'Advanced Topics', 'Project Phase', 'Job Ready'")
    items: List[LLMPathItem] = Field(description="2-4 learning steps in this phase, ordered")


class LLMGeneratedPath(BaseModel):
    phases: List[LLMPathPhase] = Field(description="3-5 phases ordered from beginner to job-ready")


def generate_llm_fallback_path(db: Session, learner_id: UUID) -> LearningPathResponse:
    """
    Generate a learning path via Gemini when the algorithmic planner fails.
    Returns a non-persisted LearningPathResponse.
    Raises ValueError if the learner/goal is missing or the LLM is unavailable.
    """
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

    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY not configured for LLM path fallback.")

    # Known skills for context
    known_skill_names: List[str] = []
    learner_skills = db.execute(
        select(LearnerSkill, Skill.name)
        .join(Skill, LearnerSkill.skill_id == Skill.id)
        .where(LearnerSkill.learner_id == learner_id)
    ).all()
    for ls, name in learner_skills:
        known_skill_names.append(f"{name} ({float(ls.mastery):.0%})")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    weekly_hours = float(profile.weekly_learning_hours) if profile.weekly_learning_hours else 8.0

    prompt = f"""
You are an expert curriculum designer. Create a personalized learning path.

Learner goal: "{goal.title}"
Experience level: {profile.experience_level or 'Beginner'}
Weekly learning hours available: {weekly_hours}
Learning preference: {profile.learning_preference or 'Mixed'}
Known skills: {', '.join(known_skill_names) if known_skill_names else 'None reported'}

Create 3-5 ordered phases (e.g. Foundations → Core Skills → Advanced Topics →
Project Phase → Job Ready). Each phase has 2-4 concrete learning steps.
Every resource step MUST include a real, working URL to a free resource
(YouTube, freeCodeCamp, MDN, Khan Academy, official docs, Coursera free
courses, GitHub projects). Prefer resources matching the learner's preference.
Include at least one hands-on project and one assessment checkpoint overall.
"""

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=LLMGeneratedPath,
        temperature=0.3,
    )

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=config,
    )

    try:
        data = json.loads(response.text)
        gen_path = LLMGeneratedPath.model_validate(data)
    except Exception as e:
        logger.error(f"Failed to parse LLM path response: {e}")
        raise ValueError(f"LLM path generation returned unparseable data: {e}")

    valid_item_types = {"resource", "project", "assessment"}
    units: List[PathUnit] = []
    skills_learning: List[str] = []
    seq = 0
    milestone_count = 0

    for phase in gen_path.phases:
        for item in phase.items:
            seq += 1
            item_type = item.item_type.lower().strip()
            if item_type not in valid_item_types:
                item_type = "resource"
            if item.skill_name and item.skill_name not in skills_learning:
                skills_learning.append(item.skill_name)
            units.append(PathUnit(
                sequence=seq,
                skill_id=None,
                skill_name=item.skill_name,
                resource_id=None,
                resource_title=item.title,
                url=item.url,
                item_type=item_type,
                estimated_hours=float(item.estimated_hours or 8.0),
                is_milestone=False,
                rationale=item.rationale or f"Builds {item.skill_name} toward your goal.",
            ))
        # Phase boundary milestone
        seq += 1
        milestone_count += 1
        units.append(PathUnit(
            sequence=seq,
            resource_title=phase.phase_name,
            item_type="milestone",
            is_milestone=True,
            rationale=f"{phase.phase_name} complete.",
        ))

    total_hours = sum(u.estimated_hours or 0.0 for u in units)
    estimated_weeks = total_hours / weekly_hours if weekly_hours else 0.0

    feasibility = PathFeasibility(
        status="feasible",
        estimated_hours=total_hours,
        estimated_weeks=round(estimated_weeks, 1),
        available_weeks=None,
        weekly_hours=weekly_hours,
        message=(
            f"AI-generated path: about {total_hours:.0f} hours "
            f"(~{estimated_weeks:.0f} weeks at {weekly_hours:.0f}h/week). "
            "This path was created by PathForge AI because detailed skill data "
            "wasn't available yet — take assessments to refine it."
        ),
    )

    role_name = goal.target_role.name if goal.target_role else None

    return LearningPathResponse(
        path_id=uuid.uuid4(),
        learner_id=learner_id,
        goal_id=goal.id,
        goal_title=goal.title,
        role_name=role_name,
        version=1,
        status="active",
        feasibility=feasibility,
        milestone_count=milestone_count,
        unit_count=len(units),
        units=units,
        skills_mastered=[],
        skills_learning=skills_learning,
        skills_unavailable=[],
    )
