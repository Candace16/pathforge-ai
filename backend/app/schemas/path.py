from pydantic import BaseModel, ConfigDict
from uuid import UUID
from typing import List, Optional
from datetime import datetime, date


class PathUnit(BaseModel):
    """A single item in a learning path."""
    sequence: int
    skill_id: Optional[UUID] = None
    skill_name: Optional[str] = None
    resource_id: Optional[UUID] = None
    resource_title: Optional[str] = None
    url: Optional[str] = None
    item_type: str  # resource, project, assessment, milestone
    estimated_hours: Optional[float] = None
    is_milestone: bool = False
    rationale: str = ""
    covers_additional_skills: List[str] = []
    recommendation_score: Optional[float] = None
    recommendation_reasons: Optional[List[str]] = None


class PathFeasibility(BaseModel):
    """Path feasibility assessment."""
    status: str  # feasible, tight, infeasible, unknown
    estimated_hours: float
    estimated_weeks: float
    available_weeks: Optional[float] = None
    weekly_hours: Optional[float] = None
    message: str


class LearningPathResponse(BaseModel):
    """Full learning path response."""
    path_id: UUID
    learner_id: UUID
    goal_id: UUID
    goal_title: str
    role_name: Optional[str] = None
    version: int
    status: str
    feasibility: PathFeasibility
    milestone_count: int
    unit_count: int
    units: List[PathUnit]
    skills_mastered: List[str]
    skills_learning: List[str]
    skills_unavailable: List[str]


class PathSummary(BaseModel):
    """Lightweight path summary for listing."""
    path_id: UUID
    version: int
    status: str
    estimated_hours: Optional[float] = None
    estimated_weeks: Optional[float] = None
    unit_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PathValidationResult(BaseModel):
    """Result of path validation."""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
