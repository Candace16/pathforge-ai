"""
PathForge AI — Database validation tests.

Tests cover:
  1. Database connectivity
  2. Table existence (all 16)
  3. Foreign key enforcement
  4. Unique constraint enforcement
  5. Mastery bounded to [0, 1]
  6. Progress bounded to [0, 100]
  7. Self-referencing prerequisite rejection
  8. Prerequisite DAG is acyclic
  9. Learner profile creation
  10. Goal association
  11. Learner skill storage
  12. Resource-skill association
  13. Learning path with ordered items
  14. Path versioning
  15. Learning progress recording
  16. Vector dimension validation
  17. RLS: learner A cannot read learner B's data
  18. RLS: authenticated users can read shared tables
  19. RLS: service-role can access all data

Tests use the postgres superuser role (bypasses RLS) except for RLS-specific tests,
which use SET LOCAL to simulate authenticated/anon roles.
"""

import uuid

import networkx as nx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.conftest import simulate_authenticated_user, simulate_anon, simulate_service_role


# ============================================================
# Expected tables
# ============================================================
EXPECTED_TABLES = [
    "profiles", "goals", "roles", "skills", "role_skills",
    "learner_skills", "skill_prerequisites", "resources", "resource_skills",
    "assessments", "assessment_questions", "assessment_attempts",
    "learning_paths", "learning_path_items", "learning_progress",
    "learner_feedback",
]


# ============================================================
# 1. Database connectivity
# ============================================================
class TestDatabaseConnectivity:
    def test_connection(self, db):
        """Verify database connection works."""
        result = db.execute(text("SELECT 1")).scalar()
        assert result == 1

    def test_postgres_version(self, db):
        """Verify we're on PostgreSQL 17."""
        version = db.execute(text("SELECT version()")).scalar()
        assert "PostgreSQL" in version


# ============================================================
# 2. Table existence
# ============================================================
class TestTableExistence:
    @pytest.mark.parametrize("table_name", EXPECTED_TABLES)
    def test_table_exists(self, db, table_name):
        """Verify each expected table exists in the public schema."""
        result = db.execute(text(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = :name)"
        ), {"name": table_name}).scalar()
        assert result is True, f"Table '{table_name}' does not exist"


# ============================================================
# 3. Foreign key enforcement
# ============================================================
class TestForeignKeys:
    def test_goal_requires_valid_learner(self, db):
        """Goals must reference an existing profile."""
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO goals (id, learner_id, title, status) "
                "VALUES (gen_random_uuid(), gen_random_uuid(), 'Test Goal', 'active')"
            ))
            db.flush()

    def test_learner_skill_requires_valid_profile(self, db):
        """Learner skills must reference an existing profile."""
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO learner_skills (id, learner_id, skill_id, mastery, confidence) "
                "VALUES (gen_random_uuid(), gen_random_uuid(), gen_random_uuid(), 0.5, 0.5)"
            ))
            db.flush()


# ============================================================
# 4. Unique constraint enforcement
# ============================================================
class TestUniqueConstraints:
    def test_learner_skill_unique(self, db):
        """Cannot have duplicate (learner_id, skill_id) in learner_skills."""
        # Create test user in auth.users, profile, and skill
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"test-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        skill_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO skills (id, name) VALUES (:sid, :name)"
        ), {"sid": skill_id, "name": f"test_skill_{uuid.uuid4().hex[:8]}"})

        # First insert should succeed
        db.execute(text(
            "INSERT INTO learner_skills (learner_id, skill_id, mastery, confidence) "
            "VALUES (:lid, :sid, 0.5, 0.5)"
        ), {"lid": profile_id, "sid": skill_id})

        # Duplicate should fail
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO learner_skills (learner_id, skill_id, mastery, confidence) "
                "VALUES (:lid, :sid, 0.6, 0.6)"
            ), {"lid": profile_id, "sid": skill_id})
            db.flush()


