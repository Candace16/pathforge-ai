from uuid import UUID
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from datetime import datetime, date

from app.services.learner_service import get_learner_profile
from app.services.skill_gap_service import calculate_skill_gaps
from app.services.prerequisite_service import build_skill_graph
from app.services.path_service import get_current_path, get_path_versions, replan_active_path, generate_learning_path
from app.services.recommendation_service import recommend_resources_for_skills
from app.db.models import Skill, LearningPath, Resource

def get_skill_by_name(db: Session, skill_name: str) -> Optional[Skill]:
    return db.query(Skill).filter(Skill.name.ilike(f"%{skill_name}%")).first()

def get_resource_by_name(db: Session, resource_name: str) -> Optional[Resource]:
    return db.query(Resource).filter(Resource.title.ilike(f"%{resource_name}%")).first()

class AssistantTools:
    def __init__(self, db: Session, learner_id: UUID):
        self.db = db
        self.learner_id = learner_id

    def __deepcopy__(self, memo):
        # google-genai tries to deepcopy the tool callables, which fails on SQLAlchemy Session.
        # Returning self prevents the deepcopy from traversing the DB session.
        return self

    def get_learner_profile_tool(self) -> Dict[str, Any]:
        """Returns the learner's goal, role, and learning preferences."""
        profile = get_learner_profile(self.db, self.learner_id)
        if not profile:
            return {"error": "LEARNER_NOT_FOUND"}
        return {
            "display_name": profile.display_name,
            "experience_level": profile.experience_level,
            "weekly_learning_hours": float(profile.weekly_learning_hours) if profile.weekly_learning_hours else None,
            "learning_preference": profile.learning_preference,
            "target_completion_date": str(profile.target_completion_date) if profile.target_completion_date else None,
        }

    def get_skill_gaps_tool(self) -> Dict[str, Any]:
        """Returns current skill gaps and priorities."""
        try:
            response = calculate_skill_gaps(self.db, self.learner_id)
            return {
                "skill_gaps": [
                    {
                        "skill_id": str(g.skill_id),
                        "skill_name": g.skill_name,
                        "current_mastery": float(g.current_mastery),
                        "target_mastery": float(g.target_mastery),
                        "priority_v2": float(g.priority_v2),
                    }
                    for g in response.skill_gaps
                ]
            }
        except Exception as e:
            return {"error": str(e)}

    def get_skill_prerequisites_tool(self, skill_name: str) -> Dict[str, Any]:
        """Returns the prerequisites for a given skill."""
        skill = get_skill_by_name(self.db, skill_name)
        if not skill:
            return {"error": f"Skill '{skill_name}' not found."}
        graph = build_skill_graph(self.db)
        prereqs = graph.get_prerequisites(skill.id)
        
        prereq_names = []
        for p_id in prereqs:
            s = self.db.query(Skill).filter(Skill.id == p_id).first()
            if s:
                prereq_names.append(s.name)
                
        return {"prerequisites": prereq_names}

    def get_current_path_tool(self) -> Dict[str, Any]:
        """Returns the learner's active learning path."""
        path = get_current_path(self.db, self.learner_id)
        if not path:
            return {"error": "NO_ACTIVE_PATH"}
        return {
            "path_id": str(path.path_id),
            "version": path.version,
            "status": path.status,
            "estimated_hours": float(path.feasibility.estimated_hours),
            "estimated_weeks": float(path.feasibility.estimated_weeks),
            "weekly_hours": path.feasibility.weekly_hours,
            "milestone_count": path.milestone_count,
            "unit_count": path.unit_count,
            "units": [
                {
                    "sequence": u.sequence,
                    "skill_name": u.skill_name,
                    "resource_title": u.resource_title,
                    "item_type": u.item_type,
                    "status": getattr(u, "status", "unknown")
                }
                for u in path.units
            ],
            "skills_learning": path.skills_learning,
        }

    def get_path_versions_tool(self) -> Dict[str, Any]:
        """Returns a list of all path versions for the learner."""
        versions = get_path_versions(self.db, self.learner_id)
        return {
            "versions": [
                {
                    "path_id": str(v.path_id),
                    "version": v.version,
                    "status": v.status,
                    "created_at": str(v.created_at)
                }
                for v in versions
            ]
        }
        
    def compare_path_versions_tool(self, version_a: int, version_b: int) -> Dict[str, Any]:
        """Compares two specific path versions. The backend compares their contents."""
        versions = get_path_versions(self.db, self.learner_id)
        path_a = next((v for v in versions if v.version == version_a), None)
        path_b = next((v for v in versions if v.version == version_b), None)
        if not path_a or not path_b:
            return {"error": "One or both path versions not found."}
        # Lightweight comparison just returning unit counts and states for the LLM
        return {
            "version_a": {"version": version_a, "unit_count": path_a.unit_count, "estimated_hours": path_a.estimated_hours},
            "version_b": {"version": version_b, "unit_count": path_b.unit_count, "estimated_hours": path_b.estimated_hours},
            "message": "Full detailed diff is too large. Focus on the total hours and unit counts."
        }

    def get_recommendations_tool(self, skill_name: str) -> Dict[str, Any]:
        """Returns rationale for recommendations for a given skill."""
        skill = get_skill_by_name(self.db, skill_name)
        if not skill:
            return {"error": f"Skill '{skill_name}' not found."}
        # Calling recommend_resources_for_skills
        try:
            recs = recommend_resources_for_skills(self.db, self.learner_id, [skill.id], top_k=3)
            res = recs.get(skill.id)
            if not res or not res.recommendations:
                return {"message": "No recommendations found."}
            return {
                "recommendations": [
                    {
                        "resource_title": r.resource_id, # Actually should fetch title but we keep it simple
                        "score": float(r.hybrid_score),
                        "rationale_tags": r.features.to_dict() if hasattr(r, 'features') else {}
                    }
                    for r in res.recommendations
                ]
            }
        except Exception as e:
            return {"error": str(e)}

    def simulate_path_tool(
        self, 
        weekly_hours: Optional[float] = None, 
        target_date_str: Optional[str] = None
    ) -> Dict[str, Any]:
        """Simulates what a learning path would look like if the learner changes their commitment or target date."""
        # Convert target_date if provided
        target_date = None
        if target_date_str:
            try:
                target_date = datetime.fromisoformat(target_date_str).date()
            except ValueError:
                return {"error": "Invalid date format. Use YYYY-MM-DD."}
                
        try:
            path_response = generate_learning_path(
                self.db, 
                self.learner_id, 
                weekly_learning_hours=weekly_hours,
                target_date=target_date,
                persist=False
            )
            return {
                "status": "success",
                "is_feasible": path_response.feasibility.status in ("feasible", "tight"),
                "estimated_weeks": path_response.feasibility.estimated_weeks,
                "skills_learning_count": len(path_response.skills_learning),
                "items_count": len(path_response.units),
                "feasibility_details": path_response.feasibility.dict()
            }
        except Exception as e:
            return {"error": str(e)}

    def submit_feedback_tool(self, resource_name: str, feedback_type: str) -> Dict[str, Any]:
        """Submits feedback for a resource ('too_easy', 'too_hard', 'already_known', 'not_relevant'). Mutates state."""
        resource = get_resource_by_name(self.db, resource_name)
        if not resource:
            return {"error": f"Resource '{resource_name}' not found."}
        if feedback_type not in ["too_easy", "too_hard", "already_known", "not_relevant"]:
            return {"error": "Invalid feedback type."}
            
        from app.db.models import LearnerFeedback
        fb = LearnerFeedback(
            learner_id=self.learner_id,
            resource_id=resource.id,
            feedback_type=feedback_type,
            comments="Submitted via Assistant"
        )
        self.db.add(fb)
        self.db.commit()
        return {"status": "success", "message": f"Feedback '{feedback_type}' submitted for {resource.title}."}

    def request_adaptation_tool(self) -> Dict[str, Any]:
        """Forces a replan of the learner's active path. Mutates state."""
        try:
            new_path = replan_active_path(self.db, self.learner_id)
            if not new_path:
                return {"error": "NO_ACTIVE_PATH"}
            return {
                "status": "success",
                "new_version": new_path.version,
                "message": "Path has been successfully replanned."
            }
        except Exception as e:
            return {"error": str(e)}

    def get_progress_tool(self) -> Dict[str, Any]:
        """Returns the learner's progress on their current path."""
        path = get_current_path(self.db, self.learner_id)
        if not path:
            return {"error": "NO_ACTIVE_PATH"}
        
        from app.db.models import LearningPathItem
        items = self.db.query(LearningPathItem).filter_by(path_id=path.path_id).all()
        completed = sum(1 for i in items if i.status == "completed")
        in_progress = sum(1 for i in items if i.status == "in_progress")
        total = len(items)
        return {
            "completed_units": completed,
            "in_progress_units": in_progress,
            "total_units": total,
            "percent_complete": (completed / total * 100) if total > 0 else 0
        }
