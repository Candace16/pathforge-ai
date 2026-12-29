"""
PathForge AI — Personalized Learning Path Generator (Phase 6).

Algorithm: Priority-aware topological scheduling (Option B).
Produces prerequisite-valid, time-aware, versioned learning paths.

This is a deterministic algorithmic planner, NOT an LLM-generated sequence.
"""

import math
import logging
from datetime import date
from collections import defaultdict
from typing import List, Dict, Set, Optional, Tuple
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.db.models import (
    Profile, Goal, Role, RoleSkill, Skill,
    LearnerSkill, Resource, ResourceSkill,
    Assessment, LearningPath, LearningPathItem,
    SkillPrerequisite,
)
from app.graph.skill_graph import SkillGraph
from app.services.prerequisite_service import build_skill_graph
from app.services.skill_gap_service import calculate_skill_gaps
from app.schemas.path import (
    PathUnit, PathFeasibility, LearningPathResponse,
    PathSummary, PathValidationResult,
)
from app.schemas.simulation import PlanningContext
from app.schemas.recommendation import RecommendationsResponse, RecommendedResource

logger = logging.getLogger(__name__)

# Default target mastery for implicit prerequisites not in role_skills.
DEFAULT_PREREQ_TARGET = 0.5

# Assessment default duration in hours.
ASSESSMENT_DEFAULT_HOURS = 1.0

# Milestone category groups and their display names.
# Order matters: milestones fire in this sequence.
MILESTONE_GROUPS = [
    ({"programming", "mathematics"}, "Foundations Complete"),
    ({"ai_ml"}, "Core ML Complete"),
    ({"infrastructure"}, "Deployment Ready"),
]


# ── Skill classification ─────────────────────────────────────

def _classify_skills(
    closure: Set[UUID],
    mastery_map: Dict[UUID, float],
    target_map: Dict[UUID, float],
) -> Tuple[Set[UUID], Set[UUID], Set[UUID]]:
    """
    Classify skills into mastered, partially_mastered, unassessed.
    Returns (mastered, needs_learning, unassessed_subset).
    """
    mastered = set()
    needs_learning = set()
    unassessed = set()

    for skill_id in closure:
        target = target_map.get(skill_id, DEFAULT_PREREQ_TARGET)
        mastery = mastery_map.get(skill_id)

        if mastery is None:
            # No learner_skills record → unassessed → needs learning
            needs_learning.add(skill_id)
            unassessed.add(skill_id)
        elif mastery >= target:
            mastered.add(skill_id)
        else:
            needs_learning.add(skill_id)

    return mastered, needs_learning, unassessed


# ── Layered topological sort ─────────────────────────────────

def _layered_topological_sort(
    needs_learning: Set[UUID],
    graph: SkillGraph,
    priority_map: Dict[UUID, float],
    skill_names: Dict[UUID, str],
) -> List[List[UUID]]:
    """
    Kahn's algorithm producing layers.

    Within each layer, skills are sorted by Priority V2 descending,
    then by skill name for deterministic tie-breaking.

    Mastered prerequisites are pre-satisfied and do not appear in
    needs_learning, so edges from them are implicitly removed.
    """
    # Build in-degree: only count edges from OTHER needs_learning nodes
    in_degree: Dict[UUID, int] = {}
    dependents_map: Dict[UUID, List[UUID]] = defaultdict(list)

    for skill_id in needs_learning:
        prereqs = set(graph.get_prerequisites(skill_id))
        prereqs_in_learning = prereqs & needs_learning
        in_degree[skill_id] = len(prereqs_in_learning)

        for prereq_id in prereqs_in_learning:
            dependents_map[prereq_id].append(skill_id)

    layers: List[List[UUID]] = []
    remaining = dict(in_degree)

    while remaining:
        # Skills with all prerequisites satisfied (in-degree 0)
        layer = [s for s, d in remaining.items() if d == 0]

        if not layer:
            raise ValueError(
                "Cycle detected in needs_learning subgraph — "
                "cannot produce a valid topological ordering."
            )

        # Sort: highest Priority V2 first, then skill name for determinism
        layer.sort(key=lambda s: (-priority_map.get(s, 0.0), skill_names.get(s, "")))
        layers.append(layer)

        for s in layer:
            del remaining[s]
            for dep in dependents_map.get(s, []):
                if dep in remaining:
                    remaining[dep] -= 1

    return layers


# ── Resource selection ────────────────────────────────────────

