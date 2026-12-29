"""
PathForge AI — Assessment API endpoints.

Provides:
  GET  /assessments           — List all assessments
  GET  /assessments/{id}      — Get assessment detail with questions (answers withheld)
  POST /assessments/{id}/grade — Server-side graded submission
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, func
from uuid import UUID
from typing import List, Optional

from app.db.session import get_db
from app.db.models import Assessment, AssessmentQuestion, Skill, LearningPath
from app.schemas.assessment import (
    AssessmentSummary,
    AssessmentDetail,
    AssessmentQuestionResponse,
    AssessmentQuestionOption,
    GradedSubmissionRequest,
    GradedSubmissionResponse,
    GenerateAssessmentRequest,
    QuestionResult,
)
from app.services import mastery_service

import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assessments", tags=["Assessments"])


def _parse_options(raw_options) -> list:
    """Parse JSONB options into structured list."""
    if not raw_options:
        return []
    if isinstance(raw_options, list):
        return [AssessmentQuestionOption(key=str(i), text=str(o)) for i, o in enumerate(raw_options)]
    if isinstance(raw_options, dict):
        return [AssessmentQuestionOption(key=k, text=str(v)) for k, v in raw_options.items()]
    return []


@router.get("", response_model=List[AssessmentSummary])
def list_assessments(
    learner_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
):
    """
    List available assessments.

    When learner_id is provided, results are STRICTLY limited to skills
    belonging to the learner's active goal (target role skills), so seeded
    assessments for unrelated domains never appear.
    """
    query = (
        select(Assessment)
        .options(joinedload(Assessment.skill), joinedload(Assessment.questions))
        .order_by(Assessment.created_at)
    )

    if learner_id:
        from app.db.models.goal import Goal
        from app.db.models.role import RoleSkill

        goal = db.execute(
            select(Goal)
            .where(Goal.learner_id == learner_id, Goal.status == "active")
            .order_by(Goal.updated_at.desc())
            .limit(1)
        ).scalar_one_or_none()

        goal_skill_ids: set = set()
        if goal and goal.target_role_id:
            role_skills = db.execute(
                select(RoleSkill.skill_id).where(RoleSkill.role_id == goal.target_role_id)
            ).scalars().all()
            goal_skill_ids = set(role_skills)
            # Include prerequisite closure so foundational checkpoints also show
            try:
                from app.services.prerequisite_service import build_skill_graph
                graph = build_skill_graph(db)
                goal_skill_ids = set(
                    graph.get_required_skill_closure(list(goal_skill_ids))
                )
            except Exception:
                pass  # fall back to direct role skills

        # Strict mapping: no goal skills → no assessments (generate instead)
        query = query.where(Assessment.skill_id.in_(goal_skill_ids or [UUID(int=0)]))

    assessments = db.execute(query).unique().scalars().all()

    results = []
    for a in assessments:
        results.append(AssessmentSummary(
            id=a.id,
            title=a.title,
            description=a.description,
            skill_id=a.skill_id,
            skill_name=a.skill.name if a.skill else None,
            difficulty=float(a.difficulty) if a.difficulty is not None else None,
            question_count=len(a.questions),
            created_at=a.created_at,
        ))
    return results


@router.post("/generate", response_model=AssessmentDetail, status_code=status.HTTP_201_CREATED)
def generate_assessment(
    request: GenerateAssessmentRequest,
    db: Session = Depends(get_db),
):
    """
    Generate a new LLM-powered assessment for a skill.

    - Full assessments: 10-15 questions with easy → hard difficulty progression.
    - Mini checkpoints (mini=true): 3-5 questions to verify comprehension
      between learning phases.
    """
    from app.services.assessment_generation_service import generate_assessment_for_skill

    try:
        assessment = generate_assessment_for_skill(
            db,
            skill_id=request.skill_id,
            skill_name=request.skill_name,
            question_count=request.question_count,
            title=request.title,
            mini=request.mini,
        )
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.error(f"Assessment generation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Assessment generation is temporarily unavailable. Please try again.",
        )

    return get_assessment(assessment.id, db)


@router.get("/{assessment_id}", response_model=AssessmentDetail)
def get_assessment(assessment_id: UUID, db: Session = Depends(get_db)):
    """Get assessment detail with questions. Correct answers are withheld.

    Questions are ordered by difficulty (easy → hard) for progression.
    """
    assessment = db.execute(
        select(Assessment)
        .where(Assessment.id == assessment_id)
        .options(joinedload(Assessment.skill), joinedload(Assessment.questions))
    ).unique().scalar_one_or_none()

    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    questions = [
        AssessmentQuestionResponse(
            id=q.id,
            question=q.question,
            options=_parse_options(q.options),
            difficulty=float(q.difficulty) if q.difficulty is not None else None,
        )
        for q in sorted(
            assessment.questions,
            key=lambda q: (
                float(q.difficulty) if q.difficulty is not None else 0.5,
                q.created_at,
            ),
        )
    ]

    return AssessmentDetail(
        id=assessment.id,
        title=assessment.title,
        description=assessment.description,
        skill_id=assessment.skill_id,
        skill_name=assessment.skill.name if assessment.skill else None,
        difficulty=float(assessment.difficulty) if assessment.difficulty is not None else None,
        questions=questions,
        created_at=assessment.created_at,
    )


@router.post("/{assessment_id}/grade", response_model=GradedSubmissionResponse)
def grade_assessment(
    assessment_id: UUID,
    learner_id: UUID,  # query param
    request: GradedSubmissionRequest,
    db: Session = Depends(get_db),
):
    """
    Server-side graded assessment submission.

    Grades the answers against stored correct answers,
    then delegates to mastery_service for EMA update + replanning.
    """
    # 1. Fetch assessment with questions (including answers)
    assessment = db.execute(
        select(Assessment)
        .where(Assessment.id == assessment_id)
        .options(joinedload(Assessment.questions))
    ).unique().scalar_one_or_none()

    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # Build answer lookup
    question_map = {q.id: q for q in assessment.questions}
    submitted_ids = {a.question_id for a in request.answers}

    if not submitted_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No answers submitted",
        )

    # 2. Grade each question
    question_results = []
    correct_count = 0

    for ans in request.answers:
        q = question_map.get(ans.question_id)
        if not q:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question {ans.question_id} not found in assessment {assessment_id}",
            )

        is_correct = ans.selected_answer.strip().lower() == q.correct_answer.strip().lower()
        if is_correct:
            correct_count += 1

        question_results.append(QuestionResult(
            question_id=q.id,
            selected_answer=ans.selected_answer,
            correct_answer=q.correct_answer,
            is_correct=is_correct,
            explanation=q.explanation,
        ))

    total_count = len(request.answers)
    score = correct_count / total_count if total_count > 0 else 0.0

    # 3. Delegate to mastery service (existing EMA + replan logic)
    try:
        from app.services.path_service import replan_active_path

        result = mastery_service.update_mastery_from_assessment(
            db, learner_id, assessment_id, score, request.time_spent_seconds or 0
        )

        old_version = None
        new_version = None
        active_version = 1

        if result["replanned"]:
            new_path = replan_active_path(db, learner_id)
            if new_path:
                old_version = new_path.version - 1
                new_version = new_path.version
                active_version = new_version
            else:
                result["replanned"] = False
                result["replan_reason"] = "no_active_path_to_replan"
        else:
            active_path = db.execute(
                select(LearningPath).where(
                    LearningPath.learner_id == learner_id,
                    LearningPath.status == "active"
                ).order_by(LearningPath.updated_at.desc()).limit(1)
            ).scalar_one_or_none()
            if active_path:
                active_version = active_path.version

        db.commit()

        return GradedSubmissionResponse(
            assessment_id=assessment_id,
            skill_id=result["skill_id"],
            score=round(score, 4),
            correct_count=correct_count,
            total_count=total_count,
            question_results=question_results,
            mastery_update=result["mastery_update"],
            replanned=result["replanned"],
            replan_reason=result["replan_reason"],
            active_path_version=active_version,
            old_path_version=old_version,
            new_path_version=new_version,
        )

    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to grade assessment.")

