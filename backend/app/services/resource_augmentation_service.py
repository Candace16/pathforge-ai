"""
PathForge AI — Recommendation augmentation.

Guarantees that every recommendation surfaced to the learner:
  1. Has a real, working URL (falls back to a targeted search URL).
  2. Covers the learner's stated learning preference (videos, books,
     courses, projects) with genuine platform links.
  3. Fills each skill group up to the requested top_k with curated,
     preference-matched resources when the DB is sparse.

All generated URLs are deterministic platform search links (YouTube,
freeCodeCamp, MDN, Coursera, edX, Khan Academy, GitHub, Exercism), so they
always resolve — no invented deep links.
"""

import uuid
from typing import List, Optional
from urllib.parse import quote_plus

from app.schemas.recommendation import (
    RecommendationsResponse,
    RecommendedResource,
    RecommendationFeatures,
    RecommendationReason,
)

_NEUTRAL_FEATURES = dict(
    semantic_similarity=0.5,
    skill_coverage=0.8,
    prerequisite_fit=0.7,
    difficulty_fit=0.6,
    time_fit=0.6,
    quality=0.7,
    preference_fit=1.0,
    redundancy_penalty=0.0,
)


def _search_url_for(resource_type: str, title: str, skill: str) -> str:
    """Best-effort real search URL for a resource missing its own link."""
    q = quote_plus(f"{title} {skill}".strip())
    rtype = (resource_type or "").lower()
    if rtype == "video":
        return f"https://www.youtube.com/results?search_query={q}"
    if rtype == "course":
        return f"https://www.coursera.org/search?query={q}"
    if rtype == "book":
        return f"https://www.goodreads.com/search?q={q}"
    if rtype == "project":
        return f"https://github.com/search?q={q}&type=repositories"
    if rtype in ("article", "documentation", "tutorial"):
        return f"https://www.google.com/search?q={q}"
    return f"https://www.google.com/search?q={q}"


def _curated_for_skill(skill: str, preference: Optional[str]) -> List[dict]:
    """Curated, always-working resources for a skill, ordered by preference."""
    q = quote_plus(skill)
    videos = [
        dict(
            title=f"{skill} — Full Video Course (YouTube)",
            resource_type="video",
            provider="YouTube",
            url=f"https://www.youtube.com/results?search_query={q}+full+course",
            estimated_hours=6.0,
            reason=f"Top free video tutorials covering {skill}.",
        ),
        dict(
            title=f"{skill} Crash Course — freeCodeCamp",
            resource_type="video",
            provider="freeCodeCamp",
            url=f"https://www.youtube.com/@freecodecamp/search?query={q}",
            estimated_hours=4.0,
            reason="freeCodeCamp's in-depth free video courses.",
        ),
    ]
    articles = [
        dict(
            title=f"{skill} Articles & Guides — freeCodeCamp News",
            resource_type="article",
            provider="freeCodeCamp",
            url=f"https://www.freecodecamp.org/news/search/?query={q}",
            estimated_hours=3.0,
            reason=f"Curated written guides on {skill}.",
        ),
        dict(
            title=f"{skill} — MDN Web Docs Search",
            resource_type="documentation",
            provider="MDN",
            url=f"https://developer.mozilla.org/en-US/search?q={q}",
            estimated_hours=2.0,
            reason="Authoritative reference documentation.",
        ),
    ]
    courses = [
        dict(
            title=f"{skill} Courses — Coursera",
            resource_type="course",
            provider="Coursera",
            url=f"https://www.coursera.org/search?query={q}",
            estimated_hours=15.0,
            reason=f"Structured university-grade courses on {skill}.",
        ),
        dict(
            title=f"{skill} Courses — edX",
            resource_type="course",
            provider="edX",
            url=f"https://www.edx.org/search?q={q}",
            estimated_hours=15.0,
            reason="Free-to-audit courses from top institutions.",
        ),
        dict(
            title=f"{skill} — Khan Academy",
            resource_type="course",
            provider="Khan Academy",
            url=f"https://www.khanacademy.org/search?page_search_query={q}",
            estimated_hours=8.0,
            reason="Free foundational lessons and practice.",
        ),
    ]
    projects = [
        dict(
            title=f"{skill} Practice Projects — GitHub",
            resource_type="project",
            provider="GitHub",
            url=f"https://github.com/search?q={q}+project&type=repositories",
            estimated_hours=10.0,
            reason=f"Real-world {skill} projects to build and study.",
        ),
        dict(
            title=f"{skill} Coding Challenges — HackerRank",
            resource_type="project",
            provider="HackerRank",
            url="https://www.hackerrank.com/domains",
            estimated_hours=5.0,
            reason="Hands-on practice challenges.",
        ),
    ]

    pref = (preference or "").lower()
    if "video" in pref:
        ordered = videos + courses + articles + projects
    elif "book" in pref or "article" in pref:
        ordered = articles + courses + videos + projects
    elif "course" in pref:
        ordered = courses + videos + articles + projects
    elif "project" in pref or "hands" in pref:
        ordered = projects + videos + courses + articles
    else:  # Mixed / unknown — one of each first
        ordered = [videos[0], courses[0], articles[0], projects[0], videos[1], courses[1], articles[1], projects[1], courses[2]]

    return ordered


def _make_synthetic_rec(entry: dict, skill_name: str) -> RecommendedResource:
    return RecommendedResource(
        resource_id=uuid.uuid4(),
        title=entry["title"],
        resource_type=entry["resource_type"],
        provider=entry["provider"],
        url=entry["url"],
        estimated_hours=entry.get("estimated_hours"),
        difficulty=0.5,
        matched_skill=skill_name,
        skill_coverage=0.8,
        similarity=0.5,
        score=0.55,
        features=RecommendationFeatures(**_NEUTRAL_FEATURES),
        reasons=[
            RecommendationReason(
                factor="preference_fit",
                value=1.0,
                message=entry.get("reason", f"Matches your learning preference for {skill_name}."),
            )
        ],
    )


def augment_recommendations(
    groups: List[RecommendationsResponse],
    learning_preference: Optional[str],
    top_k: int,
) -> List[RecommendationsResponse]:
    """
    Post-process recommendation groups:
      - Fill missing URLs with real search URLs.
      - Top up each skill group to top_k with curated preference-matched
        resources (deduplicated by title).
    """
    for group in groups:
        skill_name = group.target_skill.skill_name

        # 1. Ensure every DB-backed rec has a working URL
        fixed = []
        for rec in group.recommendations:
            if not rec.url:
                rec = rec.model_copy(update={
                    "url": _search_url_for(rec.resource_type, rec.title, skill_name)
                })
            fixed.append(rec)
        group.recommendations = fixed

        # 2. Top up with curated resources
        if len(group.recommendations) < top_k:
            existing_titles = {r.title.lower() for r in group.recommendations}
            for entry in _curated_for_skill(skill_name, learning_preference):
                if len(group.recommendations) >= top_k:
                    break
                if entry["title"].lower() in existing_titles:
                    continue
                group.recommendations.append(_make_synthetic_rec(entry, skill_name))
                existing_titles.add(entry["title"].lower())

    return groups
