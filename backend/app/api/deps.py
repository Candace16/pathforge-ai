import httpx
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from uuid import UUID

from app.db.session import get_db
from app.config import settings
from app.db.models.profile import Profile

from app.api.devices import linked_user
security = HTTPBearer(auto_error=False)

def get_current_auth_user_id(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(security), db: Session = Depends(get_db)) -> UUID:
    if credentials is None:
        uid = linked_user(request, db)
        if not uid:
            raise HTTPException(401, "Not authenticated")
        return uid
    return verify_supabase(credentials)


def verify_supabase(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())) -> UUID:
    """
    Validates the Supabase JWT and returns the authenticated user's UUID.
    Uses the Supabase Auth REST API for verification.
    """
    token = credentials.credentials
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    try:
        # Call Supabase Auth API to verify token and get user
        response = httpx.get(
            f"{settings.SUPABASE_URL}/auth/v1/user",
            headers={
                "Authorization": f"Bearer {token}",
                "apikey": settings.SUPABASE_ANON_KEY
            },
            timeout=5.0
        )
        
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        user_data = response.json()
        user_id = user_data.get("id")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User identity not found in token",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        return UUID(user_id)
        
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service unavailable"
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user ID format in token",
            headers={"WWW-Authenticate": "Bearer"},
        )

def get_current_learner_id(
    db: Session = Depends(get_db),
    auth_user_id: UUID = Depends(get_current_auth_user_id)
) -> UUID:
    """
    Resolves the authenticated User ID to the internal PathForge Profile ID.
    """
    profile = db.query(Profile).filter(Profile.user_id == auth_user_id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner profile not found for the authenticated user."
        )
    return profile.id


def require_owner(learner_id: UUID, current: UUID = Depends(get_current_learner_id)):
    if learner_id != current:
        raise HTTPException(status_code=403, detail="Access denied")


def require_assessment_owner(learner_id: UUID | None = None,
                             current: UUID = Depends(get_current_learner_id)):
    if learner_id is not None:
        require_owner(learner_id, current)
