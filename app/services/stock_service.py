import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.masters import Facility, Item, Supplier
from app.models.stock import (
    Grn,
    GrnItem,
    StockAdjustment,
    StockAdjustmentSequence,
    StockMovement,
    StockRecord,
    Transfer,
    TransferItem,
    TransferSequence,
)
from app.models.access import User
from app.models.company import Company
from app.repositories import stock as repository
from app.schemas.stock import (
    GrnCreate,
    GrnItemDraft,
    GrnPatch,
    StockAdjustmentCreate,
    TransferCreate,
    TransferItemDraft,
    TransferPatch,
)
from app.services.access_service import accessible_companies


def list_records(model, company_id, *filters, order_by=None):
    return repository.list_records(model, company_id, *filters, order_by=order_by)


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Record already exists or references are invalid") from None


def get_record(db: Session, actor: User, model: type[StockRecord], record_id, *, for_update=False):
    company_ids = accessible_companies(actor).with_only_columns(Company.id)
    record = repository.get_record(db, model, record_id, company_ids, for_update=for_update)
    if record is None:
        raise HTTPException(404, "Resource not found")
    return record


def fiscal_year(now: datetime | None = None) -> str:
    local = (now or datetime.now(UTC)).astimezone(ZoneInfo("Asia/Kolkata"))
    start = local.year if local.month >= 4 else local.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"


def _number(db: Session, model, company_id, prefix: str) -> str:
    year = fiscal_year()
    value = repository.next_number(db, model, company_id, year)
    return f"{prefix}-{year}-{value:03d}"


def _json_hash(payload) -> str:
    canonical = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _add_grn_items(grn: Grn, items: list[GrnItemDraft]) -> None:
    grn.items = [
        GrnItem(
            item_id=item.item_id,
            price=item.price,
            qty=item.qty,
            facility_breakdown=(
                [allocation.model_dump(mode="json") for allocation in item.facility_breakdown]
                if item.facility_breakdown is not None else None
            ),
        )
        for item in items
    ]
    grn.no_of_items = len(items)


def _validate_draft_grn_refs(db: Session, company_id, items: list[GrnItemDraft]) -> None:
    item_ids = {line.item_id for line in items if line.item_id is not None}
    facility_ids = {
        allocation.facility_id
        for line in items
        for allocation in (line.facility_breakdown or [])
    }
    _validate_company_refs(db, company_id, item_ids=item_ids, facility_ids=facility_ids)


def _validate_draft_transfer_refs(db: Session, company_id, items: list[TransferItemDraft]) -> None:
    item_ids = {line.item_id for line in items if line.item_id is not None}
    facility_ids = {
        facility_id
        for line in items
        for facility_id in (line.from_facility, line.to_facility)
        if facility_id is not None
    }
    _validate_company_refs(db, company_id, item_ids=item_ids, facility_ids=facility_ids)


def _validate_company_refs(db: Session, company_id, *, supplier_id=None, item_ids=(), facility_ids=()):
    if supplier_id is not None:
        supplier = db.scalar(select(Supplier).where(
            Supplier.id == supplier_id, Supplier.company_id == company_id,
            Supplier.status == "active",
        ))
        if supplier is None:
            raise HTTPException(422, "Supplier does not exist, is inactive, or belongs to another company")
    items = {}
    if item_ids:
        items = {item.id: item for item in db.scalars(select(Item).where(
            Item.id.in_(set(item_ids)), Item.company_id == company_id,
        ))}
        if len(items) != len(set(item_ids)):
            raise HTTPException(422, "One or more items do not belong to this company")
        for item in items.values():
            if item.is_stock_item is not True or item.type_of_supply == "service":
                raise HTTPException(422, f"Item {item.id} is not eligible for stock operations")
    facilities = {}
    if facility_ids:
        facilities = {facility.id: facility for facility in db.scalars(select(Facility).where(
            Facility.id.in_(set(facility_ids)), Facility.company_id == company_id,
            Facility.status == "active",
        ))}
        if len(facilities) != len(set(facility_ids)):
            raise HTTPException(422, "One or more facilities do not exist, are inactive, or belong to another company")
    return items, facilities


