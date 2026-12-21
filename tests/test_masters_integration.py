"""PostgreSQL integration checks for the Masters module.

TEST_DATABASE_URL must point to a disposable database migrated through the latest revision.
"""
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import create_session, get_engine
from app.models.access import Role, User, UserCompanyMembership
from app.models.company import Company


@pytest.fixture
def admin_client(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a disposable migrated PostgreSQL database")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("JWT_SECRET", "test-" + uuid4().hex)
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("BCRYPT_ROUNDS", "4")
    get_settings.cache_clear()
    get_engine.cache_clear()
    from app.main import create_app
    app = create_app()
    with create_session() as db:
        company = db.scalar(select(Company).where(Company.company_name == "Arkah"))
        role = db.scalar(select(Role).where(Role.role_name == "super-admin"))
        identity = "masters-admin-" + uuid4().hex
        user = User(user_id=identity, name="Masters Admin",
                    role_id=role.id, password_hash=hash_password("correct-password"),
                    status="active", token_version=0)
        db.add(user)
        db.flush()
        db.add(UserCompanyMembership(user_id=user.id, company_id=company.id))
        db.commit()
        company_id = str(company.id)
    client = TestClient(app)
    login = client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    assert login.status_code == 200
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    yield client, headers, company_id
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


def create_company(client, headers, name=None):
    response = client.post("/api/v1/companies", headers=headers,
                           json={"company_name": name or f"Company-{uuid4()}"})
    assert response.status_code == 201
    return response.json()["data"]["id"]


def create_record(client, headers, resource, company_id, payload, expected=201):
    response = client.post(f"/api/v1/masters/{resource}", params={"company_id": company_id},
                           headers=headers, json=payload)
    assert response.status_code == expected, response.text
    return response.json()["data"] if expected == 201 else response.json()


def patch_record(client, headers, resource, record_id, payload, expected=200):
    response = client.patch(f"/api/v1/masters/{resource}/{record_id}", headers=headers, json=payload)
    assert response.status_code == expected, response.text
    return response.json()["data"] if expected == 200 else response.json()


CUSTOMER_LEAD = {
    "type": "lead", "customer_name": "Lead One", "phone_number": "9876543210",
}
CUSTOMER_COMPLETE = {
    "type": "customer", "customer_name": "Customer One", "phone_number": "9876543210",
    "registration_type": "unregistered", "address": "10 Main Road",
    "state": "Tamil Nadu", "pincode": "600001",
}
ITEM_TEMP = {
    "type": "temp", "item_name": "Temporary Item", "item_type": "accessories",
    "type_of_supply": "goods", "uom": "each", "is_stock_item": False,
}
ITEM_MAIN = {
    **ITEM_TEMP, "type": "main", "item_name": "Main Item", "item_code": "ITEM-1",
    "taxability": "taxable", "gst": "18", "brand": "Brand A", "category": "Category A",
}
SUPPLIER = {
    "supplier_name": "Supplier One", "phone_number": "9876543210",
    "registration_type": "unregistered", "address": "10 Main Road",
    "state": "Tamil Nadu", "pincode": "600001",
}
FACILITY = {"facility_name": "Warehouse One", "type": "warehouse", "address": "10 Main Road"}


def test_direct_customer_and_item_creation_requires_all_mandatory_fields(admin_client):
    client, headers, _ = admin_client
    company = create_company(client, headers)

    for field in ("customer_name", "phone_number", "registration_type", "address", "state", "pincode"):
        payload = {k: v for k, v in CUSTOMER_COMPLETE.items() if k != field}
        create_record(client, headers, "customers", company, payload, 422)
    create_record(client, headers, "customers", company,
                  {**CUSTOMER_COMPLETE, "registration_type": "registered"}, 422)
    create_record(client, headers, "customers", company, {"type": "customer"}, 422)

    for field in ("item_name", "item_type", "type_of_supply", "uom", "is_stock_item"):
        payload = {k: v for k, v in ITEM_TEMP.items() if k != field}
        create_record(client, headers, "items", company, payload, 422)
    for field in ("item_name", "item_type", "type_of_supply", "uom", "is_stock_item",
                  "item_code", "taxability", "gst", "brand", "category"):
        payload = {k: v for k, v in ITEM_MAIN.items() if k != field}
        create_record(client, headers, "items", company, payload, 422)
    create_record(client, headers, "items", company, {"type": "main"}, 422)

    assert client.get("/api/v1/masters/customers", params={"company_id": company}).json()["data"] == []
    assert client.get("/api/v1/masters/items", params={"company_id": company}).json()["data"] == []


def test_customer_codes_are_generated_per_company(admin_client):
    client, headers, _ = admin_client
    first = create_company(client, headers)
    second = create_company(client, headers)

    lead = create_record(client, headers, "customers", first, CUSTOMER_LEAD)
    assert lead["customer_code"] == "CUST-001"
    assert lead["type"] == "lead"
    assert lead["gstin"] is None
    assert lead["company_id"] == first

    assert create_record(client, headers, "customers", first, {
        **CUSTOMER_LEAD, "customer_name": "Lead Two",
    })["customer_code"] == "CUST-002"
    other = create_record(client, headers, "customers", second, {
        **CUSTOMER_COMPLETE, "customer_name": "Second Company Customer",
    })
    assert other["customer_code"] == "CUST-001"
    assert other["type"] == "customer"
    assert create_record(client, headers, "customers", first, {
        **CUSTOMER_COMPLETE, "customer_name": "Customer Three",
    })["customer_code"] == "CUST-003"


def test_customer_validation_conversion_and_editing(admin_client):
    client, headers, _ = admin_client
    company = create_company(client, headers)

    missing = create_record(client, headers, "customers", company,
                            {**CUSTOMER_COMPLETE, "customer_name": "Invalid",
                             "registration_type": "registered"}, 422)
    assert missing["error"]["code"] == "VALIDATION_ERROR"
    create_record(client, headers, "customers", company,
                  {**CUSTOMER_LEAD, "customer_code": "CUST-999"}, 422)
    registered = create_record(client, headers, "customers", company, {
        **CUSTOMER_COMPLETE, "customer_name": "Registered", "registration_type": "registered",
        "gstin": "abcde1234f",
    })
    assert registered["gstin"] == "ABCDE1234F"

    lead = create_record(client, headers, "customers", company, CUSTOMER_LEAD)
    lead_filter = client.get("/api/v1/masters/customers", params={
        "company_id": company, "type": "lead",
    }).json()["data"]
    assert [row["id"] for row in lead_filter] == [lead["id"]]
    convert_url = f"/api/v1/masters/customers/{lead['id']}/convert"
    incomplete = client.patch(convert_url, headers=headers, json={
        "registration_type": "registered",
    })
    assert incomplete.status_code == 422
    stored = client.get(f"/api/v1/masters/customers/{lead['id']}").json()["data"]
    assert stored["type"] == "lead" and stored["registration_type"] is None

    converted = client.patch(convert_url, headers=headers, json={
        "registration_type": "unregistered", "address": "10 Main Road",
        "state": "Tamil Nadu", "pincode": "600001",
    })
    assert converted.status_code == 200
    assert converted.json()["data"]["type"] == "customer"
    assert converted.json()["data"]["customer_code"] == lead["customer_code"]
    assert client.patch(convert_url, headers=headers, json={}).status_code == 422

    complete_lead = create_record(client, headers, "customers", company, {
        **CUSTOMER_COMPLETE, "type": "lead", "customer_name": "Complete Lead",
    })
    assert complete_lead["type"] == "lead"
    promoted = client.patch(f"/api/v1/masters/customers/{complete_lead['id']}/convert",
                            headers=headers, json={})
    assert promoted.status_code == 200
    assert promoted.json()["data"]["type"] == "customer"

    assert patch_record(client, headers, "customers", lead["id"],
                        {"type": "customer"}, 422)
    assert patch_record(client, headers, "customers", registered["id"],
                        {"gstin": None}, 422)["error"]["code"] == "VALIDATION_ERROR"
    updated = patch_record(client, headers, "customers", registered["id"],
                           {"status": "inactive", "customer_name": "  Renamed  "})
    assert updated["customer_name"] == "Renamed"
    assert updated["status"] == "inactive"
    assert client.get(f"/api/v1/masters/customers/{registered['id']}").json()["data"]["gstin"] == "ABCDE1234F"

    active = client.get("/api/v1/masters/customers", params={
        "company_id": company, "status": "active", "search": "Renamed",
    }).json()
    assert active["data"] == []
    inactive = client.get("/api/v1/masters/customers", params={
        "company_id": company, "status": "inactive", "search": "renamed",
    }).json()
    assert [row["id"] for row in inactive["data"]] == [registered["id"]]
    assert inactive["meta"]["pagination"]["total_items"] == 1

    customer_rows = client.get("/api/v1/masters/customers", params={
        "company_id": company, "type": "customer",
    }).json()["data"]
    assert customer_rows and all(row["type"] == "customer" for row in customer_rows)
    lead_rows = client.get("/api/v1/masters/customers", params={
        "company_id": company, "type": "lead",
    }).json()["data"]
    assert lead_rows == []
    assert client.get("/api/v1/masters/customers", params={
        "company_id": company, "type": "other",
    }).status_code == 422


def test_item_validation_uniqueness_conversion_and_search(admin_client):
    client, headers, _ = admin_client
    company = create_company(client, headers)
    other_company = create_company(client, headers)

    temp = create_record(client, headers, "items", company, ITEM_TEMP)
    assert temp["type"] == "temp" and temp["is_stock_item"] is False
    assert temp["item_code"] is None
    assert temp["hsn"] is None
    updated_temp = patch_record(client, headers, "items", temp["id"], {"hsn": "73181500"})
    assert updated_temp["hsn"] == "73181500"

    for field, value in (("item_type", "other"), ("type_of_supply", "other")):
        create_record(client, headers, "items", company, {**ITEM_TEMP, field: value}, 422)
    create_record(client, headers, "items", company, {
        **ITEM_MAIN, "gst": None,
    }, 422)
    create_record(client, headers, "items", company, {
        **ITEM_MAIN, "taxability": None,
    }, 422)

    main = create_record(client, headers, "items", company, ITEM_MAIN)
    assert main["type"] == "main" and main["gst"] == "18"
    create_record(client, headers, "items", company, {
        **ITEM_MAIN, "item_name": "Duplicate", "item_code": "item-1",
    }, 409)
    assert create_record(client, headers, "items", other_company, ITEM_MAIN)["id"] != main["id"]

    convert_url = f"/api/v1/masters/items/{temp['id']}/convert"
    assert client.patch(convert_url, headers=headers, json={
        "item_code": "TEMP-1", "taxability": "nil", "gst": "0", "brand": "B",
    }).status_code == 422
    still_temp = client.get(f"/api/v1/masters/items/{temp['id']}").json()["data"]
    assert still_temp["type"] == "temp" and still_temp["item_code"] is None

    converted = client.patch(convert_url, headers=headers, json={
        "item_code": "TEMP-1", "taxability": "nil", "gst": "0",
        "brand": "B", "category": "C",
    })
    assert converted.status_code == 200
    assert converted.json()["data"]["type"] == "main"
    assert client.patch(convert_url, headers=headers, json={}).status_code == 422

    assert patch_record(client, headers, "items", main["id"], {"type": "temp"}, 422)
    assert patch_record(client, headers, "items", converted.json()["data"]["id"],
                        {"item_code": "ITEM-1"}, 409)["error"]["code"] == "HTTP_409"
    assert patch_record(client, headers, "items", main["id"],
                        {"status": "inactive", "image_url": "https://example.com/item.png"},
                        200)["image_url"] == "https://example.com/item.png"
    assert patch_record(client, headers, "items", main["id"], {"image_url": "http://example.com/x"}, 422)

    found_by_code = client.get("/api/v1/masters/items", params={
        "company_id": company, "search": "item-1", "status": "active",
    }).json()
    assert found_by_code["data"] == []
    found_active = client.get("/api/v1/masters/items", params={
        "company_id": company, "search": "Main", "status": "inactive",
    }).json()
    assert [row["id"] for row in found_active["data"]] == [main["id"]]
    found_temp = client.get("/api/v1/masters/items", params={
        "company_id": company, "search": "TEMP-1",
    }).json()
    assert [row["id"] for row in found_temp["data"]] == [converted.json()["data"]["id"]]
    main_rows = client.get("/api/v1/masters/items", params={
        "company_id": company, "type": "main",
    }).json()["data"]
    assert main_rows and all(row["type"] == "main" for row in main_rows)
    temp_rows = client.get("/api/v1/masters/items", params={
        "company_id": company, "type": "temp",
    }).json()["data"]
    assert temp_rows == []
    assert client.get("/api/v1/masters/items", params={
        "company_id": company, "type": "other",
    }).status_code == 422


def test_item_multipart_image_create_and_replace(admin_client, monkeypatch):
    client, headers, _ = admin_client
    company = create_company(client, headers)
    from app.api.v1.masters import items as item_routes
    monkeypatch.setattr(item_routes, "upload_item_image",
                        lambda image, company_id: ("https://cdn.example.com/item.png", "items/item.png"))
    deleted = []
    monkeypatch.setattr(item_routes, "delete_item_image", lambda path: deleted.append(path))

    form = {
        "type": "temp", "item_name": "Image Item", "item_type": "product",
        "type_of_supply": "goods", "uom": "each", "is_stock_item": "false",
    }
    created = client.post("/api/v1/masters/items/with-image", params={"company_id": company},
                          headers=headers, data=form,
                          files={"image": ("item.png", b"image-bytes", "image/png")})
    assert created.status_code == 201, created.text
    item = created.json()["data"]
    assert item["is_stock_item"] is False
    assert item["image_url"] == "https://cdn.example.com/item.png"
    assert deleted == []

    replaced = client.patch(f"/api/v1/masters/items/{item['id']}/image", headers=headers,
                            files={"image": ("new.png", b"new-bytes", "image/png")})
    assert replaced.status_code == 200
    assert replaced.json()["data"]["image_url"] == "https://cdn.example.com/item.png"
    assert deleted == []

    rejected = client.post("/api/v1/masters/items/with-image", params={"company_id": company},
                           headers=headers, data={**form, "company_id": company},
                           files={"image": ("item.png", b"image-bytes", "image/png")})
    assert rejected.status_code == 422


def test_supplier_validation_and_editing(admin_client):
    client, headers, _ = admin_client
    company = create_company(client, headers)

    unregistered = create_record(client, headers, "suppliers", company, SUPPLIER)
    assert unregistered["gstin"] is None
    create_record(client, headers, "suppliers", company, {
        **SUPPLIER, "supplier_name": "Missing GSTIN", "registration_type": "registered",
    }, 422)
    registered = create_record(client, headers, "suppliers", company, {
        **SUPPLIER, "supplier_name": "Registered", "registration_type": "registered",
        "gstin": "abcde1234f", "pan": "abcde1234f",
    })
    assert (registered["gstin"], registered["pan"]) == ("ABCDE1234F", "ABCDE1234F")

    for missing_field in ("supplier_name", "phone_number", "address", "state", "pincode"):
        create_record(client, headers, "suppliers", company,
                      {k: v for k, v in SUPPLIER.items() if k != missing_field}, 422)

    rejected = patch_record(client, headers, "suppliers", unregistered["id"],
                            {"registration_type": "registered"}, 422)
    assert rejected["error"]["code"] == "VALIDATION_ERROR"
    unchanged = client.get(f"/api/v1/masters/suppliers/{unregistered['id']}").json()["data"]
    assert unchanged["registration_type"] == "unregistered" and unchanged["gstin"] is None

    updated = patch_record(client, headers, "suppliers", unregistered["id"],
                           {"registration_type": "registered", "gstin": "xyzab1234c"})
    assert (updated["registration_type"], updated["gstin"]) == ("registered", "XYZAB1234C")
    patch_record(client, headers, "suppliers", unregistered["id"], {"status": "inactive"})
    listed = client.get("/api/v1/masters/suppliers", params={
        "company_id": company, "status": "inactive", "search": "Supplier One",
    }).json()
    assert [row["id"] for row in listed["data"]] == [unregistered["id"]]


def test_facility_validation_uniqueness_and_status(admin_client):
    client, headers, _ = admin_client
    company = create_company(client, headers)
    other_company = create_company(client, headers)

    warehouse = create_record(client, headers, "facilities", company, FACILITY)
    assert warehouse["type"] == "warehouse"
    store = create_record(client, headers, "facilities", company, {
        "facility_name": "Store One", "type": "store", "address": "20 Main Road",
    })
    assert store["type"] == "store"

    create_record(client, headers, "facilities", company, {**FACILITY, "type": "office"}, 422)
    create_record(client, headers, "facilities", company, {k: v for k, v in FACILITY.items()
                                                           if k != "address"}, 422)
    create_record(client, headers, "facilities", company,
                  {**FACILITY, "facility_name": "warehouse one"}, 409)
    assert create_record(client, headers, "facilities", other_company, FACILITY)["id"] != warehouse["id"]

    assert patch_record(client, headers, "facilities", warehouse["id"],
                        {"type": "store", "status": "inactive"})["type"] == "store"
    assert client.get("/api/v1/masters/facilities", params={
        "company_id": company, "status": "inactive", "search": "warehouse",
    }).json()["data"][0]["id"] == warehouse["id"]
    assert patch_record(client, headers, "facilities", store["id"],
                        {"facility_name": "WAREHOUSE ONE"}, 409)["error"]["code"] == "HTTP_409"


def test_masters_company_scope_permissions_and_validation(admin_client):
    client, headers, _ = admin_client
    company_a = create_company(client, headers)
    company_b = create_company(client, headers)
    record_b = create_record(client, headers, "customers", company_b, CUSTOMER_LEAD)

    permissions = {p["code"]: p["id"] for p in client.get("/api/v1/permissions").json()["data"]}
    role = client.post("/api/v1/roles", params={"company_id": company_a}, headers=headers, json={
        "role_name": "masters-viewer-" + uuid4().hex,
        "permission_ids": [permissions["masters.view"]],
    }).json()["data"]
    login_id = "masters-viewer-" + uuid4().hex
    created = client.post("/api/v1/users", params={"company_id": company_a}, headers=headers, json={
        "user_id": login_id, "name": "Masters Viewer", "password": "correct-password",
        "role_id": role["id"], "permission_ids": [permissions["masters.view"]],
    })
    assert created.status_code == 201

    viewer = TestClient(client.app)
    assert viewer.post("/api/v1/auth/login", json={
        "user_id": login_id, "password": "correct-password",
    }).status_code == 200
    viewer_headers = {"X-CSRF-Token": viewer.cookies["lt_csrf"]}
    record_a = create_record(client, headers, "facilities", company_a, FACILITY)

    assert viewer.get("/api/v1/masters/facilities", params={"company_id": company_a}).status_code == 200
    assert viewer.get(f"/api/v1/masters/facilities/{record_a['id']}").status_code == 200
    assert viewer.get(f"/api/v1/masters/customers/{record_b['id']}").status_code == 404
    assert viewer.patch(f"/api/v1/masters/customers/{record_b['id']}",
                        headers=viewer_headers, json={"customer_name": "Blocked"}).status_code == 404
    assert viewer.post("/api/v1/masters/facilities", params={"company_id": company_a},
                       headers=viewer_headers, json=FACILITY).status_code == 403
    assert viewer.patch(f"/api/v1/masters/facilities/{record_a['id']}",
                        headers=viewer_headers, json={"facility_name": "Blocked"}).status_code == 403
    assert viewer.get("/api/v1/masters/facilities").status_code == 422
    assert viewer.get("/api/v1/masters/facilities", params={"company_id": "bad"}).status_code == 422
    assert viewer.get("/api/v1/masters/facilities", params={"company_id": company_b}).status_code == 404
    assert viewer.post("/api/v1/masters/facilities", params={"company_id": company_b},
                       headers=viewer_headers, json=FACILITY).status_code == 404

    no_access = create_record(client, headers, "customers", company_a, {
        **CUSTOMER_LEAD, "customer_name": "Unrelated",
    })
    other_role = client.post("/api/v1/roles", params={"company_id": company_a}, headers=headers, json={
        "role_name": "no-masters-" + uuid4().hex,
        "permission_ids": [permissions["users.view"]],
    }).json()["data"]
    blocked_login = "no-masters-" + uuid4().hex
    assert client.post("/api/v1/users", params={"company_id": company_a}, headers=headers, json={
        "user_id": blocked_login, "name": "No Masters", "password": "correct-password",
        "role_id": other_role["id"], "permission_ids": [],
    }).status_code == 201
    blocked = TestClient(client.app)
    assert blocked.post("/api/v1/auth/login", json={
        "user_id": blocked_login, "password": "correct-password",
    }).status_code == 200
    blocked_headers = {"X-CSRF-Token": blocked.cookies["lt_csrf"]}
    assert blocked.get(f"/api/v1/masters/customers/{no_access['id']}").status_code == 403
    assert blocked.get(f"/api/v1/masters/customers/{record_b['id']}").status_code == 404
    assert blocked.patch(f"/api/v1/masters/customers/{record_b['id']}",
                         headers=blocked_headers, json={}).status_code == 404
    assert client.post("/api/v1/masters/facilities", params={"company_id": company_a},
                       json=FACILITY).status_code == 403


def test_item_and_customer_search_endpoints_return_lookup_fields(admin_client):
    client, headers, _ = admin_client
    company = create_company(client, headers)
    item = create_record(client, headers, "items", company, {
        **ITEM_MAIN, "item_name": "Searchable Bolt", "item_code": "SEARCH-BOLT",
        "gst": "18", "type_of_supply": "goods", "item_type": "product", "type": "main",
    })
    create_record(client, headers, "items", company, {
        **ITEM_TEMP, "item_name": "Other Service", "type_of_supply": "service",
    })
    item_response = client.get("/api/v1/items/search", params={
        "company_id": company, "type_of_supply": "goods", "item_type": "product",
        "type": "main", "search": "searchable", "page": 1, "page_size": 5,
    })
    assert item_response.status_code == 200, item_response.text
    item_data = item_response.json()["data"]
    assert len(item_data) == 1
    assert item_data[0] == {
        "id": item["id"], "name": "Searchable Bolt", "type_of_supply": "goods",
        "item_type": "product", "type": "main", "gst": "18",
    }
    assert item_response.json()["meta"]["pagination"]["total_items"] == 1

    customer = create_record(client, headers, "customers", company, {
        **CUSTOMER_COMPLETE, "customer_name": "Searchable Customer",
    })
    create_record(client, headers, "customers", company, {
        **CUSTOMER_LEAD, "customer_name": "Other Lead", "status": "inactive",
    })
    customer_response = client.get("/api/v1/customers/search", params={
        "company_id": company, "type": "customer", "status": "active", "search": "searchable",
    })
    assert customer_response.status_code == 200, customer_response.text
    assert customer_response.json()["data"] == [{
        "id": customer["id"], "name": "Searchable Customer", "type": "customer", "status": "active",
    }]
    assert set(customer_response.json()["data"][0]) == {"id", "name", "type", "status"}
