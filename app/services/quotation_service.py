"""Quotation creation, item prices, discount/GST calculation and lifecycle."""

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from app.models.masters import Customer, Item
from app.models.sales import Quotation, QuotationItem, QuotationSplit
from app.repositories import sales as repo
from app.services import access_service as access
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

CENT = Decimal("0.01")
MAX_MONEY = Decimal("9999999999999999.99")


def quotation_summary(record):
    result = {
        c.name: getattr(record, c.name)
        for c in record.__table__.columns
        if c.name not in {"created_by", "created_at", "updated_by", "updated_at"}
    }
    return {**result, "customer_name": record.reference.customer.customer_name}


def quotation_read(record, rows, created=False):
    result = {**quotation_summary(record), "items": [quotation_item_read(row) for row in rows]}
    if created:
        result["ref_name"] = record.reference.ref_name
    return result


def quotation_item_read(row):
    return {
        **item_read(row),
        "splits": [
            {
                "id": split.id,
                "quotation_item_id": split.quotation_item_id,
                "split_key": split.split_key,
                "qty": split.qty,
            }
            for split in row.splits
        ],
    }


def save_splits(db, touched):
    """Replace supplied split arrays; recheck existing splits after any qty update."""
    for row, requested in touched:
        if requested is not None:
            keys = [entry["split_key"] for entry in requested]
            if len(keys) != len(set(keys)):
                validation("splits", "split_key must be unique within an item")
            row.splits.clear()
            db.flush()
            row.splits = [QuotationSplit(**entry) for entry in requested]
        if (
            not row.is_deleted
            and row.splits
            and sum((split.qty for split in row.splits), Decimal("0")) != row.qty
        ):
            validation("splits", "Split quantities must total the quotation item quantity")
    db.flush()


def gst_rate(item):
    try:
        rate = Decimal(item.gst)
    except (InvalidOperation, ValueError, TypeError):
        return None
    return rate if rate.is_finite() and 0 <= rate <= 100 else None


def calculate_quotation(db, record, strict=False):
    rows = line_rows(db, record)
    with localcontext() as context:
        context.prec = 50
        gross = [
            (row.qty * (row.price or Decimal("0"))).quantize(CENT, rounding=ROUND_HALF_UP)
            for row in rows
        ]
    total = sum(gross, Decimal("0"))
    if total > MAX_MONEY:
        validation("items", "Quotation subtotal exceeds the supported monetary range")
    discount = record.discount_amount or Decimal("0")
    if discount > total:
        validation("discount_amount", "Discount cannot exceed subtotal")
    remaining_discount, remaining_gross = discount, total
    for row, amount in zip(rows, gross):
        # Allocate against remaining balances, carrying cent rounding into the final line.
        share = (
            (remaining_discount * amount / remaining_gross).quantize(CENT, rounding=ROUND_HALF_UP)
            if remaining_gross
            else Decimal("0")
        )
        share = min(amount, share, remaining_discount)
        remaining_discount -= share
        remaining_gross -= amount
        rate = gst_rate(row.item)
        if strict and rate is None:
            validation("items", "Each submitted item requires a numeric GST percentage")
        row.amount, row.discount_amount, row.gst_rate = amount, share, rate
        row.taxable_amount = amount - share
        row.tax_amount = (row.taxable_amount * (rate or Decimal("0")) / 100).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
    record.subtotal, record.taxable_amount = total, total - discount
    record.tax_amount = sum((row.tax_amount for row in rows), Decimal("0"))
    record.order_value = record.taxable_amount + record.tax_amount
    if record.order_value > MAX_MONEY:
        validation("items", "Quotation value exceeds the supported monetary range")


def create_quotation(db, actor, company_id, payload):
    access.validate_company(db, company_id, actor)
    ref = new_reference(db, actor, company_id, payload, "quotation")
    record = Quotation(
        company_id=company_id,
        ref_id=ref.id,
        quotation_no=repo.next_number(db, company_id, "QTN"),
        quotation_date=payload.quotation_date,
        created_by=actor.id,
    )
    db.add(record)
    db.flush()
    save_splits(db, patch_lines(db, actor, record, payload.items))
    calculate_quotation(db, record)
    access.commit(db)
    return record


def patch_quotation(db, actor, record, payload):
    draft(record)
    if payload.quotation_date is not None:
        record.quotation_date = payload.quotation_date
    if payload.items is not None:
        save_splits(db, patch_lines(db, actor, record, payload.items))
    with db.no_autoflush:
        if payload.discount_amount is not None:
            record.discount_amount = payload.discount_amount
        calculate_quotation(db, record)
    record.updated_by = actor.id
    access.commit(db)


def submit_quotation(db, actor, record):
    draft(record)
    customer = validate_master(db, record.company_id, Customer, record.reference.customer_id)
    if customer.type != "customer":
        validation("customer_id", "Promote the lead to a customer before submitting")
    rows = line_rows(db, record)
    if not rows:
        validation("items", "At least one active line is required")
    for row in rows:
        item = validate_master(db, record.company_id, Item, row.item_id)
        if item.type != "main":
            validation("items", "Promote temporary items to main before submitting")
        if row.price is None:
            validation("items", "Every line requires a price")
    calculate_quotation(db, record, strict=True)
    record.status, record.updated_by = "submitted", actor.id
    access.commit(db)


def create_from_enquiry(db, actor, record, rows):
    """Build zero-price lines on the existing reference; caller commits atomically."""
    quotation = Quotation(
        company_id=record.company_id,
        ref_id=record.ref_id,
        enquiry_id=record.id,
        quotation_no=repo.next_number(db, record.company_id, "QTN"),
        quotation_date=datetime.now(UTC).date(),
        created_by=actor.id,
    )
    db.add(quotation)
    db.flush()
    for index, line in enumerate(rows, 1):
        db.add(
            QuotationItem(
                quotation_id=quotation.id,
                item_id=line.item_id,
                qty=line.qty,
                price=Decimal("0"),
                amount=Decimal("0"),
                line_number=index,
                created_by=actor.id,
            )
        )
    return quotation


def get_quotation(db, actor, quotation_id, lock=False):
    return get_document(db, actor, Quotation, quotation_id, lock=lock)


def list_quotations(
    db, actor, company_id, pagination, status, ref_id, date_from, date_to, enquiry_id=None
):
    rows, meta = document_page(
        db, actor, company_id, Quotation, pagination, status, ref_id, date_from, date_to, enquiry_id
    )
    return {
        "message": "Documents retrieved",
        "data": [quotation_summary(row) for row in rows],
        "meta": meta,
    }


def cancel_quotation(db, actor, record, reason):
    draft(record)
    record.status, record.reason, record.updated_by = "cancelled", reason, actor.id
    access.commit(db)
