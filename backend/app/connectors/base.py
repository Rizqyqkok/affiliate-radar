"""Base abstractions for authorized marketplace connectors.

All connectors MUST:
- Use only official, documented endpoints and approved scopes.
- Read credentials from environment settings (never hardcoded, never logged).
- Enforce rate limiting and bounded exponential-backoff retries.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
import time
from typing import Callable, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class NormalizedOffer:
    """Common shape returned by any authorized marketplace connector."""

    external_id: str
    product_name: str
    brand: str | None = None
    category: str | None = None
    product_url: str | None = None
    image_url: str | None = None
    current_price: Decimal | None = None
    original_price: Decimal | None = None
    discount_rate: Decimal | None = None
    commission_rate: Decimal | None = None
    rating: Decimal | None = None
    total_sold: int | None = None
    data_source: str = "manual"


@dataclass(frozen=True)
class ConnectorInfo:
    platform_key: str
    platform_name: str
    connector_name: str
    configured: bool
    missing_env_vars: list[str]
    official_docs_url: str
    required_scopes: list[str]
    notes: str


class RateLimiter:
    """Simple per-connector minimum-interval rate limiter."""

    def __init__(self, min_interval_seconds: float = 1.0):
        self.min_interval = min_interval_seconds
        self._last_call = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_call
        if self._last_call > 0 and elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_call = time.monotonic()


def retry_with_backoff(
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay_seconds: float = 0.5,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> T:
    """Retry transient network/HTTP errors with bounded exponential backoff."""
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt >= max_attempts:
                break
            sleep_fn(base_delay_seconds * (2 ** (attempt - 1)))
    assert last_error is not None
    raise last_error


class MarketplaceConnector(ABC):
    platform_key: str
    platform_name: str
    connector_name: str

    @abstractmethod
    def status(self) -> ConnectorInfo:
        """Inspect whether required credentials exist (never return secret values)."""

    @abstractmethod
    def fetch_offers(
        self,
        *,
        keyword: str | None = None,
        limit: int = 20,
        transport: Callable | None = None,
    ) -> list[NormalizedOffer]:
        """Fetch approved product offers from the official marketplace API."""
