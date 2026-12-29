"""
Tests for the Phase 5 Explainable Heuristic Hybrid Ranker.

All tests use mock data — no database or external API required.
"""

import math
import pytest
from uuid import uuid4, UUID
from unittest.mock import patch, MagicMock
from typing import Dict, List, Optional, Tuple

from app.schemas.resource import CandidateResource
from app.schemas.recommendation import RecommendationFeatures
from app.services.recommendation_service import (
    compute_prerequisite_fit,
    compute_difficulty_fit,
    compute_time_fit,
    compute_quality,
    compute_preference_fit,
    compute_features,
    compute_hybrid_score,
    generate_reasons,
    apply_redundancy,
    rank_by_similarity_only,
    rank_by_hybrid_score,
    _get_active_weights,
    _cosine_similarity_vectors,
    RecommendedResource,
)
from app.graph.skill_graph import SkillGraph


# ── Helpers ───────────────────────────────────────────────────

def _make_candidate(
    resource_id: Optional[UUID] = None,
    title: str = "Test Resource",
    resource_type: str = "course",
    provider: str = "TestProvider",
    similarity: float = 0.80,
    skill_coverage: float = 0.85,
    difficulty: Optional[float] = 0.5,
    estimated_hours: Optional[float] = 20.0,
    matched_skill: str = "Statistics",
) -> CandidateResource:
    return CandidateResource(
        resource_id=resource_id or uuid4(),
        title=title,
        resource_type=resource_type,
        provider=provider,
        url="https://example.com",
        estimated_hours=estimated_hours,
        difficulty=difficulty,
        matched_skill=matched_skill,
        skill_coverage=skill_coverage,
        similarity=similarity,
    )


def _make_graph_with_prereqs() -> Tuple[SkillGraph, UUID, UUID, UUID]:
    """A -> B -> C  (A is prereq of B, B is prereq of C)."""
    graph = SkillGraph()
    a, b, c = uuid4(), uuid4(), uuid4()
    graph.add_edge(a, b)
    graph.add_edge(b, c)
    return graph, a, b, c


# ── Test: prerequisite_fit (continuous, strength-weighted) ────

class TestPrerequisiteFit:

    def test_no_prerequisites_returns_1(self):
        graph = SkillGraph()
        skill = uuid4()
        result = compute_prerequisite_fit(graph, skill, {}, {})
        assert result == 1.0

    def test_all_prereqs_mastered(self):
        graph, a, b, c = _make_graph_with_prereqs()
        mastery = {a: 0.9, b: 0.8}
        strengths = {(a, b): 0.7, (b, c): 0.9}
        result = compute_prerequisite_fit(graph, c, mastery, strengths)
        # Prereqs of C are {A, B}
        # weighted = (0.9 * strength_a + 0.8 * strength_b) / (strength_a + strength_b)
        assert 0.0 < result <= 1.0
        assert result > 0.7  # High mastery → high fit

    def test_no_mastery_returns_low(self):
        graph, a, b, c = _make_graph_with_prereqs()
        mastery = {}  # Unassessed = 0.0
        strengths = {(a, b): 0.7, (b, c): 0.9}
        result = compute_prerequisite_fit(graph, c, mastery, strengths)
        assert result == 0.0

    def test_partial_mastery_is_continuous(self):
        graph, a, b, c = _make_graph_with_prereqs()
        # Partial mastery
        mastery_low = {a: 0.2, b: 0.1}
        mastery_high = {a: 0.7, b: 0.6}
        strengths = {(a, b): 0.8, (b, c): 0.9}
        low = compute_prerequisite_fit(graph, c, mastery_low, strengths)
        high = compute_prerequisite_fit(graph, c, mastery_high, strengths)
        assert low < high  # Higher mastery → higher fit
        assert 0.0 < low < high <= 1.0

    def test_strength_weighting(self):
        """Stronger prerequisites have more influence on readiness."""
        graph = SkillGraph()
        a, b, target = uuid4(), uuid4(), uuid4()
        graph.add_edge(a, target)
        graph.add_edge(b, target)

        mastery = {a: 0.9, b: 0.1}  # High in A, low in B

        # Case 1: A is strong prereq, B is weak
        strengths_a_strong = {(a, target): 0.9, (b, target): 0.1}
        fit_a_strong = compute_prerequisite_fit(graph, target, mastery, strengths_a_strong)

        # Case 2: B is strong prereq, A is weak
        strengths_b_strong = {(a, target): 0.1, (b, target): 0.9}
        fit_b_strong = compute_prerequisite_fit(graph, target, mastery, strengths_b_strong)

        # When the mastered skill (A) has strong weight, fit should be higher
        assert fit_a_strong > fit_b_strong


