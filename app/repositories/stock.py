from uuid import UUID

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.stock import Inventory, StockRecord


def get_record[Record: StockRecord](
    db: Session,
    model: type[Record],
    record_id: UUID,
    company_ids: Select[tuple[UUID]],
    *,
    for_update: bool = False,
) -> Record | None:
    query = select(model).where(model.id == record_id, model.company_id.in_(company_ids))
    if for_update:
        query = query.with_for_update()
    return db.scalar(query)


def list_records[Record: StockRecord](
    model: type[Record],
    company_id: UUID,
    *filters,
    order_by=None,
) -> Select[tuple[Record]]:
    query = select(model).where(model.company_id == company_id, *filters)
    return query.order_by(*(order_by or (model.created_at.desc(), model.id)))


def lock_inventory(
    db: Session,
    company_id: UUID,
    keys: set[tuple[UUID, UUID]],
) -> dict[tuple[UUID, UUID], Inventory]:
    """Create missing balance rows, then lock each requested item/facility balance."""
    ordered = sorted(keys, key=lambda key: (str(key[0]), str(key[1])))
    if not ordered:
        return {}
    inserts = [
        {"company_id": company_id, "facility_id": facility_id, "item_id": item_id}
        for facility_id, item_id in ordered
    ]
    statement = insert(Inventory).values(inserts).on_conflict_do_nothing(
        index_elements=[Inventory.company_id, Inventory.facility_id, Inventory.item_id],
    )
    db.execute(statement)
    key_filters = [
        and_(Inventory.facility_id == facility_id, Inventory.item_id == item_id)
        for facility_id, item_id in ordered
    ]
    rows = db.scalars(
        select(Inventory)
        .where(Inventory.company_id == company_id, or_(*key_filters))
        .order_by(Inventory.facility_id, Inventory.item_id)
        .with_for_update()
    )
    return {(row.facility_id, row.item_id): row for row in rows}


def next_number(db: Session, model, company_id: UUID, fiscal_year: str) -> int:
    statement = insert(model).values(
        company_id=company_id, financial_year=fiscal_year, last_value=1,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[model.company_id, model.financial_year],
        set_={"last_value": model.last_value + 1},
    ).returning(model.last_value)
    return db.scalar(statement)
