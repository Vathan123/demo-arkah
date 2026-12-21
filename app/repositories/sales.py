"""Queries and concurrency primitives for sales documents."""

from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.access import User, role_superiors
from app.models.sales import (
    Enquiry,
    EnquiryItem,
    SalesNumberSequence,
    SalesReference,
    reference_backups,
)
from app.services.access_service import is_super_admin


def visible_references(actor: User):
    query = select(SalesReference)
    if is_super_admin(actor):
        return query
    executive_roles = (
        select(User.role_id)
        .where(
            User.id == SalesReference.sales_executive_id,
        )
        .correlate(SalesReference)
    )
    superior = exists(
        select(role_superiors.c.role_id).where(
            role_superiors.c.role_id == executive_roles.scalar_subquery(),
            role_superiors.c.superior_role_id == actor.role_id,
        )
    )
    backup = exists(
        select(reference_backups.c.user_id).where(
            reference_backups.c.reference_id == SalesReference.id,
            reference_backups.c.user_id == actor.id,
        )
    )
    return query.where(or_(SalesReference.sales_executive_id == actor.id, backup, superior))


def next_number(db: Session, company_id: UUID, kind: str) -> str:
    now = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata"))
    start = now.year if now.month >= 4 else now.year - 1
    fy = f"{start % 100:02d}-{(start + 1) % 100:02d}"
    sequence = SalesNumberSequence
    statement = (
        insert(sequence)
        .values(
            company_id=company_id,
            financial_year=fy,
            kind=kind,
            last_value=1,
        )
        .on_conflict_do_update(
            constraint="uq_sales_sequence",
            set_={"last_value": sequence.last_value + 1},
        )
        .returning(sequence.last_value)
    )
    value = db.scalar(statement)
    return f"{kind}-{fy}-{value:03d}"


def next_line_number(db: Session, enquiry_id: UUID) -> int:
    # The service must hold the parent enquiry lock when allocating line numbers.
    return (
        db.scalar(
            select(func.max(EnquiryItem.line_number)).where(
                EnquiryItem.enquiry_id == enquiry_id,
            )
        )
        or 0
    ) + 1


def enquiry_query(actor: User):
    return select(Enquiry).where(
        Enquiry.ref_id.in_(
            visible_references(actor).with_only_columns(SalesReference.id),
        )
    )
