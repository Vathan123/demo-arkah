from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.masters import Customer
from app.repositories.masters import list_records
from app.schemas.masters import (
    CompletedCustomerInput,
    CustomerCreate,
    CustomerFormOptionsRead,
    CustomerLeadInput,
    CustomerPatch,
    CustomerRead,
    CustomerType,
)
from app.services import access_service, masters_service as service
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse
from app.shared.status import Status

router = APIRouter(prefix="/masters/customers")


@router.post("", response_model=ApiResponse[CustomerRead], status_code=201)
def create_customer(payload: CustomerCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.manage")
    record = service.create_customer(db, company_id, payload)
    return ApiResponse[CustomerRead](message="Customer created", data=CustomerRead.model_validate(record))


@router.get("", response_model=ListResponse[CustomerRead])
def list_customers(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID,
                   status: Status | None = None, search: str | None = None,
                   type: CustomerType | None = None):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    query = list_records(Customer, company_id, Customer.customer_name, status, search)
    if type is not None:
        query = query.where(Customer.type == type)
    return page(db, query, pagination, CustomerRead)


@router.get("/form-options", response_model=ApiResponse[CustomerFormOptionsRead])
def get_customer_form_options(db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    options = service.get_form_options(
        db,
        Customer,
        company_id,
        {
            "registration_types": Customer.registration_type,
            "statuses": Customer.status,
            "states": Customer.state,
        },
    )
    return ApiResponse[CustomerFormOptionsRead](
        message="Customer form options retrieved",
        data=CustomerFormOptionsRead(**options),
    )


@router.get("/{customer_id}", response_model=ApiResponse[CustomerRead])
def get_customer(customer_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Customer, customer_id)
    check_permission(actor, "masters.view")
    return ApiResponse[CustomerRead](message="Customer retrieved", data=CustomerRead.model_validate(record))


@router.patch("/{customer_id}", response_model=ApiResponse[CustomerRead])
def patch_customer(customer_id: UUID, payload: CustomerPatch, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Customer, customer_id, for_update=True)
    check_permission(actor, "masters.manage")
    full_schema = CustomerLeadInput if record.type == "lead" else CompletedCustomerInput
    service.update_record(db, record, payload, full_schema)
    return ApiResponse[CustomerRead](message="Customer updated", data=CustomerRead.model_validate(record))


@router.patch("/{customer_id}/convert", response_model=ApiResponse[CustomerRead])
def convert_customer(customer_id: UUID, payload: CustomerPatch, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Customer, customer_id, for_update=True)
    check_permission(actor, "masters.manage")
    if record.type != "lead":
        raise HTTPException(422, "Only customer leads can be converted")
    service.update_record(db, record, payload, CompletedCustomerInput, converted_type="customer")
    return ApiResponse[CustomerRead](message="Customer converted", data=CustomerRead.model_validate(record))
