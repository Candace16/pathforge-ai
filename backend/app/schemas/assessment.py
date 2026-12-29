"""
PathForge AI — Assessment API schemas for read endpoints and server-side scoring.
"""

from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime


class AssessmentQuestionOption(BaseModel):
    """A single answer option for a question."""
    key: str
    text: str


class AssessmentQuestionResponse(BaseModel):
    """A question within an assessment (correct_answer excluded for client)."""
    id: UUID
    question: str
    options: Optional[List[AssessmentQuestionOption]] = None
    difficulty: Optional[float] = None


class AssessmentQuestionWithAnswer(BaseModel):
    """Full question including correct answer (for server-side grading)."""
    id: UUID
    question: str
    options: Optional[List[AssessmentQuestionOption]] = None
    correct_answer: str
    explanation: Optional[str] = None
    difficulty: Optional[float] = None


class AssessmentSummary(BaseModel):
    """Assessment listing item."""
    id: UUID
    title: str
    description: Optional[str] = None
    skill_id: UUID
    skill_name: Optional[str] = None
    difficulty: Optional[float] = None
    question_count: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssessmentDetail(BaseModel):
    """Full assessment with questions (answers withheld)."""
    id: UUID
    title: str
    description: Optional[str] = None
    skill_id: UUID
    skill_name: Optional[str] = None
    difficulty: Optional[float] = None
    questions: List[AssessmentQuestionResponse]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AnswerSubmission(BaseModel):
    """A single answer in a graded submission."""
    question_id: UUID
    selected_answer: str


class GenerateAssessmentRequest(BaseModel):
    """Request body for LLM-generated assessments.

    Use question_count 10-15 for full assessments, 3-5 for mini
    'check your understanding' checkpoints between learning phases.
    """
    skill_id: Optional[UUID] = None
    skill_name: Optional[str] = None  # used if skill_id not given; skill created if missing
    question_count: int = Field(12, ge=3, le=20)
    title: Optional[str] = None
    mini: bool = False  # mini checkpoint between phases


class GradedSubmissionRequest(BaseModel):
    """Request body for server-side graded assessment submission."""
    answers: List[AnswerSubmission]
    time_spent_seconds: Optional[int] = Field(None, ge=0)


class QuestionResult(BaseModel):
    """Per-question grading result."""
    question_id: UUID
    selected_answer: str
    correct_answer: str
    is_correct: bool
    explanation: Optional[str] = None


class GradedSubmissionResponse(BaseModel):
    """Response from server-side graded assessment."""
    assessment_id: UUID
    skill_id: str
    score: float
    correct_count: int
    total_count: int
    question_results: List[QuestionResult]
    mastery_update: dict
    replanned: bool
    replan_reason: str
    active_path_version: int
    old_path_version: Optional[int] = None
    new_path_version: Optional[int] = None
