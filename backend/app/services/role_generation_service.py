import uuid
import json
import logging
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import List, Optional

from app.db.models.role import Role, RoleSkill
from app.db.models.skill import Skill, SkillPrerequisite
from app.db.models.resource import Resource, ResourceSkill
from app.config import settings

logger = logging.getLogger(__name__)

class GeneratedResource(BaseModel):
    title: str = Field(description="Title of the learning resource, course, book, or project")
    resource_type: str = Field(description="Must be one of: course, video, article, book, project, documentation, tutorial, assessment")
    provider: str = Field(description="Provider or author, e.g. Coursera, Udemy, Official Docs, GitHub, O'Reilly")
    estimated_hours: float = Field(default=10.0, description="Estimated completion time in hours")
    description: Optional[str] = Field(default="", description="Short description of the resource")

class GeneratedSkill(BaseModel):
    skill_name: str = Field(description="Standardized name of the skill, e.g. Rust, Linear Algebra, Game Engine Architecture")
    importance: float = Field(description="Importance for this role (0.1 to 1.0)", ge=0.1, le=1.0)
    target_mastery: float = Field(description="Required target mastery level (0.1 to 1.0)", ge=0.1, le=1.0)
    resources: List[GeneratedResource] = Field(default_factory=list, description="1-2 recommended learning resources or projects for this skill")
    prerequisite_skill_names: List[str] = Field(default_factory=list, description="Names of other skills from this list that must be learned before this skill")

class GeneratedRole(BaseModel):
    role_name: str
    description: str
    skills: List[GeneratedSkill]

def generate_role_from_goal(db: Session, goal_description: str) -> Role:
    from google import genai
    from google.genai import types

    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY not configured for role generation.")

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    
    prompt = f"""
    You are an expert career and curriculum designer.
    The user wants to achieve this goal: "{goal_description}"
    
    Generate a precise target role for this goal.
    Include a clear, inspiring description.
    Generate a comprehensive curriculum of 8-12 core skills required for this role.
    For each skill:
    - Provide its relative importance (0.1 to 1.0) and required target mastery (0.5 to 1.0).
    - Provide 1-2 realistic, high-quality learning resources (courses, books, projects, official documentation).
    - Specify any direct prerequisite skill names from the same skill list.
    
    Return the response as a valid JSON object matching this schema:
    {{
        "role_name": "string",
        "description": "string",
        "skills": [
            {{
                "skill_name": "string",
                "importance": 0.0,
                "target_mastery": 0.0,
                "resources": [
                    {{
                        "title": "string",
                        "resource_type": "string (course, video, article, book, project, documentation, tutorial, assessment)",
                        "provider": "string",
                        "estimated_hours": 0.0,
                        "description": "string"
                    }}
                ],
                "prerequisite_skill_names": ["string"]
            }}
        ]
    }}
    """

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.2,
    )
    
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=config
    )
    
    try:
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        data = json.loads(text)
        gen_role = GeneratedRole.model_validate(data)
    except Exception as e:
        logger.error(f"Failed to parse AI response: {e}")
        raise ValueError(f"Failed to parse AI response: {e}")
        
    # Check if role with this name already exists
    existing_role = db.query(Role).filter(Role.name.ilike(gen_role.role_name.strip())).first()
    if existing_role:
        return existing_role

    # 1. Create the role
    new_role = Role(
        id=uuid.uuid4(),
        name=gen_role.role_name.strip(),
        description=gen_role.description.strip(),
        source="AI Generated",
        source_version="1.0"
    )
    db.add(new_role)
    db.flush()
    
    # 2. Process skills & resources
    skill_objects = {}
    valid_resource_types = {'course', 'video', 'article', 'book', 'project', 'documentation', 'tutorial', 'assessment'}

    for gs in gen_role.skills:
        skill_name_clean = gs.skill_name.strip()
        existing_skill = db.query(Skill).filter(Skill.name.ilike(skill_name_clean)).first()
        
        if existing_skill:
            skill = existing_skill
        else:
            skill = Skill(
                id=uuid.uuid4(),
                name=skill_name_clean,
                description=f"Core skill for {gen_role.role_name}: {skill_name_clean}",
                category="Specialized"
            )
            db.add(skill)
            db.flush()
            
        skill_objects[skill_name_clean.lower()] = skill

        # RoleSkill link
        role_skill = RoleSkill(
            id=uuid.uuid4(),
            role_id=new_role.id,
            skill_id=skill.id,
            importance=float(gs.importance),
            target_mastery=float(gs.target_mastery)
        )
        db.add(role_skill)

        # Resources
        for gr in gs.resources:
            rtype = gr.resource_type.lower()
            if rtype not in valid_resource_types:
                rtype = "course"

            res = Resource(
                id=uuid.uuid4(),
                title=gr.title.strip(),
                description=gr.description or f"Curated resource for {skill_name_clean}",
                resource_type=rtype,
                provider=gr.provider.strip() or "Curated Resource",
                estimated_hours=float(gr.estimated_hours or 10.0),
                quality_score=0.90,
                difficulty=0.5
            )
            db.add(res)
            db.flush()

            res_skill = ResourceSkill(
                id=uuid.uuid4(),
                resource_id=res.id,
                skill_id=skill.id,
                coverage=0.90
            )
            db.add(res_skill)

    # 3. Process prerequisites
    for gs in gen_role.skills:
        dependent_skill = skill_objects.get(gs.skill_name.strip().lower())
        if not dependent_skill:
            continue

        for prereq_name in gs.prerequisite_skill_names:
            prereq_skill = skill_objects.get(prereq_name.strip().lower())
            if prereq_skill and prereq_skill.id != dependent_skill.id:
                # Check if prereq link already exists
                existing_prereq = db.query(SkillPrerequisite).filter(
                    SkillPrerequisite.skill_id == dependent_skill.id,
                    SkillPrerequisite.prerequisite_skill_id == prereq_skill.id
                ).first()
                if not existing_prereq:
                    prereq = SkillPrerequisite(
                        id=uuid.uuid4(),
                        skill_id=dependent_skill.id,
                        prerequisite_skill_id=prereq_skill.id,
                        strength=0.9,
                        source="AI Generated"
                    )
                    db.add(prereq)

    db.commit()
    db.refresh(new_role)
    return new_role
