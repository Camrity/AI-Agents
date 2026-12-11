"""
Camrity — FastAPI Application Entrypoint

Start the development server:
    uvicorn src.api.main:app --reload

Browse the interactive docs:
    http://localhost:8000/docs
"""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.identity import protect
from src.api.routes.applications import router as applications_router
from src.api.routes.auth import router as auth_router
from src.api.routes.hiring import router as hiring_router
from src.api.routes.interview_practice import router as interview_practice_router
from src.api.routes.prep_guide import router as prep_guide_router
from src.api.routes.question_bank import router as question_bank_router
from src.api.routes.profile import router as profile_router
from src.api.routes.reports import router as reports_router
from src.api.routes.study import router as study_router
from src.api.routes.weekly_plan import router as weekly_plan_router
from src.api.routes.workspace import router as workspace_router
from src.config.settings import get_settings

app = FastAPI(
    title="Camrity API",
    description=(
        "Review ranked job and internship matches, track applications, "
        "and access tailored resumes and interview prep."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# --------------------------------------------------------------------------- #
# CORS — allow the frontend dev server (http://localhost:3000) to call the API
# --------------------------------------------------------------------------- #

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    # Comma-separated in .env (e.g. ALLOWED_ORIGINS=http://localhost:3000)
    allow_origins=(
        [_settings.FRONTEND_ORIGIN]
        if _settings.AUTH_MODE == "google"
        else [
            origin.strip()
            for origin in _settings.ALLOWED_ORIGINS.split(",")
            if origin.strip()
        ]
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------------------------------- #
# Routers
# --------------------------------------------------------------------------- #

app.include_router(auth_router)
for router in (
    profile_router,
    weekly_plan_router,
    applications_router,
    prep_guide_router,
    interview_practice_router,
    reports_router,
    hiring_router,
    workspace_router,
    study_router,
    question_bank_router,
):
    app.include_router(router, dependencies=[Depends(protect)])


# --------------------------------------------------------------------------- #
# Private responses include candidate records or OAuth state. Keep shared caches out of the account boundary.
@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    if get_settings().AUTH_MODE == "google":
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


# Health check
# --------------------------------------------------------------------------- #


@app.get("/", tags=["health"])
def health_check() -> dict:
    """Basic liveness probe.

    Returns a simple JSON object confirming the API is running.
    Useful for Docker health checks and load-balancer probes.
    """
    return {"status": "ok", "service": "camrity-api"}
