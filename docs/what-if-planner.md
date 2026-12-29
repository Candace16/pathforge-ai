# Phase 7A: What-If Learning Path Planner

## 1. Purpose
The What-If Planner allows learners to simulate alternative learning scenarios (e.g., changes to weekly hours, target date, or scope of skills) without altering their permanent profile, goal, or database state. It provides a detailed comparison between a fresh baseline and the simulated scenario to help users make informed decisions about their learning goals.

## 2. Why Simulation Does Not Mutate State
Simulations are meant for exploration. To ensure the integrity of the learner's active path and historical data, the What-If planner relies on a strict `persist=False` configuration when calling the path generator. This guarantees:
- No `INSERT`, `UPDATE`, or `DELETE` statements are executed.
- No new `learning_paths` or `learning_path_items` versions are created.
- Learner state (mastery, profile) remains untouched.

## 3. Scenario Parameters
The API accepts a `PathSimulationRequest` with the following parameters:
- `weekly_learning_hours` (Optional): Overrides the learner's weekly hour budget. This flows down into the Phase 5 Recommendation engine (`time_fit`) and affects path scheduling and feasibility.
- `target_date` (Optional): Overrides the target completion date, affecting feasibility calculations.
- `include_optional` (Optional): Flag for future inclusion of optional skills.
- `skill_scope` (Optional): A list of specific skill UUIDs to focus the simulation on. The simulator will compute the required prerequisite closure to ensure the generated path remains valid.

## 4. Baseline Semantics
The simulation endpoint dynamically generates a **fresh baseline** rather than using the currently persisted active path. This ensures that the baseline and the scenario are generated from the exact same snapshot of the learner's mastery and profile, making the comparison strictly about the scenario parameters rather than historical state.

## 5. Feasibility
Feasibility relies on the standard `compute_feasibility` logic. Scenario overrides (`weekly_learning_hours`, `target_date`) directly influence the estimated weeks and available weeks. 
Possible states: `feasible`, `tight`, `infeasible`, `unknown`.

## 6. Skill-Scope Handling
If a scenario requests a subset of skills (e.g., only "Deep Learning"), the planner automatically expands this scope to include all required prerequisites (e.g., "Machine Learning", "Statistics") based on the prerequisite graph. This guarantees that no scenario produces an invalid prerequisite path.

## 7. Comparison Logic
The `compare_paths` service analyzes the differences between the baseline and the scenario paths. It tracks:
- `hours_delta` & `weeks_delta`: Differences in estimated time.
- `feasibility_changed`, `newly_feasible`, `newly_infeasible`: Shifts in schedule viability.
- `added_skills` & `removed_skills`: Changes to the learning scope.
- `reordered_skills`: Changes in the sequence of learning.
- `changed_resources`: Indicates when a different scenario constraint (like tighter weekly hours) causes the recommendation engine to select an alternative resource.

## 8. API
**Endpoint:** `POST /api/v1/learners/{learner_id}/paths/simulate`
**Request Body:**
```json
{
    "weekly_learning_hours": 12,
    "target_date": "2026-11-30",
    "include_optional": false,
    "skill_scope": null
}
```

## 9. Examples

**Scenario 1: Increasing Weekly Hours**
- *Baseline:* 8 hours/week. Estimated weeks: 41. Feasibility: Infeasible.
- *Scenario:* 15 hours/week. Estimated weeks: 22. Feasibility: Feasible.
- *Differences:* `weeks_delta: -19`, `newly_feasible: true`. The recommendation engine might also pick longer, more comprehensive resources due to a higher `time_fit`.

**Scenario 2: Focused Skill Scope**
- *Baseline:* Full Role (Data Scientist).
- *Scenario:* `skill_scope` = [Machine Learning].
- *Differences:* `removed_skills` will list skills like "Data Visualization" and "SQL" that are not prerequisites for ML.

## 10. Limitations
- The current simulation does not support adaptive mastery updates or assessment scoring.
- Scenarios are ephemeral; there is no UI state for saving a scenario as a "draft".

## 11. Future Adaptive Integration (Phase 7B)
The `PlanningContext` architecture is designed to support future Adaptive Learning (Phase 7B). When a learner completes an assessment, their mastery updates, and a new `PlanningContext` can be passed to generate and *persist* a new path version.
