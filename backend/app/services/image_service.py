"""Local image upload storage & validation for products.

Files are validated by magic bytes (not only file extension) and saved with a
random UUID filename under backend/uploads/products/ so user filenames can
never cause path traversal or collisions.
"""
from pathlib import Path
import uuid

from fastapi import HTTPException, status

BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_ROOT = BACKEND_DIR / "uploads"
PRODUCT_UPLOAD_DIR = UPLOAD_ROOT / "products"
STATIC_DIR = BACKEND_DIR / "app" / "static"

MAX_IMAGE_BYTES = 3 * 1024 * 1024  # 3 MB
UPLOAD_URL_PREFIX = "/uploads/products/"


def _detect_image_extension(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def save_product_image(raw_bytes: bytes, upload_dir: Path | None = None) -> str:
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image file is empty.",
        )
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image file is too large (maximum 3 MB).",
        )

    ext = _detect_image_extension(raw_bytes)
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Please upload JPG, PNG, WebP, or GIF.",
        )

    target_dir = upload_dir or PRODUCT_UPLOAD_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}{ext}"
    (target_dir / filename).write_bytes(raw_bytes)
    return f"{UPLOAD_URL_PREFIX}{filename}"


def delete_local_upload(
    image_url: str | None, upload_dir: Path | None = None
) -> None:
    """Remove a previously uploaded file if the URL points to our upload dir."""
    if not image_url or not image_url.startswith(UPLOAD_URL_PREFIX):
        return
    filename = image_url[len(UPLOAD_URL_PREFIX):]
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return
    target = (upload_dir or PRODUCT_UPLOAD_DIR) / filename
    try:
        target.unlink(missing_ok=True)
    except OSError:
        pass
