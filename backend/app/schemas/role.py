from typing import Optional, List
from pydantic import BaseModel, ConfigDict
from uuid import UUID

class RoleBase(BaseModel):
    name: str
    description: Optional[str] = None

class RoleResponse(RoleBase):
    id: UUID
    
    model_config = ConfigDict(from_attributes=True)

class RoleResolveRequest(BaseModel):
    goal_description: str

class RoleResolveResponse(BaseModel):
    candidate_role: Optional[RoleResponse] = None
    confidence: float
    reason: str
    multiple_candidates: List[RoleResponse] = []
