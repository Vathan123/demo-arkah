"""Reference creation and reference response projection."""

from sqlalchemy import insert
from app.models.access import User
from app.models.masters import Customer
from app.models.sales import SalesReference, reference_backups
from app.repositories import sales as repo
from app.schemas.sales import ReferenceRead
from app.services import access_service as access
from app.services.sales_common import validate_master, validation


def new_reference(db, actor, company_id, payload, stage):
    validate_master(db, company_id, Customer, payload.customer_id)
    ids = [payload.sales_executive_id, *payload.backup_executive_id]
    if len(payload.backup_executive_id) != len(set(payload.backup_executive_id)):
        validation("backup_executive_id", "Duplicate backup executives")
    for user_id in set(ids):
        user = db.get(User, user_id)
        if user is None or user.status != "active" or user.role.status != "active":
            validation("sales_executive_id", "Executive is missing or inactive")
        if not access.is_super_admin(user) and company_id not in set(
            db.scalars(access.membership_company_ids(user.id))
        ):
            validation("sales_executive_id", "Executive has no access to the company")
    ref = SalesReference(
        company_id=company_id,
        ref_name=repo.next_number(db, company_id, "RF"),
        customer_id=payload.customer_id,
        sales_executive_id=payload.sales_executive_id,
        is_credit=payload.is_credit,
        mobile_no=payload.mobile_no,
        stage=stage,
        created_by=actor.id,
    )
    db.add(ref)
    db.flush()
    for position, user_id in enumerate(payload.backup_executive_id):
        db.execute(
            insert(reference_backups).values(
                reference_id=ref.id, user_id=user_id, position=position
            )
        )
    return ref


def reference_read(ref):
    return ReferenceRead(
        id=ref.id,
        ref_name=ref.ref_name,
        company_id=ref.company_id,
        customer_id=ref.customer_id,
        customer_name=ref.customer.customer_name,
        sales_executive_id=ref.sales_executive_id,
        sales_executive_name=ref.sales_executive.name,
        backup_executive_id=[u.id for u in ref.backups],
        backup_executive_names=[u.name for u in ref.backups],
        is_credit=ref.is_credit,
        mobile_no=ref.mobile_no,
        status=ref.status,
        stage=ref.stage,
    ).model_dump()