def _select_resource_for_skill(
    db: Session,
    skill_id: UUID,
    selected_ids: Set[UUID],
    recommendations_map: Dict[UUID, RecommendationsResponse],
) -> Optional[Tuple[RecommendedResource, List[str]]]:
    """
    Select the best Phase 5 recommendation for a skill that hasn't been selected yet.
    Returns (recommendation, additional_skill_names) or None.
    """
    rec_response = recommendations_map.get(skill_id)
    if not rec_response or not rec_response.recommendations:
        return None

    for rec in rec_response.recommendations:
        if rec.resource_id not in selected_ids:
            # Determine additional skills this resource covers
            additional = []
            other_skills = db.execute(
                select(ResourceSkill.skill_id, Skill.name)
                .join(Skill, ResourceSkill.skill_id == Skill.id)
                .where(
                    ResourceSkill.resource_id == rec.resource_id,
                    ResourceSkill.skill_id != skill_id,
                )
            ).all()
            for _, name in other_skills:
                additional.append(name)

            return rec, additional

    return None


# ── Assessment lookup ─────────────────────────────────────────

def _get_assessment_for_skill(db: Session, skill_id: UUID) -> Optional[Assessment]:
    """Get the first assessment for a skill (deterministic by title)."""
    return db.execute(
        select(Assessment)
        .where(Assessment.skill_id == skill_id)
        .order_by(Assessment.title)
        .limit(1)
    ).scalar_one_or_none()


# ── Project lookup ────────────────────────────────────────────

def _get_project_for_skill(
    db: Session,
    skill_id: UUID,
    selected_ids: Set[UUID],
) -> Optional[Resource]:
    """Get a project-type resource for a skill, if one exists."""
    return db.execute(
        select(Resource)
        .join(ResourceSkill, Resource.id == ResourceSkill.resource_id)
        .where(
            ResourceSkill.skill_id == skill_id,
            Resource.resource_type == "project",
            Resource.id.notin_(selected_ids) if selected_ids else True,
        )
        .order_by(Resource.quality_score.desc().nulls_last())
        .limit(1)
    ).scalar_one_or_none()


# ── Milestone logic ──────────────────────────────────────────

def _check_milestones(
    scheduled_skills: Set[UUID],
    needs_learning: Set[UUID],
    skill_categories: Dict[UUID, str],
    fired_milestones: Set[str],
) -> Optional[str]:
    """
    Check if a milestone group is complete after scheduling a skill.
    Returns the milestone name if one should fire, else None.
    """
    for categories, milestone_name in MILESTONE_GROUPS:
        if milestone_name in fired_milestones:
            continue

        # Skills in needs_learning that belong to these categories
        group_skills = {
            s for s in needs_learning
            if skill_categories.get(s, "") in categories
        }
        if not group_skills:
            continue

        # All group skills must be scheduled
        if group_skills.issubset(scheduled_skills):
            return milestone_name

    return None


# ── Feasibility ──────────────────────────────────────────────

def _months_phrase(weeks: float) -> str:
    """Human-friendly duration: '~3 months' or '~6 weeks'."""
    if weeks >= 9:
        months = max(1, math.ceil(weeks / 4.345))
        return f"about {months} month{'s' if months != 1 else ''}"
    w = max(1, math.ceil(weeks))
    return f"about {w} week{'s' if w != 1 else ''}"


