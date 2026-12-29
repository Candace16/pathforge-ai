# PathForge release checks

Build the API from backend/Dockerfile with backend as its context. Use one process per container. Set DATABASE_URL to the session pooler and DATABASE_URL_DIRECT for the migration job only. Configure SUPABASE_URL, SUPABASE_ANON_KEY, GEMINI_API_KEY and ALLOWED_ORIGINS (comma-separated exact frontend origins). Keep keys in the host secret store. The container preloads BAAI/bge-small-en-v1.5 during build.

From backend, run python -m alembic upgrade head against staging first. Check the current revision and back up existing data before production changes. Review the seed catalog before running python -m app.seed and python -m app.embed_resources --all --force. Do not run seed_demo or pytest against production.

Netlify uses the repository root netlify.toml. Set VITE_API_URL to the HTTPS API origin, VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to the matching public project settings and VITE_DEMO_MODE=false. Configure the exact public URL in Supabase Auth. Check /health/db for connected, verify signup, email confirmation and login with a test account, then verify a second user cannot access the first account. Exercise tutor, path generation, progress and log out before promoting.

Pending checks include container build, database policies on the actual Supabase project, rate limits for AI routes, backup restoration, and HTTPS browser smoke tests. Do not publish a build pointing to localhost.
