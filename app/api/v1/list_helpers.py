from sqlalchemy import func, select

from app.shared.pagination import ListMeta, ListResponse, pagination_meta


def page(db, query, pagination, model):
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = list(db.scalars(query.offset(pagination.offset).limit(pagination.page_size)))
    return ListResponse[model](message="Resources retrieved successfully", data=items,
                               meta=ListMeta(pagination=pagination_meta(pagination, total)))

