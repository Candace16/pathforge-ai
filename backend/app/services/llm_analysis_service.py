"""
PathForge AI — LLM-powered What-If scenario analysis.

Takes the numerical baseline/scenario comparison from the simulator and asks
Gemini for a realistic, human-physiology-aware feasibility assessment
(learning fatigue, spaced repetition, burnout risk, schedule sustainability).

If Gemini is unavailable, a deterministic heuristic produces a reasonable
analysis so the endpoint never fails.
"""

import json
import logging
from typing import Optional

from pydantic import BaseModel, Field

from app.config import settings
from app.schemas.simulation import PathSummaryStats

logger = logging.getLogger(__name__)


class ScenarioAnalysis(BaseModel):
    feasibility_score: int = Field(description="0-100: how realistic and sustainable the scenario is for a human learner", ge=0, le=100)
    verdict: str = Field(description="One of: sustainable, ambitious, risky, burnout")
    analysis: str = Field(description="3-6 sentence nuanced assessment covering fatigue, retention, burnout risk, and schedule sustainability")


def _heuristic_analysis(scenario: PathSummaryStats) -> ScenarioAnalysis:
    """Deterministic fallback when the LLM is unavailable."""
    hours = scenario.weekly_learning_hours or 8.0
    if hours <= 10:
        score, verdict = 85, "sustainable"
        msg = (
            f"At {hours:.0f} hours/week this pace is sustainable long-term. "
            "It leaves room for spaced repetition and rest, which improves retention. "
            f"Expect roughly {scenario.estimated_weeks:.0f} weeks to completion — "
            "consistency matters more than intensity at this level."
        )
    elif hours <= 20:
        score, verdict = 65, "ambitious"
        msg = (
            f"{hours:.0f} hours/week is an ambitious but workable pace if learning is "
            "your main focus. Watch for diminishing returns after long sessions — "
            "split study into shorter blocks with breaks. "
            f"Completion in about {scenario.estimated_weeks:.0f} weeks is plausible, "
            "but build in one light week per month to consolidate."
        )
    else:
        score, verdict = 35, "burnout"
        msg = (
            f"{hours:.0f} hours/week exceeds what most learners sustain: beyond ~20 "
            "hours weekly, fatigue sharply reduces retention and burnout risk rises. "
            "The calendar math looks fast, but the effective learning rate will drop. "
            "Consider 15-18 hours/week — you'll likely finish nearly as fast with far "
            "better retention."
        )
    return ScenarioAnalysis(feasibility_score=score, verdict=verdict, analysis=msg)


def analyze_scenario(
    goal_title: str,
    experience_level: Optional[str],
    baseline: PathSummaryStats,
    scenario: PathSummaryStats,
) -> ScenarioAnalysis:
    """LLM analysis of a what-if scenario. Never raises — falls back to heuristic."""
    if not settings.GEMINI_API_KEY:
        return _heuristic_analysis(scenario)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        prompt = f"""
You are an expert learning-science coach. A learner with goal "{goal_title}"
(experience: {experience_level or 'Beginner'}) is considering a schedule change.

Current plan: {baseline.weekly_learning_hours or 'unknown'}h/week,
  ~{baseline.estimated_hours:.0f} total hours, ~{baseline.estimated_weeks:.0f} weeks,
  feasibility: {baseline.feasibility_status}
Scenario: {scenario.weekly_learning_hours or 'unknown'}h/week,
  ~{scenario.estimated_hours:.0f} total hours, ~{scenario.estimated_weeks:.0f} weeks,
  feasibility: {scenario.feasibility_status}

Generate a realistic analysis considering:
1. Human learning fatigue (diminishing returns above ~20h/week)
2. Optimal spacing for memory retention
3. Risk of burnout at high hours
4. Likelihood of maintaining the schedule long-term
5. Quality of learning vs speed tradeoff

Provide a nuanced, realistic assessment (3-6 sentences), a feasibility score
(0-100), and a verdict (sustainable | ambitious | risky | burnout).
"""

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ScenarioAnalysis,
            temperature=0.4,
        )

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=config,
        )
        return ScenarioAnalysis.model_validate(json.loads(response.text))
    except Exception as e:  # noqa: BLE001 — analysis must never break simulation
        logger.warning(f"LLM scenario analysis failed, using heuristic: {e}")
        return _heuristic_analysis(scenario)
