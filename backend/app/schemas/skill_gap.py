from typing import Optional, List
from pydantic import BaseModel, ConfigDict
from uuid import UUID
from .goal import GoalSummary

class SkillGap(BaseModel):
    skill_id: UUID
    skill_name: str
    current_mastery: float
    target_mastery: float
    gap: float
    importance: float
    confidence: float
    prerequisite_impact: float
    priority_v1: float
    priority_v2: float
    impacting_downstream_skills: List[str]
    knowledge_status: str
    assessed: bool = False
    
    model_config = ConfigDict(from_attributes=True)

class SkillGapsResponse(BaseModel):
    learner_id: UUID
    goal: Optional[GoalSummary] = None
    skill_gaps: List[SkillGap]
    
    model_config = ConfigDict(from_attributes=True)
