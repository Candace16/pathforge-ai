from typing import Optional
from pydantic import BaseModel, ConfigDict
import datetime
from uuid import UUID

class LearnerSkillState(BaseModel):
    skill_id: UUID
    skill_name: str
    mastery: float
    confidence: float
    target_mastery: float
    evidence_count: int
    last_assessed_at: Optional[datetime.datetime] = None
    
    model_config = ConfigDict(from_attributes=True)