def _apply_movements(db: Session, company_id, changes, reference_id, reference_type: str):
    """Lock balances, reject negative stock, then write balances and ledger rows together."""
    keys = {(facility_id, item_id) for facility_id, item_id, _delta in changes}
    balances = repository.lock_inventory(db, company_id, keys)
    running = {key: balances[key].on_hand for key in keys}
    movements = []
    for facility_id, item_id, delta in changes:
        key = (facility_id, item_id)
        before = running[key]
        after = before + delta
        if after < 0:
            raise HTTPException(409, "Insufficient stock at the source facility")
        running[key] = after
        movements.append(StockMovement(
            company_id=company_id,
            facility_id=facility_id,
            item_id=item_id,
            movement_type=reference_type,
            category="IN" if delta > 0 else "OUT",
            qty_delta=delta,
            qty_before=before,
            qty_after=after,
            reference_id=reference_id,
            reference_type=reference_type.lower(),
        ))
    for key, balance in balances.items():
        balance.on_hand = running[key]
    db.add_all(movements)
    return movements


def create_grn(db: Session, company_id, payload: GrnCreate) -> Grn:
    digest = _json_hash(payload)
    existing = db.scalar(select(Grn).where(
        Grn.company_id == company_id, Grn.idempotency == payload.idempotency,
    ))
    if existing is not None:
        if existing.idempotency_hash != digest:
            raise HTTPException(409, "Idempotency key was already used with a different request")
        return existing
    _validate_company_refs(db, company_id, supplier_id=payload.supplier_id)
    _validate_draft_grn_refs(db, company_id, payload.items)
    grn = Grn(
        company_id=company_id,
        supplier_id=payload.supplier_id,
        grn_date=payload.grn_date,
        invoice_value=payload.invoice_value,
        no_of_items=0,
        idempotency=payload.idempotency,
        idempotency_hash=digest,
        notes=payload.notes,
    )
    _add_grn_items(grn, payload.items)
    db.add(grn)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Grn).where(
            Grn.company_id == company_id, Grn.idempotency == payload.idempotency,
        ))
        if existing is not None and existing.idempotency_hash == digest:
            return existing
        raise HTTPException(409, "Idempotency key was already used with a different request") from None
    return grn


def patch_grn(db: Session, grn: Grn, payload: GrnPatch) -> Grn:
    if grn.status != "DRAFT":
        raise HTTPException(409, "Only draft GRNs can be edited")
    changes = payload.model_dump(exclude_unset=True)
    if "supplier_id" in changes:
        _validate_company_refs(db, grn.company_id, supplier_id=changes["supplier_id"])
    items = changes.pop("items", None)
    if items is not None:
        _validate_draft_grn_refs(db, grn.company_id, payload.items or [])
    for field, value in changes.items():
        setattr(grn, field, value)
    if items is not None:
        _add_grn_items(grn, payload.items or [])
    _commit(db)
    return grn


def submit_grn(db: Session, grn: Grn) -> Grn:
    if grn.status != "DRAFT":
        raise HTTPException(409, "Only draft GRNs can be submitted")
    if grn.supplier_id is None or grn.grn_date is None or not grn.items:
        raise HTTPException(422, "A supplier, GRN date, and at least one item are required to submit")
    _validate_company_refs(db, grn.company_id, supplier_id=grn.supplier_id)
    item_ids, facility_ids, changes = set(), set(), []
    for line in grn.items:
        if line.item_id is None or line.qty is None or not line.facility_breakdown:
            raise HTTPException(422, "Each GRN item requires an item, quantity, and facility allocation")
        allocations = line.facility_breakdown
        try:
            parsed = [(UUID(entry["facility_id"]), Decimal(str(entry["qty"]))) for entry in allocations]
        except (KeyError, ValueError, TypeError):
            raise HTTPException(422, "Facility allocations must contain valid facility IDs and quantities") from None
        if any(qty <= 0 for _facility, qty in parsed) or sum((qty for _facility, qty in parsed), Decimal(0)) != line.qty:
            raise HTTPException(422, "Facility allocation quantities must be positive and sum to the GRN item quantity")
        item_ids.add(line.item_id)
        facility_ids.update(facility_id for facility_id, _qty in parsed)
        changes.extend((facility_id, line.item_id, qty) for facility_id, qty in parsed)
    _validate_company_refs(db, grn.company_id, item_ids=item_ids, facility_ids=facility_ids)
    _apply_movements(db, grn.company_id, changes, grn.id, "GRN")
    grn.status = "SUBMITTED"
    _commit(db)
    return grn


