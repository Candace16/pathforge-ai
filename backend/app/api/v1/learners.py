from app.api.deps import require_owner
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List
import logging
import traceback
import uuid

from app.db.session import get_db
from app.schemas.learner import LearnerProfile, OnboardLearnerRequest, OnboardLearnerResponse
from app.schemas.skill import LearnerSkillState
from app.schemas.skill_gap import SkillGapsResponse
from app.schemas.adaptive import AssessmentSubmissionRequest, AssessmentSubmissionResponse, AdaptResponse, AdaptRequest
from app.services import learner_service, skill_gap_service, mastery_service
from app.api.deps import get_current_auth_user_id

from app.db.models.profile import Profile
from app.db.models.goal import Goal
from app.db.models.skill import Skill
from app.db.models.learner_skill import LearnerSkill

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/learners", tags=["Learners"])

@router.post("", response_model=OnboardLearnerResponse)
def onboard_learner(
    request: OnboardLearnerRequest,
    db: Session = Depends(get_db),
    auth_user_id: UUID = Depends(get_current_auth_user_id)
):
    """
    Creates or updates a Learner Profile, Goal, and initial LearnerSkills.
    Idempotent based on the authenticated auth.users.id.
    """
    try:
        # Resolve target date: prefer explicit date, else convert duration → date
        target_date = request.target_completion_date
        if not target_date and request.target_duration_weeks:
            from datetime import date, timedelta
            target_date = date.today() + timedelta(weeks=request.target_duration_weeks)

        # 1. Profile
        profile = db.query(Profile).filter(Profile.user_id == auth_user_id).first()
        if not profile:
            profile = Profile(
                user_id=auth_user_id,
                display_name=request.display_name,
                experience_level=request.experience_level,
                weekly_learning_hours=request.weekly_learning_hours,
                target_completion_date=target_date,
                learning_preference=request.learning_preference,
            )
            db.add(profile)
            db.flush()
        else:
            profile.display_name = request.display_name or profile.display_name
            profile.experience_level = request.experience_level or profile.experience_level
            profile.weekly_learning_hours = request.weekly_learning_hours or profile.weekly_learning_hours
            profile.target_completion_date = target_date or profile.target_completion_date
            profile.learning_preference = request.learning_preference or profile.learning_preference
            db.flush()

        # 2. Goal
        role_id = request.target_role_id
        if not role_id:
            from app.services.role_generation_service import generate_role_from_goal
            gen_role = generate_role_from_goal(db, request.goal_description)
            role_id = gen_role.id

        goal = db.query(Goal).filter(Goal.learner_id == profile.id, Goal.status == "active").first()
        if not goal:
            goal = Goal(
                learner_id=profile.id,
                title=request.goal_description,
                description=request.goal_details or request.goal_description,
                target_role_id=role_id,
                target_date=target_date,
                status="active"
            )
            db.add(goal)
            db.flush()
        else:
            goal.title = request.goal_description
            goal.description = request.goal_details or request.goal_description
            goal.target_role_id = role_id
            goal.target_date = target_date
            db.flush()

        # 3. Skills
        # Determine conservative mastery based on reported experience
        mastery_map = {
            "Beginner": 0.25,
            "Intermediate": 0.45,
            "Advanced": 0.65,
            "Expert": 0.80
        }
        initial_mastery = mastery_map.get(request.experience_level, 0.25)
        initial_confidence = 0.4 # Low confidence because self-reported

        if request.known_skills:
            all_skills = db.query(Skill).all()
            skill_name_to_id = {s.name.lower(): s.id for s in all_skills}
            existing_learner_skills = {ls.skill_id: ls for ls in db.query(LearnerSkill).filter(LearnerSkill.learner_id == profile.id).all()}

            for ks in request.known_skills:
                clean_ks = ks.strip()
                skill_id = skill_name_to_id.get(clean_ks.lower())
                if not skill_id:
                    # Create new skill if it doesn't exist
                    new_skill = Skill(
                        id=uuid.uuid4(),
                        name=clean_ks,
                        description=f"Learner-provided skill: {clean_ks}",
                        category="General"
                    )
                    db.add(new_skill)
                    db.flush()
                    skill_id = new_skill.id
                    skill_name_to_id[clean_ks.lower()] = skill_id

                if skill_id not in existing_learner_skills:
                    ls = LearnerSkill(
                        learner_id=profile.id,
                        skill_id=skill_id,
                        mastery=initial_mastery,
                        confidence=initial_confidence,
                        evidence_count=1
                    )
                    db.add(ls)

        db.commit()

        # Generate initial learning path
        try:
            from app.services.path_service import generate_learning_path
            generate_learning_path(db, profile.id, persist=True)
        except Exception as pe:
            db.rollback()
            logger.warning(f"Could not generate initial path immediately: {pe}")

        return OnboardLearnerResponse(
            learner_id=profile.id,
            profile=LearnerProfile.model_validate(profile),
            goal_id=goal.id
        )

    except Exception as e:
        db.rollback()
        traceback.print_exc()
        logger.error(f"Error in onboard_learner: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unable to save this profile.")

