"""Shared company and reference visibility checks for sales documents."""

from fastapi import HTTPException
from sqlalchemy import select
from app.models.sales import SalesReference
from app.repositories import sales as repo
from app.services import access_service as access


def get_reference(db, actor, reference_id):
    ref = db.scalar(repo.visible_references(actor).where(SalesReference.id == reference_id))
    if ref is None:
        raise HTTPException(404, "Reference not found")
    access.validate_company(db, ref.company_id, actor)
    return ref


def get_document(db, actor, model, document_id, lock=False):
    query = select(model).where(model.id == document_id)
    if lock:
        query = query.with_for_update()
    record = db.scalar(query)
    if record is None:
        raise HTTPException(404, "Document not found")
    get_reference(db, actor, record.ref_id)
    return record