def cancel_grn(db: Session, grn: Grn, reason: str) -> Grn:
    if grn.status != "DRAFT":
        raise HTTPException(409, "Submitted GRNs cannot be cancelled")
    grn.status = "CANCELLED"
    grn.cancel_reason = reason
    _commit(db)
    return grn


def _add_transfer_items(transfer: Transfer, items: list[TransferItemDraft]) -> None:
    transfer.items = [TransferItem(**item.model_dump()) for item in items]
    transfer.no_of_items = len(items)


def create_transfer(db: Session, company_id, payload: TransferCreate) -> Transfer:
    transfer = Transfer(
        company_id=company_id,
        transfer_number=_number(db, TransferSequence, company_id, "TRS"),
        no_of_items=0,
        notes=payload.notes,
    )
    _validate_draft_transfer_refs(db, company_id, payload.items)
    _add_transfer_items(transfer, payload.items)
    db.add(transfer)
    _commit(db)
    return transfer


def patch_transfer(db: Session, transfer: Transfer, payload: TransferPatch) -> Transfer:
    if transfer.status != "DRAFT":
        raise HTTPException(409, "Only draft transfers can be edited")
    changes = payload.model_dump(exclude_unset=True)
    items = changes.pop("items", None)
    if items is not None:
        _validate_draft_transfer_refs(db, transfer.company_id, payload.items or [])
    for field, value in changes.items():
        setattr(transfer, field, value)
    if items is not None:
        _add_transfer_items(transfer, payload.items or [])
    _commit(db)
    return transfer


def submit_transfer(db: Session, transfer: Transfer) -> Transfer:
    if transfer.status != "DRAFT":
        raise HTTPException(409, "Only draft transfers can be submitted")
    if not transfer.items:
        raise HTTPException(422, "At least one item is required to submit a transfer")
    item_ids, facility_ids, changes = set(), set(), []
    for line in transfer.items:
        if (line.item_id is None or line.from_facility is None
                or line.to_facility is None or line.qty is None):
            raise HTTPException(422, "Each transfer item requires an item, both facilities, and a quantity")
        if line.from_facility == line.to_facility:
            raise HTTPException(422, "A transfer source and destination must be different facilities")
        item_ids.add(line.item_id)
        facility_ids.update((line.from_facility, line.to_facility))
        changes.extend(((line.from_facility, line.item_id, -line.qty),
                        (line.to_facility, line.item_id, line.qty)))
    _validate_company_refs(db, transfer.company_id, item_ids=item_ids, facility_ids=facility_ids)
    _apply_movements(db, transfer.company_id, changes, transfer.id, "TRANSFER")
    transfer.status = "SUBMITTED"
    _commit(db)
    return transfer


def create_adjustment(db: Session, company_id, payload: StockAdjustmentCreate) -> StockAdjustment:
    _validate_company_refs(
        db, company_id, item_ids={payload.item_id}, facility_ids={payload.facility_id},
    )
    adjustment_id = db.scalar(select(func.gen_random_uuid()))
    movements = _apply_movements(
        db, company_id,
        [(payload.facility_id, payload.item_id, payload.qty_adjusted)],
        adjustment_id,
        "STOCK_ADJUSTMENT",
    )
    movement = movements[0]
    adjustment = StockAdjustment(
        id=adjustment_id,
        company_id=company_id,
        facility_id=payload.facility_id,
        adjustment_number=_number(db, StockAdjustmentSequence, company_id, "ADJ"),
        item_id=payload.item_id,
        qty_adjusted=payload.qty_adjusted,
        qty_before=movement.qty_before,
        qty_after=movement.qty_after,
        reason=payload.reason,
        notes=payload.notes,
    )
    db.add(adjustment)
    _commit(db)
    return adjustment