# ── Test: difficulty_fit ──────────────────────────────────────

class TestDifficultyFit:

    def test_perfect_match(self):
        """Resource difficulty == mastery + 0.1 → score ≈ 1.0."""
        result = compute_difficulty_fit(0.5, 0.4)
        assert result == pytest.approx(1.0, abs=0.01)

    def test_too_easy(self):
        """Resource much easier than learner → lower score."""
        result = compute_difficulty_fit(0.1, 0.7)
        assert result < 0.5

    def test_too_hard(self):
        """Resource much harder than learner → lower score."""
        result = compute_difficulty_fit(0.9, 0.2)
        assert result < 0.3

    def test_none_difficulty_returns_neutral(self):
        result = compute_difficulty_fit(None, 0.5)
        assert result == 0.5

    def test_unassessed_learner_defaults_beginner(self):
        """Mastery 0.0 → ideal = 0.1."""
        result = compute_difficulty_fit(0.1, 0.0)
        assert result == pytest.approx(1.0, abs=0.01)

    def test_gaussian_decay_is_smooth(self):
        """Score decreases smoothly with distance."""
        scores = [compute_difficulty_fit(d, 0.4) for d in [0.5, 0.6, 0.7, 0.8, 0.9]]
        for i in range(len(scores) - 1):
            assert scores[i] >= scores[i + 1]

    def test_range_bounded_0_1(self):
        for d in [0.0, 0.1, 0.5, 0.9, 1.0]:
            for m in [0.0, 0.1, 0.5, 0.9, 1.0]:
                score = compute_difficulty_fit(d, m)
                assert 0.0 <= score <= 1.0


# ── Test: time_fit ────────────────────────────────────────────

class TestTimeFit:

    def test_short_resource_high_fit(self):
        """4 hours / 8 hours/week → ~0.5 weeks → high fit."""
        result = compute_time_fit(4.0, 8.0)
        assert result > 0.9

    def test_long_resource_low_fit(self):
        """60 hours / 4 hours/week → 15 weeks → low fit."""
        result = compute_time_fit(60.0, 4.0)
        assert result < 0.1

    def test_moderate_resource(self):
        """20 hours / 8 hours/week → 2.5 weeks → moderate fit."""
        result = compute_time_fit(20.0, 8.0)
        assert 0.4 < result < 0.8

    def test_none_hours_returns_neutral(self):
        assert compute_time_fit(None, 8.0) == 0.5
        assert compute_time_fit(20.0, None) == 0.5
        assert compute_time_fit(None, None) == 0.5

    def test_zero_weekly_hours_returns_neutral(self):
        assert compute_time_fit(20.0, 0.0) == 0.5

    def test_range_bounded_0_1(self):
        for hours in [1, 10, 50, 100, 500]:
            for weekly in [1, 4, 8, 20]:
                score = compute_time_fit(float(hours), float(weekly))
                assert 0.0 < score <= 1.0


# ── Test: quality ─────────────────────────────────────────────

class TestQuality:

    def test_present_quality(self):
        assert compute_quality(0.88) == 0.88

    def test_none_quality_returns_neutral(self):
        assert compute_quality(None) == 0.5


# ── Test: preference_fit ──────────────────────────────────────

