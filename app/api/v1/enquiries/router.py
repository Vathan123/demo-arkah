from datetime import date
from uuid import UUID
from fastapi import APIRouter
from app.api.auth_dependencies import CurrentUser
from app.api.dependencies import DbSession
from app.services.sales_common import paged_lines, line_rows
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse
from app.schemas.sales import (
    EnquiryCreate,
    EnquiryCreated,
    EnquiryPatch,
    EnquiryRead,
    EnquirySummary,
    SalesCancel,
)
from app.services import enquiry_service as service

router = APIRouter()


@router.post("/enquiries", response_model=ApiResponse[EnquiryCreated], status_code=201)
def create_enquiry(payload: EnquiryCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    record = service.create_enquiry(db, actor, company_id, payload)
    return {
        "message": "Enquiry created",
        "data": service.enquiry_read(record, line_rows(db, record), True),
    }


@router.get("/enquiries", response_model=ListResponse[EnquirySummary])
def list_enquiries(
    db: DbSession,
    actor: CurrentUser,
    pagination: Pagination,
    company_id: UUID,
    status: str | None = None,
    ref_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
):
    return service.list_enquiries(
        db, actor, company_id, pagination, status, ref_id, date_from, date_to
    )


@router.get("/enquiries/{enquiry_id}", response_model=ApiResponse[EnquiryRead])
def get_enquiry(enquiry_id: UUID, db: DbSession, actor: CurrentUser, pagination: Pagination):
    record = service.get_enquiry(db, actor, enquiry_id)
    rows, meta = paged_lines(db, record, pagination)
    return {
        "message": "Enquiry retrieved",
        "data": service.enquiry_read(record, rows),
        "meta": meta,
    }


@router.patch("/enquiries/{enquiry_id}", response_model=ApiResponse[EnquiryRead])
def patch_enquiry(enquiry_id: UUID, payload: EnquiryPatch, db: DbSession, actor: CurrentUser):
    record = service.get_enquiry(db, actor, enquiry_id, lock=True)
    service.patch_enquiry(db, actor, record, payload)
    return {
        "message": "Enquiry updated",
        "data": service.enquiry_read(record, line_rows(db, record)),
    }


@router.patch("/enquiries/{enquiry_id}/submit", response_model=ApiResponse[dict])
def submit_enquiry(enquiry_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_enquiry(db, actor, enquiry_id, lock=True)
    quotation = service.submit_enquiry(db, actor, record)
    return {
        "message": "Enquiry submitted; draft quotation created",
        "data": {
            **service.enquiry_summary(db, record),
            "quotation_id": quotation.id,
            "quotation_no": quotation.quotation_no,
        },
    }


@router.patch("/enquiries/{enquiry_id}/cancel", response_model=ApiResponse[EnquiryRead])
def cancel_enquiry(enquiry_id: UUID, payload: SalesCancel, db: DbSession, actor: CurrentUser):
    record = service.get_enquiry(db, actor, enquiry_id, lock=True)
    service.cancel_enquiry(db, actor, record, payload.reason)
    return {
        "message": "Enquiry cancelled",
        "data": service.enquiry_read(record, line_rows(db, record)),
    }
