from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

from app.db.session import get_db
from app.services import learner_service
from app.services.path_service import (
    generate_learning_path,
    get_current_path,
    get_path_by_id,
    get_path_versions,
    validate_existing_path,
)
from app.schemas.path import (
    LearningPathResponse,
    PathSummary,
    PathValidationResult,
)

router = APIRouter(prefix="/learners/{learner_id}/paths", tags=["Learning Paths"])


def _verify_learner(learner_id: UUID, db: Session):
    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found",
        )
    return profile


@router.post("", response_model=LearningPathResponse, status_code=status.HTTP_201_CREATED)
def create_learning_path(
    learner_id: UUID,
    goal_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
):
    """
    Generate a new personalized learning path for the learner.
    Uses priority-aware topological scheduling.
    Previous active paths are superseded.
    """
    _verify_learner(learner_id, db)
    try:
        return generate_learning_path(db, learner_id, goal_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )


@router.get("/current", response_model=LearningPathResponse)
def get_learner_current_path(
    learner_id: UUID,
    db: Session = Depends(get_db),
):
    """
    Return the latest active learning path.

    If no path exists yet, auto-generate one on first request.
    If the algorithmic generator fails (missing skill/resource data), fall
    back to an LLM-generated path so the learner always gets a usable plan.
    """
    _verify_learner(learner_id, db)
    path = get_current_path(db, learner_id)
    if path:
        return path

    # No path yet — auto-generate on first request.
    try:
        return generate_learning_path(db, learner_id)
    except Exception as gen_error:
        logger.warning(
            f"Algorithmic path generation failed for {learner_id}: {gen_error}. "
            "Attempting LLM fallback."
        )
        db.rollback()

    # Algorithmic generation failed — LLM fallback.
    try:
        from app.services.llm_path_service import generate_llm_fallback_path
        return generate_llm_fallback_path(db, learner_id)
    except Exception as llm_error:
        logger.error(f"LLM fallback path generation failed for {learner_id}: {llm_error}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "No learning path could be generated yet. Make sure your goal "
                "is set during onboarding, then try again."
            ),
        )


@router.get("", response_model=List[PathSummary])
def list_learning_paths(
    learner_id: UUID,
    db: Session = Depends(get_db),
):
    """List all path versions for a learner."""
    _verify_learner(learner_id, db)
    return get_path_versions(db, learner_id)


@router.get("/{path_id}", response_model=LearningPathResponse)
def get_learning_path_detail(
    learner_id: UUID,
    path_id: UUID,
    db: Session = Depends(get_db),
):
    """Return a specific path by ID."""
    _verify_learner(learner_id, db)
    path = get_path_by_id(db, learner_id, path_id)
    if not path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learning path not found.",
        )
    return path


@router.post("/{path_id}/validate", response_model=PathValidationResult)
def validate_path(
    learner_id: UUID,
    path_id: UUID,
    db: Session = Depends(get_db),
):
    """Run prerequisite and structural validation on a persisted path."""
    _verify_learner(learner_id, db)
    return validate_existing_path(db, learner_id, path_id)
