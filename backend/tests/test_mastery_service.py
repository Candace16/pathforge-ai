import pytest
from uuid import uuid4
from unittest.mock import MagicMock, patch

from app.services.mastery_service import update_mastery_from_assessment, get_or_create_learner_skill
from app.db.models import LearnerSkill, Assessment

def test_initial_assessment_mastery():
    db = MagicMock()
    learner_id = uuid4()
    assessment_id = uuid4()
    skill_id = uuid4()
    
    mock_assessment = Assessment(id=assessment_id, skill_id=skill_id)
    
    # 1. db.execute for Assessment -> returns mock_assessment
    # 2. db.execute for LearnerSkill -> returns None (creates new)
    # 3. db.execute for recent attempts count -> returns 0
    mock_res_1 = MagicMock()
    mock_res_1.scalar_one_or_none.return_value = mock_assessment
    
    mock_res_2 = MagicMock()
    mock_res_2.scalar_one_or_none.return_value = None
    
    mock_res_3 = MagicMock()
    mock_res_3.scalar.return_value = 0
    
    db.execute.side_effect = [mock_res_1, mock_res_2, mock_res_3]
    
    result = update_mastery_from_assessment(db, learner_id, assessment_id, score=0.8)
    
    assert result["mastery_update"]["previous_mastery"] == 0.0
    assert result["mastery_update"]["new_mastery"] == 0.8
    assert result["mastery_update"]["evidence_count"] == 1
    assert result["mastery_update"]["confidence"] == 0.5

def test_repeated_assessment_ema():
    db = MagicMock()
    learner_id = uuid4()
    assessment_id = uuid4()
    skill_id = uuid4()
    
    mock_assessment = Assessment(id=assessment_id, skill_id=skill_id)
    ls = LearnerSkill(
        learner_id=learner_id,
        skill_id=skill_id,
        mastery=0.6,
        confidence=0.5,
        evidence_count=1,
        target_mastery=0.8
    )
    
    # 1. db.execute for Assessment -> returns mock_assessment
    # 2. db.execute for LearnerSkill -> returns ls
    # 3. db.execute for recent attempts count -> returns 1
    mock_res_1 = MagicMock()
    mock_res_1.scalar_one_or_none.return_value = mock_assessment
    
    mock_res_2 = MagicMock()
    mock_res_2.scalar_one_or_none.return_value = ls
    
    mock_res_3 = MagicMock()
    mock_res_3.scalar.return_value = 1
    
    db.execute.side_effect = [mock_res_1, mock_res_2, mock_res_3]
    
    result = update_mastery_from_assessment(db, learner_id, assessment_id, score=0.8)
    
    assert result["mastery_update"]["evidence_count"] == 2
    assert round(result["mastery_update"]["new_mastery"], 4) == 0.6500

def test_replanning_triggers():
    db = MagicMock()
    learner_id = uuid4()
    assessment_id = uuid4()
    skill_id = uuid4()
    
    mock_assessment = Assessment(id=assessment_id, skill_id=skill_id)
    ls = LearnerSkill(
        learner_id=learner_id,
        skill_id=skill_id,
        mastery=0.7,
        confidence=0.6,
        evidence_count=3,
        target_mastery=0.8
    )
    
    # Run 1: Score 0.75
    mock_res_1 = MagicMock()
    mock_res_1.scalar_one_or_none.return_value = mock_assessment
    mock_res_2 = MagicMock()
    mock_res_2.scalar_one_or_none.return_value = ls
    mock_res_3 = MagicMock()
    mock_res_3.scalar.return_value = 0
    
    db.execute.side_effect = [mock_res_1, mock_res_2, mock_res_3]
    
    res = update_mastery_from_assessment(db, learner_id, assessment_id, score=0.75)
    assert not res["replanned"]
    
    # Run 2: Score 0.99
    ls2 = LearnerSkill(
        learner_id=learner_id,
        skill_id=skill_id,
        mastery=0.75,
        confidence=0.6,
        evidence_count=3,
        target_mastery=0.8
    )
    
    mock_res_1b = MagicMock()
    mock_res_1b.scalar_one_or_none.return_value = mock_assessment
    mock_res_2b = MagicMock()
    mock_res_2b.scalar_one_or_none.return_value = ls2
    mock_res_3b = MagicMock()
    mock_res_3b.scalar.return_value = 0
    
    db.execute.side_effect = [mock_res_1b, mock_res_2b, mock_res_3b]
    
    res2 = update_mastery_from_assessment(db, learner_id, assessment_id, score=0.99)
    assert res2["replanned"]
    assert res2["replan_reason"] == "skill_crossed_target_mastery"
