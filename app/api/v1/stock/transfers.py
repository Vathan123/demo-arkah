from uuid import UUID

from fastapi import APIRouter
from sqlalchemy.orm import selectinload

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.stock import Transfer
from app.schemas.stock import TransferCreate, TransferPatch, TransferRead, TransferStatus
from app.services import access_service, stock_service as service
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse

router = APIRouter(prefix="/transfers")


@router.post("", response_model=ApiResponse[TransferRead], status_code=201)
def create_transfer(payload: TransferCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.manage")
    record = service.create_transfer(db, company_id, payload)
    return ApiResponse[TransferRead](message="Transfer created", data=TransferRead.model_validate(record))


@router.get("", response_model=ListResponse[TransferRead])
def list_transfers(
    pagination: Pagination,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    status: TransferStatus | None = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.view")
    filters = [Transfer.status == status] if status is not None else []
    query = service.list_records(Transfer, company_id, *filters).options(selectinload(Transfer.items))
    return page(db, query, pagination, TransferRead)


@router.get("/{transfer_id}", response_model=ApiResponse[TransferRead])
def get_transfer(transfer_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Transfer, transfer_id)
    check_permission(actor, "stock.view")
    return ApiResponse[TransferRead](message="Transfer retrieved", data=TransferRead.model_validate(record))


@router.patch("/{transfer_id}", response_model=ApiResponse[TransferRead])
def patch_transfer(transfer_id: UUID, payload: TransferPatch, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Transfer, transfer_id, for_update=True)
    check_permission(actor, "stock.manage")
    record = service.patch_transfer(db, record, payload)
    return ApiResponse[TransferRead](message="Transfer updated", data=TransferRead.model_validate(record))


@router.post("/{transfer_id}/submit", response_model=ApiResponse[TransferRead])
def submit_transfer(transfer_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Transfer, transfer_id, for_update=True)
    check_permission(actor, "stock.manage")
    record = service.submit_transfer(db, record)
    return ApiResponse[TransferRead](message="Transfer submitted", data=TransferRead.model_validate(record))
