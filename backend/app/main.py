import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, engine, get_db
from app.models import Platform, Product  # noqa: F401  (registers tables)
from app.routes import products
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

    yield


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

app.include_router(products.router)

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
        # Database down -> 503 so the frontend can show "disconnected".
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