class TestPreferenceFit:

    def test_match(self):
        assert compute_preference_fit("course", "course") == 1.0

    def test_mismatch(self):
        assert compute_preference_fit("course", "video") == 0.3

    def test_no_preference_neutral(self):
        assert compute_preference_fit(None, "course") == 0.5
        assert compute_preference_fit("", "course") == 0.5

    def test_case_insensitive(self):
        assert compute_preference_fit("Course", "course") == 1.0


# ── Test: weight normalization & ablation ─────────────────────

class TestWeights:

    def test_all_enabled_sum_to_1(self):
        with patch("app.services.recommendation_service.settings") as mock:
            mock.W_SEMANTIC = 0.15
            mock.W_COVERAGE = 0.25
            mock.W_PREREQ = 0.20
            mock.W_DIFFICULTY = 0.15
            mock.W_TIME = 0.10
            mock.W_QUALITY = 0.10
            mock.W_PREFERENCE = 0.05
            mock.USE_SEMANTIC = True
            mock.USE_COVERAGE = True
            mock.USE_PREREQ = True
            mock.USE_DIFFICULTY = True
            mock.USE_TIME = True
            mock.USE_QUALITY = True
            mock.USE_PREFERENCE = True
            weights = _get_active_weights()
            assert sum(weights.values()) == pytest.approx(1.0)

    def test_disabled_factor_redistributes(self):
        with patch("app.services.recommendation_service.settings") as mock:
            mock.W_SEMANTIC = 0.15
            mock.W_COVERAGE = 0.25
            mock.W_PREREQ = 0.20
            mock.W_DIFFICULTY = 0.15
            mock.W_TIME = 0.10
            mock.W_QUALITY = 0.10
            mock.W_PREFERENCE = 0.05
            mock.USE_SEMANTIC = True
            mock.USE_COVERAGE = True
            mock.USE_PREREQ = True
            mock.USE_DIFFICULTY = True
            mock.USE_TIME = True
            mock.USE_QUALITY = True
            mock.USE_PREFERENCE = False  # Disabled
            weights = _get_active_weights()
            assert "preference_fit" not in weights
            assert sum(weights.values()) == pytest.approx(1.0)

    def test_disabled_factor_increases_others(self):
        with patch("app.services.recommendation_service.settings") as mock:
            mock.W_SEMANTIC = 0.15
            mock.W_COVERAGE = 0.25
            mock.W_PREREQ = 0.20
            mock.W_DIFFICULTY = 0.15
            mock.W_TIME = 0.10
            mock.W_QUALITY = 0.10
            mock.W_PREFERENCE = 0.05
            mock.USE_SEMANTIC = True
            mock.USE_COVERAGE = True
            mock.USE_PREREQ = True
            mock.USE_DIFFICULTY = True
            mock.USE_TIME = True
            mock.USE_QUALITY = True
            mock.USE_PREFERENCE = False
            weights = _get_active_weights()
            # Coverage should be > 0.25 after redistribution
            assert weights["skill_coverage"] > 0.25


# ── Test: hybrid scoring ─────────────────────────────────────

class TestHybridScoring:

    def test_score_is_weighted_sum(self):
        features = RecommendationFeatures(
            semantic_similarity=0.8,
            skill_coverage=0.9,
            prerequisite_fit=0.7,
            difficulty_fit=0.6,
            time_fit=0.5,
            quality=0.88,
            preference_fit=1.0,
        )
        weights = {
            "semantic_similarity": 0.15,
            "skill_coverage": 0.25,
            "prerequisite_fit": 0.20,
            "difficulty_fit": 0.15,
            "time_fit": 0.10,
            "quality": 0.10,
            "preference_fit": 0.05,
        }
        expected = (
            0.15 * 0.8
            + 0.25 * 0.9
            + 0.20 * 0.7
            + 0.15 * 0.6
            + 0.10 * 0.5
            + 0.10 * 0.88
            + 0.05 * 1.0
        )
        result = compute_hybrid_score(features, weights)
        assert result == pytest.approx(expected)

    def test_score_bounded(self):
        """All features at 1.0, weights sum to 1.0 → score = 1.0."""
        features = RecommendationFeatures(
            semantic_similarity=1.0,
            skill_coverage=1.0,
            prerequisite_fit=1.0,
            difficulty_fit=1.0,
            time_fit=1.0,
            quality=1.0,
            preference_fit=1.0,
        )
        weights = {
            "semantic_similarity": 0.15,
            "skill_coverage": 0.25,
            "prerequisite_fit": 0.20,
            "difficulty_fit": 0.15,
            "time_fit": 0.10,
            "quality": 0.10,
            "preference_fit": 0.05,
        }
        assert compute_hybrid_score(features, weights) == pytest.approx(1.0)


