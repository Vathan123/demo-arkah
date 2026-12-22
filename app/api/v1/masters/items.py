from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.integrations.supabase_storage import delete_item_image, upload_item_image
from app.models.masters import Item
from app.repositories.masters import list_records
from app.schemas.masters import (
    ItemConvert,
    ItemCreate,
    ItemFormOptionsRead,
    ItemLifecycle,
    ItemPatch,
    ItemRead,
    MainItemCreate,
    TemporaryItemCreate,
)
from app.services import access_service, masters_service as service
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse
from app.shared.status import Status

router = APIRouter(prefix="/masters/items")
item_create_adapter = TypeAdapter(ItemCreate)


async def reject_client_scope(request: Request) -> None:
    form = await request.form()
    if any(field in form for field in ("company_id", "actor_id", "created_by", "id")):
        raise HTTPException(422, "Send company_id in the query string. The session identifies the acting user.")


@router.post("", response_model=ApiResponse[ItemRead], status_code=201)
def create_item(payload: ItemCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.manage")
    record = service.create_record(db, Item, company_id, payload)
    return ApiResponse[ItemRead](message="Item created", data=ItemRead.model_validate(record))


@router.post("/with-image", response_model=ApiResponse[ItemRead], status_code=201)
def create_item_with_image(
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    type: Annotated[str, Form()],
    item_name: Annotated[str, Form()],
    item_type: Annotated[str, Form()],
    type_of_supply: Annotated[str, Form()],
    uom: Annotated[str, Form()],
    is_stock_item: Annotated[bool, Form()],
    image: Annotated[UploadFile, File()],
    item_code: Annotated[str | None, Form()] = None,
    taxability: Annotated[str | None, Form()] = None,
    gst: Annotated[str | None, Form()] = None,
    brand: Annotated[str | None, Form()] = None,
    category: Annotated[str | None, Form()] = None,
    description: Annotated[str | None, Form()] = None,
    status: Annotated[Status, Form()] = "active",
    _scope: None = Depends(reject_client_scope),
    hsn: Annotated[str | None, Form()] = None,
):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.manage")
    data = {
        "type": type, "item_name": item_name, "item_type": item_type,
        "type_of_supply": type_of_supply, "uom": uom,
        "is_stock_item": is_stock_item, "status": status,
    }
    optional = {
        "hsn": hsn, "item_code": item_code, "taxability": taxability, "gst": gst,
        "brand": brand, "category": category, "description": description,
    }
    data.update({key: value for key, value in optional.items() if value is not None})
    try:
        payload = item_create_adapter.validate_python(data)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from None

    record = Item(company_id=company_id, **payload.model_dump())
    db.add(record)
    object_path = None
    try:
        db.flush()
        record.image_url, object_path = upload_item_image(image, company_id)
        service.commit(db)
    except IntegrityError:
        db.rollback()
        if object_path:
            delete_item_image(object_path)
        raise HTTPException(409, "Record already exists or references are invalid") from None
    except Exception:
        db.rollback()
        if object_path:
            delete_item_image(object_path)
        raise
    return ApiResponse[ItemRead](message="Item created", data=ItemRead.model_validate(record))


@router.get("", response_model=ListResponse[ItemRead])
def list_items(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID,
               status: Status | None = None, search: str | None = None,
               type: ItemLifecycle | None = None):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    query = list_records(Item, company_id, Item.item_name, status, search, code=Item.item_code)
    if type is not None:
        query = query.where(Item.type == type)
    return page(db, query, pagination, ItemRead)


@router.get("/form-options", response_model=ApiResponse[ItemFormOptionsRead])
def get_item_form_options(db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    options = service.get_form_options(
        db,
        Item,
        company_id,
        {
            "taxabilities": Item.taxability,
            "gsts": Item.gst,
            "brands": Item.brand,
            "categories": Item.category,
            "item_types": Item.item_type,
            "types_of_supply": Item.type_of_supply,
        },
    )
    return ApiResponse[ItemFormOptionsRead](
        message="Item form options retrieved",
        data=ItemFormOptionsRead(**options),
    )


@router.get("/{item_id}", response_model=ApiResponse[ItemRead])
def get_item(item_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Item, item_id)
    check_permission(actor, "masters.view")
    return ApiResponse[ItemRead](message="Item retrieved", data=ItemRead.model_validate(record))


@router.patch("/{item_id}", response_model=ApiResponse[ItemRead])
def patch_item(item_id: UUID, payload: ItemPatch, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Item, item_id, for_update=True)
    check_permission(actor, "masters.manage")
    full_schema = TemporaryItemCreate if record.type == "temp" else MainItemCreate
    service.update_record(db, record, payload, full_schema)
    return ApiResponse[ItemRead](message="Item updated", data=ItemRead.model_validate(record))


@router.patch("/{item_id}/convert", response_model=ApiResponse[ItemRead])
def convert_item(item_id: UUID, payload: ItemConvert, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Item, item_id, for_update=True)
    check_permission(actor, "masters.manage")
    if record.type != "temp":
        raise HTTPException(422, "Only temporary items can be converted")
    service.update_record(db, record, payload, MainItemCreate, converted_type="main")
    return ApiResponse[ItemRead](message="Item converted", data=ItemRead.model_validate(record))


@router.patch("/{item_id}/image", response_model=ApiResponse[ItemRead])
def update_item_image(
    item_id: UUID,
    image: Annotated[UploadFile, File()],
    db: DbSession,
    actor: CurrentUser,
    _scope: None = Depends(reject_client_scope),
):
    record = service.get_record(db, actor, Item, item_id, for_update=True)
    check_permission(actor, "masters.manage")
    object_path = None
    try:
        new_url, object_path = upload_item_image(image, record.company_id)
        record.image_url = new_url
        service.commit(db)
    except Exception:
        db.rollback()
        if object_path:
            delete_item_image(object_path)
        raise
    return ApiResponse[ItemRead](message="Item image updated", data=ItemRead.model_validate(record))
