from decimal import Decimal

import pytest

from app.integrations.gemini_extraction import ExtractionError, parse_response


def response(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


def test_extraction_maps_source_values_without_setting_reviewed_fields():
    rows = parse_response(
        response('[{"sku_code":" CAB-001 ","sku_name":"Copper cable","qty":10.125}]')
    )
    assert rows[0].enquiry_fields() == {
        "extracted_item_name": "Copper cable",
        "extracted_item_code": "CAB-001",
        "extracted_qty": Decimal("10.125"),
    }


def test_empty_array_is_successful_but_missing_candidate_is_not():
    assert parse_response(response("[]")) == []
    with pytest.raises(ExtractionError):
        parse_response({"candidates": []})


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "{}",
        "[null]",
        '[{"sku_name":"Cable","qty":"not a quantity"}]',
        '[{"sku_name":"Cable","qty":"NaN"}]',
        '[{"sku_name":"Cable","qty":"Infinity"}]',
    ],
)
def test_invalid_response_never_returns_partial_rows(text):
    with pytest.raises(ExtractionError):
        parse_response(response(text))


def test_code_only_and_name_only_rows_are_preserved():
    rows = parse_response(response('[{"sku_code":"CAB-001"},{"sku_name":"Cable","qty":null},{}]'))
    assert len(rows) == 2
    assert rows[0].qty is None
    assert rows[1].sku_code is None


def test_truncated_provider_completion_is_not_saved():
    payload = response('[{"sku_name":"Cable"}]')
    payload["candidates"][0]["finishReason"] = "MAX_TOKENS"
    with pytest.raises(ExtractionError):
        parse_response(payload)


def test_gemini_http_contract_without_network(monkeypatch):
    import httpx
    from types import SimpleNamespace
    from app.integrations import gemini_extraction as module

    monkeypatch.setattr(
        module,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="unit-test-only", gemini_model="configured-model"),
    )
    calls = []

    def handle(request):
        import json

        body = json.loads(request.content)
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert body["contents"][0]["parts"][1] == {"text": "Cable 2"}
        assert request.headers["x-goog-api-key"] == "unit-test-only"
        calls.append(request)
        return httpx.Response(200, json=response('[{"sku_name":"Cable","qty":2}]'))

    client = httpx.Client(transport=httpx.MockTransport(handle))

    def factory(**kwargs):
        client.headers.update(kwargs.get("headers", {}))
        return client

    monkeypatch.setattr(module.httpx, "Client", factory)
    rows = module.extract_requirements(b"Cable 2", "text/plain")
    assert rows[0].qty == Decimal("2") and len(calls) == 1


def test_excel_text_conversion_and_upload_validation():
    import io
    import openpyxl
    from fastapi import HTTPException
    from app.integrations.gemini_extraction import media_part
    from app.integrations.requirement_storage import validate_file, MAX_FILE_BYTES

    book = openpyxl.Workbook()
    book.active.append(["Cable", 10])
    stream = io.BytesIO()
    book.save(stream)
    data = stream.getvalue()
    media = validate_file("requirements.xlsx", data)
    assert "Cable\t10" in media_part(data, media)["text"]
    assert validate_file("requirements.csv", b"name,qty\nCable,2") == "text/csv"
    for name, content in [
        ("bad.pdf", b"not a pdf"),
        ("bad.exe", b"file"),
        ("empty.txt", b""),
        ("large.txt", b"a" * (MAX_FILE_BYTES + 1)),
    ]:
        with pytest.raises(HTTPException) as error:
            validate_file(name, content)
        assert error.value.status_code == 422