def compute_feasibility(
    total_hours: float,
    weekly_hours: Optional[float],
    target_date: Optional[date],
) -> PathFeasibility:
    """Compute path feasibility status.

    Status codes ("feasible" / "tight" / "infeasible" / "unknown") are internal
    identifiers used by the API and simulator. Learner-facing messages are
    always framed positively — never "infeasible" / "not feasible".
    """
    if weekly_hours is None or weekly_hours <= 0:
        return PathFeasibility(
            status="unknown",
            estimated_hours=total_hours,
            estimated_weeks=0.0,
            available_weeks=None,
            weekly_hours=weekly_hours,
            message="Set your weekly learning hours to see a personalized timeline.",
        )

    estimated_weeks = math.ceil(total_hours / weekly_hours)

    if target_date is None:
        return PathFeasibility(
            status="feasible",
            estimated_hours=total_hours,
            estimated_weeks=estimated_weeks,
            available_weeks=None,
            weekly_hours=weekly_hours,
            message=(
                f"At {weekly_hours:g} hours/week, you'll reach your goal in "
                f"{_months_phrase(estimated_weeks)}."
            ),
        )

    available_weeks = (target_date - date.today()).days / 7.0

    if available_weeks <= 0:
        return PathFeasibility(
            status="infeasible",
            estimated_hours=total_hours,
            estimated_weeks=estimated_weeks,
            available_weeks=available_weeks,
            weekly_hours=weekly_hours,
            message=(
                "Your target date has passed — no problem. With your current "
                f"availability, you can complete this goal in "
                f"{_months_phrase(estimated_weeks)} from today."
            ),
        )

    if estimated_weeks <= available_weeks:
        return PathFeasibility(
            status="feasible",
            estimated_hours=total_hours,
            estimated_weeks=estimated_weeks,
            available_weeks=round(available_weeks, 1),
            weekly_hours=weekly_hours,
            message=(
                f"You're on track: the path takes {_months_phrase(estimated_weeks)} "
                f"and you have {round(available_weeks, 1)} weeks available."
            ),
        )
    elif estimated_weeks <= available_weeks * 1.2:
        return PathFeasibility(
            status="tight",
            estimated_hours=total_hours,
            estimated_weeks=estimated_weeks,
            available_weeks=round(available_weeks, 1),
            weekly_hours=weekly_hours,
            message=(
                f"An ambitious pace! The path takes {estimated_weeks} weeks and "
                f"{round(available_weeks, 1)} remain — a small boost in weekly "
                "hours will comfortably get you there."
            ),
        )
    else:
        return PathFeasibility(
            status="infeasible",
            estimated_hours=total_hours,
            estimated_weeks=estimated_weeks,
            available_weeks=round(available_weeks, 1),
            weekly_hours=weekly_hours,
            message=(
                "To achieve this goal, you will need extra time. With your "
                f"current availability of {weekly_hours:g} hours/week, it will "
                f"take a minimum of {_months_phrase(estimated_weeks)} to complete."
            ),
        )


# ── Path validation ──────────────────────────────────────────

def validate_learning_path(
    units: List[PathUnit],
    graph: SkillGraph,
    mastered: Set[UUID],
) -> PathValidationResult:
    """
    Validates a generated path for:
    - prerequisite violations
    - duplicate resources
    - duplicate sequence numbers
    - contiguous sequence numbers
    - resource before assessment ordering
    """
    errors: List[str] = []
    warnings: List[str] = []

    # Track which skills have been "taught" (by resource or mastered)
    taught_skills: Set[UUID] = set(mastered)
    seen_resources: Set[UUID] = set()
    seen_sequences: Set[int] = set()
    prev_seq = 0

    for unit in units:
        # Check contiguous sequence
        if unit.sequence in seen_sequences:
            errors.append(f"Duplicate sequence number: {unit.sequence}")
        seen_sequences.add(unit.sequence)

        if unit.sequence != prev_seq + 1:
            errors.append(
                f"Non-contiguous sequence: expected {prev_seq + 1}, got {unit.sequence}"
            )
        prev_seq = unit.sequence

        if unit.item_type == "milestone":
            continue

        skill_id = unit.skill_id

        # Check prerequisite validity for resource/project/assessment
        if skill_id and unit.item_type in ("resource", "project"):
            prereqs = set(graph.get_prerequisites(skill_id))
            unmet = prereqs - taught_skills
            if unmet:
                errors.append(
                    f"Prerequisite violation at seq {unit.sequence}: "
                    f"skill {unit.skill_name} has unmet prerequisites."
                )
            # Mark skill as taught after resource
            taught_skills.add(skill_id)

        # Check assessment comes after resource for same skill
        if unit.item_type == "assessment" and skill_id:
            if skill_id not in taught_skills:
                errors.append(
                    f"Assessment at seq {unit.sequence} for skill {unit.skill_name} "
                    f"appears before any resource teaches it."
                )

        # Check duplicate resources
        if unit.resource_id:
            if unit.resource_id in seen_resources:
                errors.append(f"Duplicate resource at seq {unit.sequence}: {unit.resource_title}")
            seen_resources.add(unit.resource_id)

    return PathValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


# ── Core generator ───────────────────────────────────────────

