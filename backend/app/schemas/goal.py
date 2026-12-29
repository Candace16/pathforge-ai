from typing import Optional
from pydantic import BaseModel, ConfigDict
from uuid import UUID

class GoalSummary(BaseModel):
    id: UUID
    title: str
    target_role_id: Optional[UUID] = None
    target_role: Optional[str] = None
    status: str
    
    model_config = ConfigDict(from_attributes=True)
