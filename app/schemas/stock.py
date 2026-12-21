from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


PositiveQuantity = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)]


def reject_zero_quantity(value: Decimal) -> Decimal:
    if value == 0:
        raise ValueError("Quantity change must not be zero")
    return value


NonZeroQuantity = Annotated[
    Decimal,
    Field(max_digits=14, decimal_places=3),
    AfterValidator(reject_zero_quantity),
]
Price = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
InvoiceValue = Annotated[Decimal, Field(max_digits=14, decimal_places=2)]
GrnStatus = Literal["DRAFT", "SUBMITTED", "CANCELLED"]
TransferStatus = Literal["DRAFT", "SUBMITTED"]


class StockInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class FacilityAllocation(StockInput):
    facility_id: UUID
    qty: PositiveQuantity


class GrnItemDraft(StockInput):
    item_id: UUID | None = None
    price: Price | None = None
    qty: PositiveQuantity | None = None
    facility_breakdown: list[FacilityAllocation] | None = None


class GrnCreate(StockInput):
    idempotency: Annotated[str, Field(min_length=1, max_length=255)]
    supplier_id: UUID | None = None
    grn_date: date | None = None
    invoice_value: InvoiceValue | None = None
    notes: str | None = None
    items: list[GrnItemDraft] = Field(default_factory=list)


class GrnPatch(StockInput):
    supplier_id: UUID | None = None
    grn_date: date | None = None
    invoice_value: InvoiceValue | None = None
    notes: str | None = None
    items: list[GrnItemDraft] | None = None


class GrnCancel(StockInput):
    reason: Annotated[str, Field(min_length=1, max_length=2000)]


class GrnItemRead(StockRead):
    grn_id: UUID
    item_id: UUID | None
    price: Decimal | None
    qty: Decimal | None
    facility_breakdown: list[dict] | None


class GrnRead(StockRead):
    company_id: UUID
    supplier_id: UUID | None
    grn_date: date | None
    invoice_value: Decimal | None
    no_of_items: int
    status: GrnStatus
    idempotency: str
    cancel_reason: str | None
    notes: str | None
    items: list[GrnItemRead]


class InventoryFacilityBalance(BaseModel):
    facility_id: UUID
    facility_name: str | None
    on_hand: Decimal


class InventoryRead(BaseModel):
    item_id: UUID
    item_name: str | None
    sku_code: str | None
    total_on_hand: Decimal
    facilities: list[InventoryFacilityBalance]


class StockMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    facility_id: UUID
    item_id: UUID
    movement_type: str
    category: Literal["IN", "OUT"]
    qty_delta: Decimal
    qty_before: Decimal
    qty_after: Decimal
    reference_id: UUID | None
    reference_type: str | None
    created_at: datetime


class StockAdjustmentCreate(StockInput):
    facility_id: UUID
    item_id: UUID
    qty_adjusted: NonZeroQuantity
    reason: Annotated[str, Field(min_length=1, max_length=200)]
    notes: str | None = None


class StockAdjustmentRead(StockRead):
    company_id: UUID
    facility_id: UUID
    adjustment_number: str
    item_id: UUID
    qty_adjusted: Decimal
    qty_before: Decimal
    qty_after: Decimal
    reason: str
    notes: str | None


class TransferItemDraft(StockInput):
    item_id: UUID | None = None
    from_facility: UUID | None = None
    to_facility: UUID | None = None
    qty: PositiveQuantity | None = None


class TransferCreate(StockInput):
    notes: str | None = None
    items: list[TransferItemDraft] = Field(default_factory=list)


class TransferPatch(StockInput):
    notes: str | None = None
    items: list[TransferItemDraft] | None = None


class TransferItemRead(StockRead):
    transfer_id: UUID
    item_id: UUID | None
    from_facility: UUID | None
    to_facility: UUID | None
    qty: Decimal | None


class TransferRead(StockRead):
    company_id: UUID
    transfer_number: str
    no_of_items: int
    status: TransferStatus
    notes: str | None
    items: list[TransferItemRead]