def generate_learning_path(
    db: Session,
    learner_id: UUID,
    goal_id: Optional[UUID] = None,
    include_optional: bool = False,
    planning_context: Optional[PlanningContext] = None,
    persist: bool = True,
    excluded_resources: Optional[Set[UUID]] = None,
) -> LearningPathResponse:
    """
    Generate a personalized, prerequisite-valid learning path.

    Algorithm: Priority-aware topological scheduling.
    1. Build required skill closure.
    2. Classify skills by learner mastery.
    3. Layered topological sort (Kahn's) on needs_learning subgraph.
    4. Within each layer, order by Priority V2 descending.
    5. Select best resource per skill (no duplicates).
    6. Add projects/assessments where available.
    7. Insert milestones at category boundaries.
    8. Schedule into weekly buckets.
    9. Validate and persist as new path version.
    """
    # ── 1. Load learner, goal, role ─────────────────────────
    profile = db.execute(
        select(Profile).where(Profile.id == learner_id)
    ).scalar_one_or_none()
    if not profile:
        raise ValueError(f"Learner {learner_id} not found.")

    if goal_id:
        goal = db.execute(
            select(Goal).where(Goal.id == goal_id, Goal.learner_id == learner_id)
        ).scalar_one_or_none()
    else:
        goal = db.execute(
            select(Goal)
            .where(Goal.learner_id == learner_id, Goal.status == "active")
            .order_by(Goal.updated_at.desc())
            .limit(1)
        ).scalar_one_or_none()

    if not goal:
        raise ValueError("No active goal found for learner.")
    if not goal.target_role_id:
        raise ValueError("Active goal does not specify a target role.")

    role = db.execute(
        select(Role).where(Role.id == goal.target_role_id)
    ).scalar_one_or_none()
    if not role:
        raise ValueError("Target role not found.")

    # ── 2. Build required skill closure ─────────────────────
    graph = build_skill_graph(db)

    role_skills_rows = db.execute(
        select(RoleSkill).where(RoleSkill.role_id == role.id)
    ).scalars().all()

    role_skill_ids = {rs.skill_id for rs in role_skills_rows}
    target_map: Dict[UUID, float] = {
        rs.skill_id: float(rs.target_mastery) for rs in role_skills_rows
    }
    importance_map: Dict[UUID, float] = {
        rs.skill_id: float(rs.importance) for rs in role_skills_rows
    }

    full_role_closure = graph.get_required_skill_closure(list(role_skill_ids))
    
    if planning_context and planning_context.skill_scope is not None:
        invalid_skills = set(planning_context.skill_scope) - full_role_closure
        if invalid_skills:
            raise ValueError(f"Skill scope contains skills not relevant to the goal: {invalid_skills}")
        closure = graph.get_required_skill_closure(planning_context.skill_scope)
    else:
        closure = full_role_closure

    # Load all skill metadata in closure
    skills_in_closure = db.execute(
        select(Skill).where(Skill.id.in_(closure))
    ).scalars().all()
    skill_names: Dict[UUID, str] = {s.id: s.name for s in skills_in_closure}
    skill_categories: Dict[UUID, str] = {
        s.id: (s.category or "") for s in skills_in_closure
    }

    # ── 3. Classify skills ──────────────────────────────────
    learner_skills = db.execute(
        select(LearnerSkill).where(LearnerSkill.learner_id == learner_id)
    ).scalars().all()
    mastery_map: Dict[UUID, float] = {
        ls.skill_id: float(ls.mastery) for ls in learner_skills
    }

    mastered, needs_learning, unassessed = _classify_skills(
        closure, mastery_map, target_map
    )

    skills_mastered_names = sorted(skill_names.get(s, str(s)) for s in mastered)
    skills_learning_names = sorted(skill_names.get(s, str(s)) for s in needs_learning)

    # ── 4. Compute Priority V2 for ordering ─────────────────
    # Use the skill_gap_service for role skills; implicit prereqs get 0.0
    priority_map: Dict[UUID, float] = {}
    try:
        gap_response = calculate_skill_gaps(db, learner_id)
        for gap in gap_response.skill_gaps:
            priority_map[gap.skill_id] = gap.priority_v2
    except Exception:
        logger.warning("Could not compute Priority V2; using default ordering.")

    # ── 5. Layered topological sort ─────────────────────────
    if not needs_learning:
        # All skills mastered — generate an empty path
        return _build_empty_path_response(
            db, profile, goal, role, skills_mastered_names,
        )

    layers = _layered_topological_sort(
        needs_learning, graph, priority_map, skill_names,
    )

    # ── 5b. Fetch Phase 5 batch recommendations ─────────────
    from app.services.recommendation_service import recommend_resources_for_skills
    recommendations_map = recommend_resources_for_skills(
        db, learner_id, list(needs_learning), top_k=5, mode="hybrid", planning_context=planning_context
    )

    # ── 6. Build path units ─────────────────────────────────
    units: List[PathUnit] = []
    selected_resource_ids: Set[UUID] = set(excluded_resources) if excluded_resources else set()
    scheduled_skills: Set[UUID] = set()
    fired_milestones: Set[str] = set()
    skills_unavailable: List[str] = []
    seq = 0

    for layer in layers:
        for skill_id in layer:
            s_name = skill_names.get(skill_id, str(skill_id))
            mastery = mastery_map.get(skill_id, 0.0)
            target = target_map.get(skill_id, DEFAULT_PREREQ_TARGET)

            # a. Select primary resource
            result = _select_resource_for_skill(
                db, skill_id, selected_resource_ids, recommendations_map,
            )

            if result is None:
                # No resource available for this skill
                skills_unavailable.append(s_name)
                scheduled_skills.add(skill_id)
                logger.warning(f"No resource available for skill: {s_name}")
                # Still check milestones even if resource unavailable
                ms = _check_milestones(
                    scheduled_skills, needs_learning, skill_categories, fired_milestones,
                )
                if ms:
                    fired_milestones.add(ms)
                    seq += 1
                    units.append(PathUnit(
                        sequence=seq,
                        item_type="milestone",
                        is_milestone=True,
                        rationale=f"All {ms.lower().replace(' complete', '').replace(' ready', '')} skills have been addressed.",
                    ))
                continue

            rec, additional_skills = result
            selected_resource_ids.add(rec.resource_id)

            # Build rationale
            prereqs_of_skill = set(graph.get_prerequisites(skill_id))
            prereq_names = sorted(
                skill_names.get(p, "") for p in prereqs_of_skill if p in mastered
            )
            if prereqs_of_skill & mastered:
                prereq_note = f" Prerequisites satisfied: {', '.join(prereq_names)}."
            elif prereqs_of_skill & scheduled_skills:
                prereq_note = " Prerequisites addressed earlier in this path."
            else:
                prereq_note = ""

            rationale = (
                f"Your {s_name} mastery ({mastery:.0%}) is below the target "
                f"({target:.0%}).{prereq_note}"
            )
            
            reasons = [r.message for r in rec.reasons] if rec.reasons else []

            seq += 1
            units.append(PathUnit(
                sequence=seq,
                skill_id=skill_id,
                skill_name=s_name,
                resource_id=rec.resource_id,
                resource_title=rec.title,
                url=rec.url,
                item_type="resource",
                estimated_hours=(
                    float(rec.estimated_hours) if rec.estimated_hours else None
                ),
                rationale=rationale,
                covers_additional_skills=additional_skills,
                recommendation_score=rec.score,
                recommendation_reasons=reasons,
            ))

            # b. Add project if available
            project = _get_project_for_skill(db, skill_id, selected_resource_ids)
            if project:
                selected_resource_ids.add(project.id)
                seq += 1
                units.append(PathUnit(
                    sequence=seq,
                    skill_id=skill_id,
                    skill_name=s_name,
                    resource_id=project.id,
                    resource_title=project.title,
                    url=project.url,
                    item_type="project",
                    estimated_hours=(
                        float(project.estimated_hours) if project.estimated_hours else None
                    ),
                    rationale=f"Hands-on project to reinforce {s_name} skills.",
                ))

            # c. Add assessment if available
            assessment = _get_assessment_for_skill(db, skill_id)
            if assessment:
                seq += 1
                units.append(PathUnit(
                    sequence=seq,
                    skill_id=skill_id,
                    skill_name=s_name,
                    resource_id=None,
                    resource_title=assessment.title,
                    item_type="assessment",
                    estimated_hours=ASSESSMENT_DEFAULT_HOURS,
                    rationale=f"Assess your {s_name} proficiency after learning.",
                ))

            scheduled_skills.add(skill_id)

            # d. Check milestones
            ms = _check_milestones(
                scheduled_skills, needs_learning, skill_categories, fired_milestones,
            )
            if ms:
                fired_milestones.add(ms)
                seq += 1
                units.append(PathUnit(
                    sequence=seq,
                    item_type="milestone",
                    is_milestone=True,
                    rationale=f"All {ms.replace('Complete', '').replace('Ready', '').strip().lower()} skills have been addressed.",
                ))

    # Final milestone: Goal Complete
    seq += 1
    units.append(PathUnit(
        sequence=seq,
        item_type="milestone",
        is_milestone=True,
        rationale=f"All required skills for {role.name} have been addressed.",
    ))
    fired_milestones.add("Goal Complete")

    # ── 7. Validate ─────────────────────────────────────────
    validation = validate_learning_path(units, graph, mastered)
    if not validation.is_valid:
        raise ValueError(
            f"Generated path is invalid: {'; '.join(validation.errors)}"
        )

    # ── 8. Compute feasibility ──────────────────────────────
    total_hours = sum(u.estimated_hours or 0.0 for u in units)
    
    if planning_context and planning_context.weekly_learning_hours is not None:
        weekly_hours = planning_context.weekly_learning_hours
    else:
        weekly_hours = float(profile.weekly_learning_hours) if profile.weekly_learning_hours else None

    if planning_context and planning_context.target_date is not None:
        target_date = planning_context.target_date
    else:
        target_date = profile.target_completion_date
        # Prefer goal's target_date if available
        if goal.target_date:
            target_date = goal.target_date

    feasibility = compute_feasibility(total_hours, weekly_hours, target_date)

    # ── 9. Persist ──────────────────────────────────────────
    if persist:
        # Supersede existing active paths for this learner+goal
        existing_active = db.execute(
            select(LearningPath).where(
                LearningPath.learner_id == learner_id,
                LearningPath.goal_id == goal.id,
                LearningPath.status == "active",
            )
        ).scalars().all()
        for p in existing_active:
            p.status = "superseded"

        # Determine next version
        max_version = db.execute(
            select(func.max(LearningPath.version)).where(
                LearningPath.learner_id == learner_id,
                LearningPath.goal_id == goal.id,
            )
        ).scalar() or 0

        new_path = LearningPath(
            learner_id=learner_id,
            goal_id=goal.id,
            version=max_version + 1,
            status="active",
            estimated_hours=total_hours,
            estimated_weeks=feasibility.estimated_weeks,
        )
        db.add(new_path)
        db.flush()  # Get the ID

        for unit in units:
            item = LearningPathItem(
                path_id=new_path.id,
                skill_id=unit.skill_id,
                resource_id=unit.resource_id,
                sequence_number=unit.sequence,
                item_type=unit.item_type,
                status="pending",
                estimated_hours=unit.estimated_hours,
                milestone=unit.is_milestone,
            )
            db.add(item)

        db.commit()
        path_id = new_path.id
        version = new_path.version
    else:
        import uuid
        path_id = uuid.uuid4()
        version = 0

    milestone_names = sorted(fired_milestones)
    return LearningPathResponse(
        path_id=path_id,
        learner_id=learner_id,
        goal_id=goal.id,
        goal_title=goal.title,
        role_name=role.name,
        version=version,
        status="active" if persist else "simulated",
        feasibility=feasibility,
        milestone_count=len(fired_milestones),
        unit_count=len(units),
        units=units,
        skills_mastered=skills_mastered_names,
        skills_learning=skills_learning_names,
        skills_unavailable=skills_unavailable,
    )


