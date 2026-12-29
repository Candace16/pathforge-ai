# Recommendation Engine (Phase 5)

## Overview

Phase 5 is an **explainable heuristic hybrid ranker**. It is not a machine-learning ranking model. It converts Phase 4's candidate resources into ranked, personalised recommendations with structured explanations.

**Phase 4** answers: *"Which resources are semantically relevant candidates for this skill gap?"*
**Phase 5** answers: *"Which of those candidates is the best next resource for THIS learner, and why?"*
**Phase 6** (future) will answer: *"In what order should the learner complete recommended resources?"*

## Architecture

```
Phase 4 candidates
    ↓
Feature extraction (7 factors per candidate)
    ↓
Weighted hybrid scoring (configurable weights)
    ↓
Greedy within-set redundancy handling
    ↓
Structured explanation generation
    ↓
Ranked recommendations
```

## Two Ranking Modes

| Mode | Description |
|---|---|
| `baseline` | Sorts candidates by `semantic_similarity` only. No personalisation. |
| `hybrid` | Weighted multi-factor scoring with redundancy handling. |

Both modes are available via the API for evaluation comparison.

## Features (7 Factors)

### 1. Semantic Similarity
- **Source**: Phase 4 (`1.0 - cosine_distance`)
- **Range**: [0, 1]
- **Default weight**: 0.15
- **Rationale**: Phase 4 already filtered for semantic relevance. Among already-relevant candidates, residual similarity differences matter less than personalisation factors.

### 2. Skill Coverage
- **Source**: `resource_skills.coverage`
- **Range**: [0, 1]
- **Default weight**: 0.25
- **Rationale**: How thoroughly the resource covers the target skill. This is the primary differentiator between candidates.
- **Design note**: Skill gap magnitude is NOT included in this factor. Priority V2 already determines which skill is selected. Including gap here would double-count — among candidates targeting the same skill, gap is constant.

### 3. Prerequisite Fit
- **Source**: Phase 3 skill graph + `skill_prerequisites.strength` + `learner_skills.mastery`
- **Range**: [0, 1]
- **Default weight**: 0.20
- **Formula**:
  ```
  prereqs = graph.get_all_prerequisites(target_skill_id)
  if no prerequisites → 1.0
  else → Σ(mastery_i × strength_i) / Σ(strength_i)
  ```
  Unassessed mastery = 0.0.
- **Rationale**: Continuous and strength-weighted. A learner with high mastery in strong prerequisites scores higher. No arbitrary binary threshold.

### 4. Difficulty Fit
- **Source**: `resource.difficulty` vs `learner mastery`
- **Range**: [0, 1]
- **Default weight**: 0.15
- **Formula**:
  ```
  ideal = clamp(mastery + 0.1, 0, 1)
  distance = abs(resource_difficulty - ideal)
  difficulty_fit = exp(-5.0 × distance²)
  ```
- **Rationale**: Resources slightly above the learner's current level are preferred. The `+0.1` offset and Gaussian decay are prototype heuristics, not empirically calibrated parameters.
- **Missing data**: NULL difficulty → 0.5 (neutral).

### 5. Time Fit
- **Source**: `resource.estimated_hours` / `profile.weekly_learning_hours`
- **Range**: (0, 1]
- **Default weight**: 0.10
- **Formula**:
  ```
  weeks = estimated_hours / weekly_hours
  time_fit = 1.0 / (1.0 + 0.1 × weeks²)
  ```
- **Missing data**: NULL hours → 0.5 (neutral).

### 6. Quality
- **Source**: `resource.quality_score`
- **Range**: [0, 1]
- **Default weight**: 0.10
- **Missing data**: NULL quality → 0.5 (neutral).

### 7. Preference Fit
- **Source**: `profile.learning_preference` vs `resource.resource_type`
- **Range**: {0.3, 0.5, 1.0}
- **Default weight**: 0.05
- **Behaviour**: Match → 1.0, Mismatch → 0.3, No preference → 0.5 (neutral).

## Hard Constraints vs Soft Factors

| Constraint | Type | Where enforced |
|---|---|---|
| Resource must map to target skill | **Hard** | Phase 4 SQL JOIN |
| Resource must have embedding | **Hard** | Phase 4 WHERE clause |
| All 7 recommendation factors | **Soft** | Phase 5 weighted scoring |

