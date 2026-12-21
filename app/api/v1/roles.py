from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.api.v1.list_helpers import page
from app.models.access import Role, role_default_permissions
from app.models.permission import Permission
from app.schemas.access import RoleCreate, RoleListRead, RolePatch, RoleRead
from app.services import access_service as service
from app.schemas.permission import PermissionRead
from app.shared.pagination import ListMeta, ListResponse, Pagination, pagination_meta
from app.shared.responses import ApiResponse

router = APIRouter()


@router.post("/roles", response_model=ApiResponse[RoleRead], status_code=201)
def create_role(payload: RoleCreate, db: DbSession, actor: CurrentUser, company_id: UUID):
    service.validate_company(db, company_id, actor)
    check_permission(actor, "roles.manage")
    if payload.role_name == "super-admin":
        raise HTTPException(409, "Role name is reserved")
    roles = service.resolve_superior_roles(db, company_id, payload.superior_role_ids)
    defaults = service.resolve_permissions(db, payload.permission_ids, actor)
    role = Role(company_id=company_id, role_name=payload.role_name, status=payload.status, superiors=roles,
                default_permissions=defaults)
    db.add(role)
    service.commit(db)
    return ApiResponse[RoleRead](message="Role created", data=service.role_read(role))


@router.get("/roles", response_model=ListResponse[RoleListRead])
def list_roles(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID):
    service.validate_company(db, company_id, actor)
    check_permission(actor, "roles.view")
    scope = (Role.company_id == company_id) | Role.company_id.is_(None)
    query = select(Role).where(scope).options(
        selectinload(Role.default_permissions), selectinload(Role.superiors)
    ).order_by(Role.id)
    total = db.scalar(select(func.count()).select_from(Role).where(scope))
    roles = db.scalars(query.offset(pagination.offset).limit(pagination.page_size)).all()
    data = [
        RoleListRead(
            **service.role_read(role).model_dump(),
            default_permissions=sorted(role.default_permissions, key=lambda permission: permission.code),
        )
        for role in roles
    ]
    return ListResponse[RoleListRead](message="Roles retrieved", data=data,
                                      meta=ListMeta(pagination=pagination_meta(pagination, total)))


@router.get("/roles/{role_id}", response_model=ApiResponse[RoleRead])
def get_role(role_id: UUID, db: DbSession, actor: CurrentUser):
    role = service.get_role(db, actor, role_id)
    check_permission(actor, "roles.view")
    return ApiResponse[RoleRead](message="Role retrieved", data=service.role_read(role))


@router.get("/roles/{role_id}/default-permissions", response_model=ListResponse[PermissionRead])
def get_role_default_permissions(role_id: UUID, pagination: Pagination, db: DbSession, actor: CurrentUser):
    service.get_role(db, actor, role_id)
    check_permission(actor, "roles.view")
    query = select(Permission).join(
        role_default_permissions, role_default_permissions.c.permission_id == Permission.id
    ).where(role_default_permissions.c.role_id == role_id)
    return page(db, query.order_by(Permission.code, Permission.id), pagination, PermissionRead)


@router.patch("/roles/{role_id}", response_model=ApiResponse[RoleRead])
def patch_role(role_id: UUID, payload: RolePatch, db: DbSession, actor: CurrentUser):
    role = service.get_role(db, actor, role_id)
    check_permission(actor, "roles.manage")
    if role.role_name == "super-admin":
        raise HTTPException(403, "Super-admin role cannot be modified")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("role_name") == "super-admin":
        raise HTTPException(409, "Role name is reserved")
    if changes.get("status") is not None and changes["status"] != role.status:
        service.validate_role_status_change(db, actor, role)
    if "permission_ids" in changes:
        permission_ids = changes.pop("permission_ids")
        if permission_ids is None:
            raise HTTPException(422, "permission_ids cannot be null")
        role.default_permissions = service.resolve_permissions(db, permission_ids, actor)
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