def _build_empty_path_response(
    db: Session,
    profile: Profile,
    goal: Goal,
    role: Role,
    skills_mastered_names: List[str],
) -> LearningPathResponse:
    """Build response when all skills are already mastered."""
    max_version = db.execute(
        select(func.max(LearningPath.version)).where(
            LearningPath.learner_id == profile.id,
            LearningPath.goal_id == goal.id,
        )
    ).scalar() or 0

    new_path = LearningPath(
        learner_id=profile.id,
        goal_id=goal.id,
        version=max_version + 1,
        status="completed",
        estimated_hours=0,
        estimated_weeks=0,
    )
    db.add(new_path)
    db.commit()

    return LearningPathResponse(
        path_id=new_path.id,
        learner_id=profile.id,
        goal_id=goal.id,
        goal_title=goal.title,
        role_name=role.name,
        version=new_path.version,
        status="completed",
        feasibility=PathFeasibility(
            status="feasible",
            estimated_hours=0.0,
            estimated_weeks=0.0,
            message="All required skills are already mastered. Goal complete!",
        ),
        milestone_count=0,
        unit_count=0,
        units=[],
        skills_mastered=skills_mastered_names,
        skills_learning=[],
        skills_unavailable=[],
    )


# ── Query helpers ────────────────────────────────────────────