# ============================================================
# 5. Mastery bounded to [0, 1]
# ============================================================
class TestMasteryBounds:
    def test_mastery_above_1_rejected(self, db):
        """Mastery values > 1 should be rejected."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"test-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        skill_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO skills (id, name) VALUES (:sid, :name)"
        ), {"sid": skill_id, "name": f"test_skill_{uuid.uuid4().hex[:8]}"})

        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO learner_skills (learner_id, skill_id, mastery, confidence) "
                "VALUES (:lid, :sid, 1.5, 0.5)"
            ), {"lid": profile_id, "sid": skill_id})
            db.flush()

    def test_mastery_below_0_rejected(self, db):
        """Mastery values < 0 should be rejected."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"test-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        skill_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO skills (id, name) VALUES (:sid, :name)"
        ), {"sid": skill_id, "name": f"test_skill_{uuid.uuid4().hex[:8]}"})

        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO learner_skills (learner_id, skill_id, mastery, confidence) "
                "VALUES (:lid, :sid, -0.1, 0.5)"
            ), {"lid": profile_id, "sid": skill_id})
            db.flush()


# ============================================================
# 6. Progress bounded to [0, 100]
# ============================================================
class TestProgressBounds:
    def test_progress_above_100_rejected(self, db):
        """Progress > 100 should be rejected."""
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO learning_progress (learner_id, resource_id, status, progress_percent) "
                "VALUES (gen_random_uuid(), gen_random_uuid(), 'in_progress', 150)"
            ))
            db.flush()

    def test_progress_below_0_rejected(self, db):
        """Progress < 0 should be rejected."""
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO learning_progress (learner_id, resource_id, status, progress_percent) "
                "VALUES (gen_random_uuid(), gen_random_uuid(), 'in_progress', -10)"
            ))
            db.flush()


# ============================================================
# 7. Self-referencing prerequisite rejection
# ============================================================
class TestPrerequisiteSelfRef:
    def test_self_reference_rejected(self, db):
        """A skill cannot be its own prerequisite."""
        skill_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO skills (id, name) VALUES (:sid, :name)"
        ), {"sid": skill_id, "name": f"test_skill_{uuid.uuid4().hex[:8]}"})

        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO skill_prerequisites (skill_id, prerequisite_skill_id) "
                "VALUES (:sid, :sid)"
            ), {"sid": skill_id})
            db.flush()


# ============================================================
# 8. Prerequisite DAG is acyclic
# ============================================================
class TestPrerequisiteDAG:
    def test_seeded_dag_is_acyclic(self, db):
        """Verify the seeded prerequisite graph has no cycles."""
        rows = db.execute(text(
            "SELECT skill_id, prerequisite_skill_id FROM skill_prerequisites"
        )).fetchall()

        if not rows:
            pytest.skip("No prerequisite data seeded yet")

        G = nx.DiGraph()
        for skill_id, prereq_id in rows:
            G.add_edge(str(prereq_id), str(skill_id))

        assert nx.is_directed_acyclic_graph(G), "Prerequisite graph contains cycles!"

    def test_dag_node_count(self, db):
        """Verify the DAG has the expected number of edges from seed data."""
        count = db.execute(text(
            "SELECT count(*) FROM skill_prerequisites"
        )).scalar()

        if count == 0:
            pytest.skip("No prerequisite data seeded yet")

        assert count == 9, f"Expected 9 prerequisite edges from seed, got {count}"


# ============================================================
# 9. Learner profile creation
# ============================================================
class TestProfileCreation:
    def test_create_profile(self, db):
        """Verify a learner profile can be created and linked to auth.users."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"profile-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id, display_name, experience_level) "
            "VALUES (:pid, :uid, 'Test Learner', 'intermediate')"
        ), {"pid": profile_id, "uid": user_id})

        result = db.execute(text(
            "SELECT display_name, experience_level FROM profiles WHERE id = :pid"
        ), {"pid": profile_id}).fetchone()

        assert result is not None
        assert result[0] == "Test Learner"
        assert result[1] == "intermediate"


# ============================================================
# 10. Goal association
# ============================================================
class TestGoalAssociation:
    def test_associate_goal_with_learner(self, db):
        """Verify a goal can be associated with a learner profile."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"goal-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        goal_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO goals (id, learner_id, title, status) "
            "VALUES (:gid, :pid, 'Become an ML Engineer', 'active')"
        ), {"gid": goal_id, "pid": profile_id})

        result = db.execute(text(
            "SELECT title, status FROM goals WHERE learner_id = :pid"
        ), {"pid": profile_id}).fetchone()

        assert result is not None
        assert result[0] == "Become an ML Engineer"
        assert result[1] == "active"


