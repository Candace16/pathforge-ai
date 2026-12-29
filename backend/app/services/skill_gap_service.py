import logging
from uuid import UUID
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.config import settings
from app.db.models import RoleSkill, Skill, LearnerSkill
from app.schemas.skill_gap import SkillGap, SkillGapsResponse
from app.services.learner_service import get_active_goal, get_learner_skills
from app.services.prerequisite_service import build_skill_graph, calculate_downstream_impact

logger = logging.getLogger(__name__)

def calculate_skill_gaps(db: Session, learner_id: UUID) -> SkillGapsResponse:
    """
    Calculates the skill gaps for a learner based on their active goal.
    """
    logger.info(f"Starting skill gap calculation for learner {learner_id}")
    
    # 1. Get active goal
    active_goal = get_active_goal(db, learner_id)
    if not active_goal or not active_goal.target_role_id:
        logger.info(f"Learner {learner_id} has no active goal with a target role.")
        return SkillGapsResponse(learner_id=learner_id, goal=active_goal, skill_gaps=[])

    target_role_id = active_goal.target_role_id
    
    # 2. Get role skills
    role_skills_query = (
        select(RoleSkill, Skill.name.label("skill_name"))
        .join(Skill, RoleSkill.skill_id == Skill.id)
        .where(RoleSkill.role_id == target_role_id)
    )
    role_skills = db.execute(role_skills_query).all()
    
    # Extract role importances & names for the graph service
    target_importances = {rs.skill_id: float(rs.importance) for rs, _ in role_skills}
    all_skills_map = {rs.skill_id: name for rs, name in role_skills}
    
    # 3. Build graph & compute impact
    graph = build_skill_graph(db)
    impact_metrics = calculate_downstream_impact(graph, target_importances, all_skills_map)
    
    # 4. Get current learner skills
    learner_skills = get_learner_skills(db, learner_id)
    learner_skills_map = {ls.skill_id: ls for ls in learner_skills}
    
    gaps: List[SkillGap] = []
    
    # 5. Calculate gaps & priorities
    alpha = settings.PREREQUISITE_IMPACT_ALPHA
    
    for rs, skill_name in role_skills:
        current_mastery = 0.0
        confidence = 0.0
        knowledge_status = "unassessed"
        assessed = False
        target_mastery = float(rs.target_mastery)
        
        learner_skill = learner_skills_map.get(rs.skill_id)
        
        if learner_skill:
            current_mastery = learner_skill.mastery
            confidence = learner_skill.confidence
            knowledge_status = "assessed"
            assessed = True
            
            # Prefer customized learner target_mastery if set > 0
            if learner_skill.target_mastery > 0:
                target_mastery = learner_skill.target_mastery
                
        gap = max(target_mastery - current_mastery, 0.0)
        importance = float(rs.importance)
        
        # Prerequisite Impact metrics
        skill_impact_data = impact_metrics.get(rs.skill_id, {})
        norm_impact = skill_impact_data.get("normalized_impact", 0.0)
        impacting_downstream_skills = skill_impact_data.get("impacting_downstream_skills", [])
        
        # Priority formula V1 (Heuristic)
        priority_v1 = gap * importance * (0.5 + 0.5 * confidence)
        
        # Priority formula V2 (Prerequisite-Aware)
        priority_v2 = priority_v1 * (1.0 + alpha * norm_impact)
        
        gaps.append(SkillGap(
            skill_id=rs.skill_id,
            skill_name=skill_name,
            current_mastery=current_mastery,
            target_mastery=target_mastery,
            gap=gap,
            importance=importance,
            confidence=confidence,
            prerequisite_impact=norm_impact,
            impacting_downstream_skills=impacting_downstream_skills,
            priority_v1=priority_v1,
            priority_v2=priority_v2,
            knowledge_status=knowledge_status,
            assessed=assessed
        ))
    
    # 6. Sort by Priority V2 descending
    gaps.sort(key=lambda x: x.priority_v2, reverse=True)
    
    logger.info(f"Calculated {len(gaps)} skill gaps for learner {learner_id}")
    
    return SkillGapsResponse(
        learner_id=learner_id,
        goal=active_goal,
        skill_gaps=gaps
    )
