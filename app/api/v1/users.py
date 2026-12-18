from uuid import UUID

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, select

from app.api.auth_dependencies import CurrentUser, require_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.access import User
from app.models.company import Company
from app.models.permission import Permission
from app.integrations.supabase_storage import delete_profile_image, upload_profile_image
from app.schemas.access import (UserCreate, UserPatch, UserRead)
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
        raise HTTPException(422, "Company and acting user are determined by the session")


@router.post("/users", response_model=ApiResponse[UserRead], status_code=201)
def create_user(payload: UserCreate, db: DbSession,
                actor: Annotated[User, Depends(require_permission("users.manage"))]):
    service.validate_company(db, actor.company_id, actor)
    role = service.validate_role(db, payload.role_id, actor)
    permissions = service.resolve_permissions(db, payload.permission_ids, actor)
    user = User(company_id=actor.company_id, user_id=payload.user_id, name=payload.name,
                role=role, permissions=permissions, status=payload.status,
                phone_number=payload.phone_number, profile_url=payload.profile_url, token_version=0)
    service.set_password(user, payload.password)
    db.add(user)
    service.commit(db)
    return ApiResponse[UserRead](message="User created", data=service.user_read(user))


@router.post("/users/with-profile", response_model=ApiResponse[UserRead], status_code=201)
def create_user_with_profile(
    db: DbSession,
    actor: Annotated[User, Depends(require_permission("users.manage"))],
    user_id: Annotated[str, Form()],
    name: Annotated[str, Form()],
    password: Annotated[str, Form()],
    role_id: Annotated[UUID, Form()],
    permission_ids: Annotated[list[UUID] | None, Form()] = None,
    status: Annotated[Status, Form()] = "active",
    phone_number: Annotated[str | None, Form()] = None,
    image: Annotated[UploadFile | None, File()] = None,
    _scope: None = Depends(reject_client_scope),
):
    try:
        payload = UserCreate(user_id=user_id, name=name,
                             password=password, role_id=role_id, permission_ids=permission_ids or [],
                             status=status, phone_number=phone_number)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from None
    service.validate_company(db, actor.company_id, actor)
    role = service.validate_role(db, payload.role_id, actor)
    permissions = service.resolve_permissions(db, payload.permission_ids, actor)
    user = User(company_id=actor.company_id, user_id=payload.user_id, name=payload.name,
                role=role, permissions=permissions, status=payload.status,
                phone_number=payload.phone_number, token_version=0)
    service.set_password(user, payload.password)
    db.add(user)
    object_path = None
    try:
        # Validate database constraints before making an external upload.
        db.flush()
        if image is not None:
            user.profile_url, object_path = upload_profile_image(image, actor.company_id)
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
    return ApiResponse[UserRead](message="User created", data=service.user_read(user))


@router.get("/users", response_model=ListResponse[UserRead])
def list_users(pagination: Pagination, db: DbSession,
               actor: Annotated[User, Depends(require_permission("users.view"))],
               status: Status | None = None, role_id: UUID | None = None):
    query = select(User)
    if actor.role.role_name != "super-admin":
        query = query.where(User.company_id == actor.company_id)
    if status is not None:
        query = query.where(User.status == status)
    if role_id is not None:
        query = query.where(User.role_id == role_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    users = db.scalars(query.order_by(User.id).offset(pagination.offset).limit(pagination.page_size))
    return ListResponse[UserRead](message="Users retrieved", data=[service.user_read(u) for u in users],
                                  meta=ListMeta(pagination=pagination_meta(pagination, total)))


@router.get("/users/{user_id}", response_model=ApiResponse[UserRead])
def get_user(user_id: UUID, db: DbSession,
             actor: Annotated[User, Depends(require_permission("users.view"))]):
    user = service.get_user(db, actor, user_id)
    return ApiResponse[UserRead](message="User retrieved", data=service.user_read(user))


@router.patch("/users/{user_id}", response_model=ApiResponse[UserRead])
def patch_user(user_id: UUID, payload: UserPatch, db: DbSession,
               actor: Annotated[User, Depends(require_permission("users.manage"))]):
    user = service.get_user(db, actor, user_id)
    if user.role.role_name == "super-admin":
        service.require_admin(actor)
    data = payload.model_dump(exclude_unset=True)
    if any(value is None for value in data.values()):
        raise HTTPException(422, "Fields cannot be null")
    if "role_id" in data:
        user.role = service.validate_role(db, data.pop("role_id"), actor)
    if "permission_ids" in data:
        user.permissions = service.resolve_permissions(db, data.pop("permission_ids"), actor)
    for key, value in data.items():
        setattr(user, key, value)
    service.commit(db)
    return ApiResponse[UserRead](message="User updated", data=service.user_read(user))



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

