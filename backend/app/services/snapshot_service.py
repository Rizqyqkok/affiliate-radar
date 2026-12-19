"""Historical snapshot business logic and CSV snapshot importer."""
import csv
from datetime import datetime
import io

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Platform, Product, ProductScore, ProductSnapshot
from app.schemas.product import CsvImportIssue, CsvImportResponse
from app.schemas.snapshot import (
    DashboardSummaryResponse,
    SnapshotCreate,
    SnapshotListResponse,
    SnapshotSummary,
)
from app.utils.normalize import product_url_hash

MAX_SNAPSHOT_CSV_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_SNAPSHOT_CSV_ROWS = 1000

SNAPSHOT_TEMPLATE_HEADERS = [
    "product_url",
    "product_id",
    "captured_at",
    "price",
    "original_price",
    "discount_rate",
    "total_sold",
    "commission_rate",
    "rating",
    "review_count",
    "source",
    "notes",
]

SNAPSHOT_HEADER_ALIASES = {
    "product_id": "product_id",
    "product_url": "product_url",
    "url": "product_url",
    "link": "product_url",
    "link_produk": "product_url",
    "captured_at": "captured_at",
    "date": "captured_at",
    "tanggal": "captured_at",
    "timestamp": "captured_at",
    "price": "price",
    "current_price": "price",
    "harga": "price",
    "original_price": "original_price",
    "harga_awal": "original_price",
    "discount_rate": "discount_rate",
    "discount": "discount_rate",
    "diskon": "discount_rate",
    "total_sold": "total_sold",
    "sold": "total_sold",
    "terjual": "total_sold",
    "commission_rate": "commission_rate",
    "commission": "commission_rate",
    "komisi": "commission_rate",
    "rating": "rating",
    "review_count": "review_count",
    "reviews": "review_count",
    "ulasan": "review_count",
    "source": "source",
    "sumber": "source",
    "notes": "notes",
    "catatan": "notes",
}


def has_product_metrics(product: Product) -> bool:
    return any(
        getattr(product, attr) is not None
        for attr in (
            "current_price",
            "discount_rate",
            "total_sold",
            "commission_rate",
            "rating",
        )
    )


def build_snapshot_from_product(
    product: Product,
    *,
    source: str | None = None,
    notes: str | None = None,
    captured_at: datetime | None = None,
) -> ProductSnapshot | None:
    if not has_product_metrics(product):
        return None
    return ProductSnapshot(
        product_id=product.id,
        price=product.current_price,
        discount_rate=product.discount_rate,
        total_sold=product.total_sold,
        commission_rate=product.commission_rate,
        rating=product.rating,
        source=source or product.data_source or "manual",
        notes=notes,
        captured_at=captured_at or datetime.now().replace(microsecond=0),
    )


def _metric_delta(items: list[ProductSnapshot], attr: str):
    values = [getattr(s, attr) for s in items if getattr(s, attr) is not None]
    if len(values) < 2:
        return None
    return values[-1] - values[0]


def _get_product_or_404(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found",
        )
    return product


def _sync_product_from_snapshot(product: Product, snapshot: ProductSnapshot) -> None:
    if snapshot.price is not None:
        product.current_price = snapshot.price
    if snapshot.discount_rate is not None:
        product.discount_rate = snapshot.discount_rate
    if snapshot.total_sold is not None:
        product.total_sold = snapshot.total_sold
    if snapshot.commission_rate is not None:
        product.commission_rate = snapshot.commission_rate
    if snapshot.rating is not None:
        product.rating = snapshot.rating


def list_snapshots(
    db: Session,
    product_id: int,
    *,
    limit: int = 200,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> SnapshotListResponse:
    product = _get_product_or_404(db, product_id)

    filters = [ProductSnapshot.product_id == product_id]
    if from_date is not None:
        filters.append(ProductSnapshot.captured_at >= from_date)
    if to_date is not None:
        filters.append(ProductSnapshot.captured_at <= to_date)

    # Fetch the most recent `limit` rows, then return them chronologically for charts.
    rows = list(
        db.scalars(
            select(ProductSnapshot)
            .where(*filters)
            .order_by(ProductSnapshot.captured_at.desc(), ProductSnapshot.id.desc())
            .limit(limit)
        ).all()
    )
    rows.reverse()

    total = db.scalar(select(func.count(ProductSnapshot.id)).where(*filters)) or 0
    summary = SnapshotSummary(
        total=total,
        first_captured_at=rows[0].captured_at if rows else None,
        latest_captured_at=rows[-1].captured_at if rows else None,
        price_change=_metric_delta(rows, "price"),
        sold_change=_metric_delta(rows, "total_sold"),
        commission_change=_metric_delta(rows, "commission_rate"),
        rating_change=_metric_delta(rows, "rating"),
    )

    return SnapshotListResponse(
        product_id=product.id,
        product_name=product.product_name,
        summary=summary,
        items=rows,
    )


def create_snapshot(
    db: Session, product_id: int, data: SnapshotCreate
) -> ProductSnapshot:
    product = _get_product_or_404(db, product_id)
    captured_at = data.captured_at or datetime.now().replace(microsecond=0)

    snapshot = ProductSnapshot(
        product_id=product.id,
        price=data.price,
        original_price=data.original_price,
        discount_rate=data.discount_rate,
        total_sold=data.total_sold,
        commission_rate=data.commission_rate,
        rating=data.rating,
        review_count=data.review_count,
        source="demo" if product.is_demo and data.source == "manual" else data.source,
        notes=data.notes,
        captured_at=captured_at,
    )
    db.add(snapshot)
    db.flush()

    if data.sync_product:
        latest_captured = db.scalar(
            select(func.max(ProductSnapshot.captured_at)).where(
                ProductSnapshot.product_id == product.id
            )
        )
        if latest_captured is None or snapshot.captured_at >= latest_captured:
            _sync_product_from_snapshot(product, snapshot)

    db.commit()
    db.refresh(snapshot)
    return snapshot


def delete_snapshot(db: Session, product_id: int, snapshot_id: int) -> None:
    snapshot = db.get(ProductSnapshot, snapshot_id)
    if snapshot is None or snapshot.product_id != product_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Snapshot {snapshot_id} not found for product {product_id}",
        )
    db.delete(snapshot)
    db.commit()


