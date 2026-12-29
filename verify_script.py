import os
import sys
import subprocess
import requests
import time
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv("backend/.env")

print("==============================")
print("PART 1: ENVIRONMENT CHECK")
print("==============================")
print(f"DATABASE_URL configured: {'yes' if os.environ.get('DATABASE_URL') else 'no'}")

try:
    engine = create_engine(os.environ.get("DATABASE_URL"))
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    print("Supabase connection: pass")
except Exception as e:
    print(f"Supabase connection: fail ({e})")

print(f"Python environment: {sys.version}")

print("==============================")
print("PART 4: FIND DEMO LEARNER")
print("==============================")
demo_learner_id = None
try:
    with engine.connect() as conn:
        result = conn.execute(text("SELECT id, display_name, target_completion_date, weekly_learning_hours FROM profiles WHERE display_name ILIKE '%Alex%' LIMIT 1")).fetchone()
        if result:
            demo_learner_id = str(result[0])
            print(f"learner_id: {demo_learner_id}")
            print(f"display_name: {result[1]}")
            print(f"target_date: {result[2]}")
            print(f"weekly_learning_hours: {result[3]}")
            
            goal = conn.execute(text("SELECT id, title, target_role_id FROM goals WHERE learner_id = :lid AND status = 'active' LIMIT 1"), {"lid": demo_learner_id}).fetchone()
            if goal:
                print(f"active_goal title: {goal[1]}")
                role = conn.execute(text("SELECT name FROM roles WHERE id = :rid"), {"rid": goal[2]}).fetchone()
                print(f"target_role: {role[0] if role else 'Unknown'}")
        else:
            # Fallback to any profile
            result = conn.execute(text("SELECT id, display_name FROM profiles LIMIT 1")).fetchone()
            if result:
                demo_learner_id = str(result[0])
                print(f"Fallback learner_id: {demo_learner_id}")
except Exception as e:
    print(f"Error querying learner: {e}")

print("==============================")
print("PART 7: DB IMMUTABILITY COUNTS (BEFORE)")
print("==============================")
counts_before = {}
if demo_learner_id:
    with engine.connect() as conn:
        counts_before["learning_paths"] = conn.execute(text("SELECT COUNT(*) FROM public.learning_paths")).scalar()
        counts_before["learning_path_items"] = conn.execute(text("SELECT COUNT(*) FROM public.learning_path_items")).scalar()
        counts_before["learner_skills"] = conn.execute(text(f"SELECT COUNT(*) FROM public.learner_skills WHERE learner_id = '{demo_learner_id}'")).scalar()
        counts_before["goals"] = conn.execute(text(f"SELECT COUNT(*) FROM public.goals WHERE learner_id = '{demo_learner_id}'")).scalar()
        counts_before["profiles"] = conn.execute(text(f"SELECT COUNT(*) FROM public.profiles WHERE id = '{demo_learner_id}'")).scalar()
        
        for k, v in counts_before.items():
            print(f"{k}: {v}")