# ── Test: baseline vs hybrid ordering ─────────────────────────

class TestBaselineVsHybrid:

    def test_baseline_ranks_by_similarity(self):
        c1 = _make_candidate(similarity=0.9, skill_coverage=0.3)
        c2 = _make_candidate(similarity=0.7, skill_coverage=0.95)
        features = [
            RecommendationFeatures(
                semantic_similarity=0.9, skill_coverage=0.3,
                prerequisite_fit=1.0, difficulty_fit=0.5,
                time_fit=0.5, quality=0.5, preference_fit=0.5,
            ),
            RecommendationFeatures(
                semantic_similarity=0.7, skill_coverage=0.95,
                prerequisite_fit=1.0, difficulty_fit=0.5,
                time_fit=0.5, quality=0.5, preference_fit=0.5,
            ),
        ]
        ranked = rank_by_similarity_only([c1, c2], features)
        assert ranked[0].similarity == 0.9  # Higher similarity first
        assert ranked[1].similarity == 0.7

    def test_hybrid_can_reorder_vs_baseline(self):
        """A resource with lower similarity but higher coverage can win in hybrid."""
        c1 = _make_candidate(similarity=0.9, skill_coverage=0.3, difficulty=0.5)
        c2 = _make_candidate(similarity=0.7, skill_coverage=0.95, difficulty=0.5)
        features = [
            RecommendationFeatures(
                semantic_similarity=0.9, skill_coverage=0.3,
                prerequisite_fit=1.0, difficulty_fit=0.9,
                time_fit=0.8, quality=0.8, preference_fit=0.5,
            ),
            RecommendationFeatures(
                semantic_similarity=0.7, skill_coverage=0.95,
                prerequisite_fit=1.0, difficulty_fit=0.9,
                time_fit=0.8, quality=0.8, preference_fit=0.5,
            ),
        ]
        weights = {
            "semantic_similarity": 0.15,
            "skill_coverage": 0.25,
            "prerequisite_fit": 0.20,
            "difficulty_fit": 0.15,
            "time_fit": 0.10,
            "quality": 0.10,
            "preference_fit": 0.05,
        }
        ranked = rank_by_hybrid_score([c1, c2], features, weights)
        # c2 (coverage=0.95) should beat c1 (coverage=0.3) in hybrid mode
        # even though c1 has higher similarity
        assert ranked[0].skill_coverage == 0.95


# ── Test: redundancy ──────────────────────────────────────────

