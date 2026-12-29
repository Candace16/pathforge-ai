from pydantic import BaseModel, ConfigDict
from uuid import UUID
from typing import List, Optional

class CandidateResource(BaseModel):
    resource_id: UUID
    title: str
    resource_type: str
    provider: Optional[str] = None
    url: Optional[str] = None
    estimated_hours: Optional[float] = None
    difficulty: Optional[float] = None
    
    # Skill relevance attributes
    matched_skill: str
    skill_coverage: float
    
    # Vector similarity attribute (1.0 - cosine_distance)
    similarity: float
    
    model_config = ConfigDict(from_attributes=True)

class TargetSkillInfo(BaseModel):
    skill_id: UUID
    skill_name: str
    priority_v2: Optional[float] = None

class ResourceCandidatesResponse(BaseModel):
    learner_id: Optional[UUID] = None
    target_skill: TargetSkillInfo
    query: str
    candidates: List[CandidateResource]
