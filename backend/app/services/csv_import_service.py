"""CSV import for products (supports preview via dry_run=True).

- Reuses ProductCreate validation so CSV rows obey the exact same rules
  as the Add Product form.
- Canonicalizes categories and prevents duplicate product URLs / external IDs
  both against the database and within the same CSV file.
- Accepts comma, semicolon (Indonesian Excel), or tab delimiters.
"""
import csv
import io

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Platform, Product
from app.schemas.product import CsvImportIssue, CsvImportResponse, ProductCreate
from app.services.product_service import resolve_provenance
from app.services.snapshot_service import build_snapshot_from_product
from app.utils.normalize import normalize_category, product_url_hash

MAX_CSV_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_CSV_ROWS = 500

TEMPLATE_HEADERS = [
    "product_name",
    "platform",
    "category",
    "brand",
    "current_price",
    "commission_rate",
    "rating",
    "total_sold",
    "product_url",
    "image_url",
    "external_id",
    "description",
]

# Friendly header aliases (normalized to lowercase + underscores).
HEADER_ALIASES = {
    "product_name": "product_name",
    "name": "product_name",
    "nama_produk": "product_name",
    "nama": "product_name",
    "platform": "platform",
    "marketplace": "platform",
    "platform_id": "platform_id",
    "external_id": "external_id",
    "brand": "brand",
    "merek": "brand",
    "category": "category",
    "kategori": "category",
    "description": "description",
    "deskripsi": "description",
    "notes": "description",
    "catatan": "description",
    "product_url": "product_url",
    "url": "product_url",
    "link": "product_url",
    "link_produk": "product_url",
    "image_url": "image_url",
    "image": "image_url",
    "gambar": "image_url",
    "current_price": "current_price",
    "price": "current_price",
    "harga": "current_price",
    "discount_rate": "discount_rate",
    "discount": "discount_rate",
    "diskon": "discount_rate",
    "commission_rate": "commission_rate",
    "commission": "commission_rate",
    "komisi": "commission_rate",
    "rating": "rating",
    "total_sold": "total_sold",
    "sold": "total_sold",
    "terjual": "total_sold",
}


