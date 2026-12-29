import logging
from uuid import UUID
from datetime import datetime, timedelta
from typing import Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.db.models import Assessment, AssessmentAttempt, LearnerSkill
from app.services.learner_service import get_active_goal

logger = logging.getLogger(__name__)

def get_or_create_learner_skill(db: Session, learner_id: UUID, skill_id: UUID) -> LearnerSkill:
    ls = db.execute(
        select(LearnerSkill).where(
            LearnerSkill.learner_id == learner_id,
            LearnerSkill.skill_id == skill_id
        )
    ).scalar_one_or_none()
    
    if not ls:
        # Note: target_mastery would normally be populated by skill gap engine.
        ls = LearnerSkill(
            learner_id=learner_id,
            skill_id=skill_id,
            mastery=0.0,
            confidence=0.0,
            evidence_count=0
        )
        db.add(ls)
        db.flush()
    return ls

def update_mastery_from_assessment(
    db: Session,
    learner_id: UUID,
    assessment_id: UUID,
    score: float,
    time_spent_seconds: int = 0
) -> Dict[str, Any]:
    """
    Updates the learner's mastery based on an assessment score.
    Returns the update details and replanning triggers.
    """
    score = max(0.0, min(1.0, score))
    
    # 1. Get assessment
    assessment = db.execute(
        select(Assessment).where(Assessment.id == assessment_id)
    ).scalar_one_or_none()
    
    if not assessment:
        raise ValueError("Assessment not found")
        
    skill_id = assessment.skill_id
    
    # 2. Get learner skill state
    learner_skill = get_or_create_learner_skill(db, learner_id, skill_id)
    previous_mastery = float(learner_skill.mastery)
    previous_confidence = float(learner_skill.confidence)
    previous_evidence_count = int(learner_skill.evidence_count)
    target_mastery = float(learner_skill.target_mastery) if learner_skill.target_mastery is not None else 0.8
    
    # 3. Check for recent repeated attempts on the SAME assessment
    recent_attempts_count = db.execute(
        select(func.count(AssessmentAttempt.id)).where(
            AssessmentAttempt.learner_id == learner_id,
            AssessmentAttempt.assessment_id == assessment_id,
            AssessmentAttempt.completed_at >= datetime.utcnow() - timedelta(hours=24)
        )
    ).scalar() or 0
    
    # 4. Calculate new mastery (EMA)
    if previous_evidence_count == 0:
        new_mastery = score
        alpha_effective = 1.0
    else:
        alpha = max(0.15, 1.0 / (previous_evidence_count + 1))
        # Halve alpha for every recent attempt
        alpha_effective = alpha * (0.5 ** recent_attempts_count)
        
        new_mastery = previous_mastery * (1 - alpha_effective) + (score * alpha_effective)
    
    new_mastery = max(0.0, min(1.0, new_mastery))
    
    # 5. Calculate new confidence
    new_evidence_count = previous_evidence_count + 1
    new_confidence = 1.0 - (0.5 ** new_evidence_count)
    new_confidence = max(0.0, min(1.0, new_confidence))
    
    mastery_delta = abs(new_mastery - previous_mastery)
    
    # 6. Check replanning triggers
    crossed_target = (previous_mastery < target_mastery) and (new_mastery >= target_mastery)
    
    should_replan = False
    replan_reason = "mastery_change_below_threshold"
    
    if crossed_target:
        should_replan = True
        replan_reason = "skill_crossed_target_mastery"
    elif mastery_delta >= 0.30 and new_confidence > 0.50:
        should_replan = True
        replan_reason = "significant_mastery_change"
        
    # 7. Update LearnerSkill
    learner_skill.mastery = new_mastery
    learner_skill.confidence = new_confidence
    learner_skill.evidence_count = new_evidence_count
    learner_skill.last_assessed_at = datetime.utcnow()
    
    # 8. Record Attempt
    attempt = AssessmentAttempt(
        learner_id=learner_id,
        assessment_id=assessment_id,
        score=score,
        completed_at=datetime.utcnow()
    )
    db.add(attempt)
    db.flush()
    
    return {
        "assessment_attempt_id": str(attempt.id),
        "skill_id": str(skill_id),
        "mastery_update": {
            "previous_mastery": round(previous_mastery, 4),
            "new_mastery": round(new_mastery, 4),
            "mastery_delta": round(mastery_delta, 4),
            "target_mastery": target_mastery,
            "confidence": round(new_confidence, 4),
            "evidence_count": new_evidence_count
        },
        "replanned": should_replan,
        "replan_reason": replan_reason
    }
