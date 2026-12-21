"""Sales references, draft enquiries and durable extraction jobs."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SalesAudit:
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


reference_backups = Table(
    "reference_backups",
    Base.metadata,
    Column("reference_id", ForeignKey("sales_references.id"), primary_key=True),
    Column("user_id", ForeignKey("users.id"), primary_key=True),
    Column("position", Integer, nullable=False),
    UniqueConstraint("reference_id", "position", name="uq_reference_backup_position"),
)


class SalesReference(SalesAudit, Base):
    __tablename__ = "sales_references"
    __table_args__ = (
        UniqueConstraint("company_id", "ref_name", name="uq_sales_reference_number"),
        UniqueConstraint("company_id", "id", name="uq_sales_reference_company_id"),
        CheckConstraint(
            "status IN ('active', 'cancelled', 'completed')", name="ck_reference_status"
        ),
    )
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    ref_name: Mapped[str] = mapped_column(String(50))
    customer_id: Mapped[UUID] = mapped_column(ForeignKey("customers.id"), index=True)
    sales_executive_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    is_credit: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    mobile_no: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(20), server_default="active", default="active")
    stage: Mapped[str] = mapped_column(String(30), default="enquiry")
    customer = relationship("Customer")
    sales_executive = relationship("User", foreign_keys=[sales_executive_id])
    backups = relationship(
        "User", secondary=reference_backups, order_by=reference_backups.c.position
    )


class SalesNumberSequence(Base):
    __tablename__ = "sales_number_sequences"
    __table_args__ = (
        UniqueConstraint("company_id", "financial_year", "kind", name="uq_sales_sequence"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    financial_year: Mapped[str] = mapped_column(String(5))
    kind: Mapped[str] = mapped_column(String(3))
    last_value: Mapped[int] = mapped_column(Integer)


class Enquiry(SalesAudit, Base):
    __tablename__ = "enquiries"
    __table_args__ = (
        UniqueConstraint("company_id", "enquiry_no", name="uq_enquiry_number"),
        UniqueConstraint("company_id", "id", name="uq_enquiry_company_id"),
        CheckConstraint("status IN ('draft', 'submitted', 'cancelled')", name="ck_enquiry_status"),
    )
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    ref_id: Mapped[UUID] = mapped_column(ForeignKey("sales_references.id"), index=True)
    enquiry_no: Mapped[str] = mapped_column(String(50))
    enquiry_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    reason: Mapped[str | None] = mapped_column(Text)
    reference = relationship("SalesReference")


class Extraction(SalesAudit, Base):
    __tablename__ = "extractions"
    __table_args__ = (
        UniqueConstraint("enquiry_id", "sequence_number", name="uq_extraction_sequence"),
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')",
            name="ck_extraction_status",
        ),
        CheckConstraint(
            "attempt_count >= 0 AND cycle_attempts BETWEEN 0 AND 3", name="ck_extraction_attempts"
        ),
    )
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    enquiry_id: Mapped[UUID] = mapped_column(ForeignKey("enquiries.id"), index=True)
    sequence_number: Mapped[int] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    object_key: Mapped[str] = mapped_column(Text)
    file_url: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending", index=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    cycle_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    lease_token: Mapped[UUID | None]
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EnquiryItem(SalesAudit, Base):
    __tablename__ = "enquiry_items"
    __table_args__ = (
        UniqueConstraint("enquiry_id", "line_number", name="uq_enquiry_line"),
        UniqueConstraint("extraction_id", "extraction_line_number", name="uq_extraction_line"),
        CheckConstraint("line_number > 0", name="ck_enquiry_line_number"),
        CheckConstraint("qty IS NULL OR qty > 0", name="ck_enquiry_line_qty"),
    )
    enquiry_id: Mapped[UUID] = mapped_column(ForeignKey("enquiries.id"), index=True)
    item_id: Mapped[UUID | None] = mapped_column(ForeignKey("items.id"))
    extraction_id: Mapped[UUID | None] = mapped_column(ForeignKey("extractions.id"))
    extraction_line_number: Mapped[int | None] = mapped_column(Integer)
    extracted_item_name: Mapped[str | None] = mapped_column(Text)
    extracted_item_code: Mapped[str | None] = mapped_column(Text)
    extracted_qty: Mapped[Decimal | None] = mapped_column(Numeric(15, 3))
    qty: Mapped[Decimal | None] = mapped_column(Numeric(15, 3))
    match_status: Mapped[str] = mapped_column(String(20), default="unmatched")
    line_number: Mapped[int] = mapped_column(Integer)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    item = relationship("Item")


class Quotation(SalesAudit, Base):
    __tablename__ = "quotations"
    __table_args__ = (
        UniqueConstraint("company_id", "quotation_no", name="uq_quotation_number"),
        UniqueConstraint("enquiry_id", name="uq_quotation_enquiry"),
        CheckConstraint(
            "status IN ('draft', 'submitted', 'cancelled')", name="ck_quotation_status"
        ),
        CheckConstraint(
            "discount_amount >= 0 AND discount_amount <= subtotal", name="ck_quotation_discount"
        ),
    )
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    ref_id: Mapped[UUID] = mapped_column(ForeignKey("sales_references.id"), index=True)
    enquiry_id: Mapped[UUID | None] = mapped_column(ForeignKey("enquiries.id"))
    quotation_no: Mapped[str] = mapped_column(String(50))
    quotation_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    reason: Mapped[str | None] = mapped_column(Text)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, server_default="0")
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, server_default="0")
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, server_default="0")
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, server_default="0")
    order_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0, server_default="0")
    reference = relationship("SalesReference")


class QuotationItem(SalesAudit, Base):
    __tablename__ = "quotation_items"
    __table_args__ = (
        UniqueConstraint("quotation_id", "line_number", name="uq_quotation_line"),
        CheckConstraint("line_number > 0 AND qty > 0", name="ck_quotation_line_qty"),
        CheckConstraint("price IS NULL OR price >= 0", name="ck_quotation_line_price"),
    )
    quotation_id: Mapped[UUID] = mapped_column(ForeignKey("quotations.id"), index=True)
    item_id: Mapped[UUID] = mapped_column(ForeignKey("items.id"))
    qty: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    price: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), default=0)
    line_number: Mapped[int] = mapped_column(Integer)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    gst_rate: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    item = relationship("Item")
    splits: Mapped[list["QuotationSplit"]] = relationship(
        back_populates="quotation_item", cascade="all, delete-orphan", order_by="QuotationSplit.id"
    )


class QuotationSplit(Base):
    __tablename__ = "quotation_splits"
    __table_args__ = (
        UniqueConstraint("quotation_item_id", "split_key", name="uq_quotation_split_key"),
        CheckConstraint("qty > 0", name="ck_quotation_split_positive_qty"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    quotation_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("quotation_items.id", ondelete="CASCADE"), index=True
    )
    split_key: Mapped[str] = mapped_column(String(100))
    qty: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    quotation_item: Mapped[QuotationItem] = relationship(back_populates="splits")
