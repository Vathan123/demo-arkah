from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.access import Role, User, UserCompanyMembership, role_superiors
from app.models.company import Company
from app.models.permission import Permission
from app.schemas.access import CompanyAccessRead, RoleRead, UserCreate, UserRead
from app.shared.status import Status


def role_read(role: Role) -> RoleRead:
    return RoleRead(id=role.id, company_id=role.company_id, role_name=role.role_name, status=role.status,
                    superior_role_ids=[r.id for r in role.superiors])


def user_read(user: User, companies: list[Company]) -> UserRead:
    return UserRead(id=user.id, company_id=companies[0].id if companies else None,
                    companies=[CompanyAccessRead.model_validate(company) for company in companies],
                    user_id=user.user_id, name=user.name,
                    role=role_read(user.role), permissions=user.permissions, status=user.status,
                    phone_number=user.phone_number, profile_url=user.profile_url)


def commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Record already exists or references are invalid") from None


def is_super_admin(user: User) -> bool:
    return user.role.role_name == "super-admin" and user.role.status == "active"


def require_admin(user: User) -> None:
    if not is_super_admin(user):
        raise HTTPException(403, "Permission denied")


def membership_company_ids(user_id: UUID):
    membership = UserCompanyMembership
    return select(membership.company_id).where(
        membership.user_id == user_id, membership.status == "active",
    )


def accessible_companies(actor: User):
    query = select(Company).where(Company.status == "active")
    if not is_super_admin(actor):
        query = query.where(Company.id.in_(membership_company_ids(actor.id)))
    return query


def visible_user_companies(db: Session, actor: User, user: User) -> list[Company]:
    query = accessible_companies(actor).where(Company.id.in_(membership_company_ids(user.id)))
    return list(db.scalars(query.order_by(Company.company_name, Company.id)))


def get_user(db: Session, actor: User, user_id: UUID, *, lock: bool = False) -> tuple[User, list[Company]]:
    user = db.get(User, user_id, with_for_update=lock)
    if user is None:
        raise HTTPException(404, "User not found")
    companies = visible_user_companies(db, actor, user)
    if not companies and not is_super_admin(actor):
        raise HTTPException(404, "User not found")
    return user, companies


def update_membership(db: Session, user_id: UUID, company_id: UUID, status: Status):
    # The unique pair makes retries safe and serializes competing changes to the same membership.
    membership = UserCompanyMembership
    statement = insert(membership).values(user_id=user_id, company_id=company_id, status=status)
    return db.scalars(statement.on_conflict_do_update(
        index_elements=[membership.user_id, membership.company_id],
        set_={"status": statement.excluded.status, "updated_at": func.now()},
    ).returning(membership)).one()


def resolve_active_companies(db: Session, ids: list[UUID]) -> list[Company]:
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Duplicate company IDs")
    companies = list(db.scalars(select(Company).where(
        Company.id.in_(ids), Company.status == "active",
    ).order_by(Company.company_name, Company.id)))
    if len(companies) != len(ids):
        raise HTTPException(422, "One or more companies do not exist or are inactive")
    return companies


def replace_user_companies(db: Session, user_id: UUID, ids: list[UUID]) -> None:
    requested = {company.id for company in resolve_active_companies(db, ids)}
    current = set(db.scalars(membership_company_ids(user_id)))
    removed = current - requested
    if removed:
        db.execute(update(UserCompanyMembership).where(
            UserCompanyMembership.user_id == user_id,
            UserCompanyMembership.company_id.in_(removed),
        ).values(status="inactive", updated_at=func.now()))
    for company_id in sorted(requested - current):
        update_membership(db, user_id, company_id, "active")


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
    company = db.scalar(accessible_companies(actor).where(Company.id == company_id))
    if company is None:
        raise HTTPException(404, "Company not found")
    return company


def get_role(db: Session, actor: User, role_id: UUID) -> Role:
    visible_company_ids = accessible_companies(actor).with_only_columns(Company.id)
    role = db.scalar(select(Role).where(
        Role.id == role_id, Role.company_id.is_(None) | Role.company_id.in_(visible_company_ids),
    ))
    if role is None:
        raise HTTPException(404, "Role not found")
    return role


