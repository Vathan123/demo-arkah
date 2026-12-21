from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.auth_dependencies import CurrentUser
from app.api.dependencies import DbSession
from app.models.sales import Enquiry, Quotation, SalesReference
from app.repositories.sales import visible_references
from app.schemas.sales import ReferenceRead
from app.services import access_service, reference_service as service
from app.shared.pagination import ListResponse, Pagination, pagination_meta
from app.shared.responses import ApiResponse
from app.services.sales_access import get_reference as resolve_reference

router = APIRouter(prefix="/references")


@router.get("", response_model=ListResponse[ReferenceRead])
def list_references(
    db: DbSession,
    actor: CurrentUser,
    pagination: Pagination,
    company_id: UUID,
    customer_id: UUID | None = None,
    sales_executive_id: UUID | None = None,
    status: str | None = None,
    stage: str | None = None,
):
    access_service.validate_company(db, company_id, actor)
    query = visible_references(actor).where(SalesReference.company_id == company_id)
    for key, value in {
        "customer_id": customer_id,
        "sales_executive_id": sales_executive_id,
        "status": status,
        "stage": stage,
    }.items():
        if value is not None:
            query = query.where(getattr(SalesReference, key) == value)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.order_by(SalesReference.created_at.desc(), SalesReference.id)
        .offset(pagination.offset)
        .limit(pagination.page_size)
    )
    return {
        "message": "References retrieved",
        "data": [service.reference_read(r) for r in rows],
        "meta": {"pagination": pagination_meta(pagination, total)},
    }


@router.get("/{reference_id}", response_model=ApiResponse[dict])
def get_reference(reference_id: UUID, db: DbSession, actor: CurrentUser):
    ref = resolve_reference(db, actor, reference_id)
    result = service.reference_read(ref)
    # One enquiry creates one reference; linked direct/generated quotations share its lifecycle.
    result["enquiries"] = [
        dict(id=r.id, enquiry_no=r.enquiry_no, status=r.status)
        for r in db.scalars(
            select(Enquiry).where(Enquiry.ref_id == ref.id).order_by(Enquiry.enquiry_no)
        )
    ]
    result["quotations"] = [
        dict(id=r.id, quotation_no=r.quotation_no, status=r.status)
        for r in db.scalars(
            select(Quotation).where(Quotation.ref_id == ref.id).order_by(Quotation.quotation_no)
        )
    ]
    return {"message": "Reference retrieved", "data": result}
