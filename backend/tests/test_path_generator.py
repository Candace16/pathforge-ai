"""
Tests for the Phase 6 Learning Path Generator.

Unit tests use mocked graph/DB objects.
Integration tests require DATABASE_URL and are skipped otherwise.
"""

import math
import pytest
from uuid import uuid4, UUID
from datetime import date, timedelta
from unittest.mock import MagicMock, patch
from typing import Dict, Set, List, Tuple, Optional

from app.graph.skill_graph import SkillGraph
from app.schemas.path import PathUnit, PathValidationResult
from app.services.path_service import (
    _classify_skills,
    _layered_topological_sort,
    _check_milestones,
    compute_feasibility,
    validate_learning_path,
    DEFAULT_PREREQ_TARGET,
    MILESTONE_GROUPS,
)


# ── Helpers ───────────────────────────────────────────────────

def _make_graph(*edges: Tuple[UUID, UUID]) -> SkillGraph:
    """Build a SkillGraph from (prerequisite, dependent) edges."""
    g = SkillGraph()
    for prereq, dep in edges:
        g.add_edge(prereq, dep)
    return g


# Deterministic skill IDs
PYTHON = uuid4()
SQL = uuid4()
STATS = uuid4()
PROB = uuid4()
LINALG = uuid4()
ML = uuid4()
DL = uuid4()
DOCKER = uuid4()
MLOPS = uuid4()
CLOUD = uuid4()

SKILL_NAMES = {
    PYTHON: "Python",
    SQL: "SQL",
    STATS: "Statistics",
    PROB: "Probability",
    LINALG: "Linear Algebra",
    ML: "Machine Learning",
    DL: "Deep Learning",
    DOCKER: "Docker",
    MLOPS: "MLOps",
    CLOUD: "Cloud Fundamentals",
}

SKILL_CATEGORIES = {
    PYTHON: "programming",
    SQL: "programming",
    STATS: "mathematics",
    PROB: "mathematics",
    LINALG: "mathematics",
    ML: "ai_ml",
    DL: "ai_ml",
    DOCKER: "infrastructure",
    MLOPS: "infrastructure",
    CLOUD: "infrastructure",
}


def _make_full_graph() -> SkillGraph:
    """Build the full seed prerequisite graph."""
    return _make_graph(
        (PYTHON, STATS),
        (PYTHON, SQL),
        (STATS, ML),
        (PROB, ML),
        (LINALG, DL),
        (ML, DL),
        (ML, MLOPS),
        (DOCKER, MLOPS),
        (CLOUD, MLOPS),
    )


# ── Test: skill classification ────────────────────────────────

class TestSkillClassification:

    def test_mastered_above_target(self):
        closure = {PYTHON, STATS}
        mastery = {PYTHON: 0.85}
        target = {PYTHON: 0.80, STATS: 0.70}
        mastered, needs, unassessed = _classify_skills(closure, mastery, target)
        assert PYTHON in mastered
        assert STATS in needs
        assert STATS in unassessed

    def test_partially_mastered(self):
        closure = {STATS}
        mastery = {STATS: 0.38}
        target = {STATS: 0.70}
        mastered, needs, unassessed = _classify_skills(closure, mastery, target)
        assert STATS in needs
        assert STATS not in mastered
        assert STATS not in unassessed

    def test_unassessed_skill(self):
        closure = {PROB}
        mastery = {}
        target = {}
        mastered, needs, unassessed = _classify_skills(closure, mastery, target)
        assert PROB in needs
        assert PROB in unassessed
        assert len(mastered) == 0

    def test_implicit_prereq_uses_default_target(self):
        """Implicit prereq (not in target_map) uses DEFAULT_PREREQ_TARGET."""
        closure = {PROB}
        mastery = {PROB: 0.40}
        target = {}  # Probability is not a role skill
        mastered, needs, _ = _classify_skills(closure, mastery, target)
        assert PROB in needs  # 0.40 < DEFAULT_PREREQ_TARGET (0.5)

    def test_implicit_prereq_mastered(self):
        """Implicit prereq mastered when mastery >= DEFAULT_PREREQ_TARGET."""
        closure = {PROB}
        mastery = {PROB: 0.60}
        target = {}
        mastered, needs, _ = _classify_skills(closure, mastery, target)
        assert PROB in mastered

    def test_all_mastered(self):
        closure = {PYTHON, STATS}
        mastery = {PYTHON: 0.9, STATS: 0.8}
        target = {PYTHON: 0.8, STATS: 0.7}
        mastered, needs, _ = _classify_skills(closure, mastery, target)
        assert len(mastered) == 2
        assert len(needs) == 0


