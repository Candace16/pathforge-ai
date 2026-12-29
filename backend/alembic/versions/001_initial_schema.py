"""PathForge AI — Initial database schema.

Creates all 16 tables, indexes, triggers, CHECK constraints, and RLS policies.

Initial embedding dimension: 1536. A later migration changes it to 384.
Do NOT generate embeddings until the embedding model is selected and locked.
To migrate dimension:
  ALTER TABLE resources ALTER COLUMN embedding TYPE vector(<new_dim>);
  DROP INDEX IF EXISTS idx_resources_embedding;
  CREATE INDEX idx_resources_embedding ON resources USING hnsw (embedding vector_cosine_ops);

Vector index: HNSW with cosine distance (vector_cosine_ops).

updated_at triggers are applied ONLY to mutable entities:
  profiles, roles, goals, skills, learner_skills, resources, learning_paths, learning_progress
NOT applied to event-like/historical records:
  role_skills, skill_prerequisites, assessments, assessment_questions,
  assessment_attempts, learning_path_items, learner_feedback

Revision ID: 001
Revises: None
Create Date: 2026-08-21
"""

from typing import Sequence, Union
from alembic import op

# revision identifiers
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# ---------------------------------------------------------------------------
# The full SQL is kept as a single string for 1:1 parity with the Supabase
# migration applied via MCP. This ensures the Alembic migration is the exact
# same DDL as what is in the live database.
# ---------------------------------------------------------------------------

