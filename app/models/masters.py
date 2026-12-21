from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MasterRecord:
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    status: Mapped[str] = mapped_column(String(8), default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
    )


class MasterContact:
    phone_number: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String())
    pan: Mapped[str | None] = mapped_column(String(32))
    gstin: Mapped[str | None] = mapped_column(String(32))
    registration_type: Mapped[str | None] = mapped_column(String(12))
    address: Mapped[str | None] = mapped_column(String(500))
    state: Mapped[str | None] = mapped_column(String())
    pincode: Mapped[str | None] = mapped_column(String())


class Customer(MasterRecord, MasterContact, Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive')", name="ck_customers_status"),
        CheckConstraint("type IN ('lead', 'customer')", name="ck_customers_type"),
        CheckConstraint(
            "registration_type IN ('registered', 'unregistered')",
            name="ck_customers_registration_type",
        ),
        Index("uq_customers_company_code", "company_id", text("lower(customer_code)"), unique=True),
        Index("ix_customers_company_name", "company_id", "customer_name"),
    )

    customer_name: Mapped[str | None] = mapped_column(String(200))
    customer_code: Mapped[str | None] = mapped_column(String(32))
    type: Mapped[str | None] = mapped_column(String(8))


class CustomerCodeSequence(Base):
    __tablename__ = "customer_code_sequences"

    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), primary_key=True)
    last_value: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")


class Supplier(MasterRecord, MasterContact, Base):
    __tablename__ = "suppliers"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive')", name="ck_suppliers_status"),
        CheckConstraint(
            "registration_type IN ('registered', 'unregistered')",
            name="ck_suppliers_registration_type",
        ),
        Index("ix_suppliers_company_name", "company_id", "supplier_name"),
    )

    supplier_name: Mapped[str | None] = mapped_column(String(200))


class Facility(MasterRecord, Base):
    __tablename__ = "facilities"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive')", name="ck_facilities_status"),
        CheckConstraint("type IN ('warehouse', 'store')", name="ck_facilities_type"),
        Index("uq_facilities_company_name", "company_id", text("lower(facility_name)"), unique=True),
    )

    facility_name: Mapped[str | None] = mapped_column(String(200))
    type: Mapped[str | None] = mapped_column(String(9))
    address: Mapped[str | None] = mapped_column(String(500))


class Item(MasterRecord, Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive')", name="ck_items_status"),
        CheckConstraint("type IN ('temp', 'main')", name="ck_items_type"),
        CheckConstraint("item_type IN ('product', 'accessories')", name="ck_items_item_type"),
        CheckConstraint("type_of_supply IN ('service', 'goods')", name="ck_items_supply_type"),
        Index("uq_items_company_code", "company_id", text("lower(item_code)"), unique=True),
        Index("ix_items_company_name", "company_id", "item_name"),
    )

    item_code: Mapped[str | None] = mapped_column(String(64))
    item_name: Mapped[str | None] = mapped_column(String(200))
    hsn: Mapped[str | None] = mapped_column(String())
    taxability: Mapped[str | None] = mapped_column(Text)
    gst: Mapped[str | None] = mapped_column(Text)
    type_of_supply: Mapped[str | None] = mapped_column(String(7))
    item_type: Mapped[str | None] = mapped_column(String(11))
    brand: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    uom: Mapped[str | None] = mapped_column(Text)
    is_stock_item: Mapped[bool | None]
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(2048))
    type: Mapped[str | None] = mapped_column(String(4))
