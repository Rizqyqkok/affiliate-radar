"""Phase 6 service: cross-platform matching, watchlist, alerts, performance, content advisor."""
import csv
from datetime import date, datetime
from decimal import Decimal
import io

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analyzers.content_advisor import generate_content_angles
from app.analyzers.cross_platform_matcher import (
    build_comparison_note,
    compute_match_similarity,
)
from app.models import (
    AffiliatePerformance,
    Alert,
    Platform,
    Product,
    ProductMatch,
    ProductScore,
    ProductSnapshot,
    WatchlistItem,
)
from app.schemas.intelligence import (
    AlertCheckResponse,
    AlertResponse,
    ContentAngleItem,
    ContentAnglesResponse,
    MatchCreateManual,
    MatchScanResponse,
    PerformanceCreate,
    PerformanceDailyPoint,
    PerformanceItemResponse,
    PerformanceSummaryResponse,
    ProductBrief,
    ProductMatchResponse,
    WatchlistCreate,
    WatchlistResponse,
    WatchlistUpdate,
)
from app.schemas.product import CsvImportIssue, CsvImportResponse

# ---- Cross-Platform Matching --------------------------------------------

def _pair_ids(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _to_match_response(row: ProductMatch) -> ProductMatchResponse:
    return ProductMatchResponse(
        id=row.id,
        product_a=ProductBrief.model_validate(row.product_a),
        product_b=ProductBrief.model_validate(row.product_b),
        similarity_score=row.similarity_score,
        match_status=row.match_status,
        match_reason=row.match_reason,
        comparison_note=build_comparison_note(row.product_a, row.product_b),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def scan_cross_platform_matches(
    db: Session, *, min_similarity: Decimal = Decimal("45.00")
) -> MatchScanResponse:
    products = list(db.scalars(select(Product).order_by(Product.id)).all())
    existing_map = {
        (m.product_a_id, m.product_b_id): m
        for m in db.scalars(select(ProductMatch)).all()
    }

    checked = 0
    created = 0
    updated = 0

    for i, a in enumerate(products):
        for b in products[i + 1 :]:
            if a.platform_id == b.platform_id:
                continue
            checked += 1
            score, reason = compute_match_similarity(a, b)
            if score < min_similarity:
                continue
            pid_a, pid_b = _pair_ids(a.id, b.id)
            existing = existing_map.get((pid_a, pid_b))
            if existing is None:
                db.add(
                    ProductMatch(
                        product_a_id=pid_a,
                        product_b_id=pid_b,
                        similarity_score=score,
                        match_status="suggested",
                        match_reason=reason,
                    )
                )
                created += 1
            elif existing.match_status == "suggested":
                # Refresh score/reason for unreviewed suggestions; never overwrite confirmed/rejected.
                existing.similarity_score = score
                existing.match_reason = reason
                updated += 1

    db.commit()
    return MatchScanResponse(
        created=created, updated=updated, total_pairs_checked=checked
    )


def list_matches(
    db: Session, *, match_status: str | None = None
) -> list[ProductMatchResponse]:
    q = select(ProductMatch)
    if match_status:
        q = q.where(ProductMatch.match_status == match_status)
    rows = db.scalars(
        q.order_by(ProductMatch.similarity_score.desc(), ProductMatch.id.desc())
    ).all()
    return [_to_match_response(r) for r in rows]


def create_manual_match(
    db: Session, data: MatchCreateManual
) -> ProductMatchResponse:
    if data.product_a_id == data.product_b_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot match a product with itself.",
        )
    a = db.get(Product, data.product_a_id)
    b = db.get(Product, data.product_b_id)
    if a is None or b is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both products do not exist.",
        )
    if a.platform_id == b.platform_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cross-platform match requires products from different marketplaces.",
        )

    pid_a, pid_b = _pair_ids(a.id, b.id)
    score, reason = compute_match_similarity(a, b)
    full_reason = f"Manual link ({data.notes})" if data.notes else f"Manual link; {reason}"

    existing = db.scalars(
        select(ProductMatch).where(
            ProductMatch.product_a_id == pid_a, ProductMatch.product_b_id == pid_b
        )
    ).first()
    if existing is not None:
        existing.match_status = "confirmed"
        existing.similarity_score = score
        existing.match_reason = full_reason
        db.commit()
        db.refresh(existing)
        return _to_match_response(existing)

    row = ProductMatch(
        product_a_id=pid_a,
        product_b_id=pid_b,
        similarity_score=score,
        match_status="confirmed",
        match_reason=full_reason,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_match_response(row)


def review_match(
    db: Session, match_id: int, new_status: str
) -> ProductMatchResponse:
    row = db.get(ProductMatch, match_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match {match_id} not found",
        )
    row.match_status = new_status
    db.commit()
    db.refresh(row)
    return _to_match_response(row)


def delete_match(db: Session, match_id: int) -> None:
    row = db.get(ProductMatch, match_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match {match_id} not found",
        )
    db.delete(row)
    db.commit()


# ---- Watchlist ----------------------------------------------------------

def _to_watchlist_response(item: WatchlistItem) -> WatchlistResponse:
    p = item.product
    price_met = (
        item.target_price is not None
        and p.current_price is not None
        and p.current_price <= item.target_price
    )
    comm_met = (
        item.target_commission is not None
        and p.commission_rate is not None
        and p.commission_rate >= item.target_commission
    )
    return WatchlistResponse(
        id=item.id,
        product_id=item.product_id,
        target_price=item.target_price,
        target_commission=item.target_commission,
        notes=item.notes,
        created_at=item.created_at,
        product=ProductBrief.model_validate(p),
        target_price_met=price_met,
        target_commission_met=comm_met,
    )


def list_watchlist(db: Session) -> list[WatchlistResponse]:
    rows = db.scalars(
        select(WatchlistItem).order_by(WatchlistItem.created_at.desc(), WatchlistItem.id.desc())
    ).all()
    return [_to_watchlist_response(r) for r in rows]


def add_to_watchlist(db: Session, data: WatchlistCreate) -> WatchlistResponse:
    if db.get(Product, data.product_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {data.product_id} not found",
        )
    existing = db.scalars(
        select(WatchlistItem).where(WatchlistItem.product_id == data.product_id)
    ).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product is already on your watchlist.",
        )
    item = WatchlistItem(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_watchlist_response(item)


def update_watchlist_item(
    db: Session, watchlist_id: int, data: WatchlistUpdate
) -> WatchlistResponse:
    item = db.get(WatchlistItem, watchlist_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Watchlist item {watchlist_id} not found",
        )
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return _to_watchlist_response(item)


def remove_from_watchlist(db: Session, watchlist_id: int) -> None:
    item = db.get(WatchlistItem, watchlist_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Watchlist item {watchlist_id} not found",
        )
    db.delete(item)
    db.commit()


# ---- Alerts -------------------------------------------------------------

def _add_alert_if_new(
    db: Session,
    *,
    product_id: int,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
) -> bool:
    dup = db.scalars(
        select(Alert).where(
            Alert.product_id == product_id,
            Alert.alert_type == alert_type,
            Alert.title == title,
            Alert.is_read.is_(False),
        )
    ).first()
    if dup is not None:
        return False
    db.add(
        Alert(
            product_id=product_id,
            alert_type=alert_type,
            severity=severity,
            title=title,
            message=message,
        )
    )
    return True


def check_and_generate_alerts(db: Session) -> AlertCheckResponse:
    """Inspect watched products, recent snapshots, and latest scores to raise real alerts."""
    created = 0

    # 1. Watchlist target checks
    for w in db.scalars(select(WatchlistItem)).all():
        p = w.product
        if (
            w.target_price is not None
            and p.current_price is not None
            and p.current_price <= w.target_price
        ):
            if _add_alert_if_new(
                db,
                product_id=p.id,
                alert_type="target_met",
                severity="high",
                title=f"Target harga tercapai: {p.product_name}",
                message=(
                    f"Harga saat ini Rp{p.current_price:,.0f} sudah mencapai / di bawah "
                    f"target Anda (Rp{w.target_price:,.0f})."
                ),
            ):
                created += 1

        if (
            w.target_commission is not None
            and p.commission_rate is not None
            and p.commission_rate >= w.target_commission
        ):
            if _add_alert_if_new(
                db,
                product_id=p.id,
                alert_type="target_met",
                severity="high",
                title=f"Target komisi tercapai: {p.product_name}",
                message=(
                    f"Komisi saat ini {float(p.commission_rate):g}% sudah mencapai "
                    f"target Anda ({float(w.target_commission):g}%)."
                ),
            ):
                created += 1

    # 2. Recent snapshot price drops (>= 5%) & commission increases (>= 1%)
    for prod in db.scalars(select(Product)).all():
        recent = list(
            db.scalars(
                select(ProductSnapshot)
                .where(ProductSnapshot.product_id == prod.id)
                .order_by(ProductSnapshot.captured_at.desc(), ProductSnapshot.id.desc())
                .limit(2)
            ).all()
        )
        if len(recent) == 2:
            latest, prev = recent[0], recent[1]
            if (
                latest.price is not None
                and prev.price is not None
                and prev.price > 0
                and latest.price < prev.price
            ):
                drop_pct = ((prev.price - latest.price) / prev.price) * Decimal("100")
                if drop_pct >= Decimal("5"):
                    if _add_alert_if_new(
                        db,
                        product_id=prod.id,
                        alert_type="price_drop",
                        severity="high" if drop_pct >= Decimal("15") else "info",
                        title=f"Harga turun {drop_pct:.1f}%: {prod.product_name}",
                        message=(
                            f"Turun dari Rp{prev.price:,.0f} menjadi Rp{latest.price:,.0f} "
                            f"pada snapshot {latest.captured_at:%d %b %Y %H:%M}."
                        ),
                    ):
                        created += 1

            if (
                latest.commission_rate is not None
                and prev.commission_rate is not None
                and latest.commission_rate - prev.commission_rate >= Decimal("1")
            ):
                diff = latest.commission_rate - prev.commission_rate
                if _add_alert_if_new(
                    db,
                    product_id=prod.id,
                    alert_type="commission_up",
                    severity="high",
                    title=f"Komisi naik +{float(diff):g}%: {prod.product_name}",
                    message=(
                        f"Komisi naik dari {float(prev.commission_rate):g}% menjadi "
                        f"{float(latest.commission_rate):g}%."
                    ),
                ):
                    created += 1

        # 3. Trending / emerging spike from latest score
        latest_score = db.scalars(
            select(ProductScore)
            .where(ProductScore.product_id == prod.id)
            .order_by(ProductScore.id.desc())
            .limit(1)
        ).first()
        if latest_score and latest_score.trend_status == "trending":
            if _add_alert_if_new(
                db,
                product_id=prod.id,
                alert_type="trend_spike",
                severity="high",
                title=f"Produk sedang Trending: {prod.product_name}",
                message=(
                    f"Skor peluang {latest_score.total_score}/100 dengan kecepatan "
                    f"{latest_score.daily_sales_velocity} unit/hari."
                ),
            ):
                created += 1

    db.commit()
    unread = (
        db.scalar(select(func.count(Alert.id)).where(Alert.is_read.is_(False))) or 0
    )
    return AlertCheckResponse(created=created, unread_total=unread)


def list_alerts(db: Session, *, unread_only: bool = False) -> list[AlertResponse]:
    q = select(Alert)
    if unread_only:
        q = q.where(Alert.is_read.is_(False))
    rows = db.scalars(q.order_by(Alert.created_at.desc(), Alert.id.desc()).limit(100)).all()
    return [
        AlertResponse(
            id=a.id,
            product_id=a.product_id,
            product_name=a.product.product_name,
            platform_name=a.product.platform_name,
            alert_type=a.alert_type,
            severity=a.severity,
            title=a.title,
            message=a.message,
            is_read=a.is_read,
            created_at=a.created_at,
        )
        for a in rows
    ]


def mark_alert_read(db: Session, alert_id: int, is_read: bool = True) -> AlertResponse:
    row = db.get(Alert, alert_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Alert {alert_id} not found"
        )
    row.is_read = is_read
    db.commit()
    db.refresh(row)
    return AlertResponse(
        id=row.id,
        product_id=row.product_id,
        product_name=row.product.product_name,
        platform_name=row.product.platform_name,
        alert_type=row.alert_type,
        severity=row.severity,
        title=row.title,
        message=row.message,
        is_read=row.is_read,
        created_at=row.created_at,
    )


def mark_all_alerts_read(db: Session) -> int:
    rows = db.scalars(select(Alert).where(Alert.is_read.is_(False))).all()
    for r in rows:
        r.is_read = True
    db.commit()
    return len(rows)


def delete_alert(db: Session, alert_id: int) -> None:
    row = db.get(Alert, alert_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Alert {alert_id} not found"
        )
    db.delete(row)
    db.commit()


# ---- Affiliate Performance ----------------------------------------------

PERF_TEMPLATE_HEADERS = [
    "report_date",
    "platform",
    "product_id",
    "product_name",
    "clicks",
    "orders",
    "gmv",
    "commission",
]


def build_performance_template_csv() -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(PERF_TEMPLATE_HEADERS)
    w.writerow(["2026-12-18", "Shopee", "", "[DEMO] Wireless Earbuds Pro", "450", "11", "2739000", "232815"])
    w.writerow(["2026-12-19", "TikTok Shop", "", "[DEMO] Serum Wajah Niacinamide", "620", "18", "1422000", "213300"])
    return buf.getvalue()


def _to_perf_response(row: AffiliatePerformance) -> PerformanceItemResponse:
    return PerformanceItemResponse(
        id=row.id,
        platform_id=row.platform_id,
        platform_name=row.platform_name,
        product_id=row.product_id,
        product_name=row.product.product_name if row.product else None,
        external_product_name=row.external_product_name,
        clicks=row.clicks,
        orders=row.orders,
        gmv=row.gmv,
        commission=row.commission,
        report_date=row.report_date,
        source=row.source,
        created_at=row.created_at,
    )


def list_performance(
    db: Session, *, platform_id: int | None = None
) -> PerformanceSummaryResponse:
    q = select(AffiliatePerformance)
    if platform_id is not None:
        q = q.where(AffiliatePerformance.platform_id == platform_id)
    rows = list(
        db.scalars(
            q.order_by(
                AffiliatePerformance.report_date.desc(),
                AffiliatePerformance.id.desc(),
            ).limit(300)
        ).all()
    )

    total_clicks = sum(r.clicks for r in rows)
    total_orders = sum(r.orders for r in rows)
    total_gmv = sum((r.gmv or Decimal("0") for r in rows), Decimal("0.00"))
    total_commission = sum((r.commission or Decimal("0") for r in rows), Decimal("0.00"))

    actual_cvr = (
        Decimal(f"{(total_orders / total_clicks) * 100:.2f}")
        if total_clicks > 0
        else None
    )
    actual_epc = (
        Decimal(f"{(total_commission / Decimal(total_clicks)):.2f}")
        if total_clicks > 0
        else None
    )

    daily_map: dict[date, dict] = {}
    for r in rows:
        bucket = daily_map.setdefault(
            r.report_date,
            {"clicks": 0, "orders": 0, "gmv": Decimal("0.00"), "commission": Decimal("0.00")},
        )
        bucket["clicks"] += r.clicks
        bucket["orders"] += r.orders
        bucket["gmv"] += r.gmv or Decimal("0.00")
        bucket["commission"] += r.commission or Decimal("0.00")

    daily = [
        PerformanceDailyPoint(report_date=d, **daily_map[d])
        for d in sorted(daily_map)
    ]

    return PerformanceSummaryResponse(
        total_records=len(rows),
        total_clicks=total_clicks,
        total_orders=total_orders,
        total_gmv=total_gmv,
        total_commission=total_commission,
        actual_cvr_pct=actual_cvr,
        actual_epc=actual_epc,
        daily=daily,
        items=[_to_perf_response(r) for r in rows],
    )


def create_performance(db: Session, data: PerformanceCreate) -> PerformanceItemResponse:
    if db.get(Platform, data.platform_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Platform {data.platform_id} does not exist.",
        )
    if data.product_id is not None and db.get(Product, data.product_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Product {data.product_id} does not exist.",
        )
    row = AffiliatePerformance(**data.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_perf_response(row)


def delete_performance(db: Session, perf_id: int) -> None:
    row = db.get(AffiliatePerformance, perf_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Performance record {perf_id} not found",
        )
    db.delete(row)
    db.commit()


def import_performance_csv(
    db: Session, raw_bytes: bytes, *, dry_run: bool = False
) -> CsvImportResponse:
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="CSV file is empty.")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 CSV.")

    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    delim = ";" if first.count(";") > first.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    try:
        headers = [h.strip().lower().replace(" ", "_") for h in next(reader)]
    except StopIteration:
        raise HTTPException(status_code=400, detail="CSV has no header row.")

    alias = {
        "report_date": "report_date",
        "date": "report_date",
        "tanggal": "report_date",
        "platform": "platform",
        "marketplace": "platform",
        "platform_id": "platform_id",
        "product_id": "product_id",
        "product_name": "external_product_name",
        "external_product_name": "external_product_name",
        "nama_produk": "external_product_name",
        "clicks": "clicks",
        "klik": "clicks",
        "orders": "orders",
        "pesanan": "orders",
        "gmv": "gmv",
        "commission": "commission",
        "komisi": "commission",
    }
    col_map = {i: alias[h] for i, h in enumerate(headers) if h in alias}
    if "report_date" not in col_map.values() or (
        "platform" not in col_map.values() and "platform_id" not in col_map.values()
    ):
        raise HTTPException(
            status_code=400,
            detail="CSV must include 'report_date' and 'platform' columns.",
        )

    platforms = db.scalars(select(Platform)).all()
    p_by_id = {p.id: p for p in platforms}
    p_by_name = {p.name.lower(): p for p in platforms}
    prod_ids = {pid for pid in db.scalars(select(Product.id)).all()}

    total_rows = 0
    created_rows: list[AffiliatePerformance] = []
    failed = 0
    issues: list[CsvImportIssue] = []

    for line_no, raw in enumerate(reader, start=2):
        if not any(c.strip() for c in raw):
            continue
        total_rows += 1
        d = {f: (raw[i].strip() if i < len(raw) else "") for i, f in col_map.items()}
        name_hint = d.get("external_product_name") or d.get("report_date")

        raw_pid = d.pop("platform_id", "")
        raw_pname = d.pop("platform", "")
        pid = None
        if raw_pid.isdigit() and int(raw_pid) in p_by_id:
            pid = int(raw_pid)
        elif raw_pname.lower() in p_by_name:
            pid = p_by_name[raw_pname.lower()].id

        if pid is None:
            failed += 1
            issues.append(
                CsvImportIssue(
                    row=line_no, status="error", product_name=name_hint, reason="Unknown platform."
                )
            )
            continue

        if d.get("product_id"):
            if not d["product_id"].isdigit() or int(d["product_id"]) not in prod_ids:
                d["product_id"] = None

        try:
            validated = PerformanceCreate.model_validate(
                {"platform_id": pid, "source": "csv_import", **d}
            )
        except ValidationError as exc:
            failed += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="error",
                    product_name=name_hint,
                    reason="; ".join(e["msg"] for e in exc.errors()),
                )
            )
            continue

        created_rows.append(AffiliatePerformance(**validated.model_dump()))

    if not dry_run and created_rows:
        db.add_all(created_rows)
        db.commit()

    return CsvImportResponse(
        dry_run=dry_run,
        total_rows=total_rows,
        created=len(created_rows),
        skipped_duplicates=0,
        failed=failed,
        issues=issues,
    )


# ---- Content Angle Advisor ----------------------------------------------

def get_product_content_angles(db: Session, product_id: int) -> ContentAnglesResponse:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found",
        )
    latest_score = db.scalars(
        select(ProductScore)
        .where(ProductScore.product_id == product.id)
        .order_by(ProductScore.id.desc())
        .limit(1)
    ).first()

    confirmed_match = db.scalars(
        select(ProductMatch)
        .where(
            ProductMatch.match_status == "confirmed",
            (ProductMatch.product_a_id == product.id)
            | (ProductMatch.product_b_id == product.id),
        )
        .limit(1)
    ).first()
    cross_note = (
        build_comparison_note(confirmed_match.product_a, confirmed_match.product_b)
        if confirmed_match
        else None
    )

    angles = generate_content_angles(
        product, score=latest_score, cross_platform_note=cross_note
    )
    return ContentAnglesResponse(
        product_id=product.id,
        product_name=product.product_name,
        angles=[ContentAngleItem(**a) for a in angles],
    )