def get_current_path(db: Session, learner_id: UUID) -> Optional[LearningPathResponse]:
    """Get the latest active path for a learner."""
    path = db.execute(
        select(LearningPath)
        .where(
            LearningPath.learner_id == learner_id,
            LearningPath.status == "active",
        )
        .order_by(LearningPath.version.desc())
        .limit(1)
    ).scalar_one_or_none()

    if not path:
        return None

    return _path_to_response(db, path)


def get_path_by_id(
    db: Session, learner_id: UUID, path_id: UUID
) -> Optional[LearningPathResponse]:
    """Get a specific path by ID."""
    path = db.execute(
        select(LearningPath).where(
            LearningPath.id == path_id,
            LearningPath.learner_id == learner_id,
        )
    ).scalar_one_or_none()

    if not path:
        return None

    return _path_to_response(db, path)


def get_path_versions(db: Session, learner_id: UUID) -> List[PathSummary]:
    """List all path versions for a learner."""
    paths = db.execute(
        select(LearningPath)
        .where(LearningPath.learner_id == learner_id)
        .order_by(LearningPath.version.desc())
    ).scalars().all()

    return [
        PathSummary(
            path_id=p.id,
            version=p.version,
            status=p.status,
            estimated_hours=float(p.estimated_hours) if p.estimated_hours else None,
            estimated_weeks=float(p.estimated_weeks) if p.estimated_weeks else None,
            unit_count=len(p.items),
            created_at=p.created_at,
        )
        for p in paths
    ]


