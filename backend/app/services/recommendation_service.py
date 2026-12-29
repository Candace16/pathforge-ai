"""
PathForge AI — Explainable Heuristic Hybrid Ranker (Phase 5).

Turns Phase 4 candidate resources into ranked, personalised recommendations.
This is NOT a machine-learning ranking model. It is a transparent, configurable
heuristic scorer with structured explanations.

Scoring formula:
    score = Σ (w_i × feature_i)   for all enabled features

Redundancy is applied as greedy within-set selection AFTER scoring.
"""

import math
import logging
from typing import List, Dict, Optional, Tuple
from uuid import UUID
from dataclasses import dataclass, field

from sqlalchemy.orm import Session
from sqlalchemy import select

from app.config import settings
from app.db.models import (
    Profile, Resource, ResourceSkill, Skill,
    SkillPrerequisite, LearnerSkill, RoleSkill,
    LearnerFeedback,
)
from app.graph.skill_graph import SkillGraph
from app.schemas.resource import CandidateResource
from app.schemas.recommendation import (
    RecommendationFeatures,
    RecommendationReason,
    RecommendedResource,
    RecommendationTargetSkill,
    RecommendationsResponse,
)
from app.services.skill_gap_service import calculate_skill_gaps
from app.services.prerequisite_service import build_skill_graph
from app.services.resource_retrieval_service import retrieve_resources_for_learner, retrieve_resources_for_skills_batch

logger = logging.getLogger(__name__)


# ── Weight helpers ────────────────────────────────────────────

def _get_active_weights() -> Dict[str, float]:
    """
    Returns weights for enabled factors only, renormalised so they sum to 1.0.
    When a factor is disabled its weight is redistributed proportionally.
    """
    raw: List[Tuple[str, float, bool]] = [
        ("semantic_similarity", settings.W_SEMANTIC, settings.USE_SEMANTIC),
        ("skill_coverage",      settings.W_COVERAGE, settings.USE_COVERAGE),
        ("prerequisite_fit",    settings.W_PREREQ,   settings.USE_PREREQ),
        ("difficulty_fit",      settings.W_DIFFICULTY, settings.USE_DIFFICULTY),
        ("time_fit",            settings.W_TIME,     settings.USE_TIME),
        ("quality",             settings.W_QUALITY,  settings.USE_QUALITY),
        ("preference_fit",      settings.W_PREFERENCE, settings.USE_PREFERENCE),
    ]

    active = {name: weight for name, weight, enabled in raw if enabled}
    total = sum(active.values())

    if total == 0:
        # Degenerate case: all factors disabled → equal weights
        return {name: 1.0 / len(raw) for name, _, _ in raw}

    return {name: w / total for name, w in active.items()}


# ── Feature computation ──────────────────────────────────────

def compute_prerequisite_fit(
    graph: SkillGraph,
    target_skill_id: UUID,
    learner_mastery_map: Dict[UUID, float],
    prereq_strengths: Dict[Tuple[UUID, UUID], float],
) -> float:
    """
    Continuous, strength-weighted prerequisite readiness.

    prereqs = graph.get_all_prerequisites(target_skill_id)
    if no prerequisites → 1.0
    else → Σ(mastery_i × strength_i) / Σ(strength_i)

    Unassessed mastery = 0.0.
    """
    prereqs = graph.get_all_prerequisites(target_skill_id)
    if not prereqs:
        return 1.0

    weighted_sum = 0.0
    total_strength = 0.0

    for prereq_id in prereqs:
        # Find the strength of the edge from prereq to target_skill
        # (or any edge involving this prereq in the path to target).
        # We use the direct edge strengths stored in the DB.
        strength = prereq_strengths.get((prereq_id, target_skill_id), None)
        if strength is None:
            # For transitive prerequisites, find ANY edge where this
            # prereq is the prerequisite — average strength of its outgoing edges.
            related_strengths = [
                s for (pid, _), s in prereq_strengths.items() if pid == prereq_id
            ]
            strength = sum(related_strengths) / len(related_strengths) if related_strengths else 1.0

        mastery = learner_mastery_map.get(prereq_id, 0.0)
        weighted_sum += mastery * strength
        total_strength += strength

    if total_strength == 0:
        return 1.0

    return weighted_sum / total_strength


