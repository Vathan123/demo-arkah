from datetime import UTC, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.api.auth_dependencies import require_permission
from app.api.dependencies import DbSession
from app.models.access import LoginEvent, User
from app.schemas.access import (LoginEventRead)
from app.shared.pagination import ListMeta, ListResponse, Pagination, pagination_meta

router = APIRouter()


@router.get("/logins", response_model=ListResponse[LoginEventRead])
def list_logins(pagination: Pagination, db: DbSession,
                actor: Annotated[User, Depends(require_permission("logins.view"))]):
    query = select(LoginEvent)
    if actor.role.role_name != "super-admin":
        query = query.where(LoginEvent.company_id == actor.company_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    events = db.scalars(query.order_by(LoginEvent.id.desc()).offset(pagination.offset)
                        .limit(pagination.page_size)).all()
    items = []
    for event in events:
        start = event.login_at.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        count = db.scalar(select(func.count()).select_from(LoginEvent).where(
            LoginEvent.user_id == event.user_id, LoginEvent.company_id == event.company_id,
            LoginEvent.login_at >= start, LoginEvent.login_at < start + timedelta(days=1)))
        items.append(LoginEventRead(id=event.id, user_id=event.user_id, company_id=event.company_id,
                                    login_at=event.login_at, daily_login_count=count))
    return ListResponse[LoginEventRead](message="Logins retrieved", data=items,
                                        meta=ListMeta(pagination=pagination_meta(pagination, total)))


@router.get("/logins/first", response_model=ListResponse[dict])
def first_logins(pagination: Pagination, db: DbSession,
                 actor: Annotated[User, Depends(require_permission("logins.view"))]):
    query = select(LoginEvent.user_id, LoginEvent.company_id,
                   func.min(LoginEvent.login_at).label("first_login_at"))
    if actor.role.role_name != "super-admin":
        query = query.where(LoginEvent.company_id == actor.company_id)
    query = query.group_by(LoginEvent.company_id, LoginEvent.user_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(LoginEvent.company_id, LoginEvent.user_id)
                      .offset(pagination.offset).limit(pagination.page_size)).all()
    data = [{"user_id": row.user_id, "company_id": row.company_id,
             "first_login_at": row.first_login_at} for row in rows]
    return ListResponse[dict](message="First logins retrieved", data=data,
                              meta=ListMeta(pagination=pagination_meta(pagination, total)))

