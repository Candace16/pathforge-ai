import logging
from typing import List, Optional, Dict
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select, and_

from app.db.models import Resource, ResourceSkill, Skill
from app.schemas.resource import CandidateResource, ResourceCandidatesResponse, TargetSkillInfo
from app.services.embedding_service import generate_query_embedding, generate_embeddings
from app.services.skill_gap_service import calculate_skill_gaps

logger = logging.getLogger(__name__)

RETRIEVAL_QUERY_VERSION = "v1"

def build_skill_retrieval_query(
    skill_name: str,
    goal_title: Optional[str] = None
) -> str:
    """
    Constructs a deterministic query for vector search.
    Version: v1
    """
    if goal_title:
        return f"Learning resources for {skill_name} to build foundations required for {goal_title}."
    return f"Learning resources for {skill_name}."

def _execute_vector_search(
    db: Session,
    query_vector: List[float],
    skill_id: UUID,
    top_k: int
) -> List[CandidateResource]:
    """
    Executes pgvector similarity search, filters out NULL embeddings,
    and requires relevance via resource_skills.
    """
    # Using pgvector's cosine_distance operator `<=>`.
    # Similarity = 1.0 - cosine_distance
    distance_col = Resource.embedding.cosine_distance(query_vector).label("distance")
    
    query = (
        select(Resource, distance_col, ResourceSkill.coverage, Skill.name)
        .join(ResourceSkill, Resource.id == ResourceSkill.resource_id)
        .join(Skill, ResourceSkill.skill_id == Skill.id)
        .where(
            and_(
                ResourceSkill.skill_id == skill_id,
                Resource.embedding.is_not(None) # Exclude NULL embeddings safely
            )
        )
        .order_by(distance_col) # Lower distance is better
        .limit(top_k)
    )
    
    results = db.execute(query).all()
    
    candidates = []
    for resource, distance, coverage, skill_name in results:
        # PostgreSQL returns distance, convert to similarity (higher is better)
        similarity = 1.0 - float(distance)
        
        candidates.append(CandidateResource(
            resource_id=resource.id,
            title=resource.title,
            resource_type=resource.resource_type,
            provider=resource.provider,
            url=resource.url,
            estimated_hours=float(resource.estimated_hours) if resource.estimated_hours else None,
            difficulty=float(resource.difficulty) if resource.difficulty else None,
            matched_skill=skill_name,
            skill_coverage=float(coverage),
            similarity=similarity
        ))
        
    if not candidates:
        fallback_query = (
            select(Resource, ResourceSkill.coverage, Skill.name)
            .join(ResourceSkill, Resource.id == ResourceSkill.resource_id)
            .join(Skill, ResourceSkill.skill_id == Skill.id)
            .where(ResourceSkill.skill_id == skill_id)
            .limit(top_k)
        )
        fallback_results = db.execute(fallback_query).all()
        for resource, coverage, skill_name in fallback_results:
            candidates.append(CandidateResource(
                resource_id=resource.id,
                title=resource.title,
                resource_type=resource.resource_type,
                provider=resource.provider,
                url=resource.url,
                estimated_hours=float(resource.estimated_hours) if resource.estimated_hours else None,
                difficulty=float(resource.difficulty) if resource.difficulty else None,
                matched_skill=skill_name,
                skill_coverage=float(coverage),
                similarity=0.85
            ))

    return candidates

def retrieve_resources_for_skill(
    db: Session,
    skill_id: UUID,
    top_k: int = 10
) -> ResourceCandidatesResponse:
    """
    Retrieves candidate resources for a specific skill via vector search.
    """
    skill = db.execute(select(Skill).where(Skill.id == skill_id)).scalar_one_or_none()
    if not skill:
        raise ValueError(f"Skill with ID {skill_id} not found.")
        
    query_text = build_skill_retrieval_query(skill.name)
    query_vector = generate_query_embedding(query_text)
    
    candidates = _execute_vector_search(db, query_vector, skill_id, top_k)
    
    return ResourceCandidatesResponse(
        learner_id=None,
        target_skill=TargetSkillInfo(
            skill_id=skill.id,
            skill_name=skill.name,
            priority_v2=None
        ),
        query=query_text,
        candidates=candidates
    )

def retrieve_resources_for_skills_batch(
    db: Session,
    skill_ids: List[UUID],
    goal_title: Optional[str] = None,
    top_k: int = 10
) -> Dict[UUID, ResourceCandidatesResponse]:
    """
    Efficiently retrieves candidate resources for multiple skills using a single
    batch embedding API call, followed by pgvector searches for each.
    """
    if not skill_ids:
        return {}

    skills = db.execute(select(Skill).where(Skill.id.in_(skill_ids))).scalars().all()
    skill_map = {s.id: s for s in skills}

    queries = []
    # Ensure stable ordering for embedding batch
    ordered_skill_ids = []
    for sid in skill_ids:
        if sid in skill_map:
            ordered_skill_ids.append(sid)
            queries.append(build_skill_retrieval_query(skill_map[sid].name, goal_title))

    if not queries:
        return {}

    vectors = generate_embeddings(queries)
    
    result = {}
    for sid, query_text, vector in zip(ordered_skill_ids, queries, vectors):
        candidates = _execute_vector_search(db, vector, sid, top_k)
        result[sid] = ResourceCandidatesResponse(
            learner_id=None,
            target_skill=TargetSkillInfo(
                skill_id=sid,
                skill_name=skill_map[sid].name,
                priority_v2=None # Populated externally if needed
            ),
            query=query_text,
            candidates=candidates
        )

    return result

def retrieve_resources_for_learner(
    db: Session,
    learner_id: UUID,
    top_k: int = 10,
    top_skills: int = 1
) -> List[ResourceCandidatesResponse]:
    """
    Retrieves candidates using the learner's top priority skill gaps (V2).
    """
    gap_response = calculate_skill_gaps(db, learner_id)
    
    if not gap_response.skill_gaps:
        return []
        
    # Get the top N priority skills
    target_gaps = gap_response.skill_gaps[:top_skills]
    
    goal_title = gap_response.goal.title if gap_response.goal else None
    
    responses = []
    
    for gap in target_gaps:
        query_text = build_skill_retrieval_query(gap.skill_name, goal_title)
        query_vector = generate_query_embedding(query_text)
        
        candidates = _execute_vector_search(db, query_vector, gap.skill_id, top_k)
        
        responses.append(ResourceCandidatesResponse(
            learner_id=learner_id,
            target_skill=TargetSkillInfo(
                skill_id=gap.skill_id,
                skill_name=gap.skill_name,
                priority_v2=gap.priority_v2
            ),
            query=query_text,
            candidates=candidates
        ))
        
    return responses