def compute_difficulty_fit(
    resource_difficulty: Optional[float],
    learner_mastery: float,
) -> float:
    """
    Gaussian proximity heuristic.
    Resources slightly above the learner's current mastery are preferred.
    This is a prototype heuristic, not a validated learning-theory claim.

    ideal = clamp(mastery + 0.1, 0, 1)
    distance = abs(difficulty - ideal)
    return exp(-5.0 × distance²)
    """
    if resource_difficulty is None:
        return 0.5  # Neutral fallback

    ideal = max(0.0, min(1.0, learner_mastery + 0.1))
    distance = abs(resource_difficulty - ideal)
    return math.exp(-5.0 * distance * distance)


def compute_time_fit(
    estimated_hours: Optional[float],
    weekly_learning_hours: Optional[float],
) -> float:
    """
    Smooth decay based on how many weeks the resource would take.

    weeks = estimated_hours / weekly_hours
    return 1.0 / (1.0 + 0.1 × weeks²)
    """
    if estimated_hours is None or weekly_learning_hours is None:
        return 0.5  # Neutral fallback
    if weekly_learning_hours <= 0:
        return 0.5

    weeks = estimated_hours / weekly_learning_hours
    return 1.0 / (1.0 + 0.1 * weeks * weeks)


def compute_quality(quality_score: Optional[float]) -> float:
    """Returns quality_score if present, else 0.5 (neutral)."""
    if quality_score is None:
        return 0.5
    return float(quality_score)


def compute_preference_fit(
    learner_preference: Optional[str],
    resource_type: str,
) -> float:
    """
    Binary preference match.
    No preference → 0.5 (neutral).
    Match → 1.0.
    Mismatch → 0.3 (not zero — mismatch isn't disqualifying).
    """
    if not learner_preference:
        return 0.5
    if resource_type.lower() == learner_preference.lower():
        return 1.0
    return 0.3


def compute_features(
    candidate: CandidateResource,
    target_skill_id: UUID,
    learner_mastery_map: Dict[UUID, float],
    learner_preference: Optional[str],
    weekly_learning_hours: Optional[float],
    resource_quality: Optional[float],
    graph: SkillGraph,
    prereq_strengths: Dict[Tuple[UUID, UUID], float],
    difficulty_shift: float = 0.0,
) -> RecommendationFeatures:
    """Extracts all 7 feature values for a single candidate."""

    # Current mastery for the target skill
    target_mastery = learner_mastery_map.get(target_skill_id, 0.0)
    effective_mastery = max(0.0, min(1.0, target_mastery + difficulty_shift))

    return RecommendationFeatures(
        semantic_similarity=candidate.similarity,
        skill_coverage=candidate.skill_coverage,
        prerequisite_fit=compute_prerequisite_fit(
            graph, target_skill_id, learner_mastery_map, prereq_strengths
        ),
        difficulty_fit=compute_difficulty_fit(candidate.difficulty, effective_mastery),
        time_fit=compute_time_fit(candidate.estimated_hours, weekly_learning_hours),
        quality=compute_quality(resource_quality),
        preference_fit=compute_preference_fit(
            learner_preference, candidate.resource_type
        ),
    )


# ── Scoring ───────────────────────────────────────────────────

def compute_hybrid_score(
    features: RecommendationFeatures,
    weights: Dict[str, float],
) -> float:
    """Weighted sum of enabled features."""
    score = 0.0
    feature_dict = {
        "semantic_similarity": features.semantic_similarity,
        "skill_coverage":      features.skill_coverage,
        "prerequisite_fit":    features.prerequisite_fit,
        "difficulty_fit":      features.difficulty_fit,
        "time_fit":            features.time_fit,
        "quality":             features.quality,
        "preference_fit":      features.preference_fit,
    }
    for name, weight in weights.items():
        score += weight * feature_dict.get(name, 0.0)
    return score


# ── Explanation generation ────────────────────────────────────

