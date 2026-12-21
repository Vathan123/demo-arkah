from uuid import UUID

from fastapi import APIRouter

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.stock import StockAdjustment
from app.schemas.stock import StockAdjustmentCreate, StockAdjustmentRead
from app.services import access_service, stock_service as service
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse

router = APIRouter(prefix="/adjustments")


@router.post("", response_model=ApiResponse[StockAdjustmentRead], status_code=201)
def create_adjustment(
    payload: StockAdjustmentCreate,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.manage")
    record = service.create_adjustment(db, company_id, payload)
    return ApiResponse[StockAdjustmentRead](message="Stock adjustment created", data=StockAdjustmentRead.model_validate(record))


@router.get("", response_model=ListResponse[StockAdjustmentRead])
def list_adjustments(
    pagination: Pagination,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    facility_id: UUID | None = None,
    item_id: UUID | None = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.view")
    filters = []
    if facility_id is not None:
        filters.append(StockAdjustment.facility_id == facility_id)
    if item_id is not None:
        filters.append(StockAdjustment.item_id == item_id)
    query = service.list_records(StockAdjustment, company_id, *filters)
    return page(db, query, pagination, StockAdjustmentRead)


@router.get("/{adjustment_id}", response_model=ApiResponse[StockAdjustmentRead])
def get_adjustment(adjustment_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, StockAdjustment, adjustment_id)
    check_permission(actor, "stock.view")
    return ApiResponse[StockAdjustmentRead](
        message="Stock adjustment retrieved", data=StockAdjustmentRead.model_validate(record),
    )
