from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID
from typing import List, Optional
from datetime import date
from .path import LearningPathResponse, PathFeasibility


class PathSimulationRequest(BaseModel):
    """API request for a what-if learning path scenario."""
    weekly_learning_hours: Optional[float] = Field(None, gt=0, description="Must be greater than 0")
    target_date: Optional[date] = None
    target_duration_weeks: Optional[int] = Field(None, gt=0, description="Alternative to target_date: weeks from today")
    include_optional: bool = False
    skill_scope: Optional[List[UUID]] = None

    model_config = ConfigDict(extra="forbid")


class PlanningContext(BaseModel):
    """Internal domain context for path generation."""
    weekly_learning_hours: Optional[float] = None
    target_date: Optional[date] = None
    include_optional: bool = False
    skill_scope: Optional[List[UUID]] = None


class PathSummaryStats(BaseModel):
    """Core stats for baseline and scenario comparison."""
    estimated_hours: float
    estimated_weeks: float
    weekly_learning_hours: Optional[float]
    target_date: Optional[date]
    feasibility_status: str
    skill_count: int
    unit_count: int


class PathDifferences(BaseModel):
    """Calculated differences between baseline and scenario."""
    hours_delta: float
    weeks_delta: float
    feasibility_changed: bool
    newly_feasible: bool
    newly_infeasible: bool
    added_skills: List[str]
    removed_skills: List[str]
    reordered_skills: List[str]
    changed_resources: List[str]


class PathSimulationResponse(BaseModel):
    """Full response containing the baseline, scenario, and their comparison."""
    learner_id: UUID
    goal: dict  # e.g. {"id": UUID, "title": str, "target_role": str}
    baseline: PathSummaryStats
    scenario: PathSummaryStats
    differences: PathDifferences
    scenario_parameters: PathSimulationRequest

    # LLM-powered realistic feasibility analysis
    llm_analysis: Optional[str] = None
    feasibility_score: Optional[int] = None  # 0-100
    feasibility_verdict: Optional[str] = None  # e.g. "sustainable", "risky", "burnout"

    baseline_path: Optional[LearningPathResponse] = None
    scenario_path: Optional[LearningPathResponse] = None