def generate_reasons(
    features: RecommendationFeatures,
    candidate: CandidateResource,
) -> List[RecommendationReason]:
    """
    Generates structured explanations from feature values.
    Uses deterministic threshold-based templates.
    Only noteworthy factors produce reasons.
    """
    reasons: List[RecommendationReason] = []

    # Positive signals (value > 0.7)
    if features.skill_coverage >= 0.7:
        pct = int(features.skill_coverage * 100)
        reasons.append(RecommendationReason(
            factor="skill_coverage",
            value=features.skill_coverage,
            message=f"Covers {pct}% of your {candidate.matched_skill} skill requirements.",
        ))

    if features.difficulty_fit >= 0.7:
        reasons.append(RecommendationReason(
            factor="difficulty_fit",
            value=features.difficulty_fit,
            message="Difficulty aligns well with your current proficiency level.",
        ))

    if features.time_fit >= 0.7:
        hours_str = f"~{int(candidate.estimated_hours)} hours" if candidate.estimated_hours else "manageable duration"
        reasons.append(RecommendationReason(
            factor="time_fit",
            value=features.time_fit,
            message=f"Fits within your weekly learning schedule ({hours_str}).",
        ))

    if features.quality >= 0.8:
        reasons.append(RecommendationReason(
            factor="quality",
            value=features.quality,
            message="Highly rated resource.",
        ))

    if features.preference_fit >= 0.9:
        reasons.append(RecommendationReason(
            factor="preference_fit",
            value=features.preference_fit,
            message=f"Matches your preferred learning format ({candidate.resource_type}).",
        ))

    if features.semantic_similarity >= 0.8:
        reasons.append(RecommendationReason(
            factor="semantic_similarity",
            value=features.semantic_similarity,
            message="Strong semantic match to your learning needs.",
        ))

    # Concern signals (value < 0.4)
    if features.prerequisite_fit < 0.4:
        reasons.append(RecommendationReason(
            factor="prerequisite_fit",
            value=features.prerequisite_fit,
            message="Some prerequisite skills may need attention before starting this resource.",
        ))

    if features.difficulty_fit < 0.4:
        reasons.append(RecommendationReason(
            factor="difficulty_fit",
            value=features.difficulty_fit,
            message="Difficulty level may not match your current proficiency.",
        ))

    # If no notable reasons, add a generic one
    if not reasons:
        reasons.append(RecommendationReason(
            factor="overall",
            value=0.0,
            message="Reasonable general match for your learning goal.",
        ))

    return reasons


# ── Redundancy (greedy within-set selection) ──────────────────

