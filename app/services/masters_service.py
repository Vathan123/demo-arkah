from uuid import UUID

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models.access import User
from app.models.company import Company
from app.models.masters import Customer, MasterRecord
from app.repositories import masters
from app.schemas.masters import MasterInput
from app.services.access_service import accessible_companies, commit


def get_record[Record: MasterRecord](
    db: Session,
    actor: User,
    model: type[Record],
    record_id: UUID,
    *,
    for_update: bool = False,
) -> Record:
    company_ids = accessible_companies(actor).with_only_columns(Company.id)
    record = masters.find_record(db, model, record_id, company_ids, for_update=for_update)
    if record is None:
        raise HTTPException(404, "Resource not found")
    return record


def create_record[Record: MasterRecord](
    db: Session, model: type[Record], company_id: UUID, payload: MasterInput,
) -> Record:
    record = model(company_id=company_id, **payload.model_dump())
    db.add(record)
    commit(db)
    return record


def create_customer(db: Session, company_id: UUID, payload: MasterInput) -> Customer:
    customer_code = masters.next_customer_code(db, company_id)
    record = Customer(company_id=company_id, customer_code=customer_code, **payload.model_dump())
    db.add(record)
    commit(db)
    return record


def update_record(
    db: Session,
    record: MasterRecord,
    payload: MasterInput,
    full_schema: type[MasterInput],
    *,
    converted_type: str | None = None,
) -> None:
    changes = payload.model_dump(exclude_unset=True)
    if converted_type is not None:
        changes["type"] = converted_type

    # Validate the full post-update record before assigning any values to the database row.
    values = {field: getattr(record, field) for field in full_schema.model_fields}
    values.update(changes)
    try:
        validated = full_schema.model_validate(values)
    except ValidationError as exc:
        raise RequestValidationError([
            {**error, "loc": ("body", *error["loc"])}
            for error in exc.errors(include_url=False, include_input=False)
        ]) from None
    normalized_values = validated.model_dump()
    for field in changes:
        setattr(record, field, normalized_values[field])
    commit(db)


def get_form_options[Record: MasterRecord](
    db: Session,
    model: type[Record],
    company_id: UUID,
    fields: dict[str, InstrumentedAttribute[str | None]],
) -> dict[str, list[str]]:
    """Collect distinct non-blank option lists for the requested model fields."""
    return {
        key: masters.distinct_values(db, model, company_id, column)
        for key, column in fields.items()
    }
