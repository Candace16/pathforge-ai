from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from uuid import UUID

class AssessmentSubmissionRequest(BaseModel):
    score: float = Field(..., ge=0.0, le=1.0)
    time_spent_seconds: Optional[int] = Field(None, ge=0)

class MasteryUpdateDetail(BaseModel):
    previous_mastery: float
    new_mastery: float
    mastery_delta: float
    target_mastery: float
    confidence: float
    evidence_count: int

class AssessmentSubmissionResponse(BaseModel):
    assessment_attempt_id: str
    skill_id: str
    mastery_update: MasteryUpdateDetail
    replanned: bool
    replan_reason: str
    active_path_version: int
    old_path_version: Optional[int] = None
    new_path_version: Optional[int] = None

class AdaptRequest(BaseModel):
    pass # Currently no body needed, explicitly requests replan

class AdaptResponse(BaseModel):
    replanned: bool
    old_path_id: Optional[str] = None
    new_path_id: Optional[str] = None
    old_version: Optional[int] = None
    new_version: Optional[int] = None
    replan_reason: str