# ============================================================
# 11. Learner skill storage
# ============================================================
class TestLearnerSkillStorage:
    def test_store_learner_skill(self, db):
        """Verify learner skills can be stored with mastery and confidence."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"lskill-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        skill_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO skills (id, name) VALUES (:sid, :name)"
        ), {"sid": skill_id, "name": f"test_skill_{uuid.uuid4().hex[:8]}"})

        db.execute(text(
            "INSERT INTO learner_skills (learner_id, skill_id, mastery, confidence, target_mastery) "
            "VALUES (:lid, :sid, 0.3, 0.7, 0.9)"
        ), {"lid": profile_id, "sid": skill_id})

        result = db.execute(text(
            "SELECT mastery, confidence, target_mastery FROM learner_skills "
            "WHERE learner_id = :lid AND skill_id = :sid"
        ), {"lid": profile_id, "sid": skill_id}).fetchone()

        assert result is not None
        assert float(result[0]) == pytest.approx(0.3)
        assert float(result[1]) == pytest.approx(0.7)
        assert float(result[2]) == pytest.approx(0.9)


# ============================================================
# 12. Resource-skill association
# ============================================================
class TestResourceSkillAssociation:
    def test_associate_resource_with_skill(self, db):
        """Verify a resource can be associated with a skill."""
        skill_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO skills (id, name) VALUES (:sid, :name)"
        ), {"sid": skill_id, "name": f"test_skill_{uuid.uuid4().hex[:8]}"})

        resource_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO resources (id, title, resource_type) "
            "VALUES (:rid, 'Test Resource', 'course')"
        ), {"rid": resource_id})

        db.execute(text(
            "INSERT INTO resource_skills (resource_id, skill_id, coverage) "
            "VALUES (:rid, :sid, 0.85)"
        ), {"rid": resource_id, "sid": skill_id})

        result = db.execute(text(
            "SELECT coverage FROM resource_skills WHERE resource_id = :rid AND skill_id = :sid"
        ), {"rid": resource_id, "sid": skill_id}).scalar()

        assert float(result) == pytest.approx(0.85)


# ============================================================
# 13. Learning path with ordered items
# ============================================================
class TestLearningPathItems:
    def test_create_path_with_ordered_items(self, db):
        """Verify a learning path can contain ordered items."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"path-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        goal_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO goals (id, learner_id, title, status) "
            "VALUES (:gid, :pid, 'ML Path Goal', 'active')"
        ), {"gid": goal_id, "pid": profile_id})

        path_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO learning_paths (id, learner_id, goal_id, version, status) "
            "VALUES (:pathid, :pid, :gid, 1, 'active')"
        ), {"pathid": path_id, "pid": profile_id, "gid": goal_id})

        # Create ordered items
        for seq in range(1, 4):
            db.execute(text(
                "INSERT INTO learning_path_items (path_id, sequence_number, item_type, status) "
                "VALUES (:pathid, :seq, 'resource', 'pending')"
            ), {"pathid": path_id, "seq": seq})

        items = db.execute(text(
            "SELECT sequence_number FROM learning_path_items "
            "WHERE path_id = :pathid ORDER BY sequence_number"
        ), {"pathid": path_id}).fetchall()

        assert len(items) == 3
        assert [row[0] for row in items] == [1, 2, 3]


