from uuid import UUID

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select

from app.api.auth_dependencies import require_permission
from app.api.dependencies import DbSession
from app.models.access import Role, User
from app.schemas.access import (RoleCreate,
                                RolePatch, RoleRead)
from app.services import access_service as service
from app.shared.pagination import ListMeta, ListResponse, Pagination, pagination_meta
from app.shared.responses import ApiResponse

router = APIRouter()


@router.post("/roles", response_model=ApiResponse[RoleRead], status_code=201)
def create_role(payload: RoleCreate, db: DbSession,
                actor: Annotated[User, Depends(require_permission("roles.manage"))]):
    ids = payload.superior_role_ids
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Duplicate superior role IDs")
    roles = list(db.scalars(select(Role).where(Role.id.in_(ids))))
    if len(roles) != len(ids):
        raise HTTPException(422, "Superior role does not exist")
    role = Role(role_name=payload.role_name, status=payload.status, superiors=roles)
    db.add(role)
    service.commit(db)
    return ApiResponse[RoleRead](message="Role created", data=service.role_read(role))


@router.get("/roles", response_model=ListResponse[RoleRead])
def list_roles(pagination: Pagination, db: DbSession,
               actor: Annotated[User, Depends(require_permission("roles.view"))]):
    query = select(Role).order_by(Role.id)
    total = db.scalar(select(func.count()).select_from(Role))
    rows = db.scalars(query.offset(pagination.offset).limit(pagination.page_size))
    return ListResponse[RoleRead](message="Roles retrieved", data=[service.role_read(r) for r in rows],
                                  meta=ListMeta(pagination=pagination_meta(pagination, total)))


@router.get("/roles/{role_id}", response_model=ApiResponse[RoleRead])
def get_role(role_id: UUID, db: DbSession,
             actor: Annotated[User, Depends(require_permission("roles.view"))]):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(404, "Role not found")
    return ApiResponse[RoleRead](message="Role retrieved", data=service.role_read(role))


@router.patch("/roles/{role_id}", response_model=ApiResponse[RoleRead])
def patch_role(role_id: UUID, payload: RolePatch, db: DbSession,
               actor: Annotated[User, Depends(require_permission("roles.manage"))]):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(404, "Role not found")
    if role.role_name == "super-admin":
        raise HTTPException(403, "Super-admin role cannot be modified")
    changes = payload.model_dump(exclude_unset=True)
    if "superior_role_ids" in changes:
        ids = changes.pop("superior_role_ids")
        if ids is None:
            raise HTTPException(422, "superior_role_ids cannot be null")
        service.replace_superior_roles(db, role, ids)
    for key, value in changes.items():
        if value is None:
            raise HTTPException(422, f"{key} cannot be null")
        setattr(role, key, value)
    service.commit(db)
    return ApiResponse[RoleRead](message="Role updated", data=service.role_read(role))

