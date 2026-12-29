"""
PathForge AI — FastAPI application with database health-check endpoints.

Endpoints:
  GET /health     — application liveness check
  GET /health/db  — database connectivity check (executes SELECT 1)
"""

import os
from fastapi.responses import JSONResponse
from app.api.deps import require_owner, require_assessment_owner
from fastapi import FastAPI, APIRouter, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.v1.learners import router as learners_router
from app.api.v1.skills import router as skills_router
from app.api.v1.resources import router as resources_router
from app.api.v1.paths import router as paths_router
from app.api.v1.assistant import router as assistant_router
from app.api.v1.assessments import router as assessments_router
from app.api.v1 import roles

app = FastAPI(
    title="PathForge AI",
    description="AI-Powered Personalized Learning Path Recommender API",
    version="0.1.0",
)

# CORS — restricted to frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:5174,http://localhost:5175").split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.api.device_approval import router as device_router
app.include_router(device_router, prefix="/api/v1")
api_router = APIRouter()
app.include_router(learners_router, prefix="/api/v1")
app.include_router(skills_router, prefix="/api/v1")
app.include_router(resources_router, prefix="/api/v1")
api_router.include_router(roles.router)
app.include_router(api_router, prefix="/api/v1")
app.include_router(paths_router, dependencies=[Depends(require_owner)], prefix="/api/v1")
app.include_router(assistant_router, prefix="/api/v1")
app.include_router(assessments_router, dependencies=[Depends(require_assessment_owner)], prefix="/api/v1")


@app.get("/health")
def health_check():
    """Application liveness check."""
    return {"status": "ok"}


@app.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    """Database connectivity check — executes a simple query."""
    try:
        result = db.execute(text("SELECT 1")).scalar()
        if result == 1:
            return {"status": "ok", "database": "connected"}
        return JSONResponse({"status": "error"}, status_code=503)
    except Exception:
        return JSONResponse({"status": "error", "database": "disconnected"}, status_code=503)

