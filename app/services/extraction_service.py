"""Requirement uploads, extraction progress and manual retry orchestration."""

from fastapi import HTTPException
from sqlalchemy import func, select
from app.models.sales import Extraction
from app.services import access_service as access
from app.services.enquiry_service import get_enquiry
from app.services.sales_common import draft
from app.integrations.requirement_storage import (
    MAX_FILE_BYTES,
    delete_requirement,
    upload_requirement,
    validate_file,
)


def extraction_read(row):
    return {
        "id": row.id,
        "company_id": row.company_id,
        "enquiry_id": row.enquiry_id,
        "status": row.status,
        "attempt_count": row.attempt_count,
        "last_error": row.last_error,
        "files": [
            {"filename": row.filename, "content_type": row.content_type, "url": row.file_url}
        ],
    }


def get_extraction(db, actor, extraction_id, lock=False):
    row = db.get(Extraction, extraction_id)
    if row is None:
        raise HTTPException(404, "Extraction not found")
    enquiry = get_enquiry(db, actor, row.enquiry_id, lock=lock)
    if lock:
        row = db.scalar(
            select(Extraction)
            .where(Extraction.id == extraction_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    return row, enquiry


def retry_extraction(db, actor, row, enquiry):
    draft(enquiry)
    if row.status != "failed":
        raise HTTPException(409, "Only failed extractions can be retried")
    # Do not replay older files after later documents have been appended out of order.
    row.status, row.cycle_attempts = "pending", 0
    row.next_attempt_at = None
    row.lease_token = row.lease_expires_at = None
    row.updated_by = actor.id
    access.commit(db)


def upload_requirements(enquiry_id, files, db, actor):
    enquiry = get_enquiry(db, actor, enquiry_id, lock=True)
    draft(enquiry)
    if not files:
        raise HTTPException(422, "At least one file is required")
    uploaded, records = [], []
    number = (
        db.scalar(
            select(func.max(Extraction.sequence_number)).where(Extraction.enquiry_id == enquiry_id)
        )
        or 0
    ) + 1
    try:
        for file in files:
            data = file.file.read(MAX_FILE_BYTES + 1)
            filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
            if not filename or len(filename) > 255:
                raise HTTPException(422, "A valid filename is required")
            media = validate_file(filename, data)
            key, url = upload_requirement(enquiry.company_id, enquiry.id, filename, data, media)
            uploaded.append(key)
            row = Extraction(
                company_id=enquiry.company_id,
                enquiry_id=enquiry.id,
                sequence_number=number,
                filename=filename,
                content_type=media,
                size_bytes=len(data),
                object_key=key,
                file_url=url,
                created_by=actor.id,
            )
            db.add(row)
            records.append(row)
            number += 1
        access.commit(db)
    except Exception:
        db.rollback()
        for key in uploaded:
            delete_requirement(key)
        raise
    return {"message": "Extractions queued", "data": [extraction_read(r) for r in records]}
