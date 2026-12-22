"""Business logic for external agent / Muse.ai endpoints."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Alert, Platform, Product, WatchlistItem
from app.schemas.agent import (
    AgentBriefingResponse,
    AgentCreativeBriefResponse,
    AgentIngestIssue,
    AgentIngestRequest,
    AgentIngestResponse,
)
from app.services import (
    analytics_service,
    intelligence_service,
    product_service,
)
from app.services.product_service import TRACKED_METRIC_FIELDS, canonical_category
from app.services.snapshot_service import build_snapshot_from_product
from app.utils.normalize import product_url_hash
from app.utils.presets import PRESET_CATEGORIES, guess_category_from_name

_BRIEF_CHECK_FIELDS = (
    "brand",
    "category",
    "current_price",
    "discount_rate",
    "commission_rate",
    "rating",
    "total_sold",
    "image_url",
    "product_url",
)

_COMPLIANCE_REMINDERS = (
    "Jangan pernah mengarang angka yang ada di missing_fields (rating, diskon, brand, terjual, atau harga).",
    "Jika video memakai klip AI realistis dari fal.ai, wajib aktifkan label/disclosure AI-generated di TikTok / Reels / Shorts.",
    "Sertakan disclosure affiliate secara jujur (mis. tautan afiliasi / keranjang kuning) dan hindari klaim berlebihan tanpa bukti.",
    "Verifikasi harga, diskon, stok, dan link affiliate terbaru sebelum video dipublikasikan.",
)


def get_briefing(
    db: Session,
    *,
    limit: int = 5,
    category: str | None = None,
    platform_id: int | None = None,
) -> AgentBriefingResponse:
    total_real_products = (
        db.scalar(select(func.count(Product.id)).where(Product.is_demo.is_(False)))
        or 0
    )
    unread_alerts = (
        db.scalar(select(func.count(Alert.id)).where(Alert.is_read.is_(False))) or 0
    )
    watchlist_count = db.scalar(select(func.count(WatchlistItem.id))) or 0

    top_opportunities = analytics_service.list_opportunities(
        db,
        page=1,
        page_size=limit,
        platform_id=platform_id,
        category=category,
        demo_filter="real",
        sort_by="total_score",
    ).items

    trending_products = analytics_service.list_opportunities(
        db,
        page=1,
        page_size=limit,
        platform_id=platform_id,
        category=category,
        demo_filter="real",
        sort_by="daily_sales_velocity",
    ).items

    return AgentBriefingResponse(
        total_real_products=total_real_products,
        unread_alerts=unread_alerts,
        watchlist_count=watchlist_count,
        preset_categories=list(PRESET_CATEGORIES),
        top_opportunities=top_opportunities,
        trending_products=trending_products,
    )


def _find_existing_product(
    db: Session,
    *,
    platform_id: int,
    url_hash: str | None,
    external_id: str | None,
) -> Product | None:
    if url_hash:
        found = db.scalars(
            select(Product).where(Product.product_url_hash == url_hash).limit(1)
        ).first()
        if found is not None:
            return found
    if external_id:
        return db.scalars(
            select(Product)
            .where(
                Product.platform_id == platform_id,
                Product.external_id == external_id,
            )
            .limit(1)
        ).first()
    return None


def _is_empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def ingest_items(db: Session, payload: AgentIngestRequest) -> AgentIngestResponse:
    platforms = list(db.scalars(select(Platform)).all())
    platform_by_id = {p.id: p.id for p in platforms}
    platform_by_name = {p.name.lower(): p.id for p in platforms}

    created = 0
    updated = 0
    skipped = 0
    failed = 0
    product_ids: list[int] = []
    affected_ids: list[int] = []
    issues: list[AgentIngestIssue] = []

    for idx, item in enumerate(payload.items):
        pid = None
        if item.platform_id is not None:
            pid = platform_by_id.get(item.platform_id)
        elif item.platform_name is not None:
            pid = platform_by_name.get(item.platform_name.lower())

        if pid is None:
            failed += 1
            issues.append(
                AgentIngestIssue(
                    index=idx,
                    product_name=item.product_name,
                    reason="Unknown platform_id or platform_name.",
                )
            )
            continue

        url_hash = product_url_hash(item.product_url)
        existing = _find_existing_product(
            db,
            platform_id=pid,
            url_hash=url_hash,
            external_id=item.external_id,
        )

        if existing is not None:
            changed = False
            metrics_changed = False

            # Fill missing metadata only (never overwrite existing user/verified values).
            for field in ("brand", "image_url", "description"):
                incoming = getattr(item, field)
                if _is_empty(getattr(existing, field)) and not _is_empty(incoming):
                    setattr(existing, field, incoming)
                    changed = True

            if _is_empty(existing.external_id) and not _is_empty(item.external_id):
                conflict = db.scalar(
                    select(Product.id)
                    .where(
                        Product.platform_id == existing.platform_id,
                        Product.external_id == item.external_id,
                        Product.id != existing.id,
                    )
                    .limit(1)
                )
                if conflict is None:
                    existing.external_id = item.external_id
                    changed = True

            if (
                existing.product_url_hash is None
                and item.product_url
                and url_hash is not None
            ):
                conflict = db.scalar(
                    select(Product.id)
                    .where(
                        Product.product_url_hash == url_hash,
                        Product.id != existing.id,
                    )
                    .limit(1)
                )
                if conflict is None:
                    existing.product_url = item.product_url
                    existing.product_url_hash = url_hash
                    changed = True

            if _is_empty(existing.category):
                guessed = item.category or guess_category_from_name(item.product_name)
                resolved_cat = canonical_category(db, guessed, exclude_id=existing.id)
                if resolved_cat:
                    existing.category = resolved_cat
                    changed = True

            # Update tracked metrics only when provided and actually changed.
            for field in TRACKED_METRIC_FIELDS:
                incoming = getattr(item, field)
                if incoming is not None and getattr(existing, field) != incoming:
                    setattr(existing, field, incoming)
                    changed = True
                    metrics_changed = True

            if metrics_changed:
                db.add(build_snapshot_from_product(existing))

            product_ids.append(existing.id)
            if changed:
                updated += 1
                affected_ids.append(existing.id)
            else:
                skipped += 1
            continue

        resolved_cat = canonical_category(
            db, item.category or guess_category_from_name(item.product_name)
        )
        product = Product(
            platform_id=pid,
            external_id=item.external_id,
            product_name=item.product_name,
            brand=item.brand,
            category=resolved_cat,
            description=item.description,
            product_url=item.product_url,
            product_url_hash=url_hash,
            image_url=item.image_url,
            current_price=item.current_price,
            discount_rate=item.discount_rate,
            commission_rate=item.commission_rate,
            rating=item.rating,
            total_sold=item.total_sold,
            data_source=item.data_source,
            is_demo=False,
        )
        db.add(product)
        db.flush()

        if any(getattr(product, f) is not None for f in TRACKED_METRIC_FIELDS):
            db.add(build_snapshot_from_product(product))

        created += 1
        product_ids.append(product.id)
        affected_ids.append(product.id)

    db.commit()

    if payload.recalculate and affected_ids:
        unique_ids = list(dict.fromkeys(affected_ids))
        if len(unique_ids) > 10:
            analytics_service.recalculate_scores(db)
        else:
            for pid in unique_ids:
                analytics_service.recalculate_scores(db, product_id=pid)

    return AgentIngestResponse(
        created=created,
        updated=updated,
        skipped=skipped,
        failed=failed,
        product_ids=product_ids,
        issues=issues,
    )


def get_creative_brief(db: Session, product_id: int) -> AgentCreativeBriefResponse:
    product = product_service.get_product(db, product_id)
    score = analytics_service.get_product_score(db, product_id)
    angles_resp = intelligence_service.get_product_content_angles(db, product_id)

    missing_fields = [
        field for field in _BRIEF_CHECK_FIELDS if _is_empty(getattr(product, field))
    ]

    return AgentCreativeBriefResponse(
        product=product,
        score=score,
        content_angles=angles_resp.angles,
        missing_fields=missing_fields,
        compliance_reminders=list(_COMPLIANCE_REMINDERS),
    )
