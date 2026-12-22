from datetime import datetime
import re
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter, field_validator, model_validator

from app.shared.status import Status


RegistrationType = Literal["registered", "unregistered"]
CustomerType = Literal["lead", "customer"]
ItemType = Literal["product", "accessories"]
SupplyType = Literal["service", "goods"]
FacilityType = Literal["warehouse", "store"]
ItemLifecycle = Literal["temp", "main"]

Name = Annotated[str, Field(min_length=1, max_length=200)]
PhoneNumber = Annotated[str, Field(min_length=1, max_length=32)]
Address = Annotated[str, Field(min_length=1, max_length=500)]
NonBlank = Annotated[str, Field(min_length=1)]
TaxIdentifier = Annotated[str, Field(min_length=1, max_length=32)]
ItemCode = Annotated[str, Field(min_length=1, max_length=64)]
StockFlag = Annotated[bool, Field(strict=True)]
http_url = TypeAdapter(HttpUrl)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email(value: str) -> str:
    if not EMAIL_PATTERN.fullmatch(value):
        raise ValueError("Enter a valid email address")
    return value


Email = Annotated[str, Field(min_length=1), AfterValidator(validate_email)]


def validate_image_url(value: str) -> str:
    if http_url.validate_python(value).scheme != "https":
        raise ValueError("Use an HTTPS image URL")
    return value


ItemImageUrl = Annotated[str, Field(max_length=2048), AfterValidator(validate_image_url)]


class MasterInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MasterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    status: Status
    created_at: datetime
    updated_at: datetime


class MasterContactFields(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    phone_number: PhoneNumber | None = None
    email: Email | None = None
    pan: TaxIdentifier | None = None
    gstin: TaxIdentifier | None = None
    registration_type: RegistrationType | None = None
    address: Address | None = None
    state: NonBlank | None = None
    pincode: NonBlank | None = None


class MasterContactInput(MasterContactFields, MasterInput):
    @field_validator("pan", "gstin")
    @classmethod
    def normalize_tax_identifier(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class RegisteredContactInput(MasterContactInput):
    phone_number: PhoneNumber
    registration_type: RegistrationType
    address: Address
    state: NonBlank
    pincode: NonBlank

    @model_validator(mode="after")
    def require_registered_gstin(self) -> Self:
        if self.registration_type == "registered" and self.gstin is None:
            raise ValueError("gstin is required when registration_type is registered")
        return self


class CustomerLeadInput(MasterContactInput):
    type: Literal["lead"]
    customer_name: Name
    phone_number: PhoneNumber
    status: Status = "active"


class CompletedCustomerInput(RegisteredContactInput):
    type: Literal["customer"]
    customer_name: Name
    status: Status = "active"


CustomerCreate = Annotated[CustomerLeadInput | CompletedCustomerInput, Field(discriminator="type")]


class CustomerPatch(MasterInput):
    customer_name: Name | None = None
    phone_number: PhoneNumber | None = None
    email: Email | None = None
    pan: TaxIdentifier | None = None
    gstin: TaxIdentifier | None = None
    registration_type: RegistrationType | None = None
    address: Address | None = None
    state: NonBlank | None = None
    pincode: NonBlank | None = None
    status: Status | None = None

    @field_validator("pan", "gstin")
    @classmethod
    def normalize_tax_identifier(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class CustomerRead(MasterContactFields, MasterRead):
    customer_name: str | None
    customer_code: str | None
    type: CustomerType | None


class CustomerFormOptionsRead(BaseModel):
    registration_types: list[str]
    statuses: list[str]
    states: list[str]


class TemporaryItemInput(MasterInput):
    item_name: Name
    hsn: str | None = None
    item_type: ItemType
    type_of_supply: SupplyType
    uom: NonBlank
    is_stock_item: StockFlag
    status: Status = "active"
    item_code: ItemCode | None = None
    taxability: NonBlank | None = None
    gst: NonBlank | None = None
    brand: NonBlank | None = None
    category: NonBlank | None = None
    description: str | None = None
    image_url: ItemImageUrl | None = None


class TemporaryItemCreate(TemporaryItemInput):
    type: Literal["temp"]


class MainItemCreate(TemporaryItemInput):
    type: Literal["main"]
    item_code: ItemCode
    taxability: NonBlank
    gst: NonBlank
    brand: NonBlank
    category: NonBlank


ItemCreate = Annotated[TemporaryItemCreate | MainItemCreate, Field(discriminator="type")]


class ItemPatch(MasterInput):
    item_code: ItemCode | None = None
    item_name: Name | None = None
    hsn: str | None = None
    item_type: ItemType | None = None
    type_of_supply: SupplyType | None = None
    uom: NonBlank | None = None
    is_stock_item: StockFlag | None = None
    status: Status | None = None
    taxability: NonBlank | None = None
    gst: NonBlank | None = None
    brand: NonBlank | None = None
    category: NonBlank | None = None
    description: str | None = None
    image_url: ItemImageUrl | None = None


class ItemConvert(ItemPatch):
    pass


class ItemRead(MasterRead):
    item_code: str | None
    item_name: str | None
    hsn: str | None
    item_type: ItemType | None
    type_of_supply: SupplyType | None
    uom: str | None
    is_stock_item: bool | None
    taxability: str | None
    gst: str | None
    brand: str | None
    category: str | None
    description: str | None
    image_url: str | None
    type: ItemLifecycle | None


class ItemFormOptionsRead(BaseModel):
    taxabilities: list[str]
    gsts: list[str]
    brands: list[str]
    categories: list[str]
    item_types: list[str]
    types_of_supply: list[str]


class SupplierCreate(RegisteredContactInput):
    supplier_name: Name
    status: Status = "active"


class SupplierPatch(MasterContactInput):
    supplier_name: Name | None = None
    status: Status | None = None


class SupplierRead(MasterContactFields, MasterRead):
    supplier_name: str | None


class FacilityCreate(MasterInput):
    facility_name: Name
    type: FacilityType
    address: Address
    status: Status = "active"


class FacilityPatch(MasterInput):
    facility_name: Name | None = None
    type: FacilityType | None = None
    address: Address | None = None
    status: Status | None = None


class FacilityRead(MasterRead):
    facility_name: str | None
    type: FacilityType | None
    address: str | None


class ItemSearchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str = Field(validation_alias="item_name")
    type_of_supply: SupplyType | None
    item_type: ItemType | None
    type: ItemLifecycle | None
    gst: str | None


class CustomerSearchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str = Field(validation_alias="customer_name")
    type: CustomerType | None
    status: Status