def _path_to_response(db: Session, path: LearningPath) -> LearningPathResponse:
    """Convert a persisted LearningPath to a response."""
    goal = path.goal
    role = goal.target_role if goal else None

    units: List[PathUnit] = []
    milestone_count = 0

    for item in path.items:
        skill_name = None
        resource_title = None
        resource_url = None

        if item.skill_id:
            skill = db.execute(select(Skill).where(Skill.id == item.skill_id)).scalar_one_or_none()
            skill_name = skill.name if skill else None

        if item.resource_id:
            resource = db.execute(select(Resource).where(Resource.id == item.resource_id)).scalar_one_or_none()
            resource_title = resource.title if resource else None
            resource_url = resource.url if resource else None
        elif item.item_type == "assessment" and item.skill_id:
            assessment = _get_assessment_for_skill(db, item.skill_id)
            resource_title = assessment.title if assessment else None

        is_milestone = item.milestone or False
        if is_milestone:
            milestone_count += 1

        units.append(PathUnit(
            sequence=item.sequence_number,
            skill_id=item.skill_id,
            skill_name=skill_name,
            resource_id=item.resource_id,
            resource_title=resource_title,
            url=resource_url,
            item_type=item.item_type,
            estimated_hours=float(item.estimated_hours) if item.estimated_hours else None,
            is_milestone=is_milestone,
        ))

    total_hours = sum(u.estimated_hours or 0.0 for u in units)
    weekly_hours = None
    target_date = None

    if path.learner:
        weekly_hours = float(path.learner.weekly_learning_hours) if path.learner.weekly_learning_hours else None
        target_date = path.learner.target_completion_date

    if goal and goal.target_date:
        target_date = goal.target_date

    feasibility = compute_feasibility(total_hours, weekly_hours, target_date)

    return LearningPathResponse(
        path_id=path.id,
        learner_id=path.learner_id,
        goal_id=path.goal_id,
        goal_title=goal.title if goal else "Unknown",
        role_name=role.name if role else None,
        version=path.version,
        status=path.status,
        feasibility=feasibility,
        milestone_count=milestone_count,
        unit_count=len(units),
        units=units,
        skills_mastered=[],
        skills_learning=[],
        skills_unavailable=[],
    )


def validate_existing_path(
    db: Session, learner_id: UUID, path_id: UUID
) -> PathValidationResult:
    """Validate a persisted path against the current prerequisite graph."""
    path = db.execute(
        select(LearningPath).where(
            LearningPath.id == path_id,
            LearningPath.learner_id == learner_id,
        )
    ).scalar_one_or_none()
    if not path:
        return PathValidationResult(
            is_valid=False,
            errors=["Path not found."],
            warnings=[],
        )

    response = _path_to_response(db, path)
    graph = build_skill_graph(db)

    # Get mastered skills
    learner_skills = db.execute(
        select(LearnerSkill).where(LearnerSkill.learner_id == learner_id)
    ).scalars().all()

    role_skills_rows = db.execute(
        select(RoleSkill).where(RoleSkill.role_id == path.goal.target_role_id)
    ).scalars().all() if path.goal and path.goal.target_role_id else []

    target_map = {rs.skill_id: float(rs.target_mastery) for rs in role_skills_rows}
    mastery_map = {ls.skill_id: float(ls.mastery) for ls in learner_skills}

    mastered = {
        s for s in mastery_map
        if mastery_map[s] >= target_map.get(s, DEFAULT_PREREQ_TARGET)
    }

    return validate_learning_path(response.units, graph, mastered)


