"""Test setup.

SAFETY: tests run against a SEPARATE database (<dev db name>_test, e.g.
affiliate_radar_test). The URL is derived from DATABASE_URL in backend/.env.
If the derived name does not end with "_test" the test run aborts, so your
real development data is never touched.

The schema is built with Alembic (`upgrade head`) so the migrations
themselves are tested too.
"""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import get_db
from app.main import app
from app.models import Platform

BACKEND_DIR = __import__("pathlib").Path(__file__).resolve().parents[1]

_dev_url = make_url(settings.DATABASE_URL)
TEST_URL = _dev_url.set(database=f"{_dev_url.database}_test")

if not TEST_URL.database.endswith("_test"):  # pragma: no cover
    raise RuntimeError("Refusing to run tests on a non-test database")

test_engine = create_engine(TEST_URL, pool_pre_ping=True)
TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)


def _reset_schema() -> None:
    """Drop every table in the TEST database, then migrate from scratch."""
    with test_engine.begin() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for table in inspect(conn).get_table_names():
            conn.execute(text(f"DROP TABLE `{table}`"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["db_url"] = TEST_URL.render_as_string(hide_password=False)
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session", autouse=True)
def test_database():
    _reset_schema()
    with TestSession() as db:
        db.add_all([Platform(name="Shopee"), Platform(name="TikTok Shop")])
        db.commit()
    yield
    test_engine.dispose()


@pytest.fixture(autouse=True)
def clean_products():
    """Each test starts with clean data tables (platforms & default weights remain)."""
    with test_engine.begin() as conn:
        existing_tables = set(inspect(conn).get_table_names())
        for table in (
            "affiliate_performance",
            "alerts",
            "watchlists",
            "product_matches",
            "api_sync_logs",
            "products",
        ):
            if table in existing_tables:
                conn.execute(text(f"DELETE FROM `{table}`"))
    yield


@pytest.fixture()
def client():
    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # No `with` block -> app lifespan (dev DB seeding) is not triggered.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def platform_ids():
    with TestSession() as db:
        return {p.name: p.id for p in db.query(Platform).all()}
