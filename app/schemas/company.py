from uuid import UUID

from app.shared.status import Status

from pydantic import BaseModel, ConfigDict, Field


class CompanyCreate(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    phone_number: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=500)
    gstin: str | None = Field(default=None, max_length=32)
    pan: str | None = Field(default=None, max_length=32)
    status: Status = "active"


class CompanyRead(CompanyCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
