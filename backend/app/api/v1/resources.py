from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.db.session import get_db
from app.schemas.resource import ResourceCandidatesResponse
from app.services.resource_retrieval_service import retrieve_resources_for_skill

router = APIRouter(prefix="/resources", tags=["Resources"])

@router.get("/search", response_model=ResourceCandidatesResponse)
def search_resources_by_skill(
    skill_id: UUID = Query(..., description="The ID of the skill to retrieve candidates for."),
    top_k: int = Query(10, ge=1, le=50, description="Max number of candidate resources to return."),
    db: Session = Depends(get_db)
):
    """
    Executes a vector search for a specific skill and returns candidate resources.
    Filters to ensure returned resources map to the requested skill.
    """
    try:
        return retrieve_resources_for_skill(db, skill_id, top_k)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