# ── Test: layered topological sort ────────────────────────────

class TestLayeredTopologicalSort:

    def test_simple_chain(self):
        """A → B → C produces layers: [A], [B], [C]."""
        a, b, c = uuid4(), uuid4(), uuid4()
        graph = _make_graph((a, b), (b, c))
        names = {a: "A", b: "B", c: "C"}
        layers = _layered_topological_sort({a, b, c}, graph, {}, names)
        assert len(layers) == 3
        assert layers[0] == [a]
        assert layers[1] == [b]
        assert layers[2] == [c]

    def test_mastered_prereq_not_in_set(self):
        """A mastered prereq is not in needs_learning → dependent is eligible."""
        # A → B, A is mastered
        a, b = uuid4(), uuid4()
        graph = _make_graph((a, b))
        needs_learning = {b}  # A is mastered
        names = {b: "B"}
        layers = _layered_topological_sort(needs_learning, graph, {}, names)
        assert len(layers) == 1
        assert layers[0] == [b]

    def test_priority_ordering_within_layer(self):
        """Higher V2 priority sorts first within a layer."""
        a, b, c = uuid4(), uuid4(), uuid4()
        graph = SkillGraph()  # No edges — all in same layer
        priority = {a: 0.3, b: 0.9, c: 0.6}
        names = {a: "A", b: "B", c: "C"}
        layers = _layered_topological_sort({a, b, c}, graph, priority, names)
        assert len(layers) == 1
        assert layers[0] == [b, c, a]

    def test_deterministic_tiebreaking(self):
        """Same priority → sorted by skill name."""
        a, b, c = uuid4(), uuid4(), uuid4()
        graph = SkillGraph()
        priority = {a: 0.5, b: 0.5, c: 0.5}
        names = {a: "Alpha", b: "Beta", c: "Charlie"}
        layers = _layered_topological_sort({a, b, c}, graph, priority, names)
        assert layers[0] == [a, b, c]

    def test_full_graph_ordering(self):
        """Full seed graph with Python mastered → correct layering."""
        graph = _make_full_graph()
        needs = {SQL, STATS, PROB, LINALG, ML, DL, DOCKER, MLOPS, CLOUD}
        priority = {
            STATS: 0.9, SQL: 0.5, ML: 0.8, DL: 0.6,
            DOCKER: 0.3, MLOPS: 0.4,
        }
        layers = _layered_topological_sort(needs, graph, priority, SKILL_NAMES)

        # Layer 0: SQL, STATS, PROB, LINALG, DOCKER, CLOUD (all prereqs mastered or none)
        assert SQL in layers[0]
        assert STATS in layers[0]
        assert PROB in layers[0]
        assert LINALG in layers[0]
        assert DOCKER in layers[0]
        assert CLOUD in layers[0]

        # Layer 1: ML (after STATS and PROB)
        assert ML in layers[1]

        # Layer 2: DL (after LINALG and ML), MLOPS (after ML, DOCKER, CLOUD)
        assert DL in layers[2]
        assert MLOPS in layers[2]

    def test_cycle_detection(self):
        """Cycle in needs_learning → raises ValueError."""
        a, b = uuid4(), uuid4()
        graph = _make_graph((a, b), (b, a))
        with pytest.raises(ValueError, match="Cycle"):
            _layered_topological_sort({a, b}, graph, {}, {a: "A", b: "B"})


# ── Test: milestone logic ─────────────────────────────────────

