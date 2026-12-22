import asyncio
from contextlib import asynccontextmanager, suppress
import logging

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, engine, get_db
from app.models import (  # noqa: F401
    AffiliatePerformance,
    Alert,
    ApiSyncLog,
    Platform,
    Product,
    ProductMatch,
    ProductScore,
    ProductSnapshot,
    ScoringWeightConfig,
    WatchlistItem,
)
from app.routes import agent, analytics, integrations, intelligence, products, snapshots
from app.schemas.snapshot import DashboardSummaryResponse
from app.services import scheduler_service, snapshot_service
from app.services.image_service import PRODUCT_UPLOAD_DIR, STATIC_DIR, UPLOAD_ROOT
from app.utils.auth import extract_api_key, is_valid_api_key

logger = logging.getLogger("affiliate_radar")

DEFAULT_PLATFORMS = ("Shopee", "TikTok Shop")


def seed_platforms() -> None:
    """Insert Shopee / TikTok Shop once (skip names that already exist)."""
    with SessionLocal() as db:
        existing = set(db.scalars(select(Platform.name)))
        for name in DEFAULT_PLATFORMS:
            if name not in existing:
                db.add(Platform(name=name))
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Tables are created by Alembic (`alembic upgrade head`), not here.
    try:
        seed_platforms()
    except SQLAlchemyError as exc:
        logger.error(
            "Could not seed platforms (is MySQL running and did you run "
            "'alembic upgrade head'?): %s",
            exc.__class__.__name__,
        )

    scheduler_task = None
    if settings.ENABLE_SCHEDULER:
        scheduler_task = asyncio.create_task(scheduler_service.run_periodic_jobs())

    try:
        yield
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            with suppress(asyncio.CancelledError):
                await scheduler_task


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def enforce_public_api_key(request: Request, call_next):
    """When exposing the backend over a public tunnel (PUBLIC_API_KEY_REQUIRED=true),
    require AGENT_API_KEY for every `/api/*` call except `/api/health` and CORS
    preflight. Direct local requests without proxy headers stay frictionless when
    TRUST_LOCALHOST_WITHOUT_KEY=true (note `/api/agent/*` still requires the key
    via its router dependency).
    """
    if settings.PUBLIC_API_KEY_REQUIRED:
        path = request.url.path
        if (
            request.method != "OPTIONS"
            and path.startswith("/api/")
            and path != "/api/health"
        ):
            client_host = request.client.host if request.client else ""
            has_proxy_header = (
                "x-forwarded-for" in request.headers
                or "cf-connecting-ip" in request.headers
            )
            is_trusted_local = (
                settings.TRUST_LOCALHOST_WITHOUT_KEY
                and client_host in ("127.0.0.1", "::1", "testclient")
                and not has_proxy_header
            )
            if not is_trusted_local:
                expected = settings.AGENT_API_KEY
                if not (expected and expected.strip()):
                    return JSONResponse(
                        status_code=503,
                        content={"detail": "AGENT_API_KEY is not configured in backend/.env"},
                    )
                provided = extract_api_key(
                    request.headers.get("x-api-key"),
                    request.headers.get("authorization"),
                )
                if not is_valid_api_key(provided, expected):
                    return JSONResponse(
                        status_code=401,
                        content={
                            "detail": "Invalid or missing API key. Provide X-API-Key or Authorization: Bearer <key>."
                        },
                    )
    return await call_next(request)


# Register snapshots & intelligence routers alongside products so specific paths
# match ahead of `/api/products/{product_id}`.
app.include_router(snapshots.router)
app.include_router(products.router)
app.include_router(analytics.router)
app.include_router(integrations.router)
app.include_router(intelligence.router)
app.include_router(agent.router)

PRODUCT_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_ROOT)), name="uploads")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def home():
    return {
        "message": "Welcome to Affiliate Radar API",
        "version": settings.APP_VERSION,
    }


@app.get("/api/health")
def health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "disconnected",
                "application": settings.APP_NAME,
            },
        )

    return {
        "status": "healthy",
        "database": "connected",
        "application": settings.APP_NAME,
    }


@app.get("/api/platforms")
def get_platforms(db: Session = Depends(get_db)):
    platforms = db.scalars(select(Platform).order_by(Platform.id)).all()
    return [{"id": p.id, "name": p.name} for p in platforms]


@app.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
def dashboard_summary(db: Session = Depends(get_db)):
    return snapshot_service.get_dashboard_summary(db)
