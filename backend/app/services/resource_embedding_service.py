import logging
from typing import List
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.config import settings
from app.db.models import Resource, ResourceSkill, Skill
from app.services.embedding_service import build_resource_embedding_text, generate_embedding

logger = logging.getLogger(__name__)

def _is_embedding_up_to_date(resource: Resource) -> bool:
    """Checks if the resource already has a valid embedding for the current configuration."""
    if not resource.embedding:
        return False
        
    meta = resource.metadata_ or {}
    return (
        meta.get("embedding_model") == settings.EMBEDDING_MODEL and
        meta.get("embedding_dimensions") == settings.EMBEDDING_DIMENSIONS and
        meta.get("embedding_version") == settings.EMBEDDING_VERSION and
        meta.get("embedding_source_version") == "resource-text-v1"
    )

def _get_resource_skill_names(db: Session, resource_id: UUID) -> List[str]:
    """Fetches skill names associated with a resource."""
    query = (
        select(Skill.name)
        .join(ResourceSkill, ResourceSkill.skill_id == Skill.id)
        .where(ResourceSkill.resource_id == resource_id)
    )
    return db.execute(query).scalars().all()

def embed_resource(db: Session, resource: Resource, force: bool = False) -> bool:
    """
    Generates and saves embedding for a single resource.
    Returns True if an embedding was generated, False if skipped.
    """
    if not force and _is_embedding_up_to_date(resource):
        return False
        
    skill_names = _get_resource_skill_names(db, resource.id)
    text = build_resource_embedding_text(resource, skill_names)
    
    logger.info(f"Generating embedding for resource {resource.id} ({resource.title})")
    
    vector = generate_embedding(text)
    
    resource.embedding = vector
    
    # Update metadata safely
    if resource.metadata_ is None:
        resource.metadata_ = {}
        
    resource.metadata_["embedding_model"] = settings.EMBEDDING_MODEL
    resource.metadata_["embedding_dimensions"] = settings.EMBEDDING_DIMENSIONS
    resource.metadata_["embedding_version"] = settings.EMBEDDING_VERSION
    resource.metadata_["embedding_source_version"] = "resource-text-v1"
    
    db.commit()
    return True

def embed_resources(db: Session, resource_ids: List[UUID], force: bool = False) -> int:
    """
    Embeds specific resources. Returns count of successfully embedded resources.
    """
    count = 0
    resources = db.execute(select(Resource).where(Resource.id.in_(resource_ids))).scalars().all()
    
    for resource in resources:
        if embed_resource(db, resource, force):
            count += 1
            
    return count

def embed_all_resources(db: Session, force: bool = False) -> int:
    """
    Embeds all resources in the database. Returns count of successfully embedded resources.
    """
    count = 0
    resources = db.execute(select(Resource)).scalars().all()
    
    for resource in resources:
        if embed_resource(db, resource, force):
            count += 1
            
    return count
