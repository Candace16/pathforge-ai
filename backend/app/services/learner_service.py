from sqlalchemy.orm import Session
from sqlalchemy import select, func
from uuid import UUID
from typing import List, Optional

from app.db.models import Profile, Goal, Role, LearnerSkill, Skill, RoleSkill
from app.schemas.goal import GoalSummary
from app.schemas.skill import LearnerSkillState


def get_learner_profile(db: Session, learner_id: UUID) -> Optional[Profile]:
    """Retrieve the learner's profile."""
    return db.execute(select(Profile).where(Profile.id == learner_id)).scalar_one_or_none()


def get_active_goal(db: Session, learner_id: UUID) -> Optional[GoalSummary]:
    """
    Retrieve the active goal for a learner. 
    Handles multiple active goals by explicitly selecting the most recently updated one.
    """
    goal_query = (
        select(Goal, Role.name.label("target_role_name"))
        .outerjoin(Role, Goal.target_role_id == Role.id)
        .where(Goal.learner_id == learner_id, Goal.status == 'active')
        .order_by(Goal.updated_at.desc())
        .limit(1)
    )
    result = db.execute(goal_query).first()
    if not result:
        return None
        
    goal, role_name = result
    return GoalSummary(
        id=goal.id,
        title=goal.title,
        target_role_id=goal.target_role_id,
        target_role=role_name,
        status=goal.status
    )


def get_learner_skills(db: Session, learner_id: UUID) -> List[LearnerSkillState]:
    """Retrieve all recorded skill states for a learner."""
    query = (
        select(LearnerSkill, Skill.name.label("skill_name"))
        .join(Skill, LearnerSkill.skill_id == Skill.id)
        .where(LearnerSkill.learner_id == learner_id)
    )
    results = db.execute(query).all()
    
    states = []
    for ls, s_name in results:
        states.append(LearnerSkillState(
            skill_id=ls.skill_id,
            skill_name=s_name,
            mastery=float(ls.mastery),
            confidence=float(ls.confidence),
            target_mastery=float(ls.target_mastery) if ls.target_mastery else 0.0,
            evidence_count=ls.evidence_count,
            last_assessed_at=ls.updated_at
        ))
    return states
