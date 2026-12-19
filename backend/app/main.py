import asyncio
from contextlib import asynccontextmanager, suppress
import logging

from fastapi import Depends, FastAPI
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
from app.routes import analytics, integrations, intelligence, products, snapshots
from app.schemas.snapshot import DashboardSummaryResponse
from app.services import scheduler_service, snapshot_service
from app.services.image_service import PRODUCT_UPLOAD_DIR, STATIC_DIR, UPLOAD_ROOT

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
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register snapshots & intelligence routers alongside products so specific paths
# match ahead of `/api/products/{product_id}`.
app.include_router(snapshots.router)
app.include_router(products.router)
app.include_router(analytics.router)
app.include_router(integrations.router)
app.include_router(intelligence.router)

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