def replan_active_path(db: Session, learner_id: UUID) -> Optional[LearningPathResponse]:
    """
    Force a replan of the learner's active path based on current mastery.
    Preserves completed items and in-progress items (unless skill is mastered).
    Returns the new path response, or None if no active path.
    """
    # 1. Get active path
    active_path = db.execute(
        select(LearningPath)
        .where(LearningPath.learner_id == learner_id, LearningPath.status == "active")
        .order_by(LearningPath.updated_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if not active_path:
        return None

    # 2. Get learner mastery
    learner_skills = db.execute(
        select(LearnerSkill).where(LearnerSkill.learner_id == learner_id)
    ).scalars().all()
    mastery_map = {ls.skill_id: float(ls.mastery) for ls in learner_skills}

    # 3. Get target mastery
    role_skills_rows = db.execute(
        select(RoleSkill).where(RoleSkill.role_id == active_path.goal.target_role_id)
    ).scalars().all() if active_path.goal and active_path.goal.target_role_id else []
    target_map = {rs.skill_id: float(rs.target_mastery) for rs in role_skills_rows}

    # Identify mastered skills
    mastered_skills = {
        s for s in mastery_map
        if mastery_map[s] >= target_map.get(s, DEFAULT_PREREQ_TARGET)
    }

    # 4. Partition items
    preserved_items = []
    excluded_resources = set()

    for item in active_path.items:
        if item.status == "completed":
            preserved_items.append(item)
            if item.resource_id:
                excluded_resources.add(item.resource_id)
        elif item.status == "in_progress":
            if item.skill_id and item.skill_id in mastered_skills:
                # Skill is mastered; we don't need to continue this resource
                if item.resource_id:
                    excluded_resources.add(item.resource_id)
            else:
                preserved_items.append(item)
                if item.resource_id:
                    excluded_resources.add(item.resource_id)
        elif item.status == "skipped":
            if item.resource_id:
                excluded_resources.add(item.resource_id)

    # 5. Generate future path
    future_path_response = generate_learning_path(
        db,
        learner_id,
        goal_id=active_path.goal_id,
        persist=False,
        excluded_resources=excluded_resources
    )

    # 6. Stitch and Persist
    new_path = LearningPath(
        learner_id=learner_id,
        goal_id=active_path.goal_id,
        version=active_path.version + 1,
        status="active",
        estimated_hours=0,
        estimated_weeks=0
    )
    db.add(new_path)
    db.flush()

    active_path.status = "superseded"

    total_hours = 0.0
    sequence_num = 1
    new_units = []

    # Copy preserved items
    for p_item in preserved_items:
        new_item = LearningPathItem(
            path_id=new_path.id,
            skill_id=p_item.skill_id,
            resource_id=p_item.resource_id,
            sequence_number=sequence_num,
            item_type=p_item.item_type,
            status=p_item.status,
            estimated_hours=p_item.estimated_hours,
            milestone=p_item.milestone
        )
        db.add(new_item)
        total_hours += float(p_item.estimated_hours or 0)
        sequence_num += 1

    # Append future items
    for unit in future_path_response.units:
        new_item = LearningPathItem(
            path_id=new_path.id,
            skill_id=unit.skill_id,
            resource_id=unit.resource_id,
            sequence_number=sequence_num,
            item_type=unit.item_type,
            status="pending",
            estimated_hours=unit.estimated_hours,
            milestone=unit.is_milestone
        )
        db.add(new_item)
        total_hours += float(unit.estimated_hours or 0)
        sequence_num += 1

    profile = db.execute(select(Profile).where(Profile.id == learner_id)).scalar_one_or_none()
    feasibility = compute_feasibility(
        total_hours=total_hours,
        weekly_learning_hours=profile.weekly_learning_hours if profile else 10.0,
        target_date=active_path.goal.target_date if active_path.goal else None
    )
    new_path.estimated_hours = total_hours
    new_path.estimated_weeks = feasibility.estimated_weeks

    db.commit()

    return _path_to_response(db, new_path)
