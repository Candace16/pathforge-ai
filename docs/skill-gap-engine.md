# Skill Gap Engine (V1)

## Purpose
The Skill Gap Engine calculates the exact difference between a learner's current knowledge and their target goal requirements. It prioritizes these gaps to help build personalized learning paths.

## Current Version: V1 (Rule/Heuristic Based)
This is an explicit, transparent rule-based engine. It does not use Machine Learning or opaque ranking models.

**Future Phases (Phase 3+) will introduce:**
- Prerequisite-aware prioritization (NetworkX graph traversal)
- Learning path optimization
- Automated learning evidence extraction
- Adaptive mastery updates (BKT)

## Inputs
1. **Learner Profile**: To determine the learner's identity.
2. **Active Goal**: The active goal the learner is pursuing.
3. **Target Role**: Derived from the active goal, this specifies what skills are required (`role_skills`).
4. **Learner Skills**: The learner's current knowledge state (`learner_skills`).

## Database Tables Used
- `profiles`
- `goals`
- `roles`
- `role_skills`
- `skills`
- `learner_skills`

## Formulas

### 1. Gap Formula
```
gap = max(target_mastery - current_mastery, 0)
```
- **target_mastery**: First checks `learner_skills.target_mastery` (if customized), otherwise falls back to the required `role_skills.target_mastery`.
- **current_mastery**: Sourced from `learner_skills.mastery`. If the skill is unassessed, it defaults to `0.0`.

### 2. Priority Formula (V1)
```
priority = gap * importance * (0.5 + (0.5 * confidence))
```
- **importance**: Sourced from `role_skills.importance`.
- **confidence**: Sourced from `learner_skills.confidence`. Defaults to `0.0` for unassessed skills.

This heuristic ensures that skills with large gaps, high importance, and high confidence in the assessment are prioritized.

## Unknown-Skill Handling
If a target role requires a skill (e.g., "Deep Learning") but the learner has no corresponding row in `learner_skills`:
- `current_mastery` = 0.0
- `confidence` = 0.0
- `knowledge_status` = "unassessed"

If the learner has a row in `learner_skills`, `knowledge_status` is marked as "assessed". This explicitly distinguishes between "tested and scored zero" vs "never tested".

## API Endpoints

### 1. `GET /api/v1/learners/{learner_id}`
Returns the basic learner profile and active goal summary.

### 2. `GET /api/v1/learners/{learner_id}/skills`
Returns the raw current skill state of the learner.

### 3. `GET /api/v1/learners/{learner_id}/skill-gaps`
Returns the ranked skill gaps for the learner.

**Example Response:**
```json
{
  "learner_id": "123e4567-e89b-12d3-a456-426614174000",
  "goal": {
    "id": "123e4567-e89b-12d3-a456-426614174001",
    "title": "Become an ML Engineer",
    "target_role_id": "123e4567-e89b-12d3-a456-426614174002",
    "target_role": "ML Engineer",
    "status": "active"
  },
  "skill_gaps": [
    {
      "skill_id": "123e4567-e89b-12d3-a456-426614174003",
      "skill_name": "Deep Learning",
      "current_mastery": 0.21,
      "target_mastery": 0.8,
      "gap": 0.59,
      "importance": 0.9,
      "confidence": 0.7,
      "priority": 0.45135,
      "knowledge_status": "assessed"
    },
    {
      "skill_id": "123e4567-e89b-12d3-a456-426614174004",
      "skill_name": "MLOps",
      "current_mastery": 0.0,
      "target_mastery": 0.75,
      "gap": 0.75,
      "importance": 0.8,
      "confidence": 0.0,
      "priority": 0.3,
      "knowledge_status": "unassessed"
    }
  ]
}
```

## Current Limitations
- **Security:** RLS is enabled at the DB level, but API-level authorization (Auth JWT validation) is deferred. The endpoints currently assume the requesting client is authorized. Do not expose this publicly without validating the Supabase Auth token against the `learner_id`.
- **Optimization:** Priority doesn't account for prerequisite chains (e.g. learning Linear Algebra before Deep Learning).
