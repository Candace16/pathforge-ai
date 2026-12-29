# PathForge AI — Database Schema Documentation

## Overview

PathForge AI uses **Supabase PostgreSQL** as the single database, with **pgvector** for embedding-based similarity search and **NetworkX** (in the FastAPI backend) for prerequisite graph traversal.

---

## ER Diagram

```mermaid
erDiagram
    AUTH_USERS ||--o| PROFILES : "user_id"
    PROFILES ||--o{ GOALS : "learner_id"
    PROFILES ||--o{ LEARNER_SKILLS : "learner_id"
    PROFILES ||--o{ ASSESSMENT_ATTEMPTS : "learner_id"
    PROFILES ||--o{ LEARNING_PATHS : "learner_id"
    PROFILES ||--o{ LEARNING_PROGRESS : "learner_id"
    PROFILES ||--o{ LEARNER_FEEDBACK : "learner_id"

    GOALS }o--o| ROLES : "target_role_id"
    GOALS ||--o{ LEARNING_PATHS : "goal_id"

    ROLES ||--o{ ROLE_SKILLS : "role_id"
    ROLE_SKILLS }o--|| SKILLS : "skill_id"

    SKILLS ||--o{ LEARNER_SKILLS : "skill_id"
    SKILLS ||--o{ SKILL_PREREQUISITES : "skill_id"
    SKILLS ||--o{ SKILL_PREREQUISITES : "prerequisite_skill_id"
    SKILLS ||--o{ RESOURCE_SKILLS : "skill_id"
    SKILLS ||--o{ ASSESSMENTS : "skill_id"

    RESOURCES ||--o{ RESOURCE_SKILLS : "resource_id"
    RESOURCES ||--o{ LEARNING_PROGRESS : "resource_id"

    ASSESSMENTS ||--o{ ASSESSMENT_QUESTIONS : "assessment_id"
    ASSESSMENTS ||--o{ ASSESSMENT_ATTEMPTS : "assessment_id"

    LEARNING_PATHS ||--o{ LEARNING_PATH_ITEMS : "path_id"
    LEARNING_PATH_ITEMS }o--o| SKILLS : "skill_id"
    LEARNING_PATH_ITEMS }o--o| RESOURCES : "resource_id"

    PROFILES {
        uuid id PK
        uuid user_id UK
        text display_name
        text experience_level
        numeric weekly_learning_hours
        date target_completion_date
        text learning_preference
    }

    ROLES {
        uuid id PK
        text name UK
        text description
        text source
        text source_version
    }

    GOALS {
        uuid id PK
        uuid learner_id FK
        text title
        uuid target_role_id FK
        text status
    }

    SKILLS {
        uuid id PK
        text name UK
        text category
        numeric difficulty
        text external_source
    }

    ROLE_SKILLS {
        uuid id PK
        uuid role_id FK
        uuid skill_id FK
        numeric importance
        numeric target_mastery
    }

    LEARNER_SKILLS {
        uuid id PK
        uuid learner_id FK
        uuid skill_id FK
        numeric mastery
        numeric confidence
        numeric target_mastery
        int evidence_count
    }

    SKILL_PREREQUISITES {
        uuid id PK
        uuid skill_id FK
        uuid prerequisite_skill_id FK
        numeric strength
    }

    RESOURCES {
        uuid id PK
        text title
        text resource_type
        numeric difficulty
        vector embedding
    }

    RESOURCE_SKILLS {
        uuid id PK
        uuid resource_id FK
        uuid skill_id FK
        numeric coverage
    }

    ASSESSMENTS {
        uuid id PK
        text title
        uuid skill_id FK
        numeric difficulty
    }

    ASSESSMENT_QUESTIONS {
        uuid id PK
        uuid assessment_id FK
        text question
        jsonb options
        text correct_answer
    }

    ASSESSMENT_ATTEMPTS {
        uuid id PK
        uuid learner_id FK
        uuid assessment_id FK
        numeric score
    }

    LEARNING_PATHS {
        uuid id PK
        uuid learner_id FK
        uuid goal_id FK
        int version
        text status
    }

    LEARNING_PATH_ITEMS {
        uuid id PK
        uuid path_id FK
        uuid skill_id FK
        uuid resource_id FK
        int sequence_number
        text item_type
        text status
    }

    LEARNING_PROGRESS {
        uuid id PK
        uuid learner_id FK
        uuid resource_id FK
        text status
        numeric progress_percent
        int time_spent_minutes
    }

    LEARNER_FEEDBACK {
        uuid id PK
        uuid learner_id FK
        uuid resource_id FK
        text feedback_type
        numeric rating
    }
```

---

## Table Descriptions