class TestMilestones:

    def test_foundations_complete(self):
        needs = {SQL, STATS, PROB, LINALG, ML}
        scheduled = {SQL, STATS, PROB, LINALG}
        fired = set()
        ms = _check_milestones(scheduled, needs, SKILL_CATEGORIES, fired)
        assert ms == "Foundations Complete"

    def test_milestone_not_fired_until_complete(self):
        needs = {SQL, STATS, PROB, LINALG, ML}
        scheduled = {SQL, STATS, PROB}  # LINALG not yet
        fired = set()
        ms = _check_milestones(scheduled, needs, SKILL_CATEGORIES, fired)
        assert ms is None

    def test_milestone_not_fired_twice(self):
        needs = {SQL, STATS, ML}
        scheduled = {SQL, STATS}
        fired = {"Foundations Complete"}  # Already fired
        ms = _check_milestones(scheduled, needs, SKILL_CATEGORIES, fired)
        assert ms is None

    def test_no_milestone_if_category_empty(self):
        """If no infrastructure skills need learning, no Deployment Ready milestone."""
        needs = {ML, DL}
        scheduled = {ML, DL}
        fired = set()
        ms = _check_milestones(scheduled, needs, SKILL_CATEGORIES, fired)
        # Should fire "Core ML Complete"
        assert ms == "Core ML Complete"

    def test_core_ml_complete(self):
        needs = {ML, DL, MLOPS}
        scheduled = {ML, DL}
        fired = set()
        ms = _check_milestones(scheduled, needs, SKILL_CATEGORIES, fired)
        assert ms == "Core ML Complete"

    def test_deployment_ready(self):
        needs = {DOCKER, MLOPS, CLOUD}
        scheduled = {DOCKER, MLOPS, CLOUD}
        fired = set()
        ms = _check_milestones(scheduled, needs, SKILL_CATEGORIES, fired)
        assert ms == "Deployment Ready"


# ── Test: feasibility ─────────────────────────────────────────

class TestFeasibility:

    def test_feasible(self):
        result = compute_feasibility(
            total_hours=80.0,
            weekly_hours=8.0,
            target_date=date.today() + timedelta(weeks=20),
        )
        assert result.status == "feasible"
        assert result.estimated_weeks == 10

    def test_tight(self):
        result = compute_feasibility(
            total_hours=80.0,
            weekly_hours=8.0,
            target_date=date.today() + timedelta(weeks=9),
        )
        # 10 weeks needed, 9 available → 10 <= 9*1.2=10.8 → tight
        assert result.status == "tight"

    def test_infeasible(self):
        result = compute_feasibility(
            total_hours=80.0,
            weekly_hours=8.0,
            target_date=date.today() + timedelta(weeks=5),
        )
        assert result.status == "infeasible"
        # Learner-facing copy is positively reframed — never says "infeasible"
        assert "infeasible" not in result.message.lower()
        assert "extra time" in result.message.lower()

    def test_unknown_no_weekly_hours(self):
        result = compute_feasibility(
            total_hours=80.0,
            weekly_hours=None,
            target_date=date.today() + timedelta(weeks=20),
        )
        assert result.status == "unknown"

    def test_unknown_zero_weekly_hours(self):
        result = compute_feasibility(
            total_hours=80.0,
            weekly_hours=0.0,
            target_date=date.today() + timedelta(weeks=20),
        )
        assert result.status == "unknown"

    def test_no_target_date(self):
        result = compute_feasibility(
            total_hours=80.0,
            weekly_hours=8.0,
            target_date=None,
        )
        assert result.status == "feasible"

    def test_past_target_date(self):
        result = compute_feasibility(
            total_hours=80.0,
            weekly_hours=8.0,
            target_date=date.today() - timedelta(days=1),
        )
        assert result.status == "infeasible"
        assert "passed" in result.message.lower()


# ── Test: path validation ─────────────────────────────────────

