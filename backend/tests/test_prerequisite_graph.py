import pytest
from uuid import uuid4

from app.graph.skill_graph import SkillGraph
from app.services.prerequisite_service import calculate_downstream_impact

def test_graph_construction_and_validation():
    g = SkillGraph()
    skill_a = uuid4()
    skill_b = uuid4()
    skill_c = uuid4()
    
    # A -> B -> C
    g.add_edge(skill_a, skill_b)
    g.add_edge(skill_b, skill_c)
    
    g.validate() # Should not raise
    
    assert g.node_count == 3
    assert g.edge_count == 2
    
def test_no_self_loops():
    g = SkillGraph()
    skill_a = uuid4()
    
    g.add_edge(skill_a, skill_a)
    
    with pytest.raises(ValueError, match="self-loops"):
        g.validate()

def test_cycle_detection():
    g = SkillGraph()
    skill_a = uuid4()
    skill_b = uuid4()
    
    g.add_edge(skill_a, skill_b)
    g.add_edge(skill_b, skill_a)
    
    with pytest.raises(ValueError, match="cycle"):
        g.validate()

def test_prerequisite_closure():
    g = SkillGraph()
    skill_a = uuid4()
    skill_b = uuid4()
    skill_c = uuid4()
    
    # A -> B -> C
    g.add_edge(skill_a, skill_b)
    g.add_edge(skill_b, skill_c)
    
    # Target is C
    closure = g.get_required_skill_closure([skill_c])
    
    # Closure should include A, B, and C
    assert skill_c in closure
    assert skill_b in closure
    assert skill_a in closure

def test_downstream_impact_and_normalization():
    g = SkillGraph()
    skill_a = uuid4() # e.g. Math
    skill_b = uuid4() # e.g. Stats
    skill_c = uuid4() # e.g. ML
    skill_d = uuid4() # Unrelated skill not in role
    
    g.add_edge(skill_a, skill_b)
    g.add_edge(skill_b, skill_c)
    g.add_edge(skill_b, skill_d) # B is prereq to D, but D is not required
    
    # Target importances
    importances = {
        skill_a: 0.5,
        skill_b: 0.8,
        skill_c: 0.9
        # Note: skill_d is not in target importances
    }
    
    all_names = {
        skill_a: "Math",
        skill_b: "Stats",
        skill_c: "ML",
        skill_d: "Unrelated"
    }
    
    impacts = calculate_downstream_impact(g, importances, all_names)
    
    # Impact of A: should sum importance of B and C (0.8 + 0.9 = 1.7)
    assert impacts[skill_a]["raw_impact"] == pytest.approx(1.7)
    assert set(impacts[skill_a]["impacting_downstream_skills"]) == {"Stats", "ML"}
    
    # Impact of B: should sum importance of C (0.9). 
    # Must NOT include D, because D is not in `importances` map (not required for role)
    assert impacts[skill_b]["raw_impact"] == 0.9
    assert impacts[skill_b]["impacting_downstream_skills"] == ["ML"]
    
    # Impact of C: 0.0
    assert impacts[skill_c]["raw_impact"] == 0.0
    
    # Normalization check
    # Max raw is 1.7 (skill_a)
    # Min raw is 0.0 (skill_c)
    assert impacts[skill_a]["normalized_impact"] == 1.0
    assert impacts[skill_b]["normalized_impact"] == (0.9 - 0.0) / (1.7 - 0.0)
    assert impacts[skill_c]["normalized_impact"] == 0.0

def test_equal_impact_normalization():
    # Test normalization when max == min does not divide by zero
    g = SkillGraph()
    skill_a = uuid4()
    
    # No edges, so all impacts are 0.0
    importances = {skill_a: 0.5}
    
    impacts = calculate_downstream_impact(g, importances, {skill_a: "Skill"})
    
    assert impacts[skill_a]["raw_impact"] == 0.0
    assert impacts[skill_a]["normalized_impact"] == 0.0
