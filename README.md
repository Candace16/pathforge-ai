# PathForge AI

[Live preview](https://pathforge-hcl-live.vercel.app) | [Download the 94-second demo](https://github.com/Candace16/pathforge-ai/raw/main/docs/PathForge-Preview.mp4)

PathForge turns a career goal, current skills and weekly study time into a personal roadmap. Explore skill gaps, compare schedules, take quizzes and ask the Gemini tutor for help.

The video replays recorded backend results for a demo learner. It skips email verification.

## Frontend

From the frontend directory, copy .env.example to .env and configure the Supabase URL and anonymous key. Run `npm ci` and `npm run dev`. For same-origin production builds, leave VITE_API_URL empty. Keep database and Gemini credentials on the server.

## Backend

Set GEMINI_API_KEY for tutoring. For local embeddings run `python -m app.embed_resources --all` after seeding. The Vercel entry point uses the bundled ONNX version of [BGE small English v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5).

## Architecture

| Layer | Technology |
|-------|-----------|
| Frontend | React + TypeScript |
| Backend | FastAPI + Python |
| Database | Supabase PostgreSQL |
| Vector Search | pgvector (HNSW, cosine) |
| Prerequisite Graph | NetworkX (in-memory) |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Auth | Supabase Auth |

## Project Setup

### 1. Prerequisites

- Python 3.11+
- A Supabase project ([dashboard](https://supabase.com/dashboard))

### 2. Clone and Install

```bash
cd backend
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
```

### 3. Environment Variables

```bash
cp .env.example .env
# Edit .env with your Supabase credentials
```

#### Required Variables

| Variable | Description |
|----------|-------------|
| `SUPABASE_URL` | Project URL (e.g., `https://xxx.supabase.co`) |
| `SUPABASE_ANON_KEY` | Public anon key (safe for frontend) |
| `SUPABASE_SERVICE_ROLE_KEY` | Service role key (**backend only, never expose**) |
| `DATABASE_URL` | Session pooler connection for FastAPI |
| `DATABASE_URL_DIRECT` | Direct connection for Alembic migrations |

#### Connection Strings

Get your database password from **Supabase Dashboard → Settings → Database → Connection string**.

**Session Pooler (FastAPI):**
```
postgresql://postgres.your-project-ref:[PASSWORD]@aws-0-ap-northeast-1.pooler.supabase.com:5432/postgres
```

**Direct (Alembic):**
```
postgresql://postgres:[PASSWORD]@db.your-project-ref.supabase.co:5432/postgres
```

### 4. Run Migrations

The initial schema is already applied to Supabase via MCP. For future migrations:

```bash
cd backend
alembic upgrade head
```

### 5. Seed Data

Seed data is already applied to the live database. To re-seed locally:

```bash
cd backend
python -m app.seed
```

To verify seed data:

```bash
python -m app.seed --check
```

### 6. Run FastAPI

```bash
cd backend
uvicorn app.main:app --reload
```

Endpoints:
- `GET /health` → `{"status": "ok"}`
- `GET /health/db` → `{"status": "ok", "database": "connected"}`

### 7. Run Tests

```bash
cd backend
python -m pytest tests/ -v
```

Tests require `DATABASE_URL` or `DATABASE_URL_DIRECT` in `.env`.

## Database Architecture

See [docs/database-schema.md](docs/database-schema.md) for:
- ER diagram (Mermaid)
- All 16 table descriptions
- Constraint details
- Indexing strategy (B-tree + HNSW)
- RLS policy matrix
- Embedding configuration

## Security

- **RLS enabled** on all 16 public tables
- Learner data is isolated per authenticated user
- Shared/reference tables are read-only for authenticated users
- Write access to shared tables is **server-only** (service-role key via FastAPI)
- **Never** expose `SUPABASE_SERVICE_ROLE_KEY` to the frontend
- `.env` is in `.gitignore`