def _cosine_similarity_vectors(a: List[float], b: List[float]) -> float:
    """Cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def apply_redundancy(
    scored_items: List[Tuple[RecommendedResource, Optional[List[float]]]],
    threshold: float,
    penalty_factor: float,
) -> List[RecommendedResource]:
    """
    Greedy within-set redundancy handling.

    1. Items arrive sorted by score descending.
    2. The first item is always selected unpenalised.
    3. For each subsequent item, compute max embedding similarity
       against all already-selected items.
    4. If max_overlap > threshold, apply penalty:
       adjusted_score = score × (1.0 - penalty_factor × max_overlap)
    5. Re-sort selected set by adjusted score.
    """
    if not scored_items:
        return []

    selected: List[Tuple[RecommendedResource, Optional[List[float]]]] = []

    for item, embedding in scored_items:
        if not selected or embedding is None:
            selected.append((item, embedding))
            continue

        # Compute max overlap against already selected
        max_overlap = 0.0
        for sel_item, sel_embedding in selected:
            if sel_embedding is not None and embedding is not None:
                sim = _cosine_similarity_vectors(embedding, sel_embedding)
                if sim > max_overlap:
                    max_overlap = sim

        if max_overlap > threshold:
            adjusted_score = item.score * (1.0 - penalty_factor * max_overlap)
            item = item.model_copy(update={
                "score": adjusted_score,
                "features": item.features.model_copy(update={
                    "redundancy_penalty": max_overlap,
                }),
            })

        selected.append((item, embedding))

    # Re-sort by adjusted score
    selected.sort(key=lambda x: x[0].score, reverse=True)
    return [item for item, _ in selected]


# ── Ranking modes ─────────────────────────────────────────────

def rank_by_similarity_only(
    candidates: List[CandidateResource],
    features_list: List[RecommendationFeatures],
) -> List[RecommendedResource]:
    """Baseline: rank by semantic_similarity descending."""
    items: List[RecommendedResource] = []
    for candidate, features in zip(candidates, features_list):
        reasons = generate_reasons(features, candidate)
        items.append(RecommendedResource(
            resource_id=candidate.resource_id,
            title=candidate.title,
            resource_type=candidate.resource_type,
            provider=candidate.provider,
            url=candidate.url,
            estimated_hours=candidate.estimated_hours,
            difficulty=candidate.difficulty,
            matched_skill=candidate.matched_skill,
            skill_coverage=candidate.skill_coverage,
            similarity=candidate.similarity,
            score=candidate.similarity,
            features=features,
            reasons=reasons,
        ))
    items.sort(key=lambda x: x.score, reverse=True)
    return items


def rank_by_hybrid_score(
    candidates: List[CandidateResource],
    features_list: List[RecommendationFeatures],
    weights: Dict[str, float],
    embeddings: Optional[Dict[UUID, List[float]]] = None,
) -> List[RecommendedResource]:
    """
    Hybrid: weighted scoring → greedy redundancy selection.
    """
    scored: List[Tuple[RecommendedResource, Optional[List[float]]]] = []

    for candidate, features in zip(candidates, features_list):
        score = compute_hybrid_score(features, weights)
        reasons = generate_reasons(features, candidate)
        rec = RecommendedResource(
            resource_id=candidate.resource_id,
            title=candidate.title,
            resource_type=candidate.resource_type,
            provider=candidate.provider,
            url=candidate.url,
            estimated_hours=candidate.estimated_hours,
            difficulty=candidate.difficulty,
            matched_skill=candidate.matched_skill,
            skill_coverage=candidate.skill_coverage,
            similarity=candidate.similarity,
            score=score,
            features=features,
            reasons=reasons,
        )
        emb = embeddings.get(candidate.resource_id) if embeddings else None
        scored.append((rec, emb))

    # Sort by score descending before redundancy
    scored.sort(key=lambda x: x[0].score, reverse=True)

    if settings.USE_REDUNDANCY and embeddings:
        return apply_redundancy(
            scored,
            threshold=settings.REDUNDANCY_THRESHOLD,
            penalty_factor=settings.REDUNDANCY_PENALTY_FACTOR,
        )

    return [item for item, _ in scored]


# ── Orchestrator ──────────────────────────────────────────────

def _load_learner_context(
    db: Session,
    learner_id: UUID,
) -> Tuple[Optional[Profile], Dict[UUID, float], Dict[Tuple[UUID, UUID], float], SkillGraph, Dict[UUID, List[str]]]:
    """Load all learner context needed for feature computation."""
    profile = db.execute(
        select(Profile).where(Profile.id == learner_id)
    ).scalar_one_or_none()

    # Learner mastery map: skill_id → mastery
    learner_skills = db.execute(
        select(LearnerSkill).where(LearnerSkill.learner_id == learner_id)
    ).scalars().all()
    mastery_map = {ls.skill_id: float(ls.mastery) for ls in learner_skills}

    # Prerequisite strength map: (prereq_id, skill_id) → strength
    all_prereqs = db.execute(select(SkillPrerequisite)).scalars().all()
    prereq_strengths = {
        (p.prerequisite_skill_id, p.skill_id): float(p.strength) if p.strength else 1.0
        for p in all_prereqs
    }

    # Learner Feedback map: resource_id -> list of feedback types
    feedbacks = db.execute(
        select(LearnerFeedback).where(LearnerFeedback.learner_id == learner_id)
    ).scalars().all()
    feedback_map: Dict[UUID, List[str]] = {}
    for fb in feedbacks:
        if fb.resource_id:
            feedback_map.setdefault(fb.resource_id, []).append(fb.feedback_type)

    graph = build_skill_graph(db)

    return profile, mastery_map, prereq_strengths, graph, feedback_map


def _load_resource_quality_map(
    db: Session,
    resource_ids: List[UUID],
) -> Dict[UUID, Optional[float]]:
    """Load quality_score for candidate resources."""
    resources = db.execute(
        select(Resource.id, Resource.quality_score).where(Resource.id.in_(resource_ids))
    ).all()
    return {r.id: float(r.quality_score) if r.quality_score is not None else None for r in resources}


def _load_resource_embeddings(
    db: Session,
    resource_ids: List[UUID],
) -> Dict[UUID, List[float]]:
    """Load raw embeddings for redundancy computation."""
    resources = db.execute(
        select(Resource.id, Resource.embedding).where(
            Resource.id.in_(resource_ids),
            Resource.embedding.is_not(None),
        )
    ).all()
    result = {}
    for r in resources:
        if r.embedding is not None:
            result[r.id] = list(r.embedding)
    return result


def recommend_resources_for_learner(
    db: Session,
    learner_id: UUID,
    top_k: int = 5,
    mode: str = "hybrid",
    top_skills: int = 1,
) -> List[RecommendationsResponse]:
    """
    End-to-end orchestrator.

    1. Retrieve candidates via Phase 4.
    2. Load learner context.
    3. Compute features for each candidate.
    4. Score and rank (baseline or hybrid).
    5. Return structured recommendations with explanations.
    """
    # 1. Phase 4 candidate retrieval
    candidate_responses = retrieve_resources_for_learner(
        db, learner_id, top_k=top_k * 3, top_skills=top_skills
    )
    if not candidate_responses:
        return []

    # 2. Load learner context once
    profile, mastery_map, prereq_strengths, graph, feedback_map = _load_learner_context(db, learner_id)

    weekly_hours = float(profile.weekly_learning_hours) if profile and profile.weekly_learning_hours else None
    learner_preference = profile.learning_preference if profile else None

    # Determine feedback effects (simplified for MVP)
    # If the user marked things "too_easy" overall, maybe we boost difficulty.
    # But since feedback is per resource, we can penalize specific resources here.
    too_easy_count = sum(1 for fbs in feedback_map.values() if "too_easy" in fbs)
    too_hard_count = sum(1 for fbs in feedback_map.values() if "too_hard" in fbs)
    difficulty_shift = 0.0
    if too_easy_count > too_hard_count:
        difficulty_shift = 0.2  # Prefer slightly harder
    elif too_hard_count > too_easy_count:
        difficulty_shift = -0.2 # Prefer slightly easier

    weights = _get_active_weights()
    results: List[RecommendationsResponse] = []

    for cand_response in candidate_responses:
        candidates = cand_response.candidates
        if not candidates:
            continue

        target_skill_id = cand_response.target_skill.skill_id
        resource_ids = [c.resource_id for c in candidates]

        # Load quality and embeddings for these candidates
        quality_map = _load_resource_quality_map(db, resource_ids)
        embeddings = _load_resource_embeddings(db, resource_ids) if settings.USE_REDUNDANCY else {}

        # Filter out resources the learner explicitly rejected
        filtered_candidates = []
        for c in candidates:
            c_fbs = feedback_map.get(c.resource_id, [])
            if "already_known" in c_fbs or "not_relevant" in c_fbs:
                continue
            filtered_candidates.append(c)
        candidates = filtered_candidates
        
        if not candidates:
            continue

        # 3. Compute features
        features_list: List[RecommendationFeatures] = []
        for candidate in candidates:
            features = compute_features(
                candidate=candidate,
                target_skill_id=target_skill_id,
                learner_mastery_map=mastery_map,
                learner_preference=learner_preference,
                weekly_learning_hours=weekly_hours,
                resource_quality=quality_map.get(candidate.resource_id),
                graph=graph,
                prereq_strengths=prereq_strengths,
                difficulty_shift=difficulty_shift,
            )
            features_list.append(features)

        # 4. Rank
        if mode == "baseline":
            recommendations = rank_by_similarity_only(candidates, features_list)
        else:
            recommendations = rank_by_hybrid_score(
                candidates, features_list, weights, embeddings
            )

        # 5. Trim to top_k
        recommendations = recommendations[:top_k]

        results.append(RecommendationsResponse(
            learner_id=learner_id,
            target_skill=RecommendationTargetSkill(
                skill_id=cand_response.target_skill.skill_id,
                skill_name=cand_response.target_skill.skill_name,
                priority_v2=cand_response.target_skill.priority_v2,
            ),
            mode=mode,
            recommendations=recommendations,
        ))

    return results


def recommend_resources_for_skills(
    db: Session,
    learner_id: UUID,
    skill_ids: List[UUID],
    top_k: int = 5,
    mode: str = "hybrid",
    planning_context=None,  # type: Optional["PlanningContext"]
) -> Dict[UUID, RecommendationsResponse]:
    """
    Efficiently computes recommendations for multiple skills.
    Performs 1 batched candidate retrieval (Phase 4), then 1 pass of context loading,
    and returns a mapping from skill_id to its RecommendationsResponse.
    """
    if not skill_ids:
        return {}

    # 1. Phase 4 candidate retrieval (Batched)
    candidate_responses_map = retrieve_resources_for_skills_batch(
        db, skill_ids, goal_title=None, top_k=top_k * 3
    )

    # 2. Load learner context once
    profile, mastery_map, prereq_strengths, graph, feedback_map = _load_learner_context(db, learner_id)

    # Determine feedback effects
    too_easy_count = sum(1 for fbs in feedback_map.values() if "too_easy" in fbs)
    too_hard_count = sum(1 for fbs in feedback_map.values() if "too_hard" in fbs)
    difficulty_shift = 0.0
    if too_easy_count > too_hard_count:
        difficulty_shift = 0.2
    elif too_hard_count > too_easy_count:
        difficulty_shift = -0.2

    # Use planning context if provided, else fall back to profile
    if planning_context and planning_context.weekly_learning_hours is not None:
        weekly_hours = float(planning_context.weekly_learning_hours)
    else:
        weekly_hours = float(profile.weekly_learning_hours) if profile and profile.weekly_learning_hours else None

    learner_preference = profile.learning_preference if profile else None

    weights = _get_active_weights()
    results: Dict[UUID, RecommendationsResponse] = {}

    for target_skill_id in skill_ids:
        cand_response = candidate_responses_map.get(target_skill_id)
        if not cand_response or not cand_response.candidates:
            results[target_skill_id] = RecommendationsResponse(
                learner_id=learner_id,
                target_skill=RecommendationTargetSkill(
                    skill_id=target_skill_id,
                    skill_name="Unknown", # Will be patched if possible
                    priority_v2=None
                ) if not cand_response else cand_response.target_skill,
                mode=mode,
                recommendations=[]
            )
            continue

        candidates = cand_response.candidates
        resource_ids = [c.resource_id for c in candidates]

        # Load quality and embeddings for these candidates
        quality_map = _load_resource_quality_map(db, resource_ids)
        embeddings = _load_resource_embeddings(db, resource_ids) if settings.USE_REDUNDANCY else {}

        # Filter out resources the learner explicitly rejected
        filtered_candidates = []
        for c in candidates:
            c_fbs = feedback_map.get(c.resource_id, [])
            if "already_known" in c_fbs or "not_relevant" in c_fbs:
                continue
            filtered_candidates.append(c)
        candidates = filtered_candidates
        
        if not candidates:
            continue

        # 3. Compute features
        features_list: List[RecommendationFeatures] = []
        for candidate in candidates:
            features = compute_features(
                candidate=candidate,
                target_skill_id=target_skill_id,
                learner_mastery_map=mastery_map,
                learner_preference=learner_preference,
                weekly_learning_hours=weekly_hours,
                resource_quality=quality_map.get(candidate.resource_id),
                graph=graph,
                prereq_strengths=prereq_strengths,
                difficulty_shift=difficulty_shift,
            )
            features_list.append(features)

        # 4. Rank
        if mode == "baseline":
            recommendations = rank_by_similarity_only(candidates, features_list)
        else:
            recommendations = rank_by_hybrid_score(
                candidates, features_list, weights, embeddings
            )

        # 5. Trim to top_k
        recommendations = recommendations[:top_k]

        results[target_skill_id] = RecommendationsResponse(
            learner_id=learner_id,
            target_skill=RecommendationTargetSkill(
                skill_id=cand_response.target_skill.skill_id,
                skill_name=cand_response.target_skill.skill_name,
                priority_v2=cand_response.target_skill.priority_v2,
            ),
            mode=mode,
            recommendations=recommendations,
        )

    return results
