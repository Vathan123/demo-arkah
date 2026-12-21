from uuid import UUID

from fastapi import APIRouter

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.masters import Facility
from app.repositories.masters import list_records
from app.schemas.masters import FacilityCreate, FacilityPatch, FacilityRead
from app.services import access_service, masters_service as service
from app.shared.pagination import ListResponse, Pagination
from app.shared.responses import ApiResponse
from app.shared.status import Status

router = APIRouter(prefix="/masters/facilities")


@router.post("", response_model=ApiResponse[FacilityRead], status_code=201)
def create_facility(payload: FacilityCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.manage")
    record = service.create_record(db, Facility, company_id, payload)
    return ApiResponse[FacilityRead](message="Facility created", data=FacilityRead.model_validate(record))


@router.get("", response_model=ListResponse[FacilityRead])
def list_facilities(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID,
                    status: Status | None = None, search: str | None = None):
    access_service.validate_company(db, company_id, actor)
    check_permission(actor, "masters.view")
    query = list_records(Facility, company_id, Facility.facility_name, status, search)
    return page(db, query, pagination, FacilityRead)


@router.get("/{facility_id}", response_model=ApiResponse[FacilityRead])
def get_facility(facility_id: UUID, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Facility, facility_id)
    check_permission(actor, "masters.view")
    return ApiResponse[FacilityRead](message="Facility retrieved", data=FacilityRead.model_validate(record))


@router.patch("/{facility_id}", response_model=ApiResponse[FacilityRead])
def patch_facility(facility_id: UUID, payload: FacilityPatch, db: DbSession, actor: CurrentUser):
    record = service.get_record(db, actor, Facility, facility_id, for_update=True)
    check_permission(actor, "masters.manage")
    service.update_record(db, record, payload, FacilityCreate)
    return ApiResponse[FacilityRead](message="Facility updated", data=FacilityRead.model_validate(record))
