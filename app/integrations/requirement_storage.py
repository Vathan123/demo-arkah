"""Bounded requirement document storage using the existing Supabase configuration."""

import io
import logging
from pathlib import PurePath
from urllib.parse import quote
from uuid import uuid4

import httpx
from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

from app.integrations.supabase_storage import _configuration

MAX_FILE_BYTES = 15 * 1024 * 1024
MEDIA = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
}
logger = logging.getLogger(__name__)


def validate_file(filename, data):
    suffix = PurePath(filename).suffix.lower()
    media = MEDIA.get(suffix)
    if not data or len(data) > MAX_FILE_BYTES:
        raise HTTPException(422, "File must be non-empty and at most 15 MB")
    if media is None:
        raise HTTPException(422, "Upload an image, PDF, Excel, text or CSV file")
    try:
        if media.startswith("image/"):
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
                if {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}.get(
                    image.format
                ) != media:
                    raise ValueError()
        elif suffix == ".pdf" and not data.startswith(b"%PDF-"):
            raise ValueError()
        elif suffix == ".xlsx" and not data.startswith(b"PK"):
            raise ValueError()
        elif suffix == ".xls" and not data.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
            raise ValueError()
        elif suffix in {".txt", ".csv"}:
            data.decode("utf-8-sig")
    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError):
        raise HTTPException(422, "File content does not match a supported format") from None
    return media


def upload_requirement(company_id, enquiry_id, filename, data, media):
    base, bucket, headers = _configuration("requirement")
    key = (
        f"enquiry-media/{company_id}/{enquiry_id}/{uuid4().hex}{PurePath(filename).suffix.lower()}"
    )
    headers = {**headers, "Content-Type": media, "x-upsert": "false"}
    try:
        response = httpx.post(
            f"{base}/storage/v1/object/{quote(bucket, safe='')}/{key}",
            headers=headers,
            content=data,
            timeout=30,
            follow_redirects=False,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(502, "Requirement upload failed") from None
    return key, f"{base}/storage/v1/object/public/{quote(bucket, safe='')}/{key}"


def delete_requirement(key):
    try:
        base, bucket, headers = _configuration("requirement")
        response = httpx.delete(
            f"{base}/storage/v1/object/{quote(bucket, safe='')}/{key}",
            headers=headers,
            timeout=20,
            follow_redirects=False,
        )
        response.raise_for_status()
    except (httpx.HTTPError, HTTPException):
        logger.error("Failed to clean up an uncommitted requirement upload")


def download_requirement(key):
    # Download using the configured storage origin and a server-created key, never a client URL.
    base, bucket, headers = _configuration("requirement")
    with httpx.stream(
        "GET",
        f"{base}/storage/v1/object/authenticated/{quote(bucket, safe='')}/{key}",
        headers=headers,
        timeout=40,
        follow_redirects=False,
    ) as response:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_bytes():
            data.extend(chunk)
            if len(data) > MAX_FILE_BYTES:
                raise ValueError("Stored file exceeds the upload limit")
    return bytes(data)
