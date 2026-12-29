import os
from pydantic import BaseModel
from google import genai
from google.genai import types

class RoleSkillGen(BaseModel):
    skill_name: str
    importance: float
    target_mastery: float

class RoleGen(BaseModel):
    role_name: str
    description: str
    skills: list[RoleSkillGen]

client = genai.Client()
config = types.GenerateContentConfig(
    response_mime_type="application/json",
    response_schema=RoleGen,
    temperature=0.0
)
res = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Generate a role for a 'Rust Game Developer'.",
    config=config
)
print(res.text)
