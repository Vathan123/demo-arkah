from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.stock import StockMovement
from app.schemas.stock import StockMovementRead
from app.services import access_service, stock_service as service
from app.shared.pagination import ListResponse, Pagination

router = APIRouter(prefix="/movements")


@router.get("", response_model=ListResponse[StockMovementRead])
def list_movements(
    pagination: Pagination,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    facility_id: UUID | None = None,
    item_id: UUID | None = None,
    reference_type: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.view")
    if created_from is not None and created_to is not None and created_from > created_to:
        raise HTTPException(422, "created_from must be before or equal to created_to")
    filters = []
    if facility_id is not None:
        filters.append(StockMovement.facility_id == facility_id)
    if item_id is not None:
        filters.append(StockMovement.item_id == item_id)
    if reference_type is not None:
        filters.append(StockMovement.reference_type == reference_type)
    if created_from is not None:
        filters.append(StockMovement.created_at >= created_from)
    if created_to is not None:
        filters.append(StockMovement.created_at <= created_to)
    query = service.list_records(StockMovement, company_id, *filters)
    return page(db, query, pagination, StockMovementRead)
