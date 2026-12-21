from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from app.schemas.stock import GrnCreate, StockAdjustmentCreate, TransferItemDraft
from app.services.stock_service import fiscal_year


def test_fiscal_year_uses_april_to_march_in_india_time():
    india = ZoneInfo("Asia/Kolkata")
    assert fiscal_year(datetime(2026, 3, 31, 23, 59, tzinfo=india)) == "25-26"
    assert fiscal_year(datetime(2026, 4, 1, 0, 0, tzinfo=india)) == "26-27"


def test_grn_requires_client_idempotency_key():
    with pytest.raises(ValidationError):
        GrnCreate.model_validate({})
    assert GrnCreate.model_validate({"idempotency": "request-1"}).items == []


def test_adjustment_is_a_nonzero_signed_quantity():
    payload = StockAdjustmentCreate.model_validate({
        "facility_id": "11111111-1111-4111-8111-111111111111",
        "item_id": "22222222-2222-4222-8222-222222222222",
        "qty_adjusted": "-1.250",
        "reason": "Count correction",
    })
    assert payload.qty_adjusted == Decimal("-1.250")
    with pytest.raises(ValidationError):
        StockAdjustmentCreate.model_validate({
            "facility_id": "11111111-1111-4111-8111-111111111111",
            "item_id": "22222222-2222-4222-8222-222222222222",
            "qty_adjusted": "0",
            "reason": "Count correction",
        })


def test_transfer_item_requires_positive_quantity_when_provided():
    with pytest.raises(ValidationError):
        TransferItemDraft.model_validate({"qty": "0"})