def validate_role_status_change(db: Session, actor: User, role: Role) -> None:
    if is_super_admin(actor):
        return
    membership = UserCompanyMembership
    cross_company_users = select(User.id).join(membership, membership.user_id == User.id).join(
        Company, Company.id == membership.company_id,
    ).where(
        User.role_id == role.id, membership.company_id != role.company_id,
        membership.status == "active", Company.status == "active",
    ).exists()
    if db.scalar(select(cross_company_users)):
        require_admin(actor)


def set_password(user: User, password: str) -> None:
    try:
        user.password_hash = hash_password(password)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


def new_user(db: Session, actor: User, company: Company, payload: UserCreate) -> tuple[User, list[Company]]:
    companies = [company]
    if payload.company_ids is not None:
        if company.id not in payload.company_ids:
            raise HTTPException(422, "company_ids must include the selected company")
        if any(company_id != company.id for company_id in payload.company_ids):
            require_admin(actor)
        selected = resolve_active_companies(db, payload.company_ids)
        companies.extend(other for other in selected if other.id != company.id)

    role = validate_role(db, payload.role_id, actor)
    if role.company_id is not None and role.company_id != company.id:
        raise HTTPException(422, "Role does not belong to the selected company")
    permissions = resolve_permissions(db, payload.permission_ids, actor)
    user = User(user_id=payload.user_id, name=payload.name,
                role=role, permissions=permissions, status=payload.status,
                phone_number=payload.phone_number, profile_url=payload.profile_url)
    set_password(user, payload.password)
    db.add(user)
    try:
        db.flush()
        for selected_company in companies:
            update_membership(db, user.id, selected_company.id, "active")
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Record already exists or references are invalid") from None
    return user, companies


def update_user(db: Session, actor: User, user: User, changes: dict) -> None:
    profile_fields = {"name", "phone_number", "profile_url"}
    if any(value is None and field not in {"phone_number", "profile_url"} for field, value in changes.items()):
        raise HTTPException(422, "Only phone_number and profile_url can be null")
    account_fields = {"user_id", "role_id", "company_ids", "permission_ids", "status"}
    if is_super_admin(user) or account_fields.intersection(changes):
        require_admin(actor)
    if not is_super_admin(actor) and profile_fields.intersection(changes):
        outside_scope = db.scalar(membership_company_ids(user.id).where(
            UserCompanyMembership.company_id.not_in(membership_company_ids(actor.id)),
        ).limit(1))
        if outside_scope is not None:
            raise HTTPException(403, "Permission denied")
    if "company_ids" in changes:
        replace_user_companies(db, user.id, changes.pop("company_ids"))
    if "role_id" in changes:
        role = validate_role(db, changes.pop("role_id"), actor)
        if role.company_id is not None and db.scalar(
            select(Company.id).where(
                Company.id == role.company_id, Company.status == "active",
                Company.id.in_(membership_company_ids(user.id)),
            ),
        ) is None:
            raise HTTPException(422, "User must have active access to the role's company")
        user.role = role
    if "permission_ids" in changes:
        user.permissions = resolve_permissions(db, changes.pop("permission_ids"), actor)
    for key, value in changes.items():
        setattr(user, key, value)


def resolve_superior_roles(db: Session, company_id: UUID | None, ids: list[UUID]) -> list[Role]:
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Duplicate superior role IDs")
    selected = list(db.scalars(select(Role).where(
        Role.id.in_(ids), (Role.company_id == company_id) | Role.company_id.is_(None),
    )))
    if len(selected) != len(ids):
        raise HTTPException(422, "Superior role must belong to the same company or be the built-in role")
    return selected


def replace_superior_roles(db: Session, role: Role, ids: list[UUID]) -> None:
    # Serialize hierarchy edits across application instances to prevent concurrent cycles.
    db.execute(text("SELECT pg_advisory_xact_lock(549291022)"))
    selected = resolve_superior_roles(db, role.company_id, ids)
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