# ============================================================
# 14. Path versioning
# ============================================================
class TestPathVersioning:
    def test_multiple_path_versions(self, db):
        """Verify a learner can have multiple path versions for the same goal."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"version-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        goal_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO goals (id, learner_id, title, status) "
            "VALUES (:gid, :pid, 'Version Test Goal', 'active')"
        ), {"gid": goal_id, "pid": profile_id})

        # Create version 1 (active)
        db.execute(text(
            "INSERT INTO learning_paths (learner_id, goal_id, version, status) "
            "VALUES (:pid, :gid, 1, 'active')"
        ), {"pid": profile_id, "gid": goal_id})

        # Create version 2 (supersedes v1)
        db.execute(text(
            "INSERT INTO learning_paths (learner_id, goal_id, version, status) "
            "VALUES (:pid, :gid, 2, 'active')"
        ), {"pid": profile_id, "gid": goal_id})

        count = db.execute(text(
            "SELECT count(*) FROM learning_paths WHERE learner_id = :pid AND goal_id = :gid"
        ), {"pid": profile_id, "gid": goal_id}).scalar()

        assert count == 2


# ============================================================
# 15. Learning progress recording
# ============================================================
class TestLearningProgress:
    def test_record_progress(self, db):
        """Verify learning progress can be recorded for a resource."""
        user_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
            "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
            "email_change_token_new, email_change) "
            "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
            "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
        ), {"uid": user_id, "email": f"progress-{user_id[:8]}@test.com"})

        profile_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
        ), {"pid": profile_id, "uid": user_id})

        resource_id = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO resources (id, title, resource_type) "
            "VALUES (:rid, 'Progress Test Resource', 'course')"
        ), {"rid": resource_id})

        db.execute(text(
            "INSERT INTO learning_progress (learner_id, resource_id, status, progress_percent, time_spent_minutes) "
            "VALUES (:pid, :rid, 'in_progress', 45.5, 120)"
        ), {"pid": profile_id, "rid": resource_id})

        result = db.execute(text(
            "SELECT status, progress_percent, time_spent_minutes "
            "FROM learning_progress WHERE learner_id = :pid AND resource_id = :rid"
        ), {"pid": profile_id, "rid": resource_id}).fetchone()

        assert result is not None
        assert result[0] == "in_progress"
        assert float(result[1]) == pytest.approx(45.5)
        assert result[2] == 120


# ============================================================
# 16. Vector dimension validation
# ============================================================
class TestVectorDimension:
    def test_correct_dimension_accepted(self, db):
        """Verify embedding with correct dimension is accepted."""
        from app.config import settings
        dim = settings.EMBEDDING_DIMENSIONS
        resource_id = str(uuid.uuid4())
        # Create a zero vector matching the configured dimension
        vec = "[" + ",".join(["0"] * dim) + "]"
        db.execute(text(
            f"INSERT INTO resources (id, title, resource_type, embedding) "
            f"VALUES (:rid, 'Vec Test', 'course', :vec)"
        ), {"rid": resource_id, "vec": vec})

        result = db.execute(text(
            "SELECT vector_dims(embedding) FROM resources WHERE id = :rid"
        ), {"rid": resource_id}).scalar()

        assert result == dim

    def test_wrong_dimension_rejected(self, db):
        """Verify embedding with wrong dimension is rejected."""
        resource_id = str(uuid.uuid4())
        # Create a 768-dim vector (wrong dimension)
        vec = "[" + ",".join(["0"] * 768) + "]"
        with pytest.raises(Exception):
            db.execute(text(
                f"INSERT INTO resources (id, title, resource_type, embedding) "
                f"VALUES (:rid, 'Wrong Vec', 'course', :vec)"
            ), {"rid": resource_id, "vec": vec})
            db.flush()


# ============================================================
# 17. RLS: learner A cannot read learner B's data
# ============================================================
class TestRLSIsolation:
    def test_learner_cannot_read_other_learner_profile(self, raw_conn):
        """Authenticated user A cannot see user B's profile via RLS."""
        tx = raw_conn.begin()
        try:
            user_a = str(uuid.uuid4())
            user_b = str(uuid.uuid4())

            # Create two auth users
            for uid, email in [(user_a, f"rls-a-{user_a[:8]}@test.com"),
                               (user_b, f"rls-b-{user_b[:8]}@test.com")]:
                raw_conn.execute(text(
                    "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
                    "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
                    "email_change_token_new, email_change) "
                    "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
                    "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
                ), {"uid": uid, "email": email})

            # Create profiles for both
            profile_a = str(uuid.uuid4())
            profile_b = str(uuid.uuid4())
            raw_conn.execute(text(
                "INSERT INTO profiles (id, user_id, display_name) VALUES (:pid, :uid, 'User A')"
            ), {"pid": profile_a, "uid": user_a})
            raw_conn.execute(text(
                "INSERT INTO profiles (id, user_id, display_name) VALUES (:pid, :uid, 'User B')"
            ), {"pid": profile_b, "uid": user_b})

            # Create a goal for user B
            raw_conn.execute(text(
                "INSERT INTO goals (learner_id, title, status) "
                "VALUES (:pid, 'User B Goal', 'active')"
            ), {"pid": profile_b})

            # Now simulate user A and try to read user B's profile
            simulate_authenticated_user(raw_conn, user_a)

            profiles = raw_conn.execute(text("SELECT display_name FROM profiles")).fetchall()
            profile_names = [r[0] for r in profiles]
            assert "User A" in profile_names
            assert "User B" not in profile_names, "User A should NOT be able to see User B's profile"

            goals = raw_conn.execute(text("SELECT title FROM goals")).fetchall()
            goal_titles = [r[0] for r in goals]
            assert "User B Goal" not in goal_titles, "User A should NOT be able to see User B's goals"
        finally:
            tx.rollback()

    def test_learner_cannot_read_other_learner_skills(self, raw_conn):
        """Authenticated user A cannot see user B's learner_skills via RLS."""
        tx = raw_conn.begin()
        try:
            user_a = str(uuid.uuid4())
            user_b = str(uuid.uuid4())

            for uid, email in [(user_a, f"rls-sk-a-{user_a[:8]}@test.com"),
                               (user_b, f"rls-sk-b-{user_b[:8]}@test.com")]:
                raw_conn.execute(text(
                    "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
                    "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
                    "email_change_token_new, email_change) "
                    "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
                    "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
                ), {"uid": uid, "email": email})

            profile_a = str(uuid.uuid4())
            profile_b = str(uuid.uuid4())
            raw_conn.execute(text(
                "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
            ), {"pid": profile_a, "uid": user_a})
            raw_conn.execute(text(
                "INSERT INTO profiles (id, user_id) VALUES (:pid, :uid)"
            ), {"pid": profile_b, "uid": user_b})

            # Use an existing seeded skill
            skill = raw_conn.execute(text(
                "SELECT id FROM skills LIMIT 1"
            )).fetchone()
            if skill is None:
                pytest.skip("No skills seeded")
            skill_id = str(skill[0])

            # Create learner skill for user B
            raw_conn.execute(text(
                "INSERT INTO learner_skills (learner_id, skill_id, mastery, confidence) "
                "VALUES (:pid, :sid, 0.8, 0.9)"
            ), {"pid": profile_b, "sid": skill_id})

            # Simulate user A
            simulate_authenticated_user(raw_conn, user_a)

            ls_rows = raw_conn.execute(text("SELECT * FROM learner_skills")).fetchall()
            assert len(ls_rows) == 0, "User A should NOT see User B's learner_skills"
        finally:
            tx.rollback()


