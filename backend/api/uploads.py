"""
API for Media Uploads (Task A2).
Supports direct multipart image upload to local static storage (converted to WebP)
and presigned upload metadata for S3-compatible client flows.
Endpoints:
- POST /api/v1/uploads/image
- POST /api/v1/uploads/presigned-url
"""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/uploads", tags=["Uploads"])

STATIC_UPLOADS_DIR = Path(__file__).resolve().parent.parent / "static" / "uploads"
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_CATEGORIES = {"products", "shops", "campaigns", "misc"}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB


class PresignedUploadRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=200)
    contentType: str = Field(default="image/webp")
    category: Literal["products", "shops", "campaigns", "misc"] = "misc"


@router.post("/image")
async def upload_image(
    file: UploadFile = File(...),
    category: str = Form(default="misc"),
):
    """Upload an image file, validate type/size, convert to WebP, and save to /static/uploads."""
    cat = category.strip().lower()
    if cat not in ALLOWED_CATEGORIES:
        cat = "misc"

    orig_name = file.filename or "image.png"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Định dạng ảnh không hợp lệ ({ext}). Chỉ hỗ trợ PNG, JPG, JPEG, WEBP.",
        )

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="File tải lên rỗng.")
    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Kích thước ảnh tối đa là 5MB.")

    target_dir = STATIC_UPLOADS_DIR / cat
    target_dir.mkdir(parents=True, exist_ok=True)
    file_id = uuid.uuid4().hex[:12]

    # Convert to WebP using Pillow when possible; fallback to original extension if Pillow fails.
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as img:
            rgb = img.convert("RGB") if img.mode not in ("RGB", "RGBA") else img
            out_name = f"{file_id}.webp"
            out_path = target_dir / out_name
            rgb.save(out_path, format="WEBP", quality=88)
            saved_bytes = out_path.stat().st_size
    except Exception:
        out_name = f"{file_id}{ext}"
        out_path = target_dir / out_name
        out_path.write_bytes(raw)
        saved_bytes = len(raw)

    public_url = f"/static/uploads/{cat}/{out_name}"
    return {
        "url": public_url,
        "filename": out_name,
        "category": cat,
        "sizeBytes": saved_bytes,
    }


@router.post("/presigned-url")
def create_presigned_upload(req: PresignedUploadRequest):
    """Return local-compatible upload target metadata (emulates S3 Presigned POST)."""
    ext = Path(req.filename).suffix.lower() or ".webp"
    if ext not in ALLOWED_EXTENSIONS:
        ext = ".webp"
    key = f"{req.category}/{uuid.uuid4().hex[:12]}{ext}"
    return {
        "uploadUrl": "/api/v1/uploads/image",
        "method": "POST",
        "key": key,
        "publicUrl": f"/static/uploads/{key}",
        "expiresIn": 900,
    }
