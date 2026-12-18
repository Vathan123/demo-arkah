from uuid import UUID

from app.shared.status import Status

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.permission import PermissionRead


class LoginRequest(BaseModel):
    company_id: UUID
    user_id: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class RoleCreate(BaseModel):
    role_name: str = Field(min_length=1, max_length=100)
    superior_role_ids: list[UUID] = Field(default_factory=list)
    status: Status = "active"


class RolePatch(BaseModel):
    superior_role_ids: list[UUID] | None = None
    role_name: str | None = Field(default=None, min_length=1, max_length=100)
    status: Status | None = None


class RoleRead(BaseModel):
    id: UUID
    role_name: str
    status: Status
    superior_role_ids: list[UUID]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=256)
    role_id: UUID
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
    name: str | None = Field(default=None, min_length=1, max_length=200)
    role_id: UUID | None = None
    permission_ids: list[UUID] | None = None
    status: Status | None = None


class UserRead(BaseModel):
    id: UUID
    company_id: UUID
    user_id: str
    name: str
    role: RoleRead
    permissions: list[PermissionRead]
    status: Status
    phone_number: str | None
    profile_url: str | None


class LoginEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    company_id: UUID
    login_at: datetime
    daily_login_count: int
