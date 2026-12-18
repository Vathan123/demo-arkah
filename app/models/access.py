from uuid import UUID

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Table, Column, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.company import Company  # noqa: F401
from app.models.permission import Permission  # noqa: F401

role_superiors = Table("role_superiors", Base.metadata,
    Column("role_id", ForeignKey("roles.id"), primary_key=True),
    Column("superior_role_id", ForeignKey("roles.id"), primary_key=True))
user_permissions = Table("user_permissions", Base.metadata,
    Column("user_id", ForeignKey("users.id"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id"), primary_key=True))


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    role_name: Mapped[str] = mapped_column(String(100), unique=True)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="active", server_default="active")
    superiors: Mapped[list["Role"]] = relationship("Role", secondary=role_superiors,
        primaryjoin=id == role_superiors.c.role_id,
        secondaryjoin=id == role_superiors.c.superior_role_id)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("company_id", "user_id"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[UUID] = mapped_column(ForeignKey("roles.id"))
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="active", server_default="active")
    phone_number: Mapped[str | None] = mapped_column(String(32))
    profile_url: Mapped[str | None] = mapped_column(String(2048))
    token_version: Mapped[int] = mapped_column(Integer, server_default="0")
    role = relationship("Role")
    company = relationship("Company")
    permissions = relationship("Permission", secondary=user_permissions)


class LoginEvent(Base):
    __tablename__ = "login_events"
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    login_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoginLimit(Base):
    __tablename__ = "login_limits"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, server_default="0")
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
