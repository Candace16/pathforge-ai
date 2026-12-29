from app.api.deps import get_current_auth_user_id
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db
from app.db.models.role import Role
from app.schemas.role import RoleResponse, RoleResolveRequest, RoleResolveResponse
from app.services.role_generation_service import generate_role_from_goal
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/roles", tags=["Roles"])

@router.get("", response_model=List[RoleResponse])
def get_roles(db: Session = Depends(get_db)):
    """Retrieve all available seeded target roles."""
    roles = db.query(Role).all()
    return roles

@router.post("/resolve", dependencies=[Depends(get_current_auth_user_id)], response_model=RoleResolveResponse)
def resolve_role(request: RoleResolveRequest, db: Session = Depends(get_db)):
    """
    Deterministically matches a natural language goal to a target role.
    """
    roles = db.query(Role).all()
    goal = request.goal_description.lower()
    
    # Simple keyword heuristics
    matches = []
    for role in roles:
        role_name_lower = role.name.lower()
        score = 0
        if role_name_lower in goal:
            score += 0.8
        elif "ml" in goal and "ml engineer" == role_name_lower:
            score += 0.8
        elif "data" in goal and "data scientist" == role_name_lower:
            score += 0.6
        elif "ai" in goal and "ai engineer" == role_name_lower:
            score += 0.6
        
        if score > 0:
            matches.append((score, role))
            
    matches.sort(key=lambda x: x[0], reverse=True)
    
    if matches and matches[0][0] >= 0.8:
        # High confidence match
        return RoleResolveResponse(
            candidate_role=matches[0][1],
            confidence=matches[0][0],
            reason="Strong keyword match found in your goal.",
            multiple_candidates=[]
        )
    else:
        # Attempt to dynamically generate a role since there's no strong match
        try:
            generated_role = generate_role_from_goal(db, request.goal_description)
            return RoleResolveResponse(
                candidate_role=generated_role,
                confidence=1.0,
                reason="We generated a custom personalized role specifically for your goal.",
                multiple_candidates=roles # Provide the defaults as alternatives just in case
            )
        except Exception as e:
            logger.error(f"Failed to generate custom role: {e}")
            if matches:
                # Fallback to top candidates
                return RoleResolveResponse(
                    candidate_role=None,
                    confidence=matches[0][0],
                    reason="We found a few related roles based on your goal.",
                    multiple_candidates=[m[1] for m in matches]
                )
            else:
                # Complete fallback
                return RoleResolveResponse(
                    candidate_role=None,
                    confidence=0.0,
                    reason="We couldn't determine a specific role, please choose from the available paths.",
                    multiple_candidates=roles
                )
