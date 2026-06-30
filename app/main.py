from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
import os

from app.core.config import settings
from app.db.database import create_tables
from app.models import Department, User, Complaint, ComplaintHistory, Notification  # noqa: F401

from app.api.routes import auth, complaints, admin, analytics, notifications, departments


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    print("✅ CivicPulse Hub v2 — Tables ready")
    print(f"✅ Allowed origins: {settings.get_allowed_origins()}")
    yield


app = FastAPI(
    title="CivicPulse Hub API",
    description="4-role civic complaint system: Citizen → Admin → Department Officer → SuperAdmin",
    version="2.0.0",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────
# CRITICAL: allow_credentials=True requires EXPLICIT origins — never ["*"]
# If ALLOWED_ORIGINS is not set, we add common dev origins automatically
allowed_origins = settings.get_allowed_origins()
if not allowed_origins:
    allowed_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "https://civicpulse-frontend1.vercel.app",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

# ── Static uploads ────────────────────────────────────────────
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# ── Routes ────────────────────────────────────────────────────
PREFIX = "/api/v1"
app.include_router(auth.router,          prefix=PREFIX)
app.include_router(complaints.router,    prefix=PREFIX)
app.include_router(admin.router,         prefix=PREFIX)
app.include_router(departments.router,   prefix=PREFIX)
app.include_router(analytics.router,     prefix=PREFIX)
app.include_router(notifications.router, prefix=PREFIX)


# ── Global exception handler ──────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"},
    )


@app.get("/", tags=["Health"])
def root():
    return {
        "status": "running",
        "version": "2.0.0",
        "docs": "/docs",
        "allowed_origins": allowed_origins,
    }

@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}
