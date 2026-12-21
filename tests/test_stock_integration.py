"""PostgreSQL integration checks for company-scoped stock workflows."""
from uuid import uuid4

from fastapi.testclient import TestClient

from test_masters_integration import admin_client as admin_client  # noqa: F401
from test_masters_integration import create_company


def _master(client, headers, company_id, resource, payload):
    response = client.post(
        f"/api/v1/masters/{resource}", params={"company_id": company_id},
        headers=headers, json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _stock_item(client, headers, company_id):
    return _master(client, headers, company_id, "items", {
        "type": "main", "item_name": "Stock item " + uuid4().hex[:8],
        "item_code": "STOCK-" + uuid4().hex[:8], "item_type": "product",
        "type_of_supply": "goods", "uom": "each", "is_stock_item": True,
        "taxability": "taxable", "gst": "18", "brand": "Example", "category": "General",
    })


def _facility(client, headers, company_id, name):
    return _master(client, headers, company_id, "facilities", {
        "facility_name": name + "-" + uuid4().hex[:8],
        "type": "warehouse", "address": "1 Main Road",
    })


def test_grn_idempotency_and_submission_updates_inventory(admin_client):
    client, headers, _ = admin_client
    company_id = create_company(client, headers)
    supplier = _master(client, headers, company_id, "suppliers", {
        "supplier_name": "Supplier " + uuid4().hex[:8], "phone_number": "123",
        "registration_type": "unregistered", "address": "1 Main Road",
        "state": "Tamil Nadu", "pincode": "600001",
    })
    facility = _facility(client, headers, company_id, "Warehouse")
    item = _stock_item(client, headers, company_id)
    payload = {
        "idempotency": uuid4().hex,
        "supplier_id": supplier["id"],
        "grn_date": "2026-05-10",
        "invoice_value": None,
        "items": [{
            "item_id": item["id"], "qty": "5.000", "price": None,
            "facility_breakdown": [{"facility_id": facility["id"], "qty": "5.000"}],
        }],
    }
    created = client.post("/api/v1/stock/grns", params={"company_id": company_id},
                          headers=headers, json=payload)
    assert created.status_code == 201, created.text
    grn = created.json()["data"]
    assert grn["status"] == "DRAFT" and grn["invoice_value"] is None
    assert client.post("/api/v1/stock/grns", params={"company_id": company_id},
                       headers=headers, json=payload).json()["data"]["id"] == grn["id"]

    inventory_url = "/api/v1/stock/inventory"
    before = client.get(inventory_url, params={"company_id": company_id}).json()["data"]
    assert before == []
    submitted = client.post(f"/api/v1/stock/grns/{grn['id']}/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["data"]["status"] == "SUBMITTED"
    after = client.get(inventory_url, params={
        "company_id": company_id, "facility_id": facility["id"], "item_id": item["id"],
    }).json()["data"]
    assert len(after) == 1 and str(after[0]["facilities"][0]["on_hand"]) == "5.000"
    movements = client.get("/api/v1/stock/movements", params={
        "company_id": company_id, "item_id": item["id"],
    }).json()["data"]
    assert len(movements) == 1 and movements[0]["item_id"] == item["id"]
    changed = {**payload, "invoice_value": "10.00"}
    conflict = client.post("/api/v1/stock/grns", params={"company_id": company_id},
                           headers=headers, json=changed)
    assert conflict.status_code == 409
    cannot_cancel = client.post(f"/api/v1/stock/grns/{grn['id']}/cancel", headers=headers,
                                json={"reason": "No longer needed"})
    assert cannot_cancel.status_code == 409


def test_draft_grn_cancellation_requires_reason(admin_client):
    client, headers, _ = admin_client
    company_id = create_company(client, headers)
    created = client.post("/api/v1/stock/grns", params={"company_id": company_id},
                          headers=headers, json={"idempotency": uuid4().hex})
    assert created.status_code == 201, created.text
    grn_id = created.json()["data"]["id"]
    assert client.post(f"/api/v1/stock/grns/{grn_id}/cancel", headers=headers,
                       json={}).status_code == 422
    cancelled = client.post(f"/api/v1/stock/grns/{grn_id}/cancel", headers=headers,
                            json={"reason": "Entered by mistake"})
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["data"]["status"] == "CANCELLED"


def test_draft_patch_list_and_detail_endpoints(admin_client):
    client, headers, _ = admin_client
    company_id = create_company(client, headers)
    supplier = _master(client, headers, company_id, "suppliers", {
        "supplier_name": "Supplier " + uuid4().hex[:8], "phone_number": "123",
        "registration_type": "unregistered", "address": "1 Main Road",
        "state": "Tamil Nadu", "pincode": "600001",
    })
    facility = _facility(client, headers, company_id, "Warehouse")
    item = _stock_item(client, headers, company_id)
    grn_create = client.post("/api/v1/stock/grns", params={"company_id": company_id},
                             headers=headers, json={"idempotency": uuid4().hex})
    assert grn_create.status_code == 201
    grn_id = grn_create.json()["data"]["id"]
    grn_patch = client.patch(f"/api/v1/stock/grns/{grn_id}", headers=headers, json={
        "supplier_id": supplier["id"], "grn_date": "2026-05-12",
        "items": [{"item_id": item["id"], "qty": "2.000",
                   "facility_breakdown": [{"facility_id": facility["id"], "qty": "2.000"}]}],
    })
    assert grn_patch.status_code == 200, grn_patch.text
    assert grn_patch.json()["data"]["no_of_items"] == 1
    assert client.get(f"/api/v1/stock/grns/{grn_id}").json()["data"]["items"][0]["item_id"] == item["id"]
    listed_grns = client.get("/api/v1/stock/grns", params={
        "company_id": company_id, "status": "DRAFT", "page": 1, "page_size": 1,
    }).json()
    assert listed_grns["data"][0]["id"] == grn_id
    assert listed_grns["meta"]["pagination"]["page_size"] == 1

    transfer_create = client.post("/api/v1/stock/transfers", params={"company_id": company_id},
                                  headers=headers, json={})
    assert transfer_create.status_code == 201
    transfer_id = transfer_create.json()["data"]["id"]
    transfer_patch = client.patch(f"/api/v1/stock/transfers/{transfer_id}", headers=headers,
                                  json={"items": [{"item_id": item["id"],
                                      "from_facility": facility["id"],
                                      "to_facility": _facility(client, headers, company_id, "Destination")["id"],
                                      "qty": "1.000"}]})
    assert transfer_patch.status_code == 200, transfer_patch.text
    assert transfer_patch.json()["data"]["no_of_items"] == 1
    assert client.get(f"/api/v1/stock/transfers/{transfer_id}").json()["data"]["items"][0]["item_id"] == item["id"]
    listed_transfers = client.get("/api/v1/stock/transfers", params={
        "company_id": company_id, "status": "DRAFT", "page_size": 1,
    }).json()
    assert listed_transfers["data"][0]["id"] == transfer_id


def test_adjustment_and_transfer_are_atomic_and_prevent_negative_stock(admin_client):
    client, headers, _ = admin_client
    company_id = create_company(client, headers)
    source = _facility(client, headers, company_id, "Source")
    destination = _facility(client, headers, company_id, "Destination")
    item = _stock_item(client, headers, company_id)
    adjustment_url = "/api/v1/stock/adjustments"
    negative = client.post(adjustment_url, params={"company_id": company_id}, headers=headers,
                          json={"facility_id": source["id"], "item_id": item["id"],
                                "qty_adjusted": "-1", "reason": "Correction"})
    assert negative.status_code == 409
    opening = client.post(adjustment_url, params={"company_id": company_id}, headers=headers,
                         json={"facility_id": source["id"], "item_id": item["id"],
                               "qty_adjusted": "5", "reason": "Opening count"})
    assert opening.status_code == 201, opening.text
    assert opening.json()["data"]["adjustment_number"].startswith("ADJ-")
    assert opening.json()["data"]["adjustment_number"].endswith("-001")

    transfer = client.post("/api/v1/stock/transfers", params={"company_id": company_id},
                           headers=headers, json={"items": [{
                               "item_id": item["id"], "from_facility": source["id"],
                               "to_facility": destination["id"], "qty": "3",
                           }]})
    assert transfer.status_code == 201, transfer.text
    draft = transfer.json()["data"]
    assert draft["status"] == "DRAFT" and draft["transfer_number"].startswith("TRS-")
    assert draft["transfer_number"].endswith("-001")
    second_draft = client.post("/api/v1/stock/transfers", params={"company_id": company_id},
                               headers=headers, json={})
    assert second_draft.status_code == 201, second_draft.text
    assert second_draft.json()["data"]["transfer_number"].endswith("-002")
    assert client.get("/api/v1/stock/inventory", params={
        "company_id": company_id, "facility_id": destination["id"],
    }).json()["data"] == []
    submitted = client.post(f"/api/v1/stock/transfers/{draft['id']}/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    source_balance = client.get("/api/v1/stock/inventory", params={
        "company_id": company_id, "facility_id": source["id"], "item_id": item["id"],
    }).json()["data"][0]["facilities"][0]["on_hand"]
    destination_balance = client.get("/api/v1/stock/inventory", params={
        "company_id": company_id, "facility_id": destination["id"], "item_id": item["id"],
    }).json()["data"][0]["facilities"][0]["on_hand"]
    assert str(source_balance) == "2.000" and str(destination_balance) == "3.000"
    submitted_again = client.post(f"/api/v1/stock/transfers/{draft['id']}/submit", headers=headers)
    assert submitted_again.status_code == 409


def test_nonstock_items_are_rejected_from_inventory_adjustments(admin_client):
    client, headers, _ = admin_client
    company_id = create_company(client, headers)
    facility = _facility(client, headers, company_id, "Warehouse")
    nonstock_item = _master(client, headers, company_id, "items", {
        "type": "main", "item_name": "Service " + uuid4().hex[:8],
        "item_code": "SERVICE-" + uuid4().hex[:8], "item_type": "product",
        "type_of_supply": "service", "uom": "each", "is_stock_item": False,
        "taxability": "non-taxable", "gst": "0", "brand": "Example", "category": "Service",
    })
    response = client.post("/api/v1/stock/adjustments", params={"company_id": company_id},
                           headers=headers, json={
                               "facility_id": facility["id"], "item_id": nonstock_item["id"],
                               "qty_adjusted": "1", "reason": "Should be rejected",
                           })
    assert response.status_code == 422


def test_stock_permissions_and_company_scope(admin_client):
    client, headers, _ = admin_client
    company_id = create_company(client, headers)
    other_company_id = create_company(client, headers)
    permissions = client.get("/api/v1/permissions", params={"page_size": 100}).json()["data"]
    view_id = next(permission["id"] for permission in permissions if permission["code"] == "stock.view")
    role_response = client.post("/api/v1/roles", params={"company_id": company_id}, headers=headers,
                                json={"role_name": "stock-view-" + uuid4().hex,
                                      "permission_ids": [view_id]})
    assert role_response.status_code == 201, role_response.text
    user_id = "stock-viewer-" + uuid4().hex
    user_response = client.post("/api/v1/users", params={"company_id": company_id}, headers=headers,
                                json={"user_id": user_id, "name": "Stock Viewer",
                                      "password": "correct-password", "role_id": role_response.json()["data"]["id"],
                                      "permission_ids": [view_id]})
    assert user_response.status_code == 201, user_response.text

    viewer = TestClient(client.app)
    login = viewer.post("/api/v1/auth/login", json={"user_id": user_id, "password": "correct-password"})
    assert login.status_code == 200
    viewer_headers = {"X-CSRF-Token": viewer.cookies["lt_csrf"]}
    assert "stock.view" in login.json()["data"]["permissions"]
    assert "stock.manage" not in login.json()["data"]["permissions"]
    assert viewer.get("/api/v1/stock/inventory", params={"company_id": company_id}).status_code == 200
    denied = viewer.post("/api/v1/stock/adjustments", params={"company_id": company_id},
                         headers=viewer_headers, json={
                             "facility_id": "11111111-1111-4111-8111-111111111111",
                             "item_id": "22222222-2222-4222-8222-222222222222",
                             "qty_adjusted": "1", "reason": "Permission check",
                         })
    assert denied.status_code == 403
    assert viewer.get("/api/v1/stock/inventory", params={"company_id": other_company_id}).status_code == 404