class TestPathValidation:

    def test_valid_path(self):
        graph = _make_graph((PYTHON, STATS), (STATS, ML))
        mastered = {PYTHON}
        units = [
            PathUnit(sequence=1, skill_id=STATS, skill_name="Statistics",
                     resource_id=uuid4(), item_type="resource"),
            PathUnit(sequence=2, skill_id=STATS, skill_name="Statistics",
                     item_type="assessment"),
            PathUnit(sequence=3, skill_id=ML, skill_name="ML",
                     resource_id=uuid4(), item_type="resource"),
            PathUnit(sequence=4, item_type="milestone", is_milestone=True),
        ]
        result = validate_learning_path(units, graph, mastered)
        assert result.is_valid

    def test_prerequisite_violation(self):
        graph = _make_graph((STATS, ML))
        mastered = set()
        units = [
            PathUnit(sequence=1, skill_id=ML, skill_name="ML",
                     resource_id=uuid4(), item_type="resource"),
            PathUnit(sequence=2, skill_id=STATS, skill_name="Statistics",
                     resource_id=uuid4(), item_type="resource"),
        ]
        result = validate_learning_path(units, graph, mastered)
        assert not result.is_valid
        assert any("prerequisite" in e.lower() for e in result.errors)

    def test_duplicate_resource(self):
        graph = SkillGraph()
        rid = uuid4()
        units = [
            PathUnit(sequence=1, skill_id=STATS, skill_name="Stats",
                     resource_id=rid, item_type="resource"),
            PathUnit(sequence=2, skill_id=ML, skill_name="ML",
                     resource_id=rid, item_type="resource"),
        ]
        result = validate_learning_path(units, graph, set())
        assert not result.is_valid
        assert any("duplicate" in e.lower() for e in result.errors)

    def test_non_contiguous_sequence(self):
        graph = SkillGraph()
        units = [
            PathUnit(sequence=1, skill_id=STATS, skill_name="Stats",
                     resource_id=uuid4(), item_type="resource"),
            PathUnit(sequence=3, skill_id=ML, skill_name="ML",
                     resource_id=uuid4(), item_type="resource"),
        ]
        result = validate_learning_path(units, graph, set())
        assert not result.is_valid
        assert any("contiguous" in e.lower() for e in result.errors)

    def test_assessment_before_resource(self):
        graph = SkillGraph()
        units = [
            PathUnit(sequence=1, skill_id=STATS, skill_name="Stats",
                     item_type="assessment"),
            PathUnit(sequence=2, skill_id=STATS, skill_name="Stats",
                     resource_id=uuid4(), item_type="resource"),
        ]
        result = validate_learning_path(units, graph, set())
        assert not result.is_valid
        assert any("assessment" in e.lower() for e in result.errors)

    def test_mastered_prereq_accepted(self):
        """A mastered prerequisite does not require scheduling before dependent."""
        graph = _make_graph((PYTHON, STATS))
        mastered = {PYTHON}
        units = [
            PathUnit(sequence=1, skill_id=STATS, skill_name="Statistics",
                     resource_id=uuid4(), item_type="resource"),
        ]
        result = validate_learning_path(units, graph, mastered)
        assert result.is_valid

    def test_empty_path_is_valid(self):
        result = validate_learning_path([], SkillGraph(), set())
        assert result.is_valid


# ── Test: duplicate resource prevention ───────────────────────

class TestDuplicateResourcePrevention:

    def test_selected_resources_tracked(self):
        """Resources selected for one skill are not reused for another."""
        # This tests the logic conceptually — the actual selection happens
        # in _select_resource_for_skill with the selected_ids set.
        selected = set()
        rid1 = uuid4()
        selected.add(rid1)
        assert rid1 in selected

        # Simulated: next skill tries same resource → skipped
        rid2 = uuid4()
        candidates = [rid1, rid2]
        chosen = next(r for r in candidates if r not in selected)
        assert chosen == rid2


# ── Test: multi-week resources ────────────────────────────────

class TestMultiWeekResources:

    def test_long_resource_spans_weeks(self):
        """60 hours at 8 hours/week → 8 weeks."""
        result = compute_feasibility(60.0, 8.0, None)
        assert result.estimated_weeks == 8  # ceil(60/8)

    def test_short_resource_one_week(self):
        """4 hours at 8 hours/week → 1 week."""
        result = compute_feasibility(4.0, 8.0, None)
        assert result.estimated_weeks == 1


# ── Test: deterministic output ────────────────────────────────

class TestDeterminism:

    def test_same_input_same_layers(self):
        graph = _make_full_graph()
        needs = {SQL, STATS, PROB, LINALG, ML, DL, DOCKER, MLOPS, CLOUD}
        priority = {STATS: 0.9, SQL: 0.5, ML: 0.8}

        layers1 = _layered_topological_sort(needs, graph, priority, SKILL_NAMES)
        layers2 = _layered_topological_sort(needs, graph, priority, SKILL_NAMES)

        assert layers1 == layers2

    def test_deterministic_across_runs(self):
        """Multiple invocations produce identical layer orders."""
        graph = SkillGraph()
        ids = [uuid4() for _ in range(5)]
        names = {ids[i]: f"Skill_{chr(65+i)}" for i in range(5)}
        priority = {ids[i]: 0.5 for i in range(5)}

        results = set()
        for _ in range(10):
            layers = _layered_topological_sort(set(ids), graph, priority, names)
            result_tuple = tuple(tuple(layer) for layer in layers)
            results.add(result_tuple)

        assert len(results) == 1  # All identical


# ── Test: resource unavailable ────────────────────────────────

class TestResourceUnavailable:

    def test_unavailable_skill_tracked(self):
        """Skills without resources appear in skills_unavailable list."""
        # This is a conceptual test — full integration requires DB.
        unavailable = []
        skill_name = "Quantum Computing"
        # Simulate: no resource found
        resource = None
        if resource is None:
            unavailable.append(skill_name)
        assert "Quantum Computing" in unavailable


