from uuid import UUID

from sqlalchemy import Select, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models.masters import CustomerCodeSequence, MasterRecord
from app.shared.status import Status


def list_records[Record: MasterRecord](
    model: type[Record],
    company_id: UUID,
    name: InstrumentedAttribute[str | None],
    status: Status | None,
    search: str | None,
    code: InstrumentedAttribute[str | None] | None = None,
) -> Select[tuple[Record]]:
    query = select(model).where(model.company_id == company_id)
    if status is not None:
        query = query.where(model.status == status)
    if search:
        search = search.strip()
    if search:
        matches = [name.icontains(search, autoescape=True)]
        if code is not None:
            matches.append(code.icontains(search, autoescape=True))
        query = query.where(or_(*matches))
    return query.order_by(name, model.id)


def next_customer_code(db: Session, company_id: UUID) -> str:
    statement = insert(CustomerCodeSequence).values(company_id=company_id, last_value=1)
    statement = statement.on_conflict_do_update(
        index_elements=[CustomerCodeSequence.company_id],
        set_={"last_value": CustomerCodeSequence.last_value + 1},
    ).returning(CustomerCodeSequence.last_value)
    value = db.scalar(statement)
    return f"CUST-{value:03d}"


def find_record[Record: MasterRecord](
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


def distinct_values[Record: MasterRecord](
    db: Session,
    model: type[Record],
    company_id: UUID,
    column: InstrumentedAttribute[str | None],
) -> list[str]:
    """Return sorted distinct non-blank values for a master record column."""
    query = (
        select(column)
        .where(
            model.company_id == company_id,
            column.is_not(None),
            column != "",
        )
        .distinct()
        .order_by(column)
    )
    return [value for value in db.scalars(query) if value is not None]