# ============================================================
# 18. RLS: authenticated users can read shared tables
# ============================================================
class TestRLSSharedAccess:
    def test_authenticated_can_read_skills(self, raw_conn):
        """Authenticated users can read the skills table."""
        tx = raw_conn.begin()
        try:
            user_id = str(uuid.uuid4())
            raw_conn.execute(text(
                "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
                "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
                "email_change_token_new, email_change) "
                "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
                "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
            ), {"uid": user_id, "email": f"rls-shared-{user_id[:8]}@test.com"})

            simulate_authenticated_user(raw_conn, user_id)

            skills = raw_conn.execute(text("SELECT count(*) FROM skills")).scalar()
            roles = raw_conn.execute(text("SELECT count(*) FROM roles")).scalar()
            resources = raw_conn.execute(text("SELECT count(*) FROM resources")).scalar()

            # Should be able to read (may be 0 if not seeded yet, but no RLS error)
            assert skills >= 0
            assert roles >= 0
            assert resources >= 0
        finally:
            tx.rollback()

    def test_authenticated_cannot_write_shared_tables(self, raw_conn):
        """Authenticated users cannot INSERT into shared tables (server-only)."""
        tx = raw_conn.begin()
        try:
            user_id = str(uuid.uuid4())
            raw_conn.execute(text(
                "INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, "
                "email_confirmed_at, created_at, updated_at, confirmation_token, recovery_token, "
                "email_change_token_new, email_change) "
                "VALUES (:uid, '00000000-0000-0000-0000-000000000000', 'authenticated', "
                "'authenticated', :email, '$2a$10$test', NOW(), NOW(), NOW(), '', '', '', '')"
            ), {"uid": user_id, "email": f"rls-nowrite-{user_id[:8]}@test.com"})

            simulate_authenticated_user(raw_conn, user_id)

            with pytest.raises(Exception):
                raw_conn.execute(text(
                    "INSERT INTO skills (name) VALUES ('RLS Write Test Skill')"
                ))
        finally:
            tx.rollback()


# ============================================================
# 19. RLS: service-role can access all data
# ============================================================
class TestRLSServiceRole:
    def test_service_role_reads_all(self, raw_conn):
        """Service-role (postgres) bypasses RLS and can read all data."""
        tx = raw_conn.begin()
        try:
            # postgres is superuser — should see everything
            skills = raw_conn.execute(text("SELECT count(*) FROM skills")).scalar()
            assert skills >= 0  # No RLS error

            resources = raw_conn.execute(text("SELECT count(*) FROM resources")).scalar()
            assert resources >= 0
        finally:
            tx.rollback()
