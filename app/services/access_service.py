from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.access import Role, User, role_superiors
from app.models.company import Company
from app.models.permission import Permission
from app.schemas.access import RoleRead, UserRead


def role_read(role: Role) -> RoleRead:
    return RoleRead(id=role.id, role_name=role.role_name, status=role.status,
                    superior_role_ids=[r.id for r in role.superiors])


def user_read(user: User) -> UserRead:
    return UserRead(id=user.id, company_id=user.company_id, user_id=user.user_id, name=user.name,
                    role=role_read(user.role), permissions=user.permissions, status=user.status,
                    phone_number=user.phone_number, profile_url=user.profile_url)


def commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Record already exists or references are invalid") from None


def require_admin(user: User) -> None:
    if user.role.role_name != "super-admin":
        raise HTTPException(403, "Permission denied")


def ensure_scope(actor: User, company_id: UUID) -> None:
    if actor.role.role_name != "super-admin" and actor.company_id != company_id:
        raise HTTPException(404, "Resource not found")


def get_user(db: Session, actor: User, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    ensure_scope(actor, user.company_id)
    return user


def resolve_permissions(db: Session, ids: list[UUID], actor: User) -> list[Permission]:
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Duplicate permission IDs")
    permissions = list(db.scalars(select(Permission).where(Permission.id.in_(ids), Permission.status == "active")))
    if len(permissions) != len(ids):
        raise HTTPException(422, "One or more permissions do not exist or are inactive")
    if actor.role.role_name != "super-admin":
        available = {p.id for p in actor.permissions if p.status == "active"}
        if not set(ids).issubset(available):
            raise HTTPException(403, "Cannot grant permissions you do not have")
    return permissions


def validate_role(db: Session, role_id: UUID, actor: User) -> Role:
    role = db.get(Role, role_id)
    if role is None or role.status != "active":
        raise HTTPException(422, "Role does not exist or is inactive")
    if role.role_name == "super-admin":
        require_admin(actor)
    return role


def validate_company(db: Session, company_id: UUID, actor: User) -> Company:
    ensure_scope(actor, company_id)
    company = db.get(Company, company_id)
    if company is None or company.status != "active":
        raise HTTPException(422, "Company does not exist or is inactive")
    return company


def set_password(user: User, password: str) -> None:
    try:
        user.password_hash = hash_password(password)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


def replace_superior_roles(db: Session, role: Role, ids: list[UUID]) -> None:
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Duplicate superior role IDs")
    # Serialize hierarchy edits across application instances to prevent concurrent cycles.
    db.execute(text("SELECT pg_advisory_xact_lock(549291022)"))
    selected = list(db.scalars(select(Role).where(Role.id.in_(ids))))
    if len(selected) != len(ids):
        raise HTTPException(422, "Superior role does not exist")
    adjacency: dict[UUID, list[UUID]] = {}
    for child, superior in db.execute(select(role_superiors.c.role_id, role_superiors.c.superior_role_id)):
        adjacency.setdefault(child, []).append(superior)
    pending = list(ids)
    visited: set[UUID] = set()
    while pending:
        current = pending.pop()
        if current == role.id:
            raise HTTPException(422, "Role hierarchy cannot contain a cycle")
        if current not in visited:
            visited.add(current)
            pending.extend(adjacency.get(current, []))
    role.superiors = selected
