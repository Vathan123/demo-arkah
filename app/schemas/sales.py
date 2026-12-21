from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Quantity = Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=3, allow_inf_nan=False)]


class SalesInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EnquiryLineInput(SalesInput):
    item_id: UUID | None = None
    qty: Quantity | None = None


class EnquiryLinePatch(EnquiryLineInput):
    id: UUID | None = None
    is_deleted: bool = False


class EnquiryCreate(SalesInput):
    customer_id: UUID
    sales_executive_id: UUID
    backup_executive_id: list[UUID] = Field(default_factory=list)
    is_credit: bool = False
    mobile_no: str | None = Field(default=None, max_length=32)
    enquiry_date: date
    items: list[EnquiryLineInput] = Field(default_factory=list)


class EnquiryPatch(SalesInput):
    enquiry_date: date | None = None
    items: list[EnquiryLinePatch] | None = None

    @model_validator(mode="after")
    def reject_explicit_null(self):
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Omit enquiry_date/items instead of setting them to null")
        return self


class SalesCancel(SalesInput):
    reason: str = Field(min_length=1)


class EnquiryLineRead(BaseModel):
    id: UUID
    enquiry_id: UUID
    item_name: str | None
    extracted_item_name: str | None
    extracted_item_code: str | None
    extracted_qty: Decimal | None
    qty: Decimal | None
    match_status: str
    line_number: int
    is_deleted: bool


class EnquirySummary(BaseModel):
    id: UUID
    enquiry_no: str
    company_id: UUID
    ref_id: UUID
    ref_name: str
    enquiry_date: date
    status: str
    reason: str | None
    customer_name: str | None
    no_of_items: int


class EnquiryRead(BaseModel):
    id: UUID
    enquiry_no: str
    company_id: UUID
    enquiry_date: date
    status: str
    reason: str | None
    customer_name: str | None
    items: list[EnquiryLineRead]


class EnquiryCreated(EnquiryRead):
    ref_id: UUID
    ref_name: str


class ReferenceRead(BaseModel):
    id: UUID
    ref_name: str
    company_id: UUID
    customer_id: UUID
    customer_name: str | None
    sales_executive_id: UUID
    sales_executive_name: str
    backup_executive_id: list[UUID]
    backup_executive_names: list[str]
    is_credit: bool
    mobile_no: str | None
    status: str
    stage: str


class ExtractionFile(BaseModel):
    filename: str
    content_type: str
    url: str


class ExtractionRead(BaseModel):
    id: UUID
    enquiry_id: UUID
    company_id: UUID
    status: Literal["pending", "processing", "completed", "failed"]
    files: list[ExtractionFile]
    attempt_count: int
    last_error: str | None


Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2, allow_inf_nan=False)]


class QuotationSplitInput(SalesInput):
    split_key: str = Field(min_length=1, max_length=100)
    qty: Quantity


class QuotationSplitRead(BaseModel):
    id: UUID
    quotation_item_id: UUID
    split_key: str
    qty: Decimal


class QuotationLineInput(SalesInput):
    item_id: UUID
    qty: Quantity
    price: Money = Decimal("0")
    splits: list[QuotationSplitInput] = Field(default_factory=list)


class QuotationLinePatch(SalesInput):
    id: UUID | None = None
    item_id: UUID | None = None
    qty: Quantity | None = None
    price: Money | None = None
    is_deleted: bool = False
    splits: list[QuotationSplitInput] | None = None

    @model_validator(mode="after")
    def no_null_business_fields(self):
        for key in self.model_fields_set - {"id"}:
            if getattr(self, key) is None:
                raise ValueError(f"{key} cannot be null")
        return self


class QuotationCreate(SalesInput):
    customer_id: UUID
    sales_executive_id: UUID
    backup_executive_id: list[UUID] = Field(default_factory=list)
    is_credit: bool = False
    mobile_no: str | None = Field(default=None, max_length=32)
    quotation_date: date
    items: list[QuotationLineInput] = Field(default_factory=list)


class QuotationPatch(SalesInput):
    quotation_date: date | None = None
    discount_amount: Money | None = None
    items: list[QuotationLinePatch] | None = None

    @model_validator(mode="after")
    def no_null_fields(self):
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Omit fields instead of setting them to null")
        return self


class QuotationLineRead(BaseModel):
    id: UUID
    quotation_id: UUID
    item_name: str | None
    qty: Decimal
    price: Decimal | None
    line_number: int
    amount: Decimal
    gst_rate: Decimal | None
    discount_amount: Decimal
    taxable_amount: Decimal
    tax_amount: Decimal
    is_deleted: bool
    splits: list[QuotationSplitRead]


class QuotationSummary(BaseModel):
    id: UUID
    quotation_no: str
    company_id: UUID
    ref_id: UUID
    enquiry_id: UUID | None
    quotation_date: date
    status: str
    reason: str | None
    customer_name: str | None
    subtotal: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    tax_amount: Decimal
    order_value: Decimal


class QuotationRead(QuotationSummary):
    items: list[QuotationLineRead]


class QuotationCreated(QuotationRead):
    ref_name: str
