"""Enquiry drafts, reviewed lines, submission and cancellation."""

from sqlalchemy import func, select
from app.models.masters import Item
from app.models.sales import Enquiry, EnquiryItem, Extraction
from app.repositories import sales as repo
from app.services import access_service as access, quotation_service
from app.services.reference_service import new_reference
from app.services.sales_access import get_document
from app.services.sales_common import (
    draft,
    document_page,
    item_read,
    line_rows,
    patch_lines,
    validate_master,
    validation,
)
from fastapi import HTTPException


def create_enquiry(db, actor, company_id, payload):
    access.validate_company(db, company_id, actor)
    ref = new_reference(db, actor, company_id, payload, "enquiry")
    record = Enquiry(
        company_id=company_id,
        ref_id=ref.id,
        enquiry_no=repo.next_number(db, company_id, "ENQ"),
        enquiry_date=payload.enquiry_date,
        created_by=actor.id,
    )
    db.add(record)
    db.flush()
    patch_lines(db, actor, record, payload.items)
    access.commit(db)
    return record


def enquiry_summary(db, record):
    return {
        "id": record.id,
        "company_id": record.company_id,
        "enquiry_no": record.enquiry_no,
        "ref_id": record.ref_id,
        "ref_name": record.reference.ref_name,
        "customer_name": record.reference.customer.customer_name,
        "enquiry_date": record.enquiry_date,
        "status": record.status,
        "reason": record.reason,
        "no_of_items": db.scalar(
            select(func.count())
            .select_from(EnquiryItem)
            .where(EnquiryItem.enquiry_id == record.id, EnquiryItem.is_deleted.is_(False))
        ),
    }


def enquiry_read(record, rows, created=False):
    result = {
        key: getattr(record, key)
        for key in ("id", "company_id", "enquiry_no", "enquiry_date", "status", "reason")
    }
    result.update(
        customer_name=record.reference.customer.customer_name,
        items=[item_read(row) for row in rows],
    )
    if created:
        result.update(ref_id=record.ref_id, ref_name=record.reference.ref_name)
    return result


def unfinished(db, enquiry_id):
    if db.scalar(
        select(Extraction.id)
        .where(
            Extraction.enquiry_id == enquiry_id, Extraction.status.in_(["pending", "processing"])
        )
        .limit(1)
    ):
        raise HTTPException(409, "Wait for pending/processing extraction to finish")


def patch_enquiry(db, actor, record, payload):
    draft(record)
    if payload.enquiry_date is not None:
        record.enquiry_date = payload.enquiry_date
    if payload.items is not None:
        patch_lines(db, actor, record, payload.items)
    record.updated_by = actor.id
    access.commit(db)


def cancel_enquiry(db, actor, record, reason):
    draft(record)
    unfinished(db, record.id)
    record.status, record.reason, record.updated_by = "cancelled", reason, actor.id
    access.commit(db)


def submit_enquiry(db, actor, record):
    draft(record)
    unfinished(db, record.id)
    rows = line_rows(db, record)
    if not rows:
        validation("items", "At least one active line is required for submission")
    for line in rows:
        if line.item_id is None or line.qty is None or line.qty <= 0:
            validation("items", "All lines require a matched item and positive final quantity")
        validate_master(db, record.company_id, Item, line.item_id)
    quotation = quotation_service.create_from_enquiry(db, actor, record, rows)
    record.status, record.updated_by = "submitted", actor.id
    record.reference.stage = "quotation"
    record.reference.updated_by = actor.id
    access.commit(db)
    return quotation


def get_enquiry(db, actor, enquiry_id, lock=False):
    return get_document(db, actor, Enquiry, enquiry_id, lock=lock)


def list_enquiries(db, actor, company_id, pagination, status, ref_id, date_from, date_to):
    rows, meta = document_page(
        db, actor, company_id, Enquiry, pagination, status, ref_id, date_from, date_to
    )
    return {
        "message": "Documents retrieved",
        "data": [enquiry_summary(db, row) for row in rows],
        "meta": meta,
    }
