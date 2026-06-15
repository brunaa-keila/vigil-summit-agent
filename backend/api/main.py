"""
FastAPI application entry point for Vigil Summit Agent.
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.database.connection import init_db
from backend.api.routes import leads, agent, dashboard

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB on startup."""
    logger.info("Initializing database...")
    init_db()
    logger.info("Database ready.")

    # Seed initial data if DB is empty
    from backend.database.seed import seed_if_empty
    seed_if_empty()

    # Start background scheduler
    from backend.scheduler.tasks import start_scheduler
    start_scheduler()

    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="Vigil Summit Agent API",
    description=(
        "Autonomous AI agent for Vigil Summit lead funnel management. "
        "Covers Capture → Enrichment → Pre-Event Engagement → Post-Event Follow-up."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow frontend and Pareto testing
ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://localhost:8000,http://127.0.0.1:8000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(leads.router)
app.include_router(agent.router)
app.include_router(dashboard.router)

# Serve frontend static files
FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "vigil-summit-agent"}
