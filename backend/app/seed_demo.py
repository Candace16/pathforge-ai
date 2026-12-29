import os
import sys
import uuid
import datetime
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db.models import Profile, Goal, LearnerSkill, Role, Skill

def seed_demo_learner():
    auth_user_id_str = os.getenv("AUTH_USER_ID")
    if not auth_user_id_str:
        print("Error: AUTH_USER_ID environment variable is required.")
        print("Please create a user in Supabase Auth and provide their UUID.")
        sys.exit(1)
        
    try:
        auth_user_id = uuid.UUID(auth_user_id_str)
    except ValueError:
        print("Error: AUTH_USER_ID must be a valid UUID.")
        sys.exit(1)

    db_url = settings.DATABASE_URL_DIRECT or settings.DATABASE_URL
    if not db_url or "YOUR-PASSWORD" in db_url:
        print("Error: Real DATABASE_URL must be configured.")
        sys.exit(1)

    engine = create_engine(db_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    print(f"Seeding demo learner for Auth User ID: {auth_user_id}")
    
    # 1. Deterministic Learner Profile ID
    learner_id = uuid.uuid5(uuid.NAMESPACE_OID, str(auth_user_id))
    
    profile = db.execute(select(Profile).where(Profile.user_id == auth_user_id)).scalar_one_or_none()
    if not profile:
        profile = Profile(
            id=learner_id,
            user_id=auth_user_id,
            display_name="Alex",
            experience_level="Intermediate",
            weekly_learning_hours=8,
            target_completion_date=datetime.date.today() + datetime.timedelta(days=180),
            learning_preference="course"
        )
        db.add(profile)
        print(f"Created Learner Profile: {learner_id}")
    else:
        learner_id = profile.id
        print(f"Found existing Learner Profile: {learner_id}")

    # 2. Get ML Engineer Role
    role = db.execute(select(Role).where(Role.name == "ML Engineer")).scalar_one_or_none()
    if not role:
        print("Error: 'ML Engineer' role not found in database. Run seed.py first.")
        sys.exit(1)
        
    # 3. Create Goal
    goal_id = uuid.uuid5(learner_id, "goal_ml_engineer")
    goal = db.execute(select(Goal).where(Goal.id == goal_id)).scalar_one_or_none()
    if not goal:
        goal = Goal(
            id=goal_id,
            learner_id=learner_id,
            title="Become an ML Engineer",
            target_role_id=role.id,
            status="active"
        )
        db.add(goal)
        print(f"Created Goal: {goal_id}")

    # 4. Create Learner Skills (Alex's state)
    alex_skills = {
        "Python": 0.82,
        "SQL": 0.55,
        "Statistics": 0.38,
        "Probability": 0.40,
        "Linear Algebra": 0.45,
        "Machine Learning": 0.61,
        "Deep Learning": 0.21,
        "Docker": 0.15,
        "MLOps": 0.08,
        "Cloud Fundamentals": 0.10
    }
    
    for skill_name, mastery in alex_skills.items():
        skill = db.execute(select(Skill).where(Skill.name == skill_name)).scalar_one_or_none()
        if not skill:
            print(f"Warning: Skill '{skill_name}' not found. Skipping.")
            continue
            
        l_skill_id = uuid.uuid5(learner_id, str(skill.id))
        l_skill = db.execute(select(LearnerSkill).where(LearnerSkill.id == l_skill_id)).scalar_one_or_none()
        
        if not l_skill:
            l_skill = LearnerSkill(
                id=l_skill_id,
                learner_id=learner_id,
                skill_id=skill.id,
                mastery=mastery,
                confidence=0.7,  # Default reasonable confidence
                evidence_count=3
            )
            db.add(l_skill)
            print(f"Created skill state for: {skill_name} = {mastery}")

    db.commit()
    print("Demo Learner seed complete.")
    
if __name__ == "__main__":
    seed_demo_learner()
