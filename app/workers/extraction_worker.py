"""Run with python -m app.workers.extraction_worker [--once]."""

import argparse
import logging
import signal
import threading
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import exists, select

from app.db.session import create_session
from app.integrations.gemini_extraction import ExtractionError, extract_requirements
from app.integrations.requirement_storage import download_requirement
from app.models.masters import Item
from app.models.sales import Enquiry, EnquiryItem, Extraction
from app.repositories.sales import next_line_number

logger = logging.getLogger(__name__)


def claim_job():
    now = datetime.now(UTC)
    with create_session() as db:
        candidates = db.scalars(
            select(Enquiry)
            .where(
                Enquiry.status == "draft",
                exists(
                    select(Extraction.id).where(
                        Extraction.enquiry_id == Enquiry.id,
                        Extraction.status.in_(["pending", "processing"]),
                    )
                ),
            )
            .order_by(Enquiry.created_at, Enquiry.id)
            .with_for_update(skip_locked=True)
        )
        for enquiry in candidates:
            # A failed earlier file intentionally holds later files until explicitly retried.
            row = db.scalar(
                select(Extraction)
                .where(Extraction.enquiry_id == enquiry.id, Extraction.status != "completed")
                .order_by(Extraction.sequence_number)
                .limit(1)
                .with_for_update()
            )
            if row is None or row.status == "failed":
                continue
            if row.status == "processing" and row.lease_expires_at and row.lease_expires_at > now:
                continue
            if row.next_attempt_at and row.next_attempt_at > now:
                continue
            if row.cycle_attempts >= 3:
                row.status, row.last_error = "failed", "Extraction exhausted three attempts"
                row.lease_token = row.lease_expires_at = None
                db.commit()
                return None
            row.status, row.lease_token = "processing", uuid4()
            row.lease_expires_at = now + timedelta(minutes=10)
            row.started_at = now
            row.attempt_count += 1
            row.cycle_attempts += 1
            job = {
                "id": row.id,
                "enquiry_id": enquiry.id,
                "token": row.lease_token,
                "key": row.object_key,
                "media": row.content_type,
            }
            db.commit()
            return job
    return None


def match_item(db, company_id, extracted):
    query = select(Item).where(Item.company_id == company_id, Item.status == "active")
    code = extracted.sku_code or extracted.sku_name
    if code:
        matches = list(db.scalars(query.where(Item.item_code == code).limit(2)))
        if len(matches) == 1:
            return matches[0]
    if extracted.sku_name:
        matches = list(db.scalars(query.where(Item.item_name == extracted.sku_name).limit(2)))
        if len(matches) == 1:
            return matches[0]
    return None


def complete_job(job, items):
    with create_session() as db:
        enquiry = db.get(Enquiry, job["enquiry_id"], with_for_update=True)
        row = db.get(Extraction, job["id"], with_for_update=True)
        if row is None or row.status != "processing" or row.lease_token != job["token"]:
            return False
        if enquiry.status != "draft":
            raise ExtractionError("Enquiry is no longer a draft")
        number = next_line_number(db, enquiry.id)
        for source_number, extracted in enumerate(items, 1):
            match = match_item(db, enquiry.company_id, extracted)
            db.add(
                EnquiryItem(
                    enquiry_id=enquiry.id,
                    extraction_id=row.id,
                    extraction_line_number=source_number,
                    line_number=number,
                    item_id=match.id if match else None,
                    match_status="matched" if match else "unmatched",
                    qty=None,
                    created_by=row.created_by,
                    **extracted.enquiry_fields(),
                )
            )
            number += 1
        row.status, row.completed_at, row.last_error = "completed", datetime.now(UTC), None
        row.lease_token = row.lease_expires_at = row.next_attempt_at = None
        db.commit()
    return True


def fail_job(job, message):
    with create_session() as db:
        db.get(Enquiry, job["enquiry_id"], with_for_update=True)
        row = db.get(Extraction, job["id"], with_for_update=True)
        if row is None or row.status != "processing" or row.lease_token != job["token"]:
            return
        row.status = "failed" if row.cycle_attempts >= 3 else "pending"
        row.last_error = message
        row.next_attempt_at = datetime.now(UTC) + timedelta(seconds=10 * row.cycle_attempts)
        row.lease_token = row.lease_expires_at = None
        db.commit()


def process_once(fetch=download_requirement, extract=extract_requirements):
    job = claim_job()
    if job is None:
        return False
    try:
        data = fetch(job["key"])
        items = extract(data, job["media"])
        complete_job(job, items)
    except Exception:
        # Keep provider/storage details and document contents out of persisted errors/log output.
        logger.warning("Extraction attempt failed for job %s", job["id"])
        fail_job(
            job,
            "Document extraction failed; retry after checking the file and service configuration",
        )
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    logging.basicConfig(level=logging.INFO)
    while not stop.is_set():
        try:
            worked = process_once()
        except Exception:
            logger.warning("Extraction queue temporarily unavailable")
            worked = False
        if args.once:
            break
        if not worked:
            stop.wait(2)


if __name__ == "__main__":
    main()