def build_template_csv() -> str:
    """Downloadable CSV template with clearly labelled [DEMO] sample rows."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(TEMPLATE_HEADERS)
    writer.writerow(
        [
            "[DEMO] Wireless Earbuds Pro",
            "Shopee",
            "Electronics",
            "DemoBrand",
            "249000",
            "8.5",
            "4.8",
            "120",
            "https://shopee.co.id/demo-wireless-earbuds",
            "/static/demo/demo-earbuds.svg",
            "",
            "Contoh baris CSV (ganti atau hapus sebelum import data asli).",
        ]
    )
    writer.writerow(
        [
            "[DEMO] Serum Wajah Niacinamide",
            "TikTok Shop",
            "Beauty",
            "",
            "79000",
            "15",
            "4.9",
            "",
            "https://www.tiktok.com/shop/demo-serum-niacinamide",
            "/static/demo/demo-serum.svg",
            "",
            "Contoh baris kedua.",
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


def _format_validation_error(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", []))
        msg = err.get("msg", "Invalid value").replace("Value error, ", "")
        parts.append(f"{loc}: {msg}" if loc else msg)
    return "; ".join(parts)


def import_products_csv(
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
    if len(raw_bytes) > MAX_CSV_BYTES:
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
        mapped = HEADER_ALIASES.get(_normalize_header(header))
        if mapped and mapped not in col_map.values():
            col_map[idx] = mapped

    mapped_fields = set(col_map.values())
    if "product_name" not in mapped_fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must have a 'product_name' (or 'name') column.",
        )
    if "platform" not in mapped_fields and "platform_id" not in mapped_fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must have a 'platform' (or 'platform_id') column.",
        )

    # Preload platforms, existing categories, existing URL hashes and external IDs.
    platforms = db.scalars(select(Platform)).all()
    platform_by_id = {p.id: p for p in platforms}
    platform_by_name = {p.name.lower(): p for p in platforms}
    valid_platform_names = ", ".join(p.name for p in sorted(platforms, key=lambda x: x.id))

    category_cache: dict[str, str] = {}
    for cat in db.scalars(
        select(Product.category)
        .where(Product.category.is_not(None), Product.category != "")
        .order_by(Product.id.asc())
    ):
        key = cat.lower()
        if key not in category_cache:
            category_cache[key] = cat

    existing_url_hashes: dict[str, str] = {
        h: name
        for h, name in db.execute(
            select(Product.product_url_hash, Product.product_name).where(
                Product.product_url_hash.is_not(None)
            )
        ).all()
    }
    existing_external_ids: set[tuple[int, str]] = {
        (pid, eid)
        for pid, eid in db.execute(
            select(Product.platform_id, Product.external_id).where(
                Product.external_id.is_not(None)
            )
        ).all()
    }

    seen_url_hashes_in_csv: dict[str, int] = {}
    seen_external_ids_in_csv: dict[tuple[int, str], int] = {}

    total_rows = 0
    created_objects: list[Product] = []
    skipped_duplicates = 0
    failed = 0
    issues: list[CsvImportIssue] = []

    for line_no, raw_row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in raw_row):
            continue

        total_rows += 1
        if total_rows > MAX_CSV_ROWS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"CSV has too many rows (maximum {MAX_CSV_ROWS} products per upload).",
            )

        row_dict: dict[str, str] = {}
        for idx, field in col_map.items():
            row_dict[field] = raw_row[idx].strip() if idx < len(raw_row) else ""

        display_name = row_dict.get("product_name") or None

        # Resolve platform_id from platform_id or platform name.
        raw_pid = row_dict.pop("platform_id", "")
        raw_pname = row_dict.pop("platform", "")
        resolved_pid: int | None = None

        if raw_pid:
            if raw_pid.isdigit() and int(raw_pid) in platform_by_id:
                resolved_pid = int(raw_pid)
            else:
                failed += 1
                issues.append(
                    CsvImportIssue(
                        row=line_no,
                        status="error",
                        product_name=display_name,
                        reason=f"Unknown platform_id '{raw_pid}'.",
                    )
                )
                continue
        elif raw_pname:
            if raw_pname.isdigit() and int(raw_pname) in platform_by_id:
                resolved_pid = int(raw_pname)
            elif raw_pname.lower() in platform_by_name:
                resolved_pid = platform_by_name[raw_pname.lower()].id
            else:
                failed += 1
                issues.append(
                    CsvImportIssue(
                        row=line_no,
                        status="error",
                        product_name=display_name,
                        reason=f"Unknown marketplace '{raw_pname}'. Use one of: {valid_platform_names}.",
                    )
                )
                continue
        else:
            failed += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="error",
                    product_name=display_name,
                    reason="Marketplace / platform is required.",
                )
            )
            continue

        payload_in = {"platform_id": resolved_pid, **row_dict}
        try:
            validated = ProductCreate.model_validate(payload_in)
        except ValidationError as exc:
            failed += 1
            issues.append(
                CsvImportIssue(
                    row=line_no,
                    status="error",
                    product_name=display_name,
                    reason=_format_validation_error(exc),
                )
            )
            continue

        # Check duplicate URL (against DB and earlier rows in this CSV).
        url_hash = product_url_hash(validated.product_url)
        if url_hash is not None:
            if url_hash in existing_url_hashes:
                skipped_duplicates += 1
                issues.append(
                    CsvImportIssue(
                        row=line_no,
                        status="duplicate",
                        product_name=validated.product_name,
                        reason=f'Product URL is already saved as "{existing_url_hashes[url_hash]}".',
                    )
                )
                continue
            if url_hash in seen_url_hashes_in_csv:
                skipped_duplicates += 1
                issues.append(
                    CsvImportIssue(
                        row=line_no,
                        status="duplicate",
                        product_name=validated.product_name,
                        reason=f"Duplicate product URL within CSV (same as row {seen_url_hashes_in_csv[url_hash]}).",
                    )
                )
                continue

        # Check duplicate (platform_id, external_id).
        ext_key = (
            (validated.platform_id, validated.external_id)
            if validated.external_id is not None
            else None
        )
        if ext_key is not None:
            if ext_key in existing_external_ids:
                skipped_duplicates += 1
                issues.append(
                    CsvImportIssue(
                        row=line_no,
                        status="duplicate",
                        product_name=validated.product_name,
                        reason=f"external_id '{validated.external_id}' already exists on this platform.",
                    )
                )
                continue
            if ext_key in seen_external_ids_in_csv:
                skipped_duplicates += 1
                issues.append(
                    CsvImportIssue(
                        row=line_no,
                        status="duplicate",
                        product_name=validated.product_name,
                        reason=f"Duplicate external_id within CSV (same as row {seen_external_ids_in_csv[ext_key]}).",
                    )
                )
                continue

        # Canonicalize category using existing DB values + earlier CSV rows.
        values = validated.model_dump()
        clean_cat = normalize_category(values["category"])
        if clean_cat is not None:
            cat_key = clean_cat.lower()
            if cat_key in category_cache:
                clean_cat = category_cache[cat_key]
            else:
                category_cache[cat_key] = clean_cat
        values["category"] = clean_cat
        values["product_url_hash"] = url_hash
        source, is_demo = resolve_provenance(
            values["product_name"],
            values.get("data_source"),
            values.get("is_demo"),
            default_source="csv_import",
        )
        values["data_source"] = source
        values["is_demo"] = is_demo

        if url_hash is not None:
            seen_url_hashes_in_csv[url_hash] = line_no
        if ext_key is not None:
            seen_external_ids_in_csv[ext_key] = line_no

        created_objects.append(Product(**values))

    if not dry_run and created_objects:
        db.add_all(created_objects)
        try:
            db.flush()
            for prod in created_objects:
                snap = build_snapshot_from_product(
                    prod,
                    source=prod.data_source,
                    notes="Initial snapshot from CSV import",
                )
                if snap is not None:
                    db.add(snap)
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Import conflicted with a product added at the same time. Please try again.",
            )

    return CsvImportResponse(
        dry_run=dry_run,
        total_rows=total_rows,
        created=len(created_objects),
        skipped_duplicates=skipped_duplicates,
        failed=failed,
        issues=issues,
    )
