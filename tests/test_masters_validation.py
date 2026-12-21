from unittest.mock import Mock

import pytest
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models.masters import Supplier
from app.schemas.masters import (
    CompletedCustomerInput,
    CustomerLeadInput,
    CustomerPatch,
    MainItemCreate,
    SupplierCreate,
    SupplierPatch,
    TemporaryItemInput,
)
from app.services.masters_service import update_record


SUPPLIER = {
    "supplier_name": "Supplier One",
    "phone_number": "+919876543210",
    "registration_type": "unregistered",
    "address": "10 Main Road",
    "state": "Tamil Nadu",
    "pincode": "600001",
}


def test_registered_supplier_requires_gstin():
    assert SupplierCreate.model_validate(SUPPLIER).gstin is None
    registered = {**SUPPLIER, "registration_type": "registered"}
    with pytest.raises(ValidationError, match="gstin is required"):
        SupplierCreate.model_validate(registered)
    assert SupplierCreate.model_validate({**registered, "gstin": "abc"}).gstin == "ABC"


def test_supplier_update_checks_saved_fields_before_changing_record():
    supplier = Supplier(**SupplierCreate.model_validate(SUPPLIER).model_dump())
    db = Mock(spec=Session)
    patch = SupplierPatch(registration_type="registered")
    with pytest.raises(RequestValidationError):
        update_record(db, supplier, patch, SupplierCreate)
    assert supplier.registration_type == "unregistered"
    db.commit.assert_not_called()

    patch = SupplierPatch(registration_type="registered", gstin="abc")
    update_record(db, supplier, patch, SupplierCreate)
    assert supplier.registration_type == "registered"
    assert supplier.gstin == "ABC"
    assert supplier.pincode == SUPPLIER["pincode"]
    db.commit.assert_called_once()


def test_temporary_item_accepts_false_stock_flag():
    payload = {
        "item_name": "Item One", "item_type": "accessories",
        "type_of_supply": "goods", "uom": "each", "is_stock_item": False,
    }
    assert TemporaryItemInput.model_validate(payload).is_stock_item is False
    for field in ("item_type", "type_of_supply"):
        with pytest.raises(ValidationError):
            TemporaryItemInput.model_validate({**payload, field: "other"})


def test_customer_and_item_stage_rules():
    lead = {
        "type": "lead", "customer_name": "Lead", "phone_number": "9876543210",
    }
    assert CustomerLeadInput.model_validate(lead).type == "lead"
    customer = {
        "type": "customer", "customer_name": "Customer", "phone_number": "9876543210",
        "registration_type": "unregistered", "address": "10 Main Road",
        "state": "Tamil Nadu", "pincode": "600001",
    }
    assert CompletedCustomerInput.model_validate(customer).gstin is None
    with pytest.raises(ValidationError, match="gstin is required"):
        CompletedCustomerInput.model_validate({**customer, "registration_type": "registered"})
    with pytest.raises(ValidationError, match="valid email"):
        CustomerLeadInput.model_validate({**lead, "email": "not-an-email"})
    patch = CustomerPatch(customer_name="  Updated  ", gstin="abcde1234f")
    assert patch.customer_name == "Updated" and patch.gstin == "ABCDE1234F"

    item = {
        "type": "main", "item_name": "Item", "item_type": "product",
        "type_of_supply": "goods", "uom": "each", "is_stock_item": True,
        "item_code": "ITEM-1", "taxability": "taxable", "gst": "18",
        "brand": "Brand", "category": "Category",
    }
    assert MainItemCreate.model_validate(item).gst == "18"
    with pytest.raises(ValidationError):
        MainItemCreate.model_validate({**item, "gst": None})
