from datetime import date
from uuid import UUID
from fastapi import APIRouter
from app.api.auth_dependencies import CurrentUser
from app.api.dependencies import DbSession
from app.services.sales_common import paged_lines, line_rows
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse
from app.schemas.sales import (
    QuotationCreate,
    QuotationCreated,
    QuotationLineRead,
    QuotationPatch,
    QuotationRead,
    QuotationSummary,
    SalesCancel,
)
from app.services import quotation_service as service

router = APIRouter()


@router.post("/quotations", response_model=ApiResponse[QuotationCreated], status_code=201)
def create_quotation(payload: QuotationCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    record = service.create_quotation(db, actor, company_id, payload)
    return {
        "message": "Quotation created",
        "data": service.quotation_read(record, line_rows(db, record), True),
    }


@router.get("/quotations", response_model=ListResponse[QuotationSummary])
def list_quotations(
    db: DbSession,
    actor: CurrentUser,
    pagination: Pagination,
    company_id: UUID,
    status: str | None = None,
    ref_id: UUID | None = None,
    enquiry_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
):
    return service.list_quotations(
        db, actor, company_id, pagination, status, ref_id, date_from, date_to, enquiry_id
    )


@router.get("/quotations/{quotation_id}", response_model=ApiResponse[QuotationRead])
def get_quotation(quotation_id: UUID, db: DbSession, actor: CurrentUser, pagination: Pagination):
    record = service.get_quotation(db, actor, quotation_id)
    rows, meta = paged_lines(db, record, pagination)
    return {
        "message": "Quotation retrieved",
        "data": service.quotation_read(record, rows),
        "meta": meta,
    }


@router.get("/quotations/{quotation_id}/items", response_model=ListResponse[QuotationLineRead])
def list_quotation_items(
    quotation_id: UUID, db: DbSession, actor: CurrentUser, pagination: Pagination
):
    record = service.get_quotation(db, actor, quotation_id)
    rows, meta = paged_lines(db, record, pagination)
    return {
        "message": "Quotation items retrieved",
        "data": [service.quotation_item_read(r) for r in rows],
        "meta": meta,
    }


@router.patch("/quotations/{quotation_id}", response_model=ApiResponse[QuotationRead])
def patch_quotation(quotation_id: UUID, payload: QuotationPatch, db: DbSession, actor: CurrentUser):
    record = service.get_quotation(db, actor, quotation_id, lock=True)
    service.patch_quotation(db, actor, record, payload)
    return {
        "message": "Quotation updated",
        "data": service.quotation_read(record, line_rows(db, record)),
    }


@router.patch("/quotations/{quotation_id}/submit", response_model=ApiResponse[QuotationSummary])
def submit_quotation(quotation_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_quotation(db, actor, quotation_id, lock=True)
    service.submit_quotation(db, actor, record)
    return {"message": "Quotation submitted", "data": service.quotation_summary(record)}


@router.patch("/quotations/{quotation_id}/cancel", response_model=ApiResponse[QuotationSummary])
def cancel_quotation(quotation_id: UUID, payload: SalesCancel, db: DbSession, actor: CurrentUser):
    record = service.get_quotation(db, actor, quotation_id, lock=True)
    service.cancel_quotation(db, actor, record, payload.reason)
    return {"message": "Quotation cancelled", "data": service.quotation_summary(record)}
