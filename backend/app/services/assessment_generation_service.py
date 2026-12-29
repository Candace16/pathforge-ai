"""
PathForge AI — LLM assessment generation.

Generates quizzes for a skill via Gemini with an explicit difficulty
progression (questions start easy and get harder). Supports full
assessments (10-15 questions) and mini checkpoint quizzes (3-5 questions)
used between learning phases.
"""

import json
import logging
import uuid
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Assessment, AssessmentQuestion, Skill

logger = logging.getLogger(__name__)


class GeneratedQuestion(BaseModel):
    question: str = Field(description="The question text")
    options: List[str] = Field(description="Exactly 4 answer options", min_length=2, max_length=6)
    correct_index: int = Field(description="0-based index of the correct option", ge=0, le=5)
    explanation: str = Field(description="One-sentence explanation of the correct answer")
    difficulty: float = Field(description="0.0 (easiest) to 1.0 (hardest)", ge=0.0, le=1.0)


class GeneratedQuiz(BaseModel):
    title: str = Field(description="Short quiz title")
    description: str = Field(description="One-sentence quiz description")
    questions: List[GeneratedQuestion]


def _resolve_skill(db: Session, skill_id: Optional[UUID], skill_name: Optional[str]) -> Skill:
    if skill_id:
        skill = db.query(Skill).filter(Skill.id == skill_id).first()
        if skill:
            return skill
        raise ValueError(f"Skill {skill_id} not found.")
    if skill_name:
        clean = skill_name.strip()
        skill = db.query(Skill).filter(Skill.name.ilike(clean)).first()
        if skill:
            return skill
        skill = Skill(
            id=uuid.uuid4(),
            name=clean,
            description=f"Skill: {clean}",
            category="General",
        )
        db.add(skill)
        db.flush()
        return skill
    raise ValueError("Provide skill_id or skill_name.")


def generate_assessment_for_skill(
    db: Session,
    skill_id: Optional[UUID] = None,
    skill_name: Optional[str] = None,
    question_count: int = 12,
    title: Optional[str] = None,
    mini: bool = False,
) -> Assessment:
    """
    Generate and persist a quiz for a skill using Gemini.
    Questions follow a difficulty progression: easy → medium → hard.
    Raises ValueError when the LLM is unavailable or output is unparseable.
    """
    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY not configured for assessment generation.")

    skill = _resolve_skill(db, skill_id, skill_name)

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    quiz_kind = (
        "a short comprehension checkpoint (mini-assessment)"
        if mini else "a thorough skill assessment"
    )

    prompt = f"""
You are an expert educator. Create {quiz_kind} for the skill: "{skill.name}".

Requirements:
- Exactly {question_count} multiple-choice questions, each with 4 options.
- STRICT difficulty progression: the first questions must be fundamentals
  (difficulty 0.1-0.3), the middle intermediate (0.4-0.6), and the final
  questions advanced/applied (0.7-0.95). Difficulty values must be
  non-decreasing across the question list.
- Each question tests practical understanding, not trivia.
- Include a one-sentence explanation for each correct answer.
- Options must be plausible; only one is correct.
"""

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=GeneratedQuiz,
        temperature=0.4,
    )

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=config,
    )

    try:
        quiz = GeneratedQuiz.model_validate(json.loads(response.text))
    except Exception as e:
        logger.error(f"Failed to parse generated quiz: {e}")
        raise ValueError(f"Assessment generation returned unparseable data: {e}")

    if not quiz.questions:
        raise ValueError("Assessment generation returned no questions.")

    # Enforce difficulty progression regardless of model output
    sorted_questions = sorted(quiz.questions, key=lambda q: q.difficulty)

    avg_difficulty = sum(q.difficulty for q in sorted_questions) / len(sorted_questions)

    assessment = Assessment(
        id=uuid.uuid4(),
        title=title or quiz.title or f"{skill.name} {'Checkpoint' if mini else 'Assessment'}",
        description=quiz.description or f"AI-generated {'mini ' if mini else ''}assessment for {skill.name}.",
        skill_id=skill.id,
        difficulty=round(avg_difficulty, 2),
    )
    db.add(assessment)
    db.flush()

    option_keys = ["a", "b", "c", "d", "e", "f"]
    for gq in sorted_questions:
        options = {option_keys[i]: opt for i, opt in enumerate(gq.options)}
        correct_idx = min(max(gq.correct_index, 0), len(gq.options) - 1)
        q = AssessmentQuestion(
            id=uuid.uuid4(),
            assessment_id=assessment.id,
            question=gq.question,
            options=options,
            correct_answer=option_keys[correct_idx],
            explanation=gq.explanation,
            difficulty=gq.difficulty,
        )
        db.add(q)

    db.commit()
    db.refresh(assessment)
    return assessment
