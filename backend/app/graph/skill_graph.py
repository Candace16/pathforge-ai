import networkx as nx
from typing import List, Set
from uuid import UUID

class SkillGraph:
    """
    Directed graph representing skill prerequisites.
    Edge direction: prerequisite_skill_id -> dependent_skill_id
    """
    def __init__(self):
        self.graph = nx.DiGraph()

    def add_edge(self, prerequisite_id: UUID, dependent_id: UUID):
        """Adds a prerequisite -> dependent relationship to the graph."""
        self.graph.add_edge(prerequisite_id, dependent_id)

    def validate(self):
        """
        Validates that the graph has no self loops and is a Directed Acyclic Graph (DAG).
        Raises ValueError if invalid, identifying the offending cycle.
        """
        # 1. No self loops
        self_loops = list(nx.nodes_with_selfloops(self.graph))
        if self_loops:
            raise ValueError(f"Graph contains self-loops at nodes: {self_loops}")

        # 2. DAG validation
        if not nx.is_directed_acyclic_graph(self.graph):
            # Only if invalid, find a cycle to report
            try:
                cycle = nx.find_cycle(self.graph, orientation="original")
                raise ValueError(f"Graph contains a cycle: {cycle}")
            except nx.NetworkXNoCycle:
                raise ValueError("Graph is not a DAG, but no simple cycle found.")

    def get_prerequisites(self, skill_id: UUID) -> List[UUID]:
        """Returns immediate prerequisites (predecessors) for a given skill."""
        if skill_id not in self.graph:
            return []
        return list(self.graph.predecessors(skill_id))

    def get_direct_dependents(self, skill_id: UUID) -> List[UUID]:
        """Returns immediate dependents (successors) for a given skill."""
        if skill_id not in self.graph:
            return []
        return list(self.graph.successors(skill_id))

    def get_all_prerequisites(self, skill_id: UUID) -> Set[UUID]:
        """Returns all transitive prerequisites (ancestors) for a given skill."""
        if skill_id not in self.graph:
            return set()
        return nx.ancestors(self.graph, skill_id)

    def get_all_dependents(self, skill_id: UUID) -> Set[UUID]:
        """Returns all transitive dependents (descendants) for a given skill."""
        if skill_id not in self.graph:
            return set()
        return nx.descendants(self.graph, skill_id)

    def is_prerequisite(self, prerequisite_id: UUID, skill_id: UUID) -> bool:
        """Checks if prerequisite_id is a transitive prerequisite of skill_id."""
        if prerequisite_id not in self.graph or skill_id not in self.graph:
            return False
        return nx.has_path(self.graph, prerequisite_id, skill_id)

    def get_topological_order(self) -> List[UUID]:
        """Returns a valid topological sort of the graph."""
        return list(nx.topological_sort(self.graph))

    def get_required_skill_closure(self, target_skill_ids: List[UUID]) -> Set[UUID]:
        """
        Returns the set of target skills PLUS all prerequisite ancestors required to reach them.
        """
        closure = set(target_skill_ids)
        for skill_id in target_skill_ids:
            if skill_id in self.graph:
                closure.update(nx.ancestors(self.graph, skill_id))
        return closure

    @property
    def node_count(self) -> int:
        return self.graph.number_of_nodes()
        
    @property
    def edge_count(self) -> int:
        return self.graph.number_of_edges()
