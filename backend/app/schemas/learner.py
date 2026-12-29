from typing import Optional, List
from pydantic import BaseModel, ConfigDict
import datetime
from uuid import UUID

class LearnerProfileBase(BaseModel):
    display_name: Optional[str] = None
    experience_level: Optional[str] = None
    weekly_learning_hours: Optional[float] = None
    target_completion_date: Optional[datetime.date] = None
    learning_preference: Optional[str] = None

class LearnerProfile(LearnerProfileBase):
    id: UUID
    user_id: UUID
    
    model_config = ConfigDict(from_attributes=True)

class OnboardLearnerRequest(BaseModel):
    display_name: Optional[str] = None
    goal_description: str
    goal_details: Optional[str] = None  # learner-edited role/goal description
    target_role_id: Optional[UUID] = None
    experience_level: Optional[str] = None
    weekly_learning_hours: Optional[float] = None
    target_completion_date: Optional[datetime.date] = None
    target_duration_weeks: Optional[int] = None  # alternative to target_completion_date
    learning_preference: Optional[str] = None
    known_skills: List[str] = []
    interests: List[str] = []

class OnboardLearnerResponse(BaseModel):
    learner_id: UUID
    profile: LearnerProfile
    goal_id: UUID

