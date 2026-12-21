from uuid import UUID

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, select

from app.api.auth_dependencies import CurrentUser, check_permission, require_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.access import User, UserCompanyMembership
from app.models.company import Company
from app.models.permission import Permission
from app.integrations.supabase_storage import delete_profile_image, upload_profile_image
from app.schemas.access import (
    CompanyMembershipRead,
    CompanyMembershipUpdate,
    UserCreate,
    UserPatch,
    UserPermissionsPatch,
    UserRead,
)
from app.schemas.company import CompanyCreate, CompanyRead
from app.schemas.permission import PermissionRead
from app.services import access_service as service
from app.shared.pagination import ListMeta, ListResponse, Pagination, pagination_meta
from app.shared.responses import ApiResponse
from app.shared.status import Status

router = APIRouter()


async def reject_client_scope(request: Request) -> None:
    form = await request.form()
    if any(field in form for field in ("company_id", "actor_id", "created_by", "id")):
        raise HTTPException(422, "Send company_id in the query string. The session identifies the acting user.")


@router.post("/users", response_model=ApiResponse[UserRead], status_code=201)
def create_user(payload: UserCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    company = service.validate_company(db, company_id, actor)
    check_permission(actor, "users.manage")
    user, companies = service.new_user(db, actor, company, payload)
    service.commit(db)
    return ApiResponse[UserRead](message="User created", data=service.user_read(user, companies))


@router.post("/users/with-profile", response_model=ApiResponse[UserRead], status_code=201)
def create_user_with_profile(
    db: DbSession,
    actor: CurrentUser,
    company_id: UUID,
    user_id: Annotated[str, Form()],
    name: Annotated[str, Form()],
    password: Annotated[str, Form()],
    role_id: Annotated[UUID, Form()],
    company_ids: Annotated[list[UUID] | None, Form(min_length=1)] = None,
    permission_ids: Annotated[list[UUID] | None, Form()] = None,
    status: Annotated[Status, Form()] = "active",
    phone_number: Annotated[str | None, Form()] = None,
    image: Annotated[UploadFile | None, File()] = None,
    _scope: None = Depends(reject_client_scope),
):
    try:
        payload = UserCreate(user_id=user_id, name=name,
                             password=password, role_id=role_id, company_ids=company_ids,
                             permission_ids=permission_ids or [],
                             status=status, phone_number=phone_number)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from None
    company = service.validate_company(db, company_id, actor)
    check_permission(actor, "users.manage")
    user, companies = service.new_user(db, actor, company, payload)
    object_path = None
    try:
        # Validate database constraints before making an external upload.
        db.flush()
        if image is not None:
            user.profile_url, object_path = upload_profile_image(image, company_id)
        service.commit(db)
    except IntegrityError:
        db.rollback()
        if object_path:
            delete_profile_image(object_path)
        raise HTTPException(409, "Record already exists or references are invalid") from None
    except Exception:
        db.rollback()
        if object_path:
            delete_profile_image(object_path)
        raise
    return ApiResponse[UserRead](message="User created", data=service.user_read(user, companies))


@router.get("/users", response_model=ListResponse[UserRead])
def list_users(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID,
               status: Status | None = None, role_id: UUID | None = None):
    company = service.validate_company(db, company_id, actor)
    check_permission(actor, "users.view")
    membership = UserCompanyMembership
    query = select(User).join(membership, membership.user_id == User.id).where(
        membership.company_id == company_id, membership.status == "active",
    )
    if status is not None:
        query = query.where(User.status == status)
    if role_id is not None:
        query = query.where(User.role_id == role_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    users = db.scalars(query.order_by(User.id).offset(pagination.offset).limit(pagination.page_size))
    return ListResponse[UserRead](message="Users retrieved", data=[service.user_read(u, [company]) for u in users],
                                  meta=ListMeta(pagination=pagination_meta(pagination, total)))


@router.get("/users/{user_id}", response_model=ApiResponse[UserRead])
def get_user(user_id: UUID, db: DbSession, actor: CurrentUser):
    user, companies = service.get_user(db, actor, user_id)
    check_permission(actor, "users.view")
    return ApiResponse[UserRead](message="User retrieved", data=service.user_read(user, companies))


@router.patch("/users/{user_id}", response_model=ApiResponse[UserRead])
def patch_user(user_id: UUID, payload: UserPatch, db: DbSession, actor: CurrentUser):
    user, companies = service.get_user(db, actor, user_id, lock=True)
    check_permission(actor, "users.manage")
    changes = payload.model_dump(exclude_unset=True)
    memberships_changed = "company_ids" in changes
    service.update_user(db, actor, user, changes)
    if memberships_changed:
        with db.no_autoflush:
            companies = service.visible_user_companies(db, actor, user)
    service.commit(db)
    return ApiResponse[UserRead](message="User updated", data=service.user_read(user, companies))


@router.patch("/users/{user_id}/permissions", response_model=ApiResponse[UserRead])
def replace_user_permissions(user_id: UUID, payload: UserPermissionsPatch, db: DbSession, actor: CurrentUser):
    user, companies = service.get_user(db, actor, user_id, lock=True)
    check_permission(actor, "users.manage")
    service.update_user(db, actor, user, payload.model_dump())
    service.commit(db)
    return ApiResponse[UserRead](message="User permissions updated", data=service.user_read(user, companies))


@router.put("/users/{user_id}/memberships", response_model=ApiResponse[CompanyMembershipRead])
def set_user_membership(user_id: UUID, payload: CompanyMembershipUpdate,
                        db: DbSession, actor: CurrentUser, company_id: UUID):
    service.validate_company(db, company_id, actor)
    service.require_admin(actor)
    if db.scalar(select(User.id).where(User.id == user_id).with_for_update()) is None:
        raise HTTPException(404, "User not found")
    membership = service.update_membership(db, user_id, company_id, payload.status)
    service.commit(db)
    return ApiResponse[CompanyMembershipRead](
        message="Company membership updated", data=CompanyMembershipRead.model_validate(membership),
    )


@router.get("/companies", response_model=ListResponse[CompanyRead])
def list_companies(pagination: Pagination, user: CurrentUser, db: DbSession,
                   status: Status | None = None):
    query = select(Company) if service.is_super_admin(user) else service.accessible_companies(user)
    if status is not None:
        query = query.where(Company.status == status)
    return page(db, query.order_by(Company.company_name, Company.id), pagination, CompanyRead)


@router.post("/companies", response_model=ApiResponse[CompanyRead], status_code=201)
def create_company(payload: CompanyCreate, user: CurrentUser, db: DbSession):
    service.require_admin(user)
    company = Company(**payload.model_dump())
    db.add(company)
    service.commit(db)
    return ApiResponse[CompanyRead](message="Company created", data=CompanyRead.model_validate(company))



@router.get("/permissions", response_model=ListResponse[PermissionRead])
def list_permissions(pagination: Pagination, db: DbSession,
                     actor: Annotated[User, Depends(require_permission("permissions.view"))]):
    query = select(Permission).where(Permission.is_visible.is_(True), Permission.status == "active").order_by(Permission.id)
    return page(db, query, pagination, PermissionRead)

