from decimal import Decimal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.product import (
    CsvImportResponse,
    DemoFilter,
    ImageUploadResponse,
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
    SortBy,
    SortOrder,
)
from app.services import csv_import_service, image_service, product_service
from app.utils.presets import PRESET_CATEGORIES

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=ProductListResponse)
def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=200),
    platform_id: int | None = Query(None, gt=0),
    category: str | None = Query(None, max_length=150),
    min_price: Decimal | None = Query(None, ge=0),
    max_price: Decimal | None = Query(None, ge=0),
    min_commission: Decimal | None = Query(None, ge=0, le=100),
    min_rating: Decimal | None = Query(None, ge=0, le=5),
    min_sold: int | None = Query(None, ge=0),
    demo_filter: DemoFilter = "all",
    sort_by: SortBy = "created_at",
    sort_order: SortOrder = "desc",
    db: Session = Depends(get_db),
):
    return product_service.list_products(
        db,
        page=page,
        page_size=page_size,
        search=search,
        platform_id=platform_id,
        category=category,
        min_price=min_price,
        max_price=max_price,
        min_commission=min_commission,
        min_rating=min_rating,
        min_sold=min_sold,
        demo_filter=demo_filter,
        sort_by=sort_by,
        sort_order=sort_order,
    )


# Must be declared BEFORE "/{product_id}", otherwise FastAPI would try to
# read "categories" as a product id.
@router.get("/categories", response_model=list[str])
def list_categories(db: Session = Depends(get_db)):
    return product_service.list_categories(db)


@router.get("/preset-categories", response_model=list[str])
def list_preset_categories():
    return list(PRESET_CATEGORIES)


@router.post("/auto-categorize")
def auto_categorize(db: Session = Depends(get_db)):
    return product_service.auto_categorize_missing(db)


@router.get("/lookup-url", response_model=ProductResponse | None)
def lookup_by_url(
    url: str = Query(..., min_length=5, max_length=2000),
    db: Session = Depends(get_db),
):
    return product_service.lookup_product_by_url(db, url)


@router.get("/import-template")
def download_csv_template():
    content = csv_import_service.build_template_csv()
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="affiliate-radar-products-template.csv"'
        },
    )


@router.post("/import-csv", response_model=CsvImportResponse)
async def import_products_csv(
    file: UploadFile = File(...),
    dry_run: bool = Query(False),
    db: Session = Depends(get_db),
):
    raw = await file.read(csv_import_service.MAX_CSV_BYTES + 1)
    return csv_import_service.import_products_csv(db, raw, dry_run=dry_run)


@router.post(
    "/upload-image",
    response_model=ImageUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_product_image(file: UploadFile = File(...)):
    raw = await file.read(image_service.MAX_IMAGE_BYTES + 1)
    image_url = image_service.save_product_image(raw)
    return ImageUploadResponse(image_url=image_url)


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(data: ProductCreate, db: Session = Depends(get_db)):
    return product_service.create_product(db, data)


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return product_service.get_product(db, product_id)


@router.patch("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int, data: ProductUpdate, db: Session = Depends(get_db)
):
    return product_service.update_product(db, product_id, data)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product_service.delete_product(db, product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