No new hard constraints are added in Phase 5. Prototype learner data is too sparse for aggressive hard filtering on optional fields.

## Scoring Formula

```
score = Σ (w_i × feature_i)   for all enabled features
```

### Default Weights

| Factor | Weight |
|---|---|
| `W_SEMANTIC` | 0.15 |
| `W_COVERAGE` | 0.25 |
| `W_PREREQ` | 0.20 |
| `W_DIFFICULTY` | 0.15 |
| `W_TIME` | 0.10 |
| `W_QUALITY` | 0.10 |
| `W_PREFERENCE` | 0.05 |
| **Total** | **1.00** |

All weights are configurable via environment variables. These are prototype parameters.

## Redundancy Handling

Redundancy is applied as **greedy within-set selection**, not as a global penalty.

1. Score all candidates (no redundancy yet).
2. Sort by score descending.
3. The first item is never penalised.
4. For each subsequent item, compute `max_overlap` = max embedding cosine similarity against all already-selected items.
5. If `max_overlap > REDUNDANCY_THRESHOLD` (default 0.90):
   ```
   adjusted_score = score × (1.0 - REDUNDANCY_PENALTY_FACTOR × max_overlap)
   ```
6. Re-sort by adjusted score.

Two similar resources are not inherently bad — we just avoid recommending both simultaneously.

## Explainability

Every recommendation carries full feature values and structured reasons:

```json
{
  "resource_id": "...",
  "score": 0.82,
  "features": {
    "semantic_similarity": 0.78,
    "skill_coverage": 0.90,
    "prerequisite_fit": 0.65,
    "difficulty_fit": 0.88,
    "time_fit": 0.91,
    "quality": 0.88,
    "preference_fit": 1.0,
    "redundancy_penalty": 0.0
  },
  "reasons": [
    { "factor": "skill_coverage", "value": 0.90, "message": "Covers 90% of your Statistics skill requirements." },
    { "factor": "difficulty_fit", "value": 0.88, "message": "Difficulty aligns well with your current proficiency level." }
  ]
}
```

Reasons are generated from feature values using deterministic threshold-based templates:
- **Positive** (value ≥ 0.7): Coverage, difficulty, time, quality, preference, similarity
- **Concern** (value < 0.4): Prerequisite fit, difficulty

## Cold-Start Handling

| Missing data | Fallback | Effect |
|---|---|---|
| Learner mastery (unassessed) | 0.0 | Conservative — prerequisites treated as unmet |
| `resource.difficulty` | 0.5 | Neutral |
| `resource.estimated_hours` | 0.5 | Neutral |
| `resource.quality_score` | 0.5 | Neutral |
| `profile.learning_preference` | 0.5 | Neutral |
| `profile.weekly_learning_hours` | 0.5 | Neutral |

**Rule**: Never punish a resource because optional metadata is absent.

## Ablation Support

Every factor can be individually disabled via settings:
```
USE_SEMANTIC=true
USE_COVERAGE=true
USE_PREREQ=true
USE_DIFFICULTY=true
USE_TIME=true
USE_QUALITY=true
USE_PREFERENCE=true
USE_REDUNDANCY=true
```

When a factor is disabled, its weight is redistributed proportionally among the remaining enabled factors so that total weight remains 1.0.

## API

### `GET /api/v1/learners/{learner_id}/recommendations`

| Parameter | Default | Description |
|---|---|---|
| `top_k` | 5 | Max recommendations per skill |
| `top_skills` | 1 | Number of top priority skills |
| `mode` | `hybrid` | `baseline` or `hybrid` |

## Known Limitations

1. **Weights are prototype parameters**, not optimised from learner outcome data.
2. **Difficulty fit** uses a heuristic offset (+0.1) that is not empirically calibrated.
3. **Redundancy** operates on in-memory embeddings — acceptable for the 10-resource prototype, would need batching at scale.
4. **No interaction data** exists yet for evaluation. The hybrid model cannot be claimed to be "better" than baseline until evaluated with real learner outcomes.

## Future: Learning-to-Rank Path

When sufficient interaction data exists (clicks, completions, ratings), the feature extraction layer can be preserved while replacing the heuristic scorer with:
- Gradient-boosted ranking (LambdaMART)
- Pointwise regression on learner outcomes
- Pairwise preference learning

The current architecture intentionally separates feature extraction from scoring to enable this transition.
