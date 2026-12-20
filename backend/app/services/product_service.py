"""Product business logic. Routes stay thin; all DB work happens here."""
from decimal import Decimal
import math

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Platform, Product
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.image_service import delete_local_upload
from app.services.snapshot_service import build_snapshot_from_product
from app.utils.normalize import normalize_category, product_url_hash
from app.utils.presets import PRESET_CATEGORIES, guess_category_from_name

_PRESET_LOOKUP = {cat.lower(): cat for cat in PRESET_CATEGORIES}

TRACKED_METRIC_FIELDS = (
    "current_price",
    "discount_rate",
    "commission_rate",
    "rating",
    "total_sold",
)


def _cleanup_unused_upload(db: Session, image_url: str | None) -> None:
    if not image_url or not image_url.startswith("/uploads/products/"):
        return
    still_used = db.scalar(
        select(func.count(Product.id)).where(Product.image_url == image_url)
    )
    if not still_used:
        delete_local_upload(image_url)


def resolve_provenance(
    product_name: str,
    data_source: str | None,
    is_demo: bool | None,
    *,
    default_source: str = "manual",
) -> tuple[str, bool]:
    """Keep `data_source` and `is_demo` consistent.

    Products whose name starts with `[DEMO]` default to demo provenance unless
    explicitly overridden.
    """
    looks_demo = product_name.strip().upper().startswith("[DEMO]")
    if is_demo is None:
        resolved_demo = looks_demo or data_source == "demo"
    else:
        resolved_demo = is_demo

    if data_source is None:
        resolved_source = "demo" if resolved_demo else default_source
    else:
        resolved_source = data_source
        if resolved_source == "demo":
            resolved_demo = True

    return resolved_source, resolved_demo


def canonical_category(
    db: Session, category: str | None, exclude_id: int | None = None
) -> str | None:
    """Reuse the spelling that is already stored.

    MySQL's utf8mb4_unicode_ci collation compares case-insensitively, so
    'electronics' finds an existing 'Electronics' and we save 'Electronics'.
    """
    category = normalize_category(category)
    if category is None:
        return None
    query = (
        select(Product.category)
        .where(Product.category == category)
        .order_by(Product.id.asc())
    )
    if exclude_id is not None:
        query = query.where(Product.id != exclude_id)
    existing = db.scalar(query.limit(1))
    if existing is not None:
        return existing
    return _PRESET_LOOKUP.get(category.lower(), category)


def duplicate_url_error(existing: Product) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "message": f'This product link is already saved as "{existing.product_name}".',
            "field": "product_url",
            "existing_product_id": existing.id,
        },
    )


def _ensure_url_unique(
    db: Session, url_hash: str | None, exclude_id: int | None = None
) -> None:
    if url_hash is None:
        return
    query = select(Product).where(Product.product_url_hash == url_hash)
    if exclude_id is not None:
        query = query.where(Product.id != exclude_id)
    existing = db.scalars(query.limit(1)).first()
    if existing is not None:
        raise duplicate_url_error(existing)


def _ensure_platform_exists(db: Session, platform_id: int) -> None:
    if db.get(Platform, platform_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=[
                {
                    "loc": ["body", "platform_id"],
                    "msg": f"Platform with id {platform_id} does not exist",
                    "type": "value_error.platform_not_found",
                }
            ],
        )


def _commit(db: Session) -> None:
    """Commit and turn duplicate-key errors into a clear 409.

    The service checks duplicates first; this catches the rare race where two
    requests save the same product at the same moment.
    """
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "uq_product_url_hash" in str(exc.orig):
            message = "This product link is already saved."
            field = "product_url"
        else:
            message = "A product with this external_id already exists on this platform."
            field = "external_id"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"message": message, "field": field},
        )


