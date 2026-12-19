from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.platform import Platform


class ApiSyncLog(Base):
    """Audit log & data-freshness tracker for authorized marketplace API syncs."""

    __tablename__ = "api_sync_logs"
    __table_args__ = (
        Index("ix_api_sync_logs_platform_started", "platform_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_id: Mapped[int] = mapped_column(
        ForeignKey("platforms.id"),
        nullable=False,
    )
    connector_name: Mapped[str] = mapped_column(String(80), nullable=False)
    mode: Mapped[str] = mapped_column(String(30), nullable=False)  # official_api | dry_run
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # success | failed | skipped_unconfigured
    items_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    items_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    items_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    snapshots_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)

    platform: Mapped[Platform] = relationship(lazy="joined")

    @property
    def platform_name(self) -> str | None:
        return self.platform.name if self.platform else None
