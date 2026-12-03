"""
SIH26009 — Manganese Reserve Prospectivity & Production Shortfall Platform
FastAPI Backend Application Entrypoint (Module E).

Provides centralized routing, dual-layer caching, 5-tier RBAC authorization,
PostGIS RFC 7946 GeoJSON export, multi-modal ingestion, production shortfall forecasting,
What-If scenario simulation sandbox, and human-in-the-loop recommendation governance.
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.db.session import init_db, SessionLocal
from app.services.cache import get_redis_client

# Import API Routers
from app.api.auth import router as auth_router
from app.api.exploration import router as exploration_router
from app.api.ingestion import router as ingestion_router
from app.api.production import router as production_router
from app.api.scenarios import router as scenarios_router
from app.api.recommendations import router as recommendations_router
from app.api.data_health import router as data_health_router

# Configure logging
logging.basicConfig(
    level=logging.INFO if not config.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("sih26009.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager:
    - Runs database initialization on startup
    - Verifies Redis connectivity with in-memory fallback
    - Handles clean shutdown
    """
    logger.info("=" * 70)
    logger.info("SIH26009 MOIL Backend Starting Up (Module E)")
    logger.info(f"Environment: {'DEBUG' if config.DEBUG else 'PRODUCTION'}")
    logger.info(f"Database URL: {config.DATABASE_URL.split('@')[-1] if '@' in config.DATABASE_URL else config.DATABASE_URL}")
    logger.info("=" * 70)

    try:
        init_db()
        logger.info("Database schemas verified and initialized.")
    except Exception as e:
        logger.error(f"Database initialization warning: {e}")

    redis_cli = get_redis_client()
    if redis_cli:
        logger.info("Redis cache connected at port 6379 (15-min TTL caching enabled).")
    else:
        logger.info("Using Thread-Safe In-Memory Cache with per-key TTL expiration.")

    yield

    logger.info("SIH26009 MOIL Backend Shutting Down gracefully.")


# OpenAPI Tags Metadata
TAGS_METADATA = [
    {
        "name": "Authentication & RBAC Security",
        "description": "Stateless JWT token issuance, verification, and 5-tier role-based access control (viewer, geologist, planner, operations_manager, admin).",
    },
    {
        "name": "Exploration Prospectivity Engine",
        "description": "Module B/E: 500m x 500m grid prospectivity scoring, RFC 7946 PostGIS GeoJSON export, and multi-source evidence inspection.",
    },
    {
        "name": "Data Ingestion & Multi-Modal Features",
        "description": "Module A/E: Ingestion pipelines for satellite spectral indices (NDVI, LST, Soil Moisture), geological metrics, borehole assays, and operational logs.",
    },
    {
        "name": "Production Forecasting & Shortfall Risk",
        "description": "Module C/E: Monthly production shortfall predictions, SHAP root-cause attributions, historical trend analysis, and model retraining.",
    },
    {
        "name": "What-If Scenario Simulation",
        "description": "Module D/E: Physics-informed simulation sandbox with sub-additive synergy factor, recovery bounding, and strict blast parameter safety enforcement.",
    },
    {
        "name": "Prescriptive Recommendations",
        "description": "Module D/E: Ranked corrective action recommendations and human-in-the-loop approval workflow (pending -> approved / rejected).",
    },
    {
        "name": "Data Health & Diagnostics",
        "description": "System health monitoring, database entity counts, spatial coverage statistics, and ML model registry metadata.",
    },
]

app = FastAPI(
    title="SIH26009 MOIL Intelligence Platform API",
    description=(
        "AI/ML + Space Technology Platform for Manganese Reserve Estimation, "
        "Spatial Exploration Prospectivity, Production Shortfall Forecasting, and What-If Scenario Simulation.\n\n"
        "Built for Ministry of Mines / MOIL Limited."
    ),
    version="1.0.0",
    debug=config.DEBUG,
    lifespan=lifespan,
    openapi_tags=TAGS_METADATA,
)

# CORS Middleware for React frontend (Vite / Next.js / Leaflet / MapLibre)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== SYSTEM ENDPOINTS ====================

@app.get("/", tags=["System"])
async def root():
    """Service status and active platform modules."""
    return {
        "service": "SIH26009 MOIL Intelligence Platform Backend",
        "status": "RUNNING",
        "version": "1.0.0",
        "modules": {
            "Module A": "Multi-Modal Ingestion & Feature Engineering",
            "Module B": "Spatial Exploration Prospectivity Scoring (PostGIS GeoJSON)",
            "Module C": "Production Shortfall Forecasting & SHAP Attribution",
            "Module D": "What-If Scenario Simulation & Prescriptive Actions",
            "Module E": "FastAPI REST API Layer with 5-Tier RBAC & Redis Caching",
        },
        "docs_url": "/docs",
        "redoc_url": "/redoc",
    }


@app.get("/health", tags=["System"])
async def health_check():
    """Quick system health check."""
    redis_cli = get_redis_client()
    return {
        "status": "healthy",
        "cache_backend": "redis" if redis_cli is not None else "in_memory",
        "use_synthetic": config.USE_SYNTHETIC,
        "gee_enabled": config.ENABLE_GEE,
    }


# ==================== INCLUDE ROUTERS ====================

app.include_router(auth_router)
app.include_router(exploration_router)
app.include_router(ingestion_router)
app.include_router(production_router)
app.include_router(scenarios_router)
app.include_router(recommendations_router)
app.include_router(data_health_router)
