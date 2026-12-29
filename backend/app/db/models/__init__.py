"""
PathForge AI — SQLAlchemy model registry.
Import all models here so that Base.metadata is populated.
"""

from app.db.models.profile import Profile
from app.db.models.goal import Goal
from app.db.models.role import Role, RoleSkill
from app.db.models.skill import Skill, SkillPrerequisite
from app.db.models.learner_skill import LearnerSkill
from app.db.models.resource import Resource, ResourceSkill
from app.db.models.assessment import Assessment, AssessmentQuestion, AssessmentAttempt
from app.db.models.learning_path import LearningPath, LearningPathItem
from app.db.models.progress import LearningProgress
from app.db.models.feedback import LearnerFeedback

__all__ = [
    "Profile",
    "Goal",
    "Role",
    "RoleSkill",
    "Skill",
    "SkillPrerequisite",
    "LearnerSkill",
    "Resource",
    "ResourceSkill",
    "Assessment",
    "AssessmentQuestion",
    "AssessmentAttempt",
    "LearningPath",
    "LearningPathItem",
    "LearningProgress",
    "LearnerFeedback",
]
from .assistant import ConversationMessage