class TestRedundancy:

    def test_first_item_never_penalized(self):
        rec = RecommendedResource(
            resource_id=uuid4(), title="A", resource_type="course",
            matched_skill="S", skill_coverage=0.9, similarity=0.8,
            score=0.85,
            features=RecommendationFeatures(
                semantic_similarity=0.8, skill_coverage=0.9,
                prerequisite_fit=1.0, difficulty_fit=0.8,
                time_fit=0.8, quality=0.8, preference_fit=0.5,
            ),
            reasons=[],
        )
        emb = [1.0] * 10
        result = apply_redundancy([(rec, emb)], threshold=0.90, penalty_factor=0.25)
        assert len(result) == 1
        assert result[0].score == 0.85  # Unchanged

    def test_similar_items_get_penalized(self):
        rec1 = RecommendedResource(
            resource_id=uuid4(), title="A", resource_type="course",
            matched_skill="S", skill_coverage=0.9, similarity=0.8,
            score=0.90,
            features=RecommendationFeatures(
                semantic_similarity=0.8, skill_coverage=0.9,
                prerequisite_fit=1.0, difficulty_fit=0.8,
                time_fit=0.8, quality=0.8, preference_fit=0.5,
            ),
            reasons=[],
        )
        rec2 = RecommendedResource(
            resource_id=uuid4(), title="B", resource_type="course",
            matched_skill="S", skill_coverage=0.85, similarity=0.75,
            score=0.88,
            features=RecommendationFeatures(
                semantic_similarity=0.75, skill_coverage=0.85,
                prerequisite_fit=1.0, difficulty_fit=0.8,
                time_fit=0.8, quality=0.8, preference_fit=0.5,
            ),
            reasons=[],
        )
        # Nearly identical embeddings → high overlap
        emb1 = [1.0, 0.0, 0.0, 0.0, 0.0]
        emb2 = [0.99, 0.01, 0.0, 0.0, 0.0]  # cosine sim ≈ 0.9999

        result = apply_redundancy(
            [(rec1, emb1), (rec2, emb2)],
            threshold=0.90,
            penalty_factor=0.25,
        )
        assert len(result) == 2
        # rec2 should be penalised (lower score than original 0.88)
        penalised_item = [r for r in result if r.title == "B"][0]
        assert penalised_item.score < 0.88
        assert penalised_item.features.redundancy_penalty > 0.0

    def test_dissimilar_items_not_penalized(self):
        rec1 = RecommendedResource(
            resource_id=uuid4(), title="A", resource_type="course",
            matched_skill="S", skill_coverage=0.9, similarity=0.8,
            score=0.90,
            features=RecommendationFeatures(
                semantic_similarity=0.8, skill_coverage=0.9,
                prerequisite_fit=1.0, difficulty_fit=0.8,
                time_fit=0.8, quality=0.8, preference_fit=0.5,
            ),
            reasons=[],
        )
        rec2 = RecommendedResource(
            resource_id=uuid4(), title="B", resource_type="tutorial",
            matched_skill="S", skill_coverage=0.85, similarity=0.75,
            score=0.88,
            features=RecommendationFeatures(
                semantic_similarity=0.75, skill_coverage=0.85,
                prerequisite_fit=1.0, difficulty_fit=0.8,
                time_fit=0.8, quality=0.8, preference_fit=0.5,
            ),
            reasons=[],
        )
        # Orthogonal embeddings → zero overlap
        emb1 = [1.0, 0.0, 0.0, 0.0, 0.0]
        emb2 = [0.0, 1.0, 0.0, 0.0, 0.0]

        result = apply_redundancy(
            [(rec1, emb1), (rec2, emb2)],
            threshold=0.90,
            penalty_factor=0.25,
        )
        unpenalised = [r for r in result if r.title == "B"][0]
        assert unpenalised.score == 0.88  # Unchanged
        assert unpenalised.features.redundancy_penalty == 0.0


# ── Test: explanation generation ──────────────────────────────

