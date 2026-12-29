"""
PathForge AI — Deterministic seed data.

Seeds the database with a minimal dataset for schema validation.
Uses uuid5 with a fixed namespace for reproducible, idempotent seeding.

Usage:
  python -m app.seed              # Seeds via DATABASE_URL
  python -m app.seed --check      # Verify seed data exists

Can also be run via Supabase MCP execute_sql with the SQL in SEED_SQL.
"""

import uuid

# Fixed namespace for deterministic UUIDs
NS = uuid.UUID("a1b2c3d4-e5f6-7890-abcd-ef1234567890")


def _id(name: str) -> str:
    """Generate a deterministic UUID string for a seed entity."""
    return str(uuid.uuid5(NS, name))


# ============================================================
# Deterministic IDs
# ============================================================
ROLE_IDS = {
    "ML Engineer": _id("role.ml_engineer"),
    "Data Scientist": _id("role.data_scientist"),
    "AI Engineer": _id("role.ai_engineer"),
}

SKILL_IDS = {
    "Python": _id("skill.python"),
    "SQL": _id("skill.sql"),
    "Statistics": _id("skill.statistics"),
    "Probability": _id("skill.probability"),
    "Linear Algebra": _id("skill.linear_algebra"),
    "Machine Learning": _id("skill.machine_learning"),
    "Deep Learning": _id("skill.deep_learning"),
    "Docker": _id("skill.docker"),
    "MLOps": _id("skill.mlops"),
    "Cloud Fundamentals": _id("skill.cloud_fundamentals"),
}

RESOURCE_IDS = {
    "python_course": _id("resource.python_course"),
    "sql_course": _id("resource.sql_course"),
    "stats_course": _id("resource.stats_course"),
    "probability_book": _id("resource.probability_book"),
    "linalg_course": _id("resource.linalg_course"),
    "ml_course": _id("resource.ml_course"),
    "dl_course": _id("resource.dl_course"),
    "docker_tutorial": _id("resource.docker_tutorial"),
    "mlops_course": _id("resource.mlops_course"),
    "cloud_course": _id("resource.cloud_course"),
}

ASSESSMENT_IDS = {
    "python_assessment": _id("assessment.python"),
    "ml_assessment": _id("assessment.ml"),
    "stats_assessment": _id("assessment.stats"),
}

QUESTION_IDS = {
    "py_q1": _id("question.py_q1"),
    "py_q2": _id("question.py_q2"),
    "ml_q1": _id("question.ml_q1"),
    "ml_q2": _id("question.ml_q2"),
    "stats_q1": _id("question.stats_q1"),
    "stats_q2": _id("question.stats_q2"),
}


