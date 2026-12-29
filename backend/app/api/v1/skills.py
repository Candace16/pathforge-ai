from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List

from app.db.session import get_db
from app.services.prerequisite_service import build_skill_graph

router = APIRouter(prefix="/skills", tags=["Skills"])

@router.get("/{skill_id}/prerequisites", response_model=List[UUID])
def get_skill_prerequisites(skill_id: UUID, db: Session = Depends(get_db)):
    """
    Returns the immediate prerequisite nodes for a given skill.
    Direction: prerequisite -> dependent
    This endpoint returns the incoming prerequisite edges.
    """
    graph = build_skill_graph(db)
    
    if skill_id not in graph.graph:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found in graph."
        )
        
    return graph.get_prerequisites(skill_id)

@router.get("/{skill_id}/dependents", response_model=List[UUID])
def get_skill_dependents(skill_id: UUID, db: Session = Depends(get_db)):
    """
    Returns the immediate dependent nodes for a given skill.
    Direction: prerequisite -> dependent
    This endpoint returns the outgoing dependent edges.
    """
    graph = build_skill_graph(db)
    
    if skill_id not in graph.graph:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found in graph."
        )
        
    return graph.get_direct_dependents(skill_id)
