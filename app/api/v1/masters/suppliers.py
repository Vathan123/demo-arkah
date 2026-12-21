from uuid import UUID

from fastapi import APIRouter

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.masters import Supplier
from app.repositories.masters import list_records
from app.schemas.masters import SupplierCreate, SupplierPatch, SupplierRead
from app.services import access_service, masters_service as service
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse
from app.shared.status import Status

router = APIRouter(prefix="/masters/suppliers")


@router.post("", response_model=ApiResponse[SupplierRead], status_code=201)
def create_supplier(payload: SupplierCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.manage")
    record = service.create_record(db, Supplier, company_id, payload)
    return ApiResponse[SupplierRead](message="Supplier created", data=SupplierRead.model_validate(record))


@router.get("", response_model=ListResponse[SupplierRead])
def list_suppliers(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID,
                   status: Status | None = None, search: str | None = None):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    query = list_records(Supplier, company_id, Supplier.supplier_name, status, search)
    return page(db, query, pagination, SupplierRead)


@router.get("/{supplier_id}", response_model=ApiResponse[SupplierRead])
def get_supplier(supplier_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Supplier, supplier_id)
    check_permission(actor, "masters.view")
    return ApiResponse[SupplierRead](message="Supplier retrieved", data=SupplierRead.model_validate(record))


@router.patch("/{supplier_id}", response_model=ApiResponse[SupplierRead])
def patch_supplier(supplier_id: UUID, payload: SupplierPatch, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Supplier, supplier_id, for_update=True)
    check_permission(actor, "masters.manage")
    service.update_record(db, record, payload, SupplierCreate)
    return ApiResponse[SupplierRead](message="Supplier updated", data=SupplierRead.model_validate(record))