| Table | Purpose | Rows (seed) |
|-------|---------|-------------|
| `profiles` | Learner profiles linked to Supabase `auth.users` | 0 |
| `goals` | Learner goals with optional target role | 0 |
| `roles` | Career roles (ESCO/O*NET compatible) | 3 |
| `skills` | Skill taxonomy | 10 |
| `role_skills` | Role → Skill mapping with importance | 18 |
| `learner_skills` | Learner knowledge state (mastery, confidence) | 0 |
| `skill_prerequisites` | Prerequisite DAG edges | 9 |
| `resources` | Learning resources with vector embedding | 10 |
| `resource_skills` | Resource → Skill coverage mapping | 15 |
| `assessments` | Skill assessments | 3 |
| `assessment_questions` | Multiple-choice questions | 6 |
| `assessment_attempts` | Learner assessment attempts | 0 |
| `learning_paths` | Versioned learning paths | 0 |
| `learning_path_items` | Ordered items within a path | 0 |
| `learning_progress` | Resource completion tracking | 0 |
| `learner_feedback` | Learner feedback on resources | 0 |

---

## Important Constraints

### Bounded Numerics
| Column | Range | Table |
|--------|-------|-------|
| mastery | [0, 1] | learner_skills |
| confidence | [0, 1] | learner_skills |
| target_mastery | [0, 1] | learner_skills, role_skills |
| importance | [0, 1] | role_skills |
| coverage | [0, 1] | resource_skills |
| difficulty | [0, 1] | skills, resources, assessments, assessment_questions |
| quality_score | [0, 1] | resources |
| strength | [0, 1] | skill_prerequisites |
| score | [0, 1] | assessment_attempts |
| progress_percent | [0, 100] | learning_progress |
| rating | [0, 5] | learner_feedback |

### Anti-Self-Reference
`skill_prerequisites` has `CHECK (skill_id != prerequisite_skill_id)`.
Cycle detection is handled at the application level via NetworkX.

### Skill Gap
`target_mastery - mastery` is **computed at query time**, not stored. This ensures it is always consistent.

### Path Versioning
Multiple `learning_paths` rows per `(learner_id, goal_id)` with different `version` values are supported. Historical versions are never overwritten.

---

## Indexing Strategy

### B-tree Indexes
All foreign key columns and frequently queried fields have explicit indexes.

### HNSW Vector Index
```sql
CREATE INDEX idx_resources_embedding ON resources
    USING hnsw (embedding vector_cosine_ops);
```
- **Algorithm**: HNSW (Hierarchical Navigable Small World)
- **Distance**: Cosine (`vector_cosine_ops`)
- **Dimension**: 1536 (placeholder — do not populate until embedding model is locked)

### Composite Indexes
- `learning_path_items(path_id, sequence_number)` — for ordered item retrieval

---

## RLS Strategy

### User-Owned Tables
Ownership is determined by `profiles.user_id = auth.uid()`.

| Table | SELECT | INSERT | UPDATE | DELETE |
|-------|--------|--------|--------|--------|
| profiles | ✅ Own | ✅ Own | ✅ Own | ✅ Own |
| goals | ✅ Own | ✅ Own | ✅ Own | ✅ Own |
| learner_skills | ✅ Own | ✅ Own | ✅ Own | ✅ Own |
| assessment_attempts | ✅ Own | ✅ Own | ✅ Own | — |
| learning_paths | ✅ Own | ✅ Own | ✅ Own | ✅ Own |
| learning_path_items | ✅ Own | ✅ Own | ✅ Own | ✅ Own |
| learning_progress | ✅ Own | ✅ Own | ✅ Own | ✅ Own |
| learner_feedback | ✅ Own | ✅ Own | — | — |

### Shared/Reference Tables
| Table | SELECT | INSERT | UPDATE | DELETE |
|-------|--------|--------|--------|--------|
| roles | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |
| skills | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |
| role_skills | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |
| skill_prerequisites | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |
| resources | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |
| resource_skills | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |
| assessments | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |
| assessment_questions | ✅ Authenticated | ❌ Server-only | ❌ Server-only | ❌ Server-only |

> **Server-only** = Only accessible via FastAPI backend using the `service_role` key. Never expose this key to the frontend.

---

## Embedding Configuration

- **Current dimension**: 384 for BGE small English v1.5
- **Index type**: HNSW with cosine distance
- **Status**: Column exists but is unpopulated. **Do not generate embeddings** until the model is selected and locked.
- **Migration path**:
  ```sql
  ALTER TABLE resources ALTER COLUMN embedding TYPE vector(<new_dim>);
  DROP INDEX IF EXISTS idx_resources_embedding;
  CREATE INDEX idx_resources_embedding ON resources USING hnsw (embedding vector_cosine_ops);
  ```

---

## updated_at Triggers

Automatic `updated_at` triggers are applied **only to mutable entities**:
- profiles, roles, goals, skills, learner_skills, resources, learning_paths, learning_progress

**Not applied** to event-like/historical records:
- role_skills, skill_prerequisites, assessments, assessment_questions, assessment_attempts, learning_path_items, learner_feedback