UPGRADE_SQL = """
-- ============================================================
-- PathForge AI — Initial Database Schema
-- ============================================================

-- Ensure pgvector is available
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;

-- ============================================================
-- TRIGGER FUNCTION: auto-update updated_at
-- Applied only to mutable entities, not historical/event-like records.
-- ============================================================
CREATE OR REPLACE FUNCTION public.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================
-- 1. profiles
-- ============================================================
CREATE TABLE public.profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID UNIQUE NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    display_name TEXT,
    experience_level TEXT,
    weekly_learning_hours NUMERIC CHECK (weekly_learning_hours >= 0),
    target_completion_date DATE,
    learning_preference TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_profiles_user_id ON public.profiles(user_id);
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 2. roles
-- ============================================================
CREATE TABLE public.roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    source TEXT,
    source_version TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TRIGGER trg_roles_updated_at
    BEFORE UPDATE ON public.roles
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 3. goals
-- ============================================================
CREATE TABLE public.goals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT,
    target_role_id UUID REFERENCES public.roles(id) ON DELETE SET NULL,
    target_date DATE,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'completed', 'paused', 'abandoned')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_goals_learner_id ON public.goals(learner_id);
CREATE INDEX idx_goals_target_role_id ON public.goals(target_role_id);
CREATE TRIGGER trg_goals_updated_at
    BEFORE UPDATE ON public.goals
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 4. skills
-- ============================================================
CREATE TABLE public.skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    category TEXT,
    difficulty NUMERIC CHECK (difficulty >= 0 AND difficulty <= 1),
    external_source TEXT,
    external_source_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TRIGGER trg_skills_updated_at
    BEFORE UPDATE ON public.skills
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 5. role_skills
-- ============================================================
CREATE TABLE public.role_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id UUID NOT NULL REFERENCES public.roles(id) ON DELETE CASCADE,
    skill_id UUID NOT NULL REFERENCES public.skills(id) ON DELETE CASCADE,
    importance NUMERIC NOT NULL CHECK (importance >= 0 AND importance <= 1),
    target_mastery NUMERIC NOT NULL CHECK (target_mastery >= 0 AND target_mastery <= 1),
    UNIQUE(role_id, skill_id)
);
CREATE INDEX idx_role_skills_role_id ON public.role_skills(role_id);
CREATE INDEX idx_role_skills_skill_id ON public.role_skills(skill_id);

-- ============================================================
-- 6. learner_skills
-- ============================================================
CREATE TABLE public.learner_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    skill_id UUID NOT NULL REFERENCES public.skills(id) ON DELETE CASCADE,
    mastery NUMERIC NOT NULL DEFAULT 0 CHECK (mastery >= 0 AND mastery <= 1),
    confidence NUMERIC NOT NULL DEFAULT 0 CHECK (confidence >= 0 AND confidence <= 1),
    target_mastery NUMERIC CHECK (target_mastery >= 0 AND target_mastery <= 1),
    evidence_count INTEGER NOT NULL DEFAULT 0 CHECK (evidence_count >= 0),
    last_assessed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(learner_id, skill_id)
);
CREATE INDEX idx_learner_skills_learner_id ON public.learner_skills(learner_id);
CREATE INDEX idx_learner_skills_skill_id ON public.learner_skills(skill_id);
CREATE TRIGGER trg_learner_skills_updated_at
    BEFORE UPDATE ON public.learner_skills
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 7. skill_prerequisites
-- ============================================================
CREATE TABLE public.skill_prerequisites (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    skill_id UUID NOT NULL REFERENCES public.skills(id) ON DELETE CASCADE,
    prerequisite_skill_id UUID NOT NULL REFERENCES public.skills(id) ON DELETE CASCADE,
    strength NUMERIC DEFAULT 1 CHECK (strength >= 0 AND strength <= 1),
    source TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(skill_id, prerequisite_skill_id),
    CHECK (skill_id != prerequisite_skill_id)
);
CREATE INDEX idx_skill_prereqs_skill_id ON public.skill_prerequisites(skill_id);
CREATE INDEX idx_skill_prereqs_prereq_id ON public.skill_prerequisites(prerequisite_skill_id);

-- ============================================================
-- 8. resources
-- Embedding dimension: 1536 (placeholder — do NOT populate until model is locked)
-- ============================================================
CREATE TABLE public.resources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    description TEXT,
    resource_type TEXT NOT NULL CHECK (resource_type IN (
        'course', 'video', 'article', 'book', 'project',
        'documentation', 'tutorial', 'assessment'
    )),
    provider TEXT,
    url TEXT,
    difficulty NUMERIC CHECK (difficulty >= 0 AND difficulty <= 1),
    estimated_hours NUMERIC CHECK (estimated_hours >= 0),
    quality_score NUMERIC CHECK (quality_score >= 0 AND quality_score <= 1),
    embedding vector(1536),
    metadata JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- HNSW index with cosine distance for vector similarity search
CREATE INDEX idx_resources_embedding ON public.resources
    USING hnsw (embedding vector_cosine_ops);
CREATE TRIGGER trg_resources_updated_at
    BEFORE UPDATE ON public.resources
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 9. resource_skills
-- ============================================================
CREATE TABLE public.resource_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resource_id UUID NOT NULL REFERENCES public.resources(id) ON DELETE CASCADE,
    skill_id UUID NOT NULL REFERENCES public.skills(id) ON DELETE CASCADE,
    coverage NUMERIC NOT NULL CHECK (coverage >= 0 AND coverage <= 1),
    UNIQUE(resource_id, skill_id)
);
CREATE INDEX idx_resource_skills_resource_id ON public.resource_skills(resource_id);
CREATE INDEX idx_resource_skills_skill_id ON public.resource_skills(skill_id);

-- ============================================================
-- 10. assessments
-- ============================================================
CREATE TABLE public.assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    description TEXT,
    skill_id UUID NOT NULL REFERENCES public.skills(id) ON DELETE CASCADE,
    difficulty NUMERIC CHECK (difficulty >= 0 AND difficulty <= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_assessments_skill_id ON public.assessments(skill_id);

-- ============================================================
-- 11. assessment_questions
-- ============================================================
CREATE TABLE public.assessment_questions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL REFERENCES public.assessments(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    options JSONB,
    correct_answer TEXT NOT NULL,
    explanation TEXT,
    difficulty NUMERIC CHECK (difficulty >= 0 AND difficulty <= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_assessment_questions_assessment_id ON public.assessment_questions(assessment_id);

-- ============================================================
-- 12. assessment_attempts
-- ============================================================
CREATE TABLE public.assessment_attempts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    assessment_id UUID NOT NULL REFERENCES public.assessments(id) ON DELETE CASCADE,
    score NUMERIC CHECK (score >= 0 AND score <= 1),
    started_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);
CREATE INDEX idx_assessment_attempts_learner_id ON public.assessment_attempts(learner_id);
CREATE INDEX idx_assessment_attempts_assessment_id ON public.assessment_attempts(assessment_id);

-- ============================================================
-- 13. learning_paths
-- ============================================================
CREATE TABLE public.learning_paths (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    goal_id UUID NOT NULL REFERENCES public.goals(id) ON DELETE CASCADE,
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL CHECK (status IN ('draft', 'active', 'completed', 'superseded')),
    estimated_hours NUMERIC CHECK (estimated_hours >= 0),
    estimated_weeks NUMERIC CHECK (estimated_weeks >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_learning_paths_learner_id ON public.learning_paths(learner_id);
CREATE INDEX idx_learning_paths_goal_id ON public.learning_paths(goal_id);
CREATE TRIGGER trg_learning_paths_updated_at
    BEFORE UPDATE ON public.learning_paths
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 14. learning_path_items
-- ============================================================
CREATE TABLE public.learning_path_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    path_id UUID NOT NULL REFERENCES public.learning_paths(id) ON DELETE CASCADE,
    skill_id UUID REFERENCES public.skills(id) ON DELETE SET NULL,
    resource_id UUID REFERENCES public.resources(id) ON DELETE SET NULL,
    sequence_number INTEGER NOT NULL CHECK (sequence_number > 0),
    item_type TEXT NOT NULL CHECK (item_type IN ('resource', 'project', 'assessment', 'milestone')),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'in_progress', 'completed', 'skipped')),
    estimated_hours NUMERIC CHECK (estimated_hours >= 0),
    milestone BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_learning_path_items_path_id ON public.learning_path_items(path_id);
CREATE INDEX idx_learning_path_items_sequence ON public.learning_path_items(path_id, sequence_number);

-- ============================================================
-- 15. learning_progress
-- ============================================================
CREATE TABLE public.learning_progress (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    resource_id UUID NOT NULL REFERENCES public.resources(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'not_started'
        CHECK (status IN ('not_started', 'in_progress', 'completed', 'abandoned')),
    progress_percent NUMERIC DEFAULT 0 CHECK (progress_percent >= 0 AND progress_percent <= 100),
    time_spent_minutes INTEGER DEFAULT 0 CHECK (time_spent_minutes >= 0),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(learner_id, resource_id)
);
CREATE INDEX idx_learning_progress_learner_id ON public.learning_progress(learner_id);
CREATE INDEX idx_learning_progress_resource_id ON public.learning_progress(resource_id);
CREATE TRIGGER trg_learning_progress_updated_at
    BEFORE UPDATE ON public.learning_progress
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at_column();

-- ============================================================
-- 16. learner_feedback
-- ============================================================
CREATE TABLE public.learner_feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    learner_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    resource_id UUID REFERENCES public.resources(id) ON DELETE SET NULL,
    feedback_type TEXT NOT NULL CHECK (feedback_type IN (
        'helpful', 'not_helpful', 'too_easy', 'too_hard',
        'already_known', 'not_relevant'
    )),
    rating NUMERIC CHECK (rating >= 0 AND rating <= 5),
    comment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_learner_feedback_learner_id ON public.learner_feedback(learner_id);

-- ============================================================
-- ROW LEVEL SECURITY — Enable on all public tables
-- ============================================================
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.goals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.role_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learner_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.skill_prerequisites ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resource_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assessment_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assessment_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learning_paths ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learning_path_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learning_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.learner_feedback ENABLE ROW LEVEL SECURITY;

-- ============================================================
-- RLS POLICIES: User-owned tables
-- Ownership via profiles.user_id = auth.uid()
-- ============================================================

-- profiles: direct user_id match
CREATE POLICY profiles_select ON public.profiles
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY profiles_insert ON public.profiles
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY profiles_update ON public.profiles
    FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY profiles_delete ON public.profiles
    FOR DELETE USING (auth.uid() = user_id);

-- goals: ownership via learner_id -> profiles
CREATE POLICY goals_select ON public.goals
    FOR SELECT USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY goals_insert ON public.goals
    FOR INSERT WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY goals_update ON public.goals
    FOR UPDATE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()))
    WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY goals_delete ON public.goals
    FOR DELETE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));

-- learner_skills
CREATE POLICY learner_skills_select ON public.learner_skills
    FOR SELECT USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learner_skills_insert ON public.learner_skills
    FOR INSERT WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learner_skills_update ON public.learner_skills
    FOR UPDATE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()))
    WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learner_skills_delete ON public.learner_skills
    FOR DELETE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));

-- assessment_attempts
CREATE POLICY assessment_attempts_select ON public.assessment_attempts
    FOR SELECT USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY assessment_attempts_insert ON public.assessment_attempts
    FOR INSERT WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY assessment_attempts_update ON public.assessment_attempts
    FOR UPDATE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()))
    WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));

-- learning_paths
CREATE POLICY learning_paths_select ON public.learning_paths
    FOR SELECT USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learning_paths_insert ON public.learning_paths
    FOR INSERT WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learning_paths_update ON public.learning_paths
    FOR UPDATE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()))
    WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learning_paths_delete ON public.learning_paths
    FOR DELETE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));

-- learning_path_items: ownership via learning_paths -> profiles
CREATE POLICY learning_path_items_select ON public.learning_path_items
    FOR SELECT USING (path_id IN (
        SELECT id FROM public.learning_paths
        WHERE learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid())
    ));
CREATE POLICY learning_path_items_insert ON public.learning_path_items
    FOR INSERT WITH CHECK (path_id IN (
        SELECT id FROM public.learning_paths
        WHERE learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid())
    ));
CREATE POLICY learning_path_items_update ON public.learning_path_items
    FOR UPDATE USING (path_id IN (
        SELECT id FROM public.learning_paths
        WHERE learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid())
    )) WITH CHECK (path_id IN (
        SELECT id FROM public.learning_paths
        WHERE learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid())
    ));
CREATE POLICY learning_path_items_delete ON public.learning_path_items
    FOR DELETE USING (path_id IN (
        SELECT id FROM public.learning_paths
        WHERE learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid())
    ));

-- learning_progress
CREATE POLICY learning_progress_select ON public.learning_progress
    FOR SELECT USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learning_progress_insert ON public.learning_progress
    FOR INSERT WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learning_progress_update ON public.learning_progress
    FOR UPDATE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()))
    WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learning_progress_delete ON public.learning_progress
    FOR DELETE USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));

-- learner_feedback: insert + select only (write-once)
CREATE POLICY learner_feedback_select ON public.learner_feedback
    FOR SELECT USING (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));
CREATE POLICY learner_feedback_insert ON public.learner_feedback
    FOR INSERT WITH CHECK (learner_id IN (SELECT id FROM public.profiles WHERE user_id = auth.uid()));

-- ============================================================
-- RLS POLICIES: Shared/reference tables
-- Read-only for authenticated users. Write access is server-only.
-- ============================================================
CREATE POLICY roles_select ON public.roles
    FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY skills_select ON public.skills
    FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY role_skills_select ON public.role_skills
    FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY skill_prerequisites_select ON public.skill_prerequisites
    FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY resources_select ON public.resources
    FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY resource_skills_select ON public.resource_skills
    FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY assessments_select ON public.assessments
    FOR SELECT USING (auth.role() = 'authenticated');
CREATE POLICY assessment_questions_select ON public.assessment_questions
    FOR SELECT USING (auth.role() = 'authenticated');
"""