@router.get("/me", response_model=dict)
def get_current_learner(db: Session = Depends(get_db), auth_user_id: UUID = Depends(get_current_auth_user_id)):
    profile = db.query(Profile).filter(Profile.user_id == auth_user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    
    goal = db.query(Goal).filter(Goal.learner_id == profile.id, Goal.status == "active").first()
    
    return {
        "learner_id": profile.id,
        "profile": LearnerProfile.model_validate(profile),
        "goal_id": goal.id if goal else None
    }

@router.get("/{learner_id}", dependencies=[Depends(require_owner)], response_model=dict)
def get_learner_summary(learner_id: UUID, db: Session = Depends(get_db)):
    """
    Get a learner's profile and active goal summary.
    """
    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found"
        )
        
    goal = learner_service.get_active_goal(db, learner_id)
    
    return {
        "profile": LearnerProfile.model_validate(profile),
        "active_goal": goal
    }


@router.get("/{learner_id}/skills", dependencies=[Depends(require_owner)], response_model=List[LearnerSkillState])
def get_learner_skills(learner_id: UUID, db: Session = Depends(get_db)):
    """
    Get the current skill state for a learner.
    """
    # Verify learner exists
    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found"
        )
        
    skills = learner_service.get_learner_skills(db, learner_id)
    return skills


@router.get("/{learner_id}/skill-gaps", dependencies=[Depends(require_owner)], response_model=SkillGapsResponse)
def get_learner_skill_gaps(learner_id: UUID, db: Session = Depends(get_db)):
    """
    Calculate and return ranked skill gaps for a learner based on their active goal.
    """
    # Verify learner exists
    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found"
        )
        
    # Verify active goal exists
    goal = learner_service.get_active_goal(db, learner_id)
    if not goal:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Learner has no active learning goal"
        )
        
    if not goal.target_role_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Active goal does not specify a target role"
        )

    # Calculate skill gaps
    response = skill_gap_service.calculate_skill_gaps(db, learner_id)
    return response

from app.schemas.resource import ResourceCandidatesResponse
from app.services.resource_retrieval_service import retrieve_resources_for_learner
from fastapi import Query

@router.get("/{learner_id}/resource-candidates", dependencies=[Depends(require_owner)], response_model=List[ResourceCandidatesResponse])
def get_learner_resource_candidates(
    learner_id: UUID,
    top_k: int = Query(10, ge=1, le=50, description="Max candidate resources per skill."),
    top_skills: int = Query(1, ge=1, le=5, description="Number of top priority skills to retrieve resources for."),
    db: Session = Depends(get_db)
):
    """
    Retrieves candidate resources for the learner's top priority skill gaps (V2).
    """
    # Verify learner exists
    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found"
        )
        
    responses = retrieve_resources_for_learner(db, learner_id, top_k, top_skills)
    return responses


from app.schemas.recommendation import RecommendationsResponse as RecResponse
from app.services.recommendation_service import recommend_resources_for_learner


