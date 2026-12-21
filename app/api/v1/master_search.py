from typing import Literal
from uuid import UUID

from fastapi import APIRouter

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.masters import Customer, Item
from app.repositories.masters import list_records
from app.schemas.masters import CustomerSearchRead, ItemSearchRead
from app.services import access_service
from app.shared.pagination import ListResponse, Pagination
from app.shared.status import Status

router = APIRouter()


@router.get("/items/search", response_model=ListResponse[ItemSearchRead])
def search_items(
    pagination: Pagination,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    type_of_supply: Literal["service", "goods"] | None = None,
    item_type: Literal["product", "accessories"] | None = None,
    type: Literal["temp", "main"] | None = None,
    status: Status | None = None,
    search: str | None = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    query = list_records(Item, company_id, Item.item_name, status, search, code=Item.item_code)
    if type_of_supply is not None:
        query = query.where(Item.type_of_supply == type_of_supply)
    if item_type is not None:
        query = query.where(Item.item_type == item_type)
    if type is not None:
        query = query.where(Item.type == type)
    return page(db, query, pagination, ItemSearchRead)


@router.get("/customers/search", response_model=ListResponse[CustomerSearchRead])
def search_customers(
    pagination: Pagination,
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    type: Literal["lead", "customer"] | None = None,
    status: Status | None = None,
    search: str | None = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    query = list_records(Customer, company_id, Customer.customer_name, status, search)
    if type is not None:
        query = query.where(Customer.type == type)
    return page(db, query, pagination, CustomerSearchRead)
