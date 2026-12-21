from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.models.masters import Facility, Item
from app.models.stock import Inventory
from app.schemas.stock import InventoryFacilityBalance, InventoryRead
from app.services import access_service
from app.shared.pagination import ListMeta, ListResponse, Pagination, pagination_meta

router = APIRouter(prefix="/inventory")


@router.get("", response_model=ListResponse[InventoryRead])
def list_inventory(
    pagination: Pagination,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    facility_id: UUID | None = None,
    item_id: UUID | None = None,
    sku_code: str | None = None,
    search: str | None = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "stock.view")
    filters = [Inventory.company_id == company_id, Item.company_id == company_id]
    if facility_id is not None:
        filters.append(Inventory.facility_id == facility_id)
    if item_id is not None:
        filters.append(Inventory.item_id == item_id)
    if sku_code and sku_code.strip():
        filters.append(Item.item_code.icontains(sku_code.strip(), autoescape=True))
    if search and search.strip():
        filters.append(Item.item_name.icontains(search.strip(), autoescape=True))

    base = (
        select(Item.id)
        .join(Inventory, Inventory.item_id == Item.id)
        .where(*filters)
        .distinct()
    )
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        select(Item.id, Item.item_name, Item.item_code)
        .join(Inventory, Inventory.item_id == Item.id)
        .where(*filters)
        .group_by(Item.id, Item.item_name, Item.item_code)
        .order_by(Item.item_name, Item.id)
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()

    balances: dict[UUID, list[InventoryFacilityBalance]] = {}
    item_ids = [row.id for row in rows]
    if item_ids:
        balance_filters = [
            Inventory.company_id == company_id,
            Inventory.item_id.in_(item_ids),
        ]
        if facility_id is not None:
            balance_filters.append(Inventory.facility_id == facility_id)
        balance_rows = db.execute(
            select(
                Inventory.item_id,
                Inventory.facility_id,
                Facility.facility_name,
                Inventory.on_hand,
            )
            .join(Facility, Facility.id == Inventory.facility_id)
            .where(*balance_filters)
            .order_by(Facility.facility_name, Inventory.facility_id)
        ).all()
        for row in balance_rows:
            balances.setdefault(row.item_id, []).append(
                InventoryFacilityBalance(
                    facility_id=row.facility_id,
                    facility_name=row.facility_name,
                    on_hand=row.on_hand,
                )
            )

    data = []
    for row in rows:
        facilities = balances.get(row.id, [])
        data.append(
            InventoryRead(
                item_id=row.id,
                item_name=row.item_name,
                sku_code=row.item_code,
                total_on_hand=sum((entry.on_hand for entry in facilities), Decimal("0")),
                facilities=facilities,
            )
        )
    return ListResponse[InventoryRead](
        message="Resources retrieved successfully",
        data=data,
        meta=ListMeta(pagination=pagination_meta(pagination, total)),
    )