@router.get("/{learner_id}/recommendations", dependencies=[Depends(require_owner)], response_model=List[RecResponse])
def get_learner_recommendations(
    learner_id: UUID,
    top_k: int = Query(8, ge=1, le=20, description="Max recommendations per skill."),
    top_skills: int = Query(3, ge=1, le=5, description="Number of top priority skills."),
    mode: str = Query("hybrid", description="Ranking mode: 'baseline' or 'hybrid'."),
    db: Session = Depends(get_db),
):
    """
    Returns ranked, personalised resource recommendations for the learner.
    Supports 'baseline' (semantic similarity only) and 'hybrid'
    (explainable heuristic multi-factor ranking) modes.

    Every recommendation is guaranteed a working URL, and sparse skill
    groups are topped up with curated preference-matched resources.
    """
    if mode not in ("baseline", "hybrid"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mode must be 'baseline' or 'hybrid'.",
        )

    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found",
        )

    try:
        groups = recommend_resources_for_learner(db, learner_id, top_k, mode, top_skills)
    except Exception as e:
        logger.warning(f"Core recommendation engine failed for {learner_id}: {e}")
        groups = []

    # If the engine produced nothing (no embeddings / no resources), build
    # groups directly from the learner's top skill gaps so the page is never empty.
    if not groups:
        try:
            gap_response = skill_gap_service.calculate_skill_gaps(db, learner_id)
            from app.schemas.recommendation import (
                RecommendationsResponse as RecsResp,
                RecommendationTargetSkill,
            )
            for gap in gap_response.skill_gaps[:top_skills]:
                groups.append(RecsResp(
                    learner_id=learner_id,
                    target_skill=RecommendationTargetSkill(
                        skill_id=gap.skill_id,
                        skill_name=gap.skill_name,
                        priority_v2=gap.priority_v2,
                    ),
                    mode=mode,
                    recommendations=[],
                ))
        except Exception as e:
            logger.warning(f"Skill-gap fallback for recommendations failed: {e}")

    from app.services.resource_augmentation_service import augment_recommendations
    return augment_recommendations(groups, profile.learning_preference, top_k)


from app.schemas.simulation import (
    PathSimulationRequest,
    PathSimulationResponse,
    PathSummaryStats,
    PlanningContext,
)
from app.services.path_service import generate_learning_path
from app.services.simulation_service import compare_paths


