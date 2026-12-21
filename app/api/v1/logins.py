from datetime import UTC, timedelta
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import and_, func, or_, select

from app.api.auth_dependencies import CurrentUser, check_permission
from app.api.dependencies import DbSession
from app.models.access import LoginEvent, UserCompanyMembership
from app.schemas.access import LoginEventRead
from app.services.access_service import validate_company
from app.shared.pagination import ListMeta, ListResponse, Pagination, pagination_meta

router = APIRouter()


def login_company_scope(company_id: UUID):
    membership = UserCompanyMembership
    active_member = select(membership.id).where(
        membership.user_id == LoginEvent.user_id, membership.company_id == company_id,
        membership.status == "active",
    ).exists()
    return or_(LoginEvent.company_id == company_id,
               and_(LoginEvent.company_id.is_(None), active_member))


@router.get("/logins", response_model=ListResponse[LoginEventRead])
def list_logins(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID):
    validate_company(db, company_id, actor)
    check_permission(actor, "logins.view")
    scope = login_company_scope(company_id)
    query = select(LoginEvent).where(scope)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    events = db.scalars(query.order_by(LoginEvent.login_at.desc(), LoginEvent.id.desc()).offset(pagination.offset)
                        .limit(pagination.page_size)).all()
    items = []
    for event in events:
        start = event.login_at.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        count = db.scalar(select(func.count()).select_from(LoginEvent).where(
            LoginEvent.user_id == event.user_id, scope,
            LoginEvent.login_at >= start, LoginEvent.login_at < start + timedelta(days=1)))
        items.append(LoginEventRead(id=event.id, user_id=event.user_id, company_id=event.company_id,
                                    login_at=event.login_at, daily_login_count=count))
    return ListResponse[LoginEventRead](message="Logins retrieved", data=items,
                                        meta=ListMeta(pagination=pagination_meta(pagination, total)))


@router.get("/logins/first", response_model=ListResponse[dict])
def first_logins(pagination: Pagination, db: DbSession, actor: CurrentUser, company_id: UUID):
    validate_company(db, company_id, actor)
    check_permission(actor, "logins.view")
    query = select(LoginEvent.user_id, func.min(LoginEvent.login_at).label("first_login_at")).where(
        login_company_scope(company_id),
    ).group_by(LoginEvent.user_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(LoginEvent.user_id)
                      .offset(pagination.offset).limit(pagination.page_size)).all()
    data = [{"user_id": row.user_id, "company_id": company_id,
             "first_login_at": row.first_login_at} for row in rows]
    return ListResponse[dict](message="First logins retrieved", data=data,
                              meta=ListMeta(pagination=pagination_meta(pagination, total)))