def list_products(
    db: Session,
    *,
    page: int,
    page_size: int,
    search: str | None,
    platform_id: int | None,
    category: str | None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    min_commission: Decimal | None = None,
    min_rating: Decimal | None = None,
    min_sold: int | None = None,
    demo_filter: str = "all",
    sort_by: str,
    sort_order: str,
) -> dict:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_price cannot be greater than max_price.",
        )

    filters = []
    if search and search.strip():
        # icontains + autoescape: "50%" searches for the literal text "50%".
        filters.append(Product.product_name.icontains(search.strip(), autoescape=True))
    if platform_id is not None:
        filters.append(Product.platform_id == platform_id)
    if category and category.strip():
        filters.append(Product.category == normalize_category(category))
    if min_price is not None:
        filters.append(Product.current_price >= min_price)
    if max_price is not None:
        filters.append(Product.current_price <= max_price)
    if min_commission is not None:
        filters.append(Product.commission_rate >= min_commission)
    if min_rating is not None:
        filters.append(Product.rating >= min_rating)
    if min_sold is not None:
        filters.append(Product.total_sold >= min_sold)
    if demo_filter == "real":
        filters.append(Product.is_demo.is_(False))
    elif demo_filter == "demo":
        filters.append(Product.is_demo.is_(True))

    total = db.scalar(select(func.count(Product.id)).where(*filters)) or 0

    # sort_by is already restricted to a whitelist by the route (Literal),
    # so getattr cannot reach arbitrary attributes.
    column = getattr(Product, sort_by)
    order = column.asc() if sort_order == "asc" else column.desc()
    tie_breaker = Product.id.asc() if sort_order == "asc" else Product.id.desc()

    items = db.scalars(
        select(Product)
        .where(*filters)
        .order_by(order, tie_breaker)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


def list_categories(db: Session) -> list[str]:
    rows = db.scalars(
        select(Product.category)
        .where(Product.category.is_not(None), Product.category != "")
        .distinct()
        .order_by(Product.category)
    ).all()
    return list(rows)


def get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found",
        )
    return product


def lookup_product_by_url(db: Session, url: str) -> Product | None:
    """Find an existing product by normalized URL (ignores Shopee/TikTok tracking params)."""
    digest = product_url_hash(url)
    if digest is None:
        return None
    return db.scalars(
        select(Product).where(Product.product_url_hash == digest).limit(1)
    ).first()


def create_product(db: Session, data: ProductCreate) -> Product:
    _ensure_platform_exists(db, data.platform_id)
    values = data.model_dump()
    values["category"] = canonical_category(db, values["category"])
    values["product_url_hash"] = product_url_hash(values["product_url"])
    _ensure_url_unique(db, values["product_url_hash"])

    source, is_demo = resolve_provenance(
        values["product_name"], values.get("data_source"), values.get("is_demo")
    )
    values["data_source"] = source
    values["is_demo"] = is_demo

    product = Product(**values)
    db.add(product)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if "uq_product_url_hash" in str(exc.orig):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"message": "This product link is already saved.", "field": "product_url"},
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "A product with this external_id already exists on this platform.",
                "field": "external_id",
            },
        )

    initial_snapshot = build_snapshot_from_product(
        product,
        source=product.data_source,
        notes="Initial snapshot on product creation",
    )
    if initial_snapshot is not None:
        db.add(initial_snapshot)

    _commit(db)
    db.refresh(product)
    return product


def update_product(db: Session, product_id: int, data: ProductUpdate) -> Product:
    product = get_product(db, product_id)
    changes = data.model_dump(exclude_unset=True)  # PATCH: only sent fields

    if "platform_id" in changes:
        _ensure_platform_exists(db, changes["platform_id"])
    if "category" in changes:
        changes["category"] = canonical_category(
            db, changes["category"], exclude_id=product.id
        )
    if "product_url" in changes:
        changes["product_url_hash"] = product_url_hash(changes["product_url"])
        _ensure_url_unique(db, changes["product_url_hash"], exclude_id=product.id)

    if "is_demo" in changes and "data_source" not in changes:
        if changes["is_demo"] is True:
            changes["data_source"] = "demo"
        elif product.data_source == "demo":
            changes["data_source"] = "manual"
    elif "data_source" in changes and "is_demo" not in changes:
        if changes["data_source"] == "demo":
            changes["is_demo"] = True

    old_image_url = product.image_url
    metric_changed = any(
        field in changes and getattr(product, field) != changes[field]
        for field in TRACKED_METRIC_FIELDS
    )

    for field, value in changes.items():
        setattr(product, field, value)

    if changes:
        if metric_changed:
            snap = build_snapshot_from_product(
                product,
                source=product.data_source,
                notes="Auto-recorded from product update",
            )
            if snap is not None:
                db.add(snap)

        _commit(db)
        db.refresh(product)
        if "image_url" in changes and old_image_url != product.image_url:
            _cleanup_unused_upload(db, old_image_url)
    return product


def delete_product(db: Session, product_id: int) -> None:
    product = get_product(db, product_id)
    old_image_url = product.image_url
    db.delete(product)
    db.commit()
    _cleanup_unused_upload(db, old_image_url)


def auto_categorize_missing(db: Session) -> dict:
    """Fill `category` only where currently NULL/blank using keyword presets."""
    rows = db.scalars(
        select(Product).where((Product.category.is_(None)) | (Product.category == ""))
    ).all()
    updated = 0
    skipped = 0
    for prod in rows:
        guessed = guess_category_from_name(prod.product_name)
        if guessed:
            prod.category = guessed
            updated += 1
        else:
            skipped += 1
    if updated:
        db.commit()
    return {"checked": len(rows), "updated": updated, "skipped": skipped}