DOWNGRADE_SQL = """
-- Drop all tables in reverse dependency order
DROP TABLE IF EXISTS public.learner_feedback CASCADE;
DROP TABLE IF EXISTS public.learning_progress CASCADE;
DROP TABLE IF EXISTS public.learning_path_items CASCADE;
DROP TABLE IF EXISTS public.learning_paths CASCADE;
DROP TABLE IF EXISTS public.assessment_attempts CASCADE;
DROP TABLE IF EXISTS public.assessment_questions CASCADE;
DROP TABLE IF EXISTS public.assessments CASCADE;
DROP TABLE IF EXISTS public.resource_skills CASCADE;
DROP TABLE IF EXISTS public.resources CASCADE;
DROP TABLE IF EXISTS public.skill_prerequisites CASCADE;
DROP TABLE IF EXISTS public.learner_skills CASCADE;
DROP TABLE IF EXISTS public.role_skills CASCADE;
DROP TABLE IF EXISTS public.goals CASCADE;
DROP TABLE IF EXISTS public.skills CASCADE;
DROP TABLE IF EXISTS public.roles CASCADE;
DROP TABLE IF EXISTS public.profiles CASCADE;
DROP FUNCTION IF EXISTS public.update_updated_at_column() CASCADE;
"""


def upgrade() -> None:
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute(DOWNGRADE_SQL)