class TestExplanations:

    def test_high_coverage_produces_reason(self):
        features = RecommendationFeatures(
            semantic_similarity=0.5, skill_coverage=0.9,
            prerequisite_fit=1.0, difficulty_fit=0.5,
            time_fit=0.5, quality=0.5, preference_fit=0.5,
        )
        candidate = _make_candidate(matched_skill="Statistics")
        reasons = generate_reasons(features, candidate)
        assert any(r.factor == "skill_coverage" for r in reasons)
        assert any("90%" in r.message for r in reasons)

    def test_low_prereq_produces_concern(self):
        features = RecommendationFeatures(
            semantic_similarity=0.5, skill_coverage=0.5,
            prerequisite_fit=0.2, difficulty_fit=0.5,
            time_fit=0.5, quality=0.5, preference_fit=0.5,
        )
        candidate = _make_candidate()
        reasons = generate_reasons(features, candidate)
        assert any(r.factor == "prerequisite_fit" for r in reasons)
        assert any("prerequisite" in r.message.lower() for r in reasons)

    def test_generic_reason_when_nothing_notable(self):
        features = RecommendationFeatures(
            semantic_similarity=0.5, skill_coverage=0.5,
            prerequisite_fit=0.5, difficulty_fit=0.5,
            time_fit=0.5, quality=0.5, preference_fit=0.5,
        )
        candidate = _make_candidate()
        reasons = generate_reasons(features, candidate)
        assert len(reasons) >= 1

    def test_reasons_include_values(self):
        features = RecommendationFeatures(
            semantic_similarity=0.85, skill_coverage=0.9,
            prerequisite_fit=1.0, difficulty_fit=0.8,
            time_fit=0.8, quality=0.9, preference_fit=1.0,
        )
        candidate = _make_candidate()
        reasons = generate_reasons(features, candidate)
        for r in reasons:
            assert isinstance(r.value, float)
            assert isinstance(r.message, str)
            assert len(r.factor) > 0


# ── Test: cold start / missing data ──────────────────────────

class TestColdStart:

    def test_all_neutral_features(self):
        """Learner with no optional data — all features return neutral 0.5."""
        candidate = _make_candidate(difficulty=None, estimated_hours=None)
        graph = SkillGraph()
        target_skill = uuid4()

        features = compute_features(
            candidate=candidate,
            target_skill_id=target_skill,
            learner_mastery_map={},
            learner_preference=None,
            weekly_learning_hours=None,
            resource_quality=None,
            graph=graph,
            prereq_strengths={},
        )
        assert features.difficulty_fit == 0.5
        assert features.time_fit == 0.5
        assert features.quality == 0.5
        assert features.preference_fit == 0.5
        assert features.prerequisite_fit == 1.0  # No prereqs → 1.0

    def test_missing_quality_does_not_penalize(self):
        """Missing quality → 0.5 (neutral), not 0.0."""
        assert compute_quality(None) == 0.5


# ── Test: stable ranking ──────────────────────────────────────

class TestStableRanking:

    def test_deterministic_ordering(self):
        """Same inputs → same output order every time."""
        candidates = [
            _make_candidate(resource_id=uuid4(), similarity=0.8, skill_coverage=0.9),
            _make_candidate(resource_id=uuid4(), similarity=0.7, skill_coverage=0.6),
            _make_candidate(resource_id=uuid4(), similarity=0.9, skill_coverage=0.4),
        ]
        features_list = [
            RecommendationFeatures(
                semantic_similarity=c.similarity, skill_coverage=c.skill_coverage,
                prerequisite_fit=1.0, difficulty_fit=0.5,
                time_fit=0.5, quality=0.5, preference_fit=0.5,
            )
            for c in candidates
        ]
        weights = {
            "semantic_similarity": 0.15, "skill_coverage": 0.25,
            "prerequisite_fit": 0.20, "difficulty_fit": 0.15,
            "time_fit": 0.10, "quality": 0.10, "preference_fit": 0.05,
        }
        order1 = [r.resource_id for r in rank_by_hybrid_score(candidates, features_list, weights)]
        order2 = [r.resource_id for r in rank_by_hybrid_score(candidates, features_list, weights)]
        assert order1 == order2


# ── Test: cosine similarity helper ────────────────────────────

class TestCosineSimilarity:

    def test_identical_vectors(self):
        v = [1.0, 0.0, 0.0]
        assert _cosine_similarity_vectors(v, v) == pytest.approx(1.0)

    def test_orthogonal_vectors(self):
        a = [1.0, 0.0, 0.0]
        b = [0.0, 1.0, 0.0]
        assert _cosine_similarity_vectors(a, b) == pytest.approx(0.0)

    def test_zero_vector(self):
        a = [0.0, 0.0, 0.0]
        b = [1.0, 0.0, 0.0]
        assert _cosine_similarity_vectors(a, b) == 0.0
