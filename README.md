# CivicPulse Hub v2 — Backend

FastAPI + SQLite backend for the CivicPulse civic complaint management system.

## Quick Start (SQLite — no database setup needed)

```bash
cd civicpulse_backend_v2

# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. The .env file is already configured for SQLite
#    (civicpulse.db will be created automatically on first run)

# 4. Start the server
uvicorn app.main:app --reload --port 8000
```

The database file `civicpulse.db` is created automatically in the project root on first startup.

## API Docs
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Roles
| Role | Capabilities |
|------|-------------|
| citizen | Submit & track complaints |
| admin | Review, assign, reject complaints |
| department_officer | Update progress, resolve assigned complaints |
| superadmin | Full control — manage users, roles, departments |

## Default Setup
After first run, register a user via `/api/v1/auth/register` then use the SuperAdmin endpoint to promote them:
`PATCH /api/v1/admin/users/{id}/role` with `{"role": "superadmin"}`

## Switching to PostgreSQL (production)
Edit `.env`:
```
DATABASE_URL=postgresql://user:password@localhost:5432/civicpulse
```
And install: `pip install psycopg2-binary`
