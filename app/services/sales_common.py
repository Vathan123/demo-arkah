"""Shared sales line operations and pagination, used by module services."""

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, select
from app.models.masters import Item
from app.models.sales import Enquiry, EnquiryItem, QuotationItem, SalesReference
from app.repositories.sales import visible_references
from app.services import access_service
from app.shared.pagination import pagination_meta


def validation(field, message):
    raise RequestValidationError([{"loc": ("body", field), "msg": message, "type": "value_error"}])


def draft(record):
    if record.status != "draft":
        raise HTTPException(409, "Only draft documents can be changed or cancelled")


def validate_master(db, company_id, model, master_id):
    record = db.get(model, master_id)
    if record is None or record.company_id != company_id or record.status != "active":
        validation(
            "item_id" if model is Item else "customer_id",
            "Master is missing, inactive or outside company",
        )
    return record


def line_rows(db, record):
    model, parent = (
        (EnquiryItem, EnquiryItem.enquiry_id)
        if isinstance(record, Enquiry)
        else (QuotationItem, QuotationItem.quotation_id)
    )
    return list(
        db.scalars(
            select(model)
            .where(parent == record.id, model.is_deleted.is_(False))
            .order_by(model.line_number)
        )
    )


def patch_lines(db, actor, record, payloads):
    enquiry = isinstance(record, Enquiry)
    model, parent = (
        (EnquiryItem, EnquiryItem.enquiry_id)
        if enquiry
        else (QuotationItem, QuotationItem.quotation_id)
    )
    next_number = (
        db.scalar(select(func.max(model.line_number)).where(parent == record.id)) or 0
    ) + 1
    seen = set()
    touched = []
    for payload in payloads:
        values = payload.model_dump(exclude_unset=True)
        splits = values.pop("splits", None)
        has_splits = "splits" in payload.model_fields_set
        line_id = values.pop("id", None)
        if line_id:
            if line_id in seen:
                validation("items", "Duplicate line UUID")
            seen.add(line_id)
            line = db.scalar(select(model).where(model.id == line_id, parent == record.id))
            if line is None:
                validation("items", "Line does not belong to this document")
        else:
            if values.get("is_deleted"):
                validation("items", "A new line cannot be deleted")
            if not enquiry and (values.get("item_id") is None or values.get("qty") is None):
                validation("items", "New quotation lines require item_id and qty")
            parent_key = "enquiry_id" if enquiry else "quotation_id"
            line = model(**{parent_key: record.id}, line_number=next_number, created_by=actor.id)
            next_number += 1
        if "item_id" in values:
            if values["item_id"] is not None:
                validate_master(db, record.company_id, Item, values["item_id"])
            if enquiry:
                line.match_status = "manually_matched" if values["item_id"] else "unmatched"
        for key, value in values.items():
            setattr(line, key, value)
        line.updated_by = actor.id
        db.add(line)
        if not enquiry:
            touched.append((line, splits if has_splits else None))
    db.flush()
    # FK updates must not leave previously loaded item names/GST cached on the row.
    for line in db.scalars(select(model).where(parent == record.id)):
        db.expire(line, ["item"])
    return touched


def item_read(row):
    excluded = {
        "created_by",
        "updated_by",
        "created_at",
        "updated_at",
        "item_id",
        "extraction_id",
        "extraction_line_number",
    }
    values = {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in excluded}
    return {**values, "item_name": row.item.item_name if row.item else None}


def paged_lines(db, record, pagination):
    is_enquiry = isinstance(record, Enquiry)
    model = EnquiryItem if is_enquiry else QuotationItem
    parent = model.enquiry_id if is_enquiry else model.quotation_id
    query = select(model).where(parent == record.id, model.is_deleted.is_(False))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = list(
        db.scalars(
            query.order_by(model.line_number).offset(pagination.offset).limit(pagination.page_size)
        )
    )
    return rows, {"pagination": pagination_meta(pagination, total)}


def document_page(
    db, actor, company_id, model, pagination, status, ref_id, date_from, date_to, enquiry_id=None
):
    access_service.validate_company(db, company_id, actor)
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not exceed date_to")
    query = select(model).where(
        model.company_id == company_id,
        model.ref_id.in_(visible_references(actor).with_only_columns(SalesReference.id)),
    )
    if status:
        query = query.where(model.status == status)
    if ref_id:
        query = query.where(model.ref_id == ref_id)
    if enquiry_id:
        query = query.where(model.enquiry_id == enquiry_id)
    date_column = model.enquiry_date if model is Enquiry else model.quotation_date
    if date_from:
        query = query.where(date_column >= date_from)
    if date_to:
        query = query.where(date_column <= date_to)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.order_by(model.created_at.desc(), model.id)
        .offset(pagination.offset)
        .limit(pagination.page_size)
    )
    return list(rows), {"pagination": pagination_meta(pagination, total)}
