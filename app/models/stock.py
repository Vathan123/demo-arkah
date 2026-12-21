from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class StockRecord:
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
    )


class Grn(StockRecord, Base):
    __tablename__ = "grns"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'SUBMITTED', 'CANCELLED')", name="ck_grns_status"),
        UniqueConstraint("company_id", "idempotency", name="uq_grns_company_idempotency"),
        Index("ix_grns_company_date", "company_id", "grn_date"),
    )

    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    supplier_id: Mapped[UUID | None] = mapped_column(ForeignKey("suppliers.id"))
    grn_date: Mapped[date | None] = mapped_column(Date)
    invoice_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    no_of_items: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(12), default="DRAFT", server_default="DRAFT")
    idempotency: Mapped[str] = mapped_column(String(255))
    idempotency_hash: Mapped[str] = mapped_column(String(64))
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    items: Mapped[list["GrnItem"]] = relationship(
        back_populates="grn", cascade="all, delete-orphan", order_by="GrnItem.id",
    )


class GrnItem(StockRecord, Base):
    __tablename__ = "grn_items"
    __table_args__ = (
        CheckConstraint("qty IS NULL OR qty > 0", name="ck_grn_items_positive_qty"),
        CheckConstraint("price IS NULL OR price >= 0", name="ck_grn_items_nonnegative_price"),
    )

    grn_id: Mapped[UUID] = mapped_column(ForeignKey("grns.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[UUID | None] = mapped_column(ForeignKey("items.id"))
    price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    facility_breakdown: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    grn: Mapped[Grn] = relationship(back_populates="items")


class Inventory(StockRecord, Base):
    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("company_id", "facility_id", "item_id", name="uq_inventory_company_facility_item"),
        CheckConstraint("on_hand >= 0", name="ck_inventory_nonnegative_on_hand"),
        Index("ix_inventory_company_item", "company_id", "item_id"),
    )

    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    facility_id: Mapped[UUID] = mapped_column(ForeignKey("facilities.id"))
    item_id: Mapped[UUID] = mapped_column(ForeignKey("items.id"))
    on_hand: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0"), server_default="0")


class StockMovement(Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint("category IN ('IN', 'OUT')", name="ck_stock_movements_category"),
        CheckConstraint("qty_delta <> 0", name="ck_stock_movements_nonzero_delta"),
        CheckConstraint(
            "(category = 'IN' AND qty_delta > 0) OR (category = 'OUT' AND qty_delta < 0)",
            name="ck_stock_movements_category_sign",
        ),
        CheckConstraint("qty_after = qty_before + qty_delta", name="ck_stock_movements_balance_math"),
        CheckConstraint("qty_before >= 0 AND qty_after >= 0", name="ck_stock_movements_nonnegative_balance"),
        Index("ix_stock_movements_company_created", "company_id", "created_at"),
        Index("ix_stock_movements_company_item_facility", "company_id", "item_id", "facility_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    facility_id: Mapped[UUID] = mapped_column(ForeignKey("facilities.id"))
    item_id: Mapped[UUID] = mapped_column(ForeignKey("items.id"))
    movement_type: Mapped[str] = mapped_column(String(32))
    category: Mapped[str] = mapped_column(String(3))
    qty_delta: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    qty_before: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    qty_after: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    reference_id: Mapped[UUID | None]
    reference_type: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StockAdjustment(StockRecord, Base):
    __tablename__ = "stock_adjustments"
    __table_args__ = (
        UniqueConstraint("company_id", "adjustment_number", name="uq_stock_adjustments_company_number"),
        CheckConstraint("qty_adjusted <> 0", name="ck_stock_adjustments_nonzero_delta"),
        CheckConstraint("qty_before >= 0 AND qty_after >= 0", name="ck_stock_adjustments_nonnegative_balance"),
        CheckConstraint("qty_after = qty_before + qty_adjusted", name="ck_stock_adjustments_balance_math"),
        Index("ix_stock_adjustments_company_created", "company_id", "created_at"),
    )

    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    facility_id: Mapped[UUID] = mapped_column(ForeignKey("facilities.id"))
    adjustment_number: Mapped[str] = mapped_column(String(32))
    item_id: Mapped[UUID] = mapped_column(ForeignKey("items.id"))
    qty_adjusted: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    qty_before: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    qty_after: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    reason: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)


class Transfer(StockRecord, Base):
    __tablename__ = "transfers"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT', 'SUBMITTED')", name="ck_transfers_status"),
        UniqueConstraint("company_id", "transfer_number", name="uq_transfers_company_number"),
        Index("ix_transfers_company_created", "company_id", "created_at"),
    )

    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    transfer_number: Mapped[str] = mapped_column(String(32))
    no_of_items: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(12), default="DRAFT", server_default="DRAFT")
    notes: Mapped[str | None] = mapped_column(Text)
    items: Mapped[list["TransferItem"]] = relationship(
        back_populates="transfer", cascade="all, delete-orphan", order_by="TransferItem.id",
    )


class TransferItem(StockRecord, Base):
    __tablename__ = "transfer_items"
    __table_args__ = (
        UniqueConstraint(
            "transfer_id", "item_id", "from_facility", "to_facility",
            name="uq_transfer_items_transfer_item_facilities",
        ),
        CheckConstraint("qty IS NULL OR qty > 0", name="ck_transfer_items_positive_qty"),
        CheckConstraint(
            "from_facility IS NULL OR to_facility IS NULL OR from_facility <> to_facility",
            name="ck_transfer_items_distinct_facilities",
        ),
    )

    transfer_id: Mapped[UUID] = mapped_column(ForeignKey("transfers.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[UUID | None] = mapped_column(ForeignKey("items.id"))
    from_facility: Mapped[UUID | None] = mapped_column(ForeignKey("facilities.id"))
    to_facility: Mapped[UUID | None] = mapped_column(ForeignKey("facilities.id"))
    qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    transfer: Mapped[Transfer] = relationship(back_populates="items")


class StockAdjustmentSequence(Base):
    __tablename__ = "stock_adjustment_sequences"
    __table_args__ = (UniqueConstraint("company_id", "financial_year", name="uq_stock_adjustment_seq_company_fy"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    financial_year: Mapped[str] = mapped_column(String(5))
    last_value: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")


class TransferSequence(Base):
    __tablename__ = "transfer_sequences"
    __table_args__ = (UniqueConstraint("company_id", "financial_year", name="uq_transfer_seq_company_fy"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    financial_year: Mapped[str] = mapped_column(String(5))
    last_value: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