def build_snapshot_template_csv() -> str:
    """Downloadable CSV template for historical snapshots (uses demo product URL)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(SNAPSHOT_TEMPLATE_HEADERS)
    writer.writerow(
        [
            "https://shopee.co.id/demo-wireless-earbuds",
            "",
            "2026-12-18 09:00",
            "259000",
            "299000",
            "13.4",
            "100",
            "8",
            "4.7",
            "42",
            "demo",
            "Contoh snapshot hari ke-1 (data demo)",
        ]
    )
    writer.writerow(
        [
            "https://shopee.co.id/demo-wireless-earbuds",
            "",
            "2026-12-19 09:00",
            "249000",
            "299000",
            "16.7",
            "135",
            "8.5",
            "4.8",
            "51",
            "demo",
            "Contoh snapshot hari ke-2 (data demo)",
        ]
    )
    writer.writerow(
        [
            "https://shopee.co.id/demo-wireless-earbuds",
            "",
            "2026-12-20 09:00",
            "239000",
            "299000",
            "20",
            "185",
            "9",
            "4.8",
            "64",
            "demo",
            "Contoh snapshot hari ke-3 (data demo)",
        ]
    )
    return buf.getvalue()


def _detect_delimiter(text: str) -> str:
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    counts = {d: first_line.count(d) for d in (",", ";", "\t")}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def _normalize_header(raw: str) -> str:
    return "_".join(raw.strip().lower().replace("-", " ").split())


def _parse_timestamp(raw: str) -> datetime | None:
    val = raw.strip()
    if not val:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
    ):
        try:
            return datetime.strptime(val, fmt)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt
    except ValueError:
        return None


def _format_validation_error(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", []))
        msg = err.get("msg", "Invalid value").replace("Value error, ", "")
        parts.append(f"{loc}: {msg}" if loc else msg)
    return "; ".join(parts)


def import_snapshots_csv(
    db: Session,
    raw_bytes: bytes,
    *,
    dry_run: bool = False,
) -> CsvImportResponse:
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file is empty.",
        )
    if len(raw_bytes) > MAX_SNAPSHOT_CSV_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file is too large (maximum 2 MB).",
        )

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a UTF-8 encoded CSV file (not .xlsx or binary).",
        )

    delimiter = _detect_delimiter(text)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        raw_headers = next(reader)
    except StopIteration:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file has no header row.",
        )

    col_map: dict[int, str] = {}
    for idx, header in enumerate(raw_headers):
        mapped = SNAPSHOT_HEADER_ALIASES.get(_normalize_header(header))
        if mapped and mapped not in col_map.values():
            col_map[idx] = mapped

    mapped_fields = set(col_map.values())
    if "product_id" not in mapped_fields and "product_url" not in mapped_fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must have a 'product_id' or 'product_url' column to match products.",
        )
    if "captured_at" not in mapped_fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must have a 'captured_at' (or 'date') column.",
        )

    # Preload products by id and normalised URL hash.
    all_products = db.scalars(select(Product)).all()
    products_by_id = {p.id: p for p in all_products}
    products_by_url_hash = {
        p.product_url_hash: p for p in all_products if p.product_url_hash
    }

    existing_keys: set[tuple[int, datetime]] = {
        (pid, ts)
        for pid, ts in db.execute(
            select(ProductSnapshot.product_id, ProductSnapshot.captured_at)
        ).all()
    }
    seen_in_csv: dict[tuple[int, datetime], int] = {}

    total_rows = 0
    to_create: list[ProductSnapshot] = []
    newest_per_product: dict[int, ProductSnapshot] = {}
    skipped_duplicates = 0
    failed = 0
    issues: list[CsvImportIssue] = []

    for line_no, raw_row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in raw_row):
            continue

        total_rows += 1
        if total_rows > MAX_SNAPSHOT_CSV_ROWS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"CSV has too many rows (maximum {MAX_SNAPSHOT_CSV_ROWS} snapshots per upload).",
            )

        row_dict = {
            field: (raw_row[idx].strip() if idx < len(raw_row) else "")
            for idx, field in col_map.items()
        }

        raw_pid = row_dict.pop("product_id", "")
        raw_url = row_dict.pop("product_url", "")
        raw_ts = row_dict.pop("captured_at", "")

        # Resolve product
        product: Product | None = None
        if raw_pid:
            if raw_pid.isdigit():
                product = products_by_id.get(int(raw_pid))
        if product is None and raw_url:
            h = product_url_hash(raw_url)
            if h:
                product = products_by_url_hash.get(h)

        if product is None:
            failed += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="error",
                    product_name=raw_url or raw_pid or None,
                    reason="No matching product found for product_id / product_url.",
                )
            )
            continue

        captured_at = _parse_timestamp(raw_ts)
        if captured_at is None:
            failed += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="error",
                    product_name=product.product_name,
                    reason="Invalid or missing captured_at (use YYYY-MM-DD or YYYY-MM-DD HH:MM).",
                )
            )
            continue

        if not row_dict.get("source"):
            row_dict["source"] = "demo" if product.is_demo else "csv_import"

        try:
            validated = SnapshotCreate.model_validate(
                {**row_dict, "captured_at": captured_at}
            )
        except ValidationError as exc:
            failed += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="error",
                    product_name=product.product_name,
                    reason=_format_validation_error(exc),
                )
            )
            continue

        dedup_key = (product.id, validated.captured_at)
        if dedup_key in existing_keys:
            skipped_duplicates += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="duplicate",
                    product_name=product.product_name,
                    reason=f"Snapshot at {validated.captured_at:%Y-%m-%d %H:%M} already exists.",
                )
            )
            continue
        if dedup_key in seen_in_csv:
            skipped_duplicates += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="duplicate",
                    product_name=product.product_name,
                    reason=f"Duplicate snapshot timestamp within CSV (same as row {seen_in_csv[dedup_key]}).",
                )
            )
            continue

        seen_in_csv[dedup_key] = line_no
        snap = ProductSnapshot(
            product_id=product.id,
            price=validated.price,
            original_price=validated.original_price,
            discount_rate=validated.discount_rate,
            total_sold=validated.total_sold,
            commission_rate=validated.commission_rate,
            rating=validated.rating,
            review_count=validated.review_count,
            source=validated.source,
            notes=validated.notes,
            captured_at=validated.captured_at,
        )
        to_create.append(snap)

        prev = newest_per_product.get(product.id)
        if prev is None or snap.captured_at >= prev.captured_at:
            newest_per_product[product.id] = snap

    if not dry_run and to_create:
        db.add_all(to_create)
        db.flush()

        # Sync current values on each affected product if imported snapshot is newest.
        for pid, latest_imported in newest_per_product.items():
            db_max = db.scalar(
                select(func.max(ProductSnapshot.captured_at)).where(
                    ProductSnapshot.product_id == pid
                )
            )
            if db_max is None or latest_imported.captured_at >= db_max:
                _sync_product_from_snapshot(products_by_id[pid], latest_imported)

        db.commit()

    return CsvImportResponse(
        dry_run=dry_run,
        total_rows=total_rows,
        created=len(to_create),
        skipped_duplicates=skipped_duplicates,
        failed=failed,
        issues=issues,
    )


def get_dashboard_summary(db: Session) -> DashboardSummaryResponse:
    total_products = db.scalar(select(func.count(Product.id))) or 0
    demo_products = (
        db.scalar(select(func.count(Product.id)).where(Product.is_demo.is_(True))) or 0
    )
    total_snapshots = db.scalar(select(func.count(ProductSnapshot.id))) or 0

    history_subq = (
        select(ProductSnapshot.product_id)
        .group_by(ProductSnapshot.product_id)
        .having(func.count(ProductSnapshot.id) >= 2)
        .subquery()
    )
    products_with_history = db.scalar(select(func.count()).select_from(history_subq)) or 0
    marketplaces = db.scalar(select(func.count(Platform.id))) or 0

    latest_score_ids = (
        select(func.max(ProductScore.id))
        .group_by(ProductScore.product_id)
        .subquery()
    )
    trending_products = (
        db.scalar(
            select(func.count(ProductScore.id)).where(
                ProductScore.id.in_(select(latest_score_ids)),
                ProductScore.trend_status.in_(("trending", "emerging")),
            )
        )
        or 0
    )
    hot_opportunities = (
        db.scalar(
            select(func.count(ProductScore.id)).where(
                ProductScore.id.in_(select(latest_score_ids)),
                ProductScore.total_score >= 70,
            )
        )
        or 0
    )

    return DashboardSummaryResponse(
        total_products=total_products,
        real_products=total_products - demo_products,
        demo_products=demo_products,
        total_snapshots=total_snapshots,
        products_with_history=products_with_history,
        trending_products=trending_products,
        hot_opportunities=hot_opportunities,
        marketplaces=marketplaces,
    )
