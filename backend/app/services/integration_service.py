"""Service orchestrating authorized marketplace connectors & sync audit logs."""
from datetime import datetime, timedelta
from decimal import Decimal
import time
from typing import Callable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import MarketplaceConnector
from app.connectors.shopee_affiliate import ShopeeAffiliateConnector
from app.connectors.tiktok_shop_affiliate import TikTokShopAffiliateConnector
from app.models import AffiliatePerformance, ApiSyncLog, Platform, Product, ProductSnapshot
from app.schemas.integration import ConnectorStatusResponse
from app.services.product_service import canonical_category
from app.utils.normalize import product_url_hash

CONNECTORS: dict[str, MarketplaceConnector] = {
    "shopee": ShopeeAffiliateConnector(),
    "tiktok_shop": TikTokShopAffiliateConnector(),
}


def _get_platform_by_name(db: Session, name: str) -> Platform:
    platform = db.scalars(select(Platform).where(Platform.name == name)).first()
    if platform is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Platform '{name}' not registered in database.",
        )
    return platform


def get_connectors_status(db: Session) -> list[ConnectorStatusResponse]:
    results: list[ConnectorStatusResponse] = []
    for connector in CONNECTORS.values():
        info = connector.status()
        platform = db.scalars(
            select(Platform).where(Platform.name == info.platform_name)
        ).first()
        last_log = None
        if platform is not None:
            last_log = db.scalars(
                select(ApiSyncLog)
                .where(ApiSyncLog.platform_id == platform.id)
                .order_by(ApiSyncLog.started_at.desc(), ApiSyncLog.id.desc())
                .limit(1)
            ).first()
        results.append(
            ConnectorStatusResponse(
                platform_key=info.platform_key,
                platform_name=info.platform_name,
                connector_name=info.connector_name,
                configured=info.configured,
                missing_env_vars=info.missing_env_vars,
                official_docs_url=info.official_docs_url,
                required_scopes=info.required_scopes,
                notes=info.notes,
                last_sync_at=last_log.finished_at or last_log.started_at if last_log else None,
                last_sync_status=last_log.status if last_log else None,
            )
        )
    return results


def sync_connector(
    db: Session,
    platform_key: str,
    *,
    keyword: str | None = None,
    limit: int = 20,
    dry_run: bool = False,
    sort_type: int | None = None,
    is_ams_offer: bool | None = None,
    is_key_seller: bool | None = None,
    transport: Callable | None = None,
) -> ApiSyncLog:
    connector = CONNECTORS.get(platform_key)
    if connector is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown connector '{platform_key}'. Available: {', '.join(CONNECTORS)}",
        )

    info = connector.status()
    platform = _get_platform_by_name(db, info.platform_name)
    started = datetime.now().replace(microsecond=0)

    log = ApiSyncLog(
        platform_id=platform.id,
        connector_name=info.connector_name,
        mode="dry_run" if dry_run else "official_api",
        status="failed",
        items_fetched=0,
        items_created=0,
        items_updated=0,
        snapshots_created=0,
        started_at=started,
    )

    if not info.configured:
        log.status = "skipped_unconfigured"
        log.error_message = (
            f"Connector not configured. Add {', '.join(info.missing_env_vars)} to "
            "backend/.env (never commit secrets to Git)."
        )
        log.finished_at = datetime.now().replace(microsecond=0)
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    try:
        if isinstance(connector, ShopeeAffiliateConnector):
            offers = connector.fetch_offers(
                keyword=keyword,
                limit=limit,
                sort_type=sort_type if sort_type is not None else 2,
                is_ams_offer=is_ams_offer,
                is_key_seller=is_key_seller,
                transport=transport,
            )
        else:
            offers = connector.fetch_offers(
                keyword=keyword, limit=limit, transport=transport
            )
    except Exception as exc:  # noqa: BLE001
        log.status = "failed"
        log.error_message = str(exc)[:1000]
        log.finished_at = datetime.now().replace(microsecond=0)
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    log.items_fetched = len(offers)
    now = datetime.now().replace(microsecond=0)

    if not dry_run:
        for offer in offers:
            url_hash = product_url_hash(offer.product_url)
            existing = db.scalars(
                select(Product).where(
                    Product.platform_id == platform.id,
                    Product.external_id == offer.external_id,
                )
            ).first()
            if existing is None and url_hash is not None:
                existing = db.scalars(
                    select(Product).where(Product.product_url_hash == url_hash)
                ).first()

            if existing is None:
                prod = Product(
                    platform_id=platform.id,
                    external_id=offer.external_id,
                    product_name=offer.product_name,
                    brand=offer.brand,
                    category=canonical_category(db, offer.category),
                    product_url=offer.product_url,
                    product_url_hash=url_hash,
                    image_url=offer.image_url,
                    current_price=offer.current_price,
                    discount_rate=offer.discount_rate,
                    commission_rate=offer.commission_rate,
                    rating=offer.rating,
                    total_sold=offer.total_sold,
                    data_source=offer.data_source,
                    is_demo=False,
                )
                db.add(prod)
                db.flush()
                log.items_created += 1
            else:
                prod = existing
                prod.product_name = offer.product_name
                if offer.brand is not None:
                    prod.brand = offer.brand
                if offer.category is not None:
                    prod.category = canonical_category(
                        db, offer.category, exclude_id=prod.id
                    )
                if offer.image_url is not None:
                    prod.image_url = offer.image_url
                if offer.current_price is not None:
                    prod.current_price = offer.current_price
                if offer.discount_rate is not None:
                    prod.discount_rate = offer.discount_rate
                if offer.commission_rate is not None:
                    prod.commission_rate = offer.commission_rate
                if offer.rating is not None:
                    prod.rating = offer.rating
                if offer.total_sold is not None:
                    prod.total_sold = offer.total_sold
                prod.data_source = offer.data_source
                prod.is_demo = False
                log.items_updated += 1

            snap = ProductSnapshot(
                product_id=prod.id,
                price=offer.current_price,
                original_price=offer.original_price,
                discount_rate=offer.discount_rate,
                total_sold=offer.total_sold,
                commission_rate=offer.commission_rate,
                rating=offer.rating,
                source=offer.data_source,
                notes=f"Synced via {info.connector_name}",
                captured_at=now,
            )
            db.add(snap)
            log.snapshots_created += 1

    log.status = "success"
    log.finished_at = datetime.now().replace(microsecond=0)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def list_sync_logs(db: Session, limit: int = 50) -> list[ApiSyncLog]:
    return list(
        db.scalars(
            select(ApiSyncLog)
            .order_by(ApiSyncLog.started_at.desc(), ApiSyncLog.id.desc())
            .limit(limit)
        ).all()
    )


