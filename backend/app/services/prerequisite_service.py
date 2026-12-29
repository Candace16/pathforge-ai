from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Dict, Any, List
from uuid import UUID

from app.db.models import SkillPrerequisite, Skill
from app.graph.skill_graph import SkillGraph


def build_skill_graph(db: Session) -> SkillGraph:
    """Builds the prerequisite graph from the database."""
    graph = SkillGraph()
    
    edges = db.execute(select(SkillPrerequisite)).scalars().all()
    for edge in edges:
        graph.add_edge(edge.prerequisite_skill_id, edge.skill_id)
        
    return graph

def calculate_downstream_impact(
    graph: SkillGraph, 
    target_skill_importances: Dict[UUID, float],
    all_skills_map: Dict[UUID, str]
) -> Dict[UUID, Dict[str, Any]]:
    """
    Calculates downstream impact for each skill in the target_skills set.
    
    raw_impact(skill) = sum(importance(descendant) for descendant in relevant target descendants)
    
    Returns a dictionary mapping skill_id to its impact metrics:
    {
        skill_id: {
            "raw_impact": float,
            "normalized_impact": float,
            "impacting_downstream_skills": List[str]
        }
    }
    """
    target_skill_ids = set(target_skill_importances.keys())
    results = {}
    
    max_raw_impact = 0.0
    min_raw_impact = float('inf')
    
    for skill_id in target_skill_ids:
        # Find all descendants in the graph
        descendants = graph.get_all_dependents(skill_id)
        
        # Filter: Only count descendants that are actually required for the target role
        relevant_descendants = descendants.intersection(target_skill_ids)
        
        raw_impact = 0.0
        impacting_skill_names = []
        
        for desc_id in relevant_descendants:
            importance = target_skill_importances.get(desc_id, 0.0)
            raw_impact += importance
            
            # Map name for explainability
            if desc_id in all_skills_map:
                impacting_skill_names.append(all_skills_map[desc_id])
                
        results[skill_id] = {
            "raw_impact": raw_impact,
            "impacting_downstream_skills": impacting_skill_names
        }
        
        if raw_impact > max_raw_impact:
            max_raw_impact = raw_impact
        if raw_impact < min_raw_impact:
            min_raw_impact = raw_impact

    # Normalize (Min-Max scaling)
    range_impact = max_raw_impact - min_raw_impact
    
    for skill_id, data in results.items():
        if range_impact > 0:
            data["normalized_impact"] = (data["raw_impact"] - min_raw_impact) / range_impact
        else:
            # Handle max == min without division by zero
            data["normalized_impact"] = 0.0
            
    return results
