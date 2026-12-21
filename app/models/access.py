from uuid import UUID

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Table, Column, UniqueConstraint, func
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
role_default_permissions = Table(
    "role_default_permissions", Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (
        CheckConstraint("(role_name = 'super-admin') = (company_id IS NULL)",
                        name="ck_roles_company_scope"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    company_id: Mapped[UUID | None] = mapped_column(ForeignKey("companies.id"), index=True)
    role_name: Mapped[str] = mapped_column(String(100), unique=True)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="active", server_default="active")
    superiors: Mapped[list["Role"]] = relationship("Role", secondary=role_superiors,
        primaryjoin=id == role_superiors.c.role_id,
        secondaryjoin=id == role_superiors.c.superior_role_id)
    default_permissions: Mapped[list["Permission"]] = relationship(
        "Permission", secondary=role_default_permissions,
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("user_id", name="users_user_id_key"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[UUID] = mapped_column(ForeignKey("roles.id"))
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="active", server_default="active")
    phone_number: Mapped[str | None] = mapped_column(String(32))
    profile_url: Mapped[str | None] = mapped_column(String(2048))
    token_version: Mapped[int] = mapped_column(Integer, server_default="0")
    role = relationship("Role")
    permissions = relationship("Permission", secondary=user_permissions)


class LoginEvent(Base):
    __tablename__ = "login_events"
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    company_id: Mapped[UUID | None] = mapped_column(ForeignKey("companies.id"), index=True)
    login_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserCompanyMembership(Base):
    __tablename__ = "user_company_memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "company_id", name="uq_user_company_memberships_user_company"),
        CheckConstraint("status IN ('active', 'inactive')", name="ck_user_company_membership_status"),
        Index("ix_user_company_memberships_company_status", "company_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    company_id: Mapped[UUID] = mapped_column(ForeignKey("companies.id"))
    status: Mapped[str] = mapped_column(String(8), default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoginLimit(Base):
    __tablename__ = "login_limits"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, server_default="0")
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
