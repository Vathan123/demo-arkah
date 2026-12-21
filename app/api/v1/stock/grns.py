from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import selectinload

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.stock import Grn
from app.schemas.stock import GrnCancel, GrnCreate, GrnPatch, GrnRead
from app.services import access_service, stock_service as service
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse

router = APIRouter(prefix="/grns")


@router.post("", response_model=ApiResponse[GrnRead], status_code=201)
def create_grn(payload: GrnCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.manage")
    record = service.create_grn(db, company_id, payload)
    return ApiResponse[GrnRead](message="GRN created", data=GrnRead.model_validate(record))


@router.get("", response_model=ListResponse[GrnRead])
def list_grns(
    pagination: Pagination,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    status: Literal["DRAFT", "SUBMITTED", "CANCELLED"] | None = None,
    supplier_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.view")
    filters = []
    if status is not None:
        filters.append(Grn.status == status)
    if supplier_id is not None:
        filters.append(Grn.supplier_id == supplier_id)
    if date_from is not None:
        filters.append(Grn.grn_date >= date_from)
    if date_to is not None:
        filters.append(Grn.grn_date <= date_to)
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(422, "date_from must be before or equal to date_to")
    query = service.list_records(Grn, company_id, *filters).options(selectinload(Grn.items))
    return page(db, query, pagination, GrnRead)


@router.get("/{grn_id}", response_model=ApiResponse[GrnRead])
def get_grn(grn_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Grn, grn_id)
    check_permission(actor, "stock.view")
    return ApiResponse[GrnRead](message="GRN retrieved", data=GrnRead.model_validate(record))


@router.patch("/{grn_id}", response_model=ApiResponse[GrnRead])
def patch_grn(grn_id: UUID, payload: GrnPatch, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Grn, grn_id, for_update=True)
    check_permission(actor, "stock.manage")
    record = service.patch_grn(db, record, payload)
    return ApiResponse[GrnRead](message="GRN updated", data=GrnRead.model_validate(record))


@router.post("/{grn_id}/submit", response_model=ApiResponse[GrnRead])
def submit_grn(grn_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Grn, grn_id, for_update=True)
    check_permission(actor, "stock.manage")
    record = service.submit_grn(db, record)
    return ApiResponse[GrnRead](message="GRN submitted", data=GrnRead.model_validate(record))


@router.post("/{grn_id}/cancel", response_model=ApiResponse[GrnRead])
def cancel_grn(grn_id: UUID, payload: GrnCancel, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Grn, grn_id, for_update=True)
    check_permission(actor, "stock.manage")
    record = service.cancel_grn(db, record, payload.reason)
    return ApiResponse[GrnRead](message="GRN cancelled", data=GrnRead.model_validate(record))
