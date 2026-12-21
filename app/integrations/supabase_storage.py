"""Server-side image storage. The bucket must already exist and be public."""
from uuid import UUID

import io
import logging
import re
import warnings
from urllib.parse import quote, urlsplit
from uuid import uuid4

import httpx
from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings

logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"),
                 "WEBP": ("webp", "image/webp")}


def _configuration(kind: str):
    settings = get_settings()
    base = settings.supabase_url.rstrip("/")
    parsed = urlsplit(base)
    bucket = settings.supabase_bucket
    key = settings.supabase_secret_key
    if (parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", bucket)
            or not key):
        raise HTTPException(503, f"{kind.capitalize()} image storage is not configured")
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    return base, bucket, headers


def _upload_image(image: UploadFile, company_id: UUID, directory: str, kind: str) -> tuple[str, str]:
    content = image.file.read(MAX_IMAGE_BYTES + 1)
    if not content or len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(422, "Image must be non-empty and at most 5 MB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as decoded:
                image_format = decoded.format
                decoded.verify()
        if image_format not in IMAGE_FORMATS:
            raise ValueError("Unsupported format")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning):
        raise HTTPException(422, "Upload a valid JPEG, PNG or WebP image") from None
    extension, content_type = IMAGE_FORMATS[image_format]
    base, bucket, headers = _configuration(kind)
    object_path = f"{directory}/{company_id}/{uuid4().hex}.{extension}"
    headers.update({"Content-Type": content_type, "x-upsert": "false"})
    url = f"{base}/storage/v1/object/{quote(bucket, safe='')}/{object_path}"
    try:
        result = httpx.post(url, content=content, headers=headers, timeout=20.0,
                            follow_redirects=False)
        result.raise_for_status()
    except httpx.HTTPError:
        logger.warning("Supabase %s upload failed", kind)
        raise HTTPException(502, f"{kind.capitalize()} image upload failed") from None
    return f"{base}/storage/v1/object/public/{quote(bucket, safe='')}/{object_path}", object_path


def _delete_image(object_path: str, kind: str) -> None:
    try:
        base, bucket, headers = _configuration(kind)
        url = f"{base}/storage/v1/object/{quote(bucket, safe='')}/{object_path}"
        result = httpx.delete(url, headers=headers, timeout=20.0, follow_redirects=False)
        result.raise_for_status()
    except (httpx.HTTPError, HTTPException):
        logger.error("Could not clean up %s image at storage path %s", kind, object_path)


def upload_profile_image(image: UploadFile, company_id: UUID) -> tuple[str, str]:
    return _upload_image(image, company_id, "profiles", "profile")


def delete_profile_image(object_path: str) -> None:
    _delete_image(object_path, "profile")


def upload_item_image(image: UploadFile, company_id: UUID) -> tuple[str, str]:
    return _upload_image(image, company_id, "items", "item")


def delete_item_image(object_path: str) -> None:
    _delete_image(object_path, "item")