def generate_shopee_short_link(
    origin_url: str,
    *,
    sub_ids: list[str] | None = None,
    transport: Callable | None = None,
) -> str:
    connector = CONNECTORS["shopee"]
    assert isinstance(connector, ShopeeAffiliateConnector)
    info = connector.status()
    if not info.configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"Shopee connector not configured. Add {', '.join(info.missing_env_vars)} "
                "to backend/.env."
            ),
        )
    try:
        return connector.generate_short_link(
            origin_url, sub_ids=sub_ids, transport=transport
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


def sync_shopee_conversions(
    db: Session,
    *,
    days: int = 7,
    limit: int = 100,
    dry_run: bool = False,
    transport: Callable | None = None,
) -> ApiSyncLog:
    connector = CONNECTORS["shopee"]
    assert isinstance(connector, ShopeeAffiliateConnector)
    info = connector.status()
    platform = _get_platform_by_name(db, info.platform_name)
    started = datetime.now().replace(microsecond=0)

    log = ApiSyncLog(
        platform_id=platform.id,
        connector_name="shopee_conversion_report",
        mode="dry_run" if dry_run else "official_api",
        status="failed",
        items_fetched=0,
        items_created=0,
        items_updated=0,
        snapshots_created=0,
        started_at=started,
    )

    if not info.configured:
        log.status = "skipped_unconfigured"
        log.error_message = (
            f"Connector not configured. Add {', '.join(info.missing_env_vars)} to "
            "backend/.env (never commit secrets to Git)."
        )
        log.finished_at = datetime.now().replace(microsecond=0)
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    end_ts = int(time.time())
    start_ts = int((datetime.now() - timedelta(days=days)).timestamp())
    try:
        rows = connector.fetch_conversion_report(
            purchase_time_start=start_ts,
            purchase_time_end=end_ts,
            limit=limit,
            transport=transport,
        )
    except Exception as exc:  # noqa: BLE001
        log.status = "failed"
        log.error_message = str(exc)[:1000]
        log.finished_at = datetime.now().replace(microsecond=0)
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    log.items_fetched = len(rows)

    if not dry_run and rows:
        # Aggregate per (report_date, external_item_id/name) and replace cleanly per synced item-day.
        ext_map = {
            p.external_id: p.id
            for p in db.scalars(
                select(Product).where(
                    Product.platform_id == platform.id,
                    Product.external_id.is_not(None),
                )
            ).all()
            if p.external_id
        }
        grouped: dict[tuple, dict] = {}
        for r in rows:
            key = (r["report_date"], r["external_item_id"] or r["external_product_name"] or "unknown")
            bucket = grouped.setdefault(
                key,
                {
                    "report_date": r["report_date"],
                    "product_id": ext_map.get(r["external_item_id"]) if r["external_item_id"] else None,
                    "external_product_name": r["external_product_name"],
                    "orders": 0,
                    "gmv": Decimal("0.00"),
                    "commission": Decimal("0.00"),
                },
            )
            bucket["orders"] += r["qty"]
            bucket["gmv"] += r["gmv"] or Decimal("0.00")
            bucket["commission"] += r["commission"] or Decimal("0.00")

        for b in grouped.values():
            existing = db.scalars(
                select(AffiliatePerformance).where(
                    AffiliatePerformance.platform_id == platform.id,
                    AffiliatePerformance.report_date == b["report_date"],
                    AffiliatePerformance.external_product_name == b["external_product_name"],
                    AffiliatePerformance.source == "shopee_api",
                )
            ).first()
            if existing is None:
                db.add(
                    AffiliatePerformance(
                        platform_id=platform.id,
                        product_id=b["product_id"],
                        external_product_name=b["external_product_name"],
                        clicks=0,
                        orders=b["orders"],
                        gmv=b["gmv"],
                        commission=b["commission"],
                        report_date=b["report_date"],
                        source="shopee_api",
                    )
                )
                log.items_created += 1
            else:
                existing.product_id = b["product_id"]
                existing.orders = b["orders"]
                existing.gmv = b["gmv"]
                existing.commission = b["commission"]
                log.items_updated += 1

    log.status = "success"
    log.finished_at = datetime.now().replace(microsecond=0)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log