# ============================================================
# Seed SQL
# ============================================================
SEED_SQL = f"""
-- ============================================================
-- PathForge AI — Seed Data (deterministic, idempotent)
-- ============================================================

-- Roles
INSERT INTO public.roles (id, name, description, source) VALUES
    ('{ROLE_IDS["ML Engineer"]}', 'ML Engineer',
     'Designs, builds, and deploys machine learning models and pipelines.', 'custom'),
    ('{ROLE_IDS["Data Scientist"]}', 'Data Scientist',
     'Analyzes complex data to extract insights and build predictive models.', 'custom'),
    ('{ROLE_IDS["AI Engineer"]}', 'AI Engineer',
     'Builds and integrates AI systems including deep learning and MLOps.', 'custom')
ON CONFLICT (name) DO NOTHING;

-- Skills
INSERT INTO public.skills (id, name, description, category, difficulty) VALUES
    ('{SKILL_IDS["Python"]}', 'Python',
     'General-purpose programming language widely used in data science and ML.', 'programming', 0.3),
    ('{SKILL_IDS["SQL"]}', 'SQL',
     'Structured Query Language for relational database management.', 'programming', 0.3),
    ('{SKILL_IDS["Statistics"]}', 'Statistics',
     'Mathematical discipline for data analysis and inference.', 'mathematics', 0.5),
    ('{SKILL_IDS["Probability"]}', 'Probability',
     'Branch of mathematics dealing with random events and uncertainty.', 'mathematics', 0.5),
    ('{SKILL_IDS["Linear Algebra"]}', 'Linear Algebra',
     'Mathematics of vectors, matrices, and linear transformations.', 'mathematics', 0.6),
    ('{SKILL_IDS["Machine Learning"]}', 'Machine Learning',
     'Algorithms that learn patterns from data to make predictions.', 'ai_ml', 0.7),
    ('{SKILL_IDS["Deep Learning"]}', 'Deep Learning',
     'Neural network architectures for complex pattern recognition.', 'ai_ml', 0.8),
    ('{SKILL_IDS["Docker"]}', 'Docker',
     'Container platform for packaging and deploying applications.', 'infrastructure', 0.4),
    ('{SKILL_IDS["MLOps"]}', 'MLOps',
     'Practices for deploying and maintaining ML models in production.', 'infrastructure', 0.7),
    ('{SKILL_IDS["Cloud Fundamentals"]}', 'Cloud Fundamentals',
     'Core concepts of cloud computing platforms (AWS, GCP, Azure).', 'infrastructure', 0.4)
ON CONFLICT (name) DO NOTHING;

-- Skill Prerequisites (valid DAG — no cycles)
-- Direction: skill_id = dependent, prerequisite_skill_id = prerequisite
-- Python → Statistics (Statistics requires Python)
-- Python → SQL (SQL requires Python — for data contexts)
-- Statistics → Machine Learning
-- Probability → Machine Learning
-- Linear Algebra → Deep Learning
-- Machine Learning → Deep Learning
-- Machine Learning → MLOps
-- Docker → MLOps
-- Cloud Fundamentals → MLOps
INSERT INTO public.skill_prerequisites (skill_id, prerequisite_skill_id, strength, source) VALUES
    ('{SKILL_IDS["Statistics"]}', '{SKILL_IDS["Python"]}', 0.7, 'seed'),
    ('{SKILL_IDS["SQL"]}', '{SKILL_IDS["Python"]}', 0.5, 'seed'),
    ('{SKILL_IDS["Machine Learning"]}', '{SKILL_IDS["Statistics"]}', 0.9, 'seed'),
    ('{SKILL_IDS["Machine Learning"]}', '{SKILL_IDS["Probability"]}', 0.8, 'seed'),
    ('{SKILL_IDS["Deep Learning"]}', '{SKILL_IDS["Linear Algebra"]}', 0.8, 'seed'),
    ('{SKILL_IDS["Deep Learning"]}', '{SKILL_IDS["Machine Learning"]}', 0.9, 'seed'),
    ('{SKILL_IDS["MLOps"]}', '{SKILL_IDS["Machine Learning"]}', 0.7, 'seed'),
    ('{SKILL_IDS["MLOps"]}', '{SKILL_IDS["Docker"]}', 0.8, 'seed'),
    ('{SKILL_IDS["MLOps"]}', '{SKILL_IDS["Cloud Fundamentals"]}', 0.6, 'seed')
ON CONFLICT (skill_id, prerequisite_skill_id) DO NOTHING;

-- Role-Skills mappings
INSERT INTO public.role_skills (role_id, skill_id, importance, target_mastery) VALUES
    -- ML Engineer
    ('{ROLE_IDS["ML Engineer"]}', '{SKILL_IDS["Python"]}', 1.0, 0.8),
    ('{ROLE_IDS["ML Engineer"]}', '{SKILL_IDS["SQL"]}', 0.7, 0.6),
    ('{ROLE_IDS["ML Engineer"]}', '{SKILL_IDS["Statistics"]}', 0.9, 0.7),
    ('{ROLE_IDS["ML Engineer"]}', '{SKILL_IDS["Machine Learning"]}', 1.0, 0.9),
    ('{ROLE_IDS["ML Engineer"]}', '{SKILL_IDS["Deep Learning"]}', 0.8, 0.7),
    ('{ROLE_IDS["ML Engineer"]}', '{SKILL_IDS["Docker"]}', 0.6, 0.5),
    ('{ROLE_IDS["ML Engineer"]}', '{SKILL_IDS["MLOps"]}', 0.7, 0.6),
    -- Data Scientist
    ('{ROLE_IDS["Data Scientist"]}', '{SKILL_IDS["Python"]}', 1.0, 0.8),
    ('{ROLE_IDS["Data Scientist"]}', '{SKILL_IDS["SQL"]}', 0.9, 0.8),
    ('{ROLE_IDS["Data Scientist"]}', '{SKILL_IDS["Statistics"]}', 1.0, 0.9),
    ('{ROLE_IDS["Data Scientist"]}', '{SKILL_IDS["Probability"]}', 0.9, 0.8),
    ('{ROLE_IDS["Data Scientist"]}', '{SKILL_IDS["Machine Learning"]}', 1.0, 0.8),
    -- AI Engineer
    ('{ROLE_IDS["AI Engineer"]}', '{SKILL_IDS["Python"]}', 1.0, 0.9),
    ('{ROLE_IDS["AI Engineer"]}', '{SKILL_IDS["Machine Learning"]}', 0.9, 0.8),
    ('{ROLE_IDS["AI Engineer"]}', '{SKILL_IDS["Deep Learning"]}', 1.0, 0.9),
    ('{ROLE_IDS["AI Engineer"]}', '{SKILL_IDS["Docker"]}', 0.7, 0.6),
    ('{ROLE_IDS["AI Engineer"]}', '{SKILL_IDS["MLOps"]}', 0.8, 0.7),
    ('{ROLE_IDS["AI Engineer"]}', '{SKILL_IDS["Cloud Fundamentals"]}', 0.6, 0.5)
ON CONFLICT (role_id, skill_id) DO NOTHING;

-- Resources (no embeddings — will be populated after model selection)
INSERT INTO public.resources (id, title, description, resource_type, provider, url, difficulty, estimated_hours, quality_score) VALUES
    ('{RESOURCE_IDS["python_course"]}', 'Python for Data Science',
     'Comprehensive Python course covering fundamentals through advanced data manipulation.',
     'course', 'Coursera', 'https://www.coursera.org/learn/python-for-applied-data-science-ai', 0.3, 40, 0.9),
    ('{RESOURCE_IDS["sql_course"]}', 'SQL Fundamentals',
     'Learn SQL from basics to advanced queries for data analysis.',
     'course', 'DataCamp', 'https://www.datacamp.com/courses/introduction-to-sql', 0.3, 20, 0.85),
    ('{RESOURCE_IDS["stats_course"]}', 'Statistics for Data Science',
     'Applied statistics covering descriptive stats, hypothesis testing, and regression.',
     'course', 'Khan Academy', 'https://www.khanacademy.org/math/statistics-probability', 0.5, 35, 0.88),
    ('{RESOURCE_IDS["probability_book"]}', 'Introduction to Probability',
     'Textbook covering probability theory, distributions, and Bayesian inference.',
     'book', 'ProbabilityCourse', 'https://www.probabilitycourse.com/', 0.5, 50, 0.92),
    ('{RESOURCE_IDS["linalg_course"]}', 'Linear Algebra for ML',
     'Linear algebra concepts essential for machine learning and deep learning.',
     'course', 'Khan Academy', 'https://www.khanacademy.org/math/linear-algebra', 0.6, 30, 0.87),
    ('{RESOURCE_IDS["ml_course"]}', 'Machine Learning Specialization',
     'Andrew Ng style ML course covering supervised, unsupervised, and reinforcement learning.',
     'course', 'Coursera', 'https://www.coursera.org/specializations/machine-learning-introduction', 0.7, 60, 0.95),
    ('{RESOURCE_IDS["dl_course"]}', 'Deep Learning with PyTorch',
     'Hands-on deep learning course using PyTorch for CNNs, RNNs, and transformers.',
     'course', 'fast.ai', 'https://course.fast.ai/', 0.8, 50, 0.93),
    ('{RESOURCE_IDS["docker_tutorial"]}', 'Docker for Developers',
     'Practical tutorial on containerization with Docker and Docker Compose.',
     'tutorial', 'Docker Docs', 'https://docs.docker.com/get-started/', 0.4, 10, 0.82),
    ('{RESOURCE_IDS["mlops_course"]}', 'MLOps Fundamentals',
     'End-to-end ML deployment covering CI/CD, monitoring, and model serving.',
     'article', 'Google Cloud', 'https://cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning', 0.7, 40, 0.88),
    ('{RESOURCE_IDS["cloud_course"]}', 'Cloud Computing Essentials',
     'Overview of cloud platforms covering compute, storage, and networking.',
     'article', 'AWS', 'https://aws.amazon.com/what-is-cloud-computing/', 0.4, 25, 0.84)
ON CONFLICT (id) DO UPDATE SET
    url = EXCLUDED.url, provider = EXCLUDED.provider, resource_type = EXCLUDED.resource_type,
    embedding = NULL
WHERE resources.url LIKE 'https://example.com/%';

-- Resource-Skills mappings
INSERT INTO public.resource_skills (resource_id, skill_id, coverage) VALUES
    ('{RESOURCE_IDS["python_course"]}', '{SKILL_IDS["Python"]}', 0.9),
    ('{RESOURCE_IDS["sql_course"]}', '{SKILL_IDS["SQL"]}', 0.9),
    ('{RESOURCE_IDS["stats_course"]}', '{SKILL_IDS["Statistics"]}', 0.85),
    ('{RESOURCE_IDS["stats_course"]}', '{SKILL_IDS["Python"]}', 0.3),
    ('{RESOURCE_IDS["probability_book"]}', '{SKILL_IDS["Probability"]}', 0.9),
    ('{RESOURCE_IDS["linalg_course"]}', '{SKILL_IDS["Linear Algebra"]}', 0.9),
    ('{RESOURCE_IDS["ml_course"]}', '{SKILL_IDS["Machine Learning"]}', 0.9),
    ('{RESOURCE_IDS["ml_course"]}', '{SKILL_IDS["Python"]}', 0.4),
    ('{RESOURCE_IDS["ml_course"]}', '{SKILL_IDS["Statistics"]}', 0.3),
    ('{RESOURCE_IDS["dl_course"]}', '{SKILL_IDS["Deep Learning"]}', 0.9),
    ('{RESOURCE_IDS["dl_course"]}', '{SKILL_IDS["Machine Learning"]}', 0.4),
    ('{RESOURCE_IDS["docker_tutorial"]}', '{SKILL_IDS["Docker"]}', 0.8),
    ('{RESOURCE_IDS["mlops_course"]}', '{SKILL_IDS["MLOps"]}', 0.85),
    ('{RESOURCE_IDS["mlops_course"]}', '{SKILL_IDS["Docker"]}', 0.3),
    ('{RESOURCE_IDS["cloud_course"]}', '{SKILL_IDS["Cloud Fundamentals"]}', 0.85)
ON CONFLICT (resource_id, skill_id) DO NOTHING;

-- Assessments
INSERT INTO public.assessments (id, title, description, skill_id, difficulty) VALUES
    ('{ASSESSMENT_IDS["python_assessment"]}', 'Python Proficiency Assessment',
     'Tests Python fundamentals including data structures, OOP, and libraries.',
     '{SKILL_IDS["Python"]}', 0.4),
    ('{ASSESSMENT_IDS["ml_assessment"]}', 'Machine Learning Concepts Assessment',
     'Tests understanding of ML algorithms, evaluation metrics, and model selection.',
     '{SKILL_IDS["Machine Learning"]}', 0.7),
    ('{ASSESSMENT_IDS["stats_assessment"]}', 'Statistics Knowledge Assessment',
     'Tests statistical concepts including distributions, hypothesis testing, and regression.',
     '{SKILL_IDS["Statistics"]}', 0.5)
ON CONFLICT (id) DO NOTHING;

-- Assessment Questions
INSERT INTO public.assessment_questions (id, assessment_id, question, options, correct_answer, explanation, difficulty) VALUES
    ('{QUESTION_IDS["py_q1"]}', '{ASSESSMENT_IDS["python_assessment"]}',
     'What is the output of len([1, [2, 3], 4])?',
     '{{"A": "3", "B": "4", "C": "5", "D": "Error"}}',
     'A', 'The list has 3 elements: 1, [2,3], and 4. Nested lists count as one element.', 0.3),
    ('{QUESTION_IDS["py_q2"]}', '{ASSESSMENT_IDS["python_assessment"]}',
     'Which keyword is used to create a generator in Python?',
     '{{"A": "return", "B": "yield", "C": "generate", "D": "iter"}}',
     'B', 'The yield keyword is used to create generator functions.', 0.5),
    ('{QUESTION_IDS["ml_q1"]}', '{ASSESSMENT_IDS["ml_assessment"]}',
     'What does a high bias model indicate?',
     '{{"A": "Overfitting", "B": "Underfitting", "C": "Perfect fit", "D": "High variance"}}',
     'B', 'High bias means the model is too simple and underfits the training data.', 0.6),
    ('{QUESTION_IDS["ml_q2"]}', '{ASSESSMENT_IDS["ml_assessment"]}',
     'Which metric is most appropriate for imbalanced classification?',
     '{{"A": "Accuracy", "B": "F1 Score", "C": "MSE", "D": "R-squared"}}',
     'B', 'F1 Score balances precision and recall, making it suitable for imbalanced datasets.', 0.7),
    ('{QUESTION_IDS["stats_q1"]}', '{ASSESSMENT_IDS["stats_assessment"]}',
     'What does a p-value of 0.03 indicate at alpha=0.05?',
     '{{"A": "Fail to reject null", "B": "Reject null", "C": "Accept alternative", "D": "Insufficient data"}}',
     'B', 'Since p-value (0.03) < alpha (0.05), we reject the null hypothesis.', 0.5),
    ('{QUESTION_IDS["stats_q2"]}', '{ASSESSMENT_IDS["stats_assessment"]}',
     'The Central Limit Theorem states that sample means approximate which distribution?',
     '{{"A": "Uniform", "B": "Exponential", "C": "Normal", "D": "Poisson"}}',
     'C', 'The CLT states that sample means approximate a normal distribution as sample size increases.', 0.4)
ON CONFLICT (id) DO NOTHING;
"""


