# Prerequisite Graph & Priority V2

## Overview
Phase 3 introduces a graph-based understanding of the skill taxonomy using NetworkX. By mapping skills into a Directed Acyclic Graph (DAG), the engine calculates the "downstream impact" of a skill—how many important, role-required skills depend on it. This enables the V2 priority formula to recommend strategic foundation skills early, even if their raw gap is smaller than more advanced skills.

## Graph Direction & Construction
- **Direction**: `prerequisite_skill -> dependent_skill`
- **Edges**: Sourced from the `skill_prerequisites` database table.
- **Library**: `networkx.DiGraph`

## Graph Validation
When the graph is constructed from the DB, it undergoes strict validation:
1. **No Self Loops**: A skill cannot be a prerequisite for itself.
2. **DAG Requirement**: The graph must be acyclic.
   - We check `nx.is_directed_acyclic_graph(graph)`.
   - If invalid, we explicitly trace and raise the cycle using `nx.find_cycle()`.

## Prerequisite Queries
The `SkillGraph` service exposes reusable queries:
- `get_prerequisites(skill_id)`: Immediate incoming nodes.
- `get_direct_dependents(skill_id)`: Immediate outgoing nodes.
- `get_all_prerequisites(skill_id)`: Transitive ancestors.
- `get_all_dependents(skill_id)`: Transitive descendants.
- `get_topological_order()`: Resolves sequential resolution paths.
- `get_required_skill_closure(target_skill_ids)`: Returns target skills + all necessary ancestors.

## Downstream Impact (Heuristic)
To prevent unrelated skills from incorrectly boosting a skill's priority, the impact calculation filters descendants strictly against the active target role's requirements.

```
raw_impact(skill) = sum(importance(desc) for desc in valid_target_descendants)
```

The raw impacts are then Min-Max normalized `[0, 1]` across the active goal's required skills to produce `normalized_impact`. If all impacts are equal (e.g. no prerequisites, or flat graph), normalization gracefully outputs `0.0` avoiding division by zero.

## Prioritization Formulas

### V1 Priority (Raw Heuristic)
```python
priority_v1 = gap * importance * (0.5 + 0.5 * confidence)
```
*V1 strictly evaluates the immediate state of the skill.*

### V2 Priority (Prerequisite-Aware)
```python
alpha = PREREQUISITE_IMPACT_ALPHA # Configurable in .env, defaults to 0.5
priority_v2 = priority_v1 * (1 + alpha * normalized_impact)
```
*V2 multiplies the base priority by a scaling factor that rewards skills unlocking multiple downstream objectives.*

## API Endpoints

### 1. `GET /api/v1/skills/{skill_id}/prerequisites`
Returns the IDs of immediate incoming prerequisite edges.

### 2. `GET /api/v1/skills/{skill_id}/dependents`
Returns the IDs of immediate outgoing dependent edges.

### 3. `GET /api/v1/learners/{learner_id}/skill-gaps`
The response schema is enriched. It sorts by `priority_v2` descending and explains the downstream impact.

**Example Response**:
```json
{
  "learner_id": "00000000-0000-0000-0000-000000000000",
  "goal": {
    "id": "11111111-...",
    "title": "Become an ML Engineer",
    "target_role_id": "22222222-...",
    "target_role": "ML Engineer",
    "status": "active"
  },
  "skill_gaps": [
    {
      "skill_id": "33333333-...",
      "skill_name": "Statistics",
      "current_mastery": 0.38,
      "target_mastery": 0.75,
      "gap": 0.37,
      "importance": 0.85,
      "confidence": 0.55,
      "prerequisite_impact": 0.78,
      "priority_v1": 0.2437,
      "priority_v2": 0.3387,
      "impacting_downstream_skills": [
        "Machine Learning",
        "Deep Learning"
      ],
      "knowledge_status": "assessed"
    }
  ]
}
```

## Current Limitations
- The `alpha` value is a heuristic weight, not mathematically optimized by ML.
- Graph traversal happens in-memory on the Python application layer. While fast for typical skill graphs (nodes < 10,000), extremely massive graphs might eventually require graph database optimizations.
