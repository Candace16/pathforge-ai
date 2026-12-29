# Learning Path Generator (Phase 6)

## Overview

Phase 6 transforms ranked learning resources and the learner's skill state into a coherent, ordered, prerequisite-valid, time-aware learning path.

This is a **deterministic algorithmic planner**, not an LLM-generated sequence.

## Algorithm: Priority-Aware Topological Scheduling

### Why Option B?

| Option | Approach | Weakness |
|---|---|---|
| A: Simple topological | Order by topology only | Ignores priority; high-priority skills can be buried |
| **B: Priority-aware topological** | **Layered Kahn's + V2 ordering** | **None for MVP** |
| C: Constrained greedy | Greedily pick highest-priority eligible | Can interleave skills pathologically |

Option B produces clean, layered curricula (foundations → core → advanced) while surfacing the learner's most important gaps first within each tier.

### Algorithm Steps

```
1. Build required skill closure (role skills + transitive prerequisites).
2. Classify each skill: mastered / partially_mastered / unassessed.
3. Remove mastered skills from learning set (keep as satisfied dependencies).
4. Build needs_learning subgraph (edges only between unmastered skills).
5. Layered Kahn's algorithm → produces topological layers.
6. Within each layer, sort by Priority V2 descending, then skill name.
7. For each skill in order:
   a. Select best resource (by quality_score, not already selected).
   b. Add project if available (resource_type = 'project').
   c. Add assessment if available (assessments table).
   d. Check milestone at category boundaries.
8. Append "Goal Complete" milestone.
9. Validate: prerequisites, duplicates, sequence contiguity.
10. Compute feasibility against weekly hours and target date.
11. Persist as new versioned path.
```

## Required Skill Closure

Uses `graph.get_required_skill_closure(role_skill_ids)` from Phase 3.

For an ML Engineer targeting: Python, SQL, Statistics, ML, Deep Learning, Docker, MLOps

The closure expands to include transitive prerequisites:
- **Probability** (prereq of ML, not a role skill)
- **Linear Algebra** (prereq of Deep Learning, not a role skill)
- **Cloud Fundamentals** (prereq of MLOps, not a role skill)

Implicit prerequisites that are not mastered are included in the learning path.

## Mastery Classification

| Class | Condition | Treatment |
|---|---|---|
| `mastered` | `mastery ≥ target_mastery` | Excluded from learning. Treated as satisfied prerequisite. |
| `partially_mastered` | `0 < mastery < target_mastery` | Scheduled for learning. |
| `unassessed` | No `learner_skills` row | Mastery = 0.0. Scheduled for learning. |

For implicit prerequisites without a role_skills entry, `target_mastery` defaults to 0.5.

### Mastered Prerequisite Handling

A mastered prerequisite is **pre-satisfied**. Its dependents become eligible immediately:

```
Python (mastered, 0.82 ≥ 0.80)
    ↓
Statistics (partially_mastered, 0.38)  ← eligible in Layer 0
    ↓
Machine Learning (partially_mastered, 0.61)  ← eligible in Layer 1
```

Statistics does NOT wait for Python to be "scheduled" — Python is already mastered.

## Path Unit Model

Each unit maps 1:1 to a `learning_path_items` row:

```
PathUnit:
    sequence: int           # 1-indexed, contiguous
    skill_id: UUID | null   # null for milestones
    skill_name: str | null
    resource_id: UUID | null  # null for assessments/milestones
    resource_title: str | null
    item_type: resource | project | assessment | milestone
    estimated_hours: float | null
    is_milestone: bool
    rationale: str          # deterministic explanation
    covers_additional_skills: [str]
```

## Resource Selection

For each skill, the generator queries `resource_skills JOIN resources` ordered by:
1. `quality_score` descending
2. `coverage` descending

A `selected_resource_ids` set prevents the same resource from appearing twice. If the top resource was already selected for another skill, the next best candidate is chosen.

When a selected resource covers additional skills (via `resource_skills`), those are noted in `covers_additional_skills`.

## Project and Assessment Placement

### Projects
Projects are resources with `resource_type = 'project'`. If one exists for the target skill:
```
Resource → Project → Assessment
```
If none exists, nothing is inserted.

### Assessments
Resolved from the `assessments` table via `skill_id`. Stored as `learning_path_items` with:
- `item_type = 'assessment'`
- `resource_id = NULL`
- `skill_id = target skill`

Assessment default duration: 1 hour.

## Milestones

Deterministic category-boundary milestones:

| Milestone | Fires after all skills in categories |
|---|---|
| **Foundations Complete** | `programming` + `mathematics` |
| **Core ML Complete** | `ai_ml` |
| **Deployment Ready** | `infrastructure` |
| **Goal Complete** | All skills (always last) |

A milestone only fires if at least one skill in its categories is in the learning set.

## Time Scheduling

Resources can span multiple weeks:
```
Resource: 60 hours, learner: 8 hours/week
→ weeks = ceil(60 / 8) = 8 weeks
```

Total path weeks = `ceil(total_hours / weekly_hours)`.

## Feasibility

```
available_weeks = (target_date - today) / 7
required_weeks = ceil(total_hours / weekly_hours)

feasible:    required ≤ available
tight:       required ≤ available × 1.2
infeasible:  otherwise
unknown:     weekly_hours missing or zero
```

For infeasible paths, a structured message explains the constraint.

## Versioning

Each `generate_learning_path()` call:
1. Marks existing active paths as `superseded`.
2. Creates a new `learning_paths` row with `version = max + 1`.
3. Only the latest version has `status = 'active'`.

Historical versions are never deleted.

## Validation

Before persistence, the validator checks:
- No prerequisite violations (dependency before dependent)
- No duplicate resource IDs
- No duplicate sequence numbers
- Contiguous sequence numbers
- Assessments after resources for the same skill
- Mastered prerequisites accepted as satisfied

If validation fails, the path is **not persisted** and an error is raised.

## Resource Unavailable

If a skill needs learning but no resource exists:
- The skill is NOT silently removed.
- It appears in `skills_unavailable` in the response.
- No placeholder item is persisted (would be a useless row).

## API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/learners/{id}/paths` | Generate new path |
| `GET` | `/api/v1/learners/{id}/paths/current` | Latest active path |
| `GET` | `/api/v1/learners/{id}/paths` | All path versions |
| `GET` | `/api/v1/learners/{id}/paths/{path_id}` | Path detail |
| `POST` | `/api/v1/learners/{id}/paths/{path_id}/validate` | Validate path |

## Known Limitations

1. **Resource selection** uses quality scores to rank resources independently of external APIs.
2. **Milestones are category-based**, not learner-specific. A more adaptive milestone system could consider learner progress patterns.
3. **No What-If parameters yet.** The generator accepts `include_optional` but does not implement optional content ranking.
4. **Single-path generation.** Multiple competing paths are not generated and compared.
5. **No adaptive re-planning.** Mastery updates do not automatically trigger path regeneration.

## Future Enhancements

- **What-If Planner**: Accept parameters (weekly_hours, target_date, excluded_skills) and compare resulting paths.
- **Adaptive regeneration**: Trigger path v2 when assessment results change mastery significantly.
- **Optional content**: Surface enrichment resources beyond the core path.
- **Multi-path comparison**: Generate and rank multiple valid paths.