@router.post("/{learner_id}/paths/simulate", dependencies=[Depends(require_owner)], response_model=PathSimulationResponse)
def simulate_learning_path(
    learner_id: UUID,
    request: PathSimulationRequest,
    db: Session = Depends(get_db),
):
    """
    Simulate a learning path scenario without saving to the database.
    Compares the generated scenario against a fresh baseline path.
    """
    # Verify learner and goal
    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found"
        )

    goal = learner_service.get_active_goal(db, learner_id)
    if not goal:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Learner has no active learning goal"
        )

    # Duration-based input: convert weeks → concrete target date
    scenario_target_date = request.target_date
    if not scenario_target_date and request.target_duration_weeks:
        from datetime import date as _date, timedelta
        scenario_target_date = _date.today() + timedelta(weeks=request.target_duration_weeks)

    # 1. Generate Fresh Baseline (no persistence)
    try:
        baseline_path = generate_learning_path(
            db, learner_id=learner_id, goal_id=goal.id, persist=False
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Baseline generation failed: {e}")

    # 2. Create Planning Context
    planning_ctx = PlanningContext(
        weekly_learning_hours=request.weekly_learning_hours,
        target_date=scenario_target_date,
        include_optional=request.include_optional,
        skill_scope=request.skill_scope,
    )

    # 3. Generate Scenario (no persistence)
    try:
        scenario_path = generate_learning_path(
            db, learner_id=learner_id, goal_id=goal.id, 
            planning_context=planning_ctx, persist=False
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Scenario generation failed: {e}")

    # 4. Compare
    differences = compare_paths(baseline_path, scenario_path)

    # 5. Build stats
    baseline_stats = PathSummaryStats(
        estimated_hours=baseline_path.feasibility.estimated_hours,
        estimated_weeks=baseline_path.feasibility.estimated_weeks,
        weekly_learning_hours=baseline_path.feasibility.weekly_hours,
        target_date=profile.target_completion_date,
        feasibility_status=baseline_path.feasibility.status,
        skill_count=len(baseline_path.skills_learning),
        unit_count=len(baseline_path.units),
    )

    scenario_stats = PathSummaryStats(
        estimated_hours=scenario_path.feasibility.estimated_hours,
        estimated_weeks=scenario_path.feasibility.estimated_weeks,
        weekly_learning_hours=scenario_path.feasibility.weekly_hours,
        target_date=scenario_target_date or profile.target_completion_date,
        feasibility_status=scenario_path.feasibility.status,
        skill_count=len(scenario_path.skills_learning),
        unit_count=len(scenario_path.units),
    )

    goal_dict = {
        "id": goal.id,
        "title": goal.title,
        "target_role": baseline_path.role_name
    }

    # LLM-powered realistic feasibility analysis (never raises)
    from app.services.llm_analysis_service import analyze_scenario
    analysis = analyze_scenario(
        goal_title=goal.title,
        experience_level=profile.experience_level,
        baseline=baseline_stats,
        scenario=scenario_stats,
    )

    return PathSimulationResponse(
        learner_id=learner_id,
        goal=goal_dict,
        baseline=baseline_stats,
        scenario=scenario_stats,
        differences=differences,
        scenario_parameters=request,
        llm_analysis=analysis.analysis,
        feasibility_score=analysis.feasibility_score,
        feasibility_verdict=analysis.verdict,
    )

@router.post("/{learner_id}/assessments/{assessment_id}/submit", dependencies=[Depends(require_owner)], response_model=AssessmentSubmissionResponse)
def submit_assessment(
    learner_id: UUID, 
    assessment_id: UUID, 
    request: AssessmentSubmissionRequest,
    db: Session = Depends(get_db)
):
    from app.services.path_service import replan_active_path
    
    try:
        # Update mastery and get triggers
        result = mastery_service.update_mastery_from_assessment(
            db, learner_id, assessment_id, request.score, request.time_spent_seconds or 0
        )
        
        # Determine replanning
        old_version = None
        new_version = None
        active_version = 1 # fallback if no active path
        
        if result["replanned"]:
            # Need to invoke path_service replan
            new_path = replan_active_path(db, learner_id)
            if new_path:
                old_version = new_path.version - 1
                new_version = new_path.version
                active_version = new_version
            else:
                result["replanned"] = False
                result["replan_reason"] = "no_active_path_to_replan"
        else:
            # Just get the active version for the response
            from app.db.models import LearningPath
            from sqlalchemy import select
            active_path = db.execute(
                select(LearningPath).where(
                    LearningPath.learner_id == learner_id,
                    LearningPath.status == "active"
                ).order_by(LearningPath.updated_at.desc()).limit(1)
            ).scalar_one_or_none()
            if active_path:
                active_version = active_path.version
                
        # Must commit the mastery update and (if replanned) the new path
        db.commit()
        
        return AssessmentSubmissionResponse(
            assessment_attempt_id=result["assessment_attempt_id"],
            skill_id=result["skill_id"],
            mastery_update=result["mastery_update"],
            replanned=result["replanned"],
            replan_reason=result["replan_reason"],
            active_path_version=active_version,
            old_path_version=old_version,
            new_path_version=new_version
        )
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/{learner_id}/domain-insights", dependencies=[Depends(require_owner)])
def get_learner_domain_insights(learner_id: UUID, db: Session = Depends(get_db)):
    """
    Industry context & inspiration for the learner's chosen domain:
    famous personalities working in it, plus adjacent domains where the
    learner's skills transfer. LLM-powered with a safe fallback.
    """
    profile = learner_service.get_learner_profile(db, learner_id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner not found",
        )
    from app.services.domain_insights_service import get_domain_insights
    try:
        return get_domain_insights(db, learner_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/{learner_id}/adapt", dependencies=[Depends(require_owner)], response_model=AdaptResponse)
def adapt_path(learner_id: UUID, db: Session = Depends(get_db)):
    from app.services.path_service import replan_active_path
    try:
        new_path = replan_active_path(db, learner_id)
        if not new_path:
            return AdaptResponse(
                replanned=False,
                replan_reason="no_active_path_to_replan"
            )
            
        db.commit()
        return AdaptResponse(
            replanned=True,
            old_path_id=None, # could fetch
            new_path_id=str(new_path.path_id),
            old_version=new_path.version - 1,
            new_version=new_path.version,
            replan_reason="explicit_adapt_request"
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

