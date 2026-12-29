from pydantic import BaseModel, ConfigDict
from uuid import UUID
from typing import List, Optional


class RecommendationFeatures(BaseModel):
    """All computed feature values for a single candidate resource."""
    semantic_similarity: float
    skill_coverage: float
    prerequisite_fit: float
    difficulty_fit: float
    time_fit: float
    quality: float
    preference_fit: float
    redundancy_penalty: float = 0.0


class RecommendationReason(BaseModel):
    """A single structured explanation for a recommendation."""
    factor: str
    value: float
    message: str


class RecommendedResource(BaseModel):
    """A ranked recommendation with score, features, and explanations."""
    resource_id: UUID
    title: str
    resource_type: str
    provider: Optional[str] = None
    url: Optional[str] = None
    estimated_hours: Optional[float] = None
    difficulty: Optional[float] = None
    matched_skill: str
    skill_coverage: float
    similarity: float
    score: float
    features: RecommendationFeatures
    reasons: List[RecommendationReason]

    model_config = ConfigDict(from_attributes=True)


class RecommendationTargetSkill(BaseModel):
    skill_id: UUID
    skill_name: str
    priority_v2: Optional[float] = None


class RecommendationsResponse(BaseModel):
    learner_id: UUID
    target_skill: RecommendationTargetSkill
    mode: str  # "baseline" or "hybrid"
    recommendations: List[RecommendedResource]