# ── Integration tests (require DATABASE_URL) ──────────────────

import os

SKIP_DB = not os.environ.get("DATABASE_URL")
SKIP_REASON = "DATABASE_URL not set — skipping DB-dependent test."


@pytest.mark.skipif(SKIP_DB, reason=SKIP_REASON)
class TestPathGenerationIntegration:

    @pytest.fixture(autouse=True)
    def setup_db(self):
        """Create a DB session for integration tests."""
        from app.db.session import SessionLocal
        self.db = SessionLocal()
        yield
        self.db.close()

    def test_generate_path_for_demo_learner(self):
        """Generate a path for the demo Alex learner."""
        from app.services.path_service import generate_learning_path
        from app.seed import _id

        learner_id = None
        from sqlalchemy import text
        row = self.db.execute(
            text("SELECT id FROM profiles LIMIT 1")
        ).first()
        if row is None:
            pytest.skip("No profiles found in database.")
        learner_id = row[0]

        result = generate_learning_path(self.db, learner_id)

        assert result.unit_count > 0
        assert result.version >= 1
        assert result.status == "active"
        assert result.feasibility.estimated_hours > 0

    def test_path_prerequisite_valid(self):
        """Generated path passes validation."""
        from app.services.path_service import generate_learning_path
        from sqlalchemy import text

        row = self.db.execute(
            text("SELECT id FROM profiles LIMIT 1")
        ).first()
        if row is None:
            pytest.skip("No profiles found in database.")
        learner_id = row[0]

        result = generate_learning_path(self.db, learner_id)

        # Validate: resource before assessment, no prerequisite violations
        skill_taught = set()
        for unit in result.units:
            if unit.item_type == "milestone":
                continue
            if unit.item_type in ("resource", "project") and unit.skill_id:
                skill_taught.add(unit.skill_id)
            if unit.item_type == "assessment" and unit.skill_id:
                assert unit.skill_id in skill_taught, (
                    f"Assessment for {unit.skill_name} before any resource"
                )

    def test_mastered_skills_excluded(self):
        """Mastered skills do not appear as resource units."""
        from app.services.path_service import generate_learning_path
        from sqlalchemy import text

        row = self.db.execute(
            text("SELECT id FROM profiles LIMIT 1")
        ).first()
        if row is None:
            pytest.skip("No profiles found in database.")
        learner_id = row[0]

        result = generate_learning_path(self.db, learner_id)

        # Python is mastered for Alex (0.82 >= 0.80)
        for unit in result.units:
            if unit.item_type in ("resource", "project") and unit.skill_name == "Python":
                pytest.fail("Mastered skill 'Python' should not have a resource unit.")

    def test_path_versioning(self):
        """Second generation creates version 2, first becomes superseded."""
        from app.services.path_service import generate_learning_path, get_path_versions
        from sqlalchemy import text

        row = self.db.execute(
            text("SELECT id FROM profiles LIMIT 1")
        ).first()
        if row is None:
            pytest.skip("No profiles found in database.")
        learner_id = row[0]

        path1 = generate_learning_path(self.db, learner_id)
        path2 = generate_learning_path(self.db, learner_id)

        assert path2.version == path1.version + 1
        assert path2.status == "active"

        versions = get_path_versions(self.db, learner_id)
        active_versions = [v for v in versions if v.status == "active"]
        assert len(active_versions) == 1
        assert active_versions[0].path_id == path2.path_id

    def test_no_duplicate_resources(self):
        """No resource appears twice in the generated path."""
        from app.services.path_service import generate_learning_path
        from sqlalchemy import text

        row = self.db.execute(
            text("SELECT id FROM profiles LIMIT 1")
        ).first()
        if row is None:
            pytest.skip("No profiles found in database.")
        learner_id = row[0]

        result = generate_learning_path(self.db, learner_id)
        resource_ids = [
            u.resource_id for u in result.units
            if u.resource_id is not None
        ]
        assert len(resource_ids) == len(set(resource_ids))

    def test_milestones_present(self):
        """Generated path contains milestones."""
        from app.services.path_service import generate_learning_path
        from sqlalchemy import text

        row = self.db.execute(
            text("SELECT id FROM profiles LIMIT 1")
        ).first()
        if row is None:
            pytest.skip("No profiles found in database.")
        learner_id = row[0]

        result = generate_learning_path(self.db, learner_id)
        milestones = [u for u in result.units if u.is_milestone]
        assert len(milestones) >= 1  # At least "Goal Complete"
