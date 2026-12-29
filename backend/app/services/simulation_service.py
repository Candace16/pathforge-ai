import logging
from typing import Set

from app.schemas.path import LearningPathResponse
from app.schemas.simulation import PathDifferences

logger = logging.getLogger(__name__)

def compare_paths(baseline: LearningPathResponse, scenario: LearningPathResponse) -> PathDifferences:
    """
    Compare a baseline learning path and a scenario learning path to generate the differences.
    """
    # 1. Hours and weeks delta
    baseline_hours = baseline.feasibility.estimated_hours
    scenario_hours = scenario.feasibility.estimated_hours
    hours_delta = scenario_hours - baseline_hours

    baseline_weeks = baseline.feasibility.estimated_weeks
    scenario_weeks = scenario.feasibility.estimated_weeks
    weeks_delta = scenario_weeks - baseline_weeks

    # 2. Feasibility
    feasibility_changed = baseline.feasibility.status != scenario.feasibility.status
    
    # Consider "tight" and "feasible" as feasible for the boolean flag,
    # and "infeasible" as infeasible. "unknown" is neither.
    def is_feasible(status: str) -> bool:
        return status in ("feasible", "tight")
    
    baseline_is_feasible = is_feasible(baseline.feasibility.status)
    scenario_is_feasible = is_feasible(scenario.feasibility.status)

    newly_feasible = not baseline_is_feasible and scenario_is_feasible
    newly_infeasible = baseline_is_feasible and not scenario_is_feasible

    # 3. Skills added / removed
    baseline_skills = set(baseline.skills_learning)
    scenario_skills = set(scenario.skills_learning)
    
    added_skills = sorted(list(scenario_skills - baseline_skills))
    removed_skills = sorted(list(baseline_skills - scenario_skills))
    
    # 4. Reordered skills
    baseline_order = [s for s in baseline.skills_learning if s in scenario_skills]
    scenario_order = [s for s in scenario.skills_learning if s in baseline_skills]
    
    reordered_skills = []
    if baseline_order != scenario_order:
        # If the relative order changed, list the skills that changed position
        for bs, ss in zip(baseline_order, scenario_order):
            if bs != ss:
                if bs not in reordered_skills:
                    reordered_skills.append(bs)
                if ss not in reordered_skills:
                    reordered_skills.append(ss)
    
    # 5. Changed resources
    # Map skill_name -> resource_title
    baseline_resource_map = {
        unit.skill_name: unit.resource_title 
        for unit in baseline.units 
        if unit.item_type == "resource" and unit.skill_name
    }
    
    scenario_resource_map = {
        unit.skill_name: unit.resource_title 
        for unit in scenario.units 
        if unit.item_type == "resource" and unit.skill_name
    }
    
    changed_resources = []
    # Only compare for skills present in both paths
    for skill_name in baseline_resource_map:
        if skill_name in scenario_resource_map:
            if baseline_resource_map[skill_name] != scenario_resource_map[skill_name]:
                changed_resources.append(skill_name)
    
    changed_resources.sort()

    return PathDifferences(
        hours_delta=hours_delta,
        weeks_delta=weeks_delta,
        feasibility_changed=feasibility_changed,
        newly_feasible=newly_feasible,
        newly_infeasible=newly_infeasible,
        added_skills=added_skills,
        removed_skills=removed_skills,
        reordered_skills=reordered_skills,
        changed_resources=changed_resources,
    )
