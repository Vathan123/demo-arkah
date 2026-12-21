from uuid import UUID

from app.shared.status import Status

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.permission import PermissionRead


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class RoleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role_name: str = Field(min_length=1, max_length=100)
    permission_ids: list[UUID] = Field(min_length=1)
    superior_role_ids: list[UUID] = Field(default_factory=list)
    status: Status = "active"


class RolePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permission_ids: list[UUID] | None = Field(default=None, min_length=1)
    superior_role_ids: list[UUID] | None = None
    role_name: str | None = Field(default=None, min_length=1, max_length=100)
    status: Status | None = None


class RoleRead(BaseModel):
    id: UUID
    company_id: UUID | None
    role_name: str
    status: Status
    superior_role_ids: list[UUID]


class RoleListRead(RoleRead):
    default_permissions: list[PermissionRead]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=256)
    role_id: UUID
    company_ids: list[UUID] | None = Field(default=None, min_length=1)
    permission_ids: list[UUID] = Field(default_factory=list)
    status: Status = "active"
    phone_number: str | None = Field(default=None, max_length=32)
    profile_url: str | None = Field(default=None, max_length=2048)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str | None = Field(default=None, min_length=1, max_length=100)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    phone_number: str | None = Field(default=None, max_length=32)
    profile_url: str | None = Field(default=None, max_length=2048)
    role_id: UUID | None = None
    company_ids: list[UUID] | None = None
    permission_ids: list[UUID] | None = None
    status: Status | None = None


class UserPermissionsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permission_ids: list[UUID]


class CompanyAccessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    company_name: str


class CompanyMembershipUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status


class CompanyMembershipRead(CompanyMembershipUpdate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    company_id: UUID
    created_at: datetime
    updated_at: datetime


class UserIdentityRead(BaseModel):
    id: UUID
    company_id: UUID | None
    companies: list[CompanyAccessRead]
    user_id: str
    name: str
    role: RoleRead
    status: Status
    phone_number: str | None
    profile_url: str | None


class UserRead(UserIdentityRead):
    permissions: list[PermissionRead]


class LoginUserRead(UserIdentityRead):
    company_name: str | None


class LoginRead(BaseModel):
    user: LoginUserRead
    permissions: list[str]


class LoginEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    company_id: UUID | None
    login_at: datetime
    daily_login_count: int