def seed_via_sqlalchemy():
    """Seed the database using SQLAlchemy and the configured DATABASE_URL."""
    import sys
    from sqlalchemy import create_engine, text
    from app.config import settings

    url = settings.DATABASE_URL_DIRECT or settings.DATABASE_URL
    if not url:
        print("ERROR: No DATABASE_URL configured. Set DATABASE_URL or DATABASE_URL_DIRECT in .env")
        sys.exit(1)

    engine = create_engine(url)
    with engine.connect() as conn:
        conn.execute(text(SEED_SQL))
        conn.commit()
    print("Seed data applied successfully.")
    print(f"  Roles: {len(ROLE_IDS)}")
    print(f"  Skills: {len(SKILL_IDS)}")
    print(f"  Prerequisites: 9 edges")
    print(f"  Resources: {len(RESOURCE_IDS)}")
    print(f"  Assessments: {len(ASSESSMENT_IDS)}")
    print(f"  Questions: {len(QUESTION_IDS)}")


if __name__ == "__main__":
    import sys
    if "--check" in sys.argv:
        from sqlalchemy import create_engine, text
        from app.config import settings
        url = settings.DATABASE_URL_DIRECT or settings.DATABASE_URL
        engine = create_engine(url)
        with engine.connect() as conn:
            for table in ["roles", "skills", "resources", "assessments"]:
                count = conn.execute(text(f"SELECT count(*) FROM public.{table}")).scalar()
                print(f"  {table}: {count} rows")
    else:
        seed_via_sqlalchemy()
