"""Sales flow checks against a disposable PostgreSQL database, without provider calls."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, select

from test_masters_integration import (
    CUSTOMER_COMPLETE,
    ITEM_MAIN,
    admin_client as admin_client,
    create_record,
)
from app.core.security import decode_access_token
from app.db.session import create_session
from app.integrations.gemini_extraction import ExtractedItem
from app.models.access import Role, User, UserCompanyMembership, role_superiors
from app.models.sales import Extraction, SalesReference
from app.workers.extraction_worker import claim_job, complete_job, fail_job, process_once


def seed(client, headers, company):
    customer = create_record(client, headers, "customers", company, CUSTOMER_COMPLETE)
    item = create_record(
        client,
        headers,
        "items",
        company,
        {**ITEM_MAIN, "item_code": uuid4().hex, "item_name": "Cable " + uuid4().hex},
    )
    user = decode_access_token(client.cookies["lt_access"])["sub"]
    return customer, item, user


def enquiry(client, headers, company, customer, user, items=None):
    response = client.post(
        "/api/v1/enquiries",
        params={"company_id": company},
        headers=headers,
        json={
            "customer_id": customer["id"],
            "sales_executive_id": user,
            "enquiry_date": "2026-12-19",
            "items": items or [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def upload(client, headers, enquiry_id, monkeypatch, count=1):
    from app.services import extraction_service as extraction

    monkeypatch.setattr(
        extraction,
        "upload_requirement",
        lambda *args: ("test/" + uuid4().hex, "https://example.supabase.co/file"),
    )
    response = client.post(
        f"/api/v1/enquiries/{enquiry_id}/extractions",
        headers=headers,
        files=[
            ("files", (f"requirements-{i}.txt", b"Cable 10", "text/plain")) for i in range(count)
        ],
    )
    assert response.status_code == 202, response.text
    return response.json()["data"]


def test_enquiry_draft_nested_patch_and_generated_zero_price_quotation(admin_client):
    client, headers, company = admin_client
    customer, item, user = seed(client, headers, company)
    created = enquiry(client, headers, company, customer, user)
    assert created["items"] == [] and created["ref_id"]
    url = f"/api/v1/enquiries/{created['id']}"
    assert client.patch(url + "/submit", headers=headers).status_code == 422
    patched = client.patch(
        url, headers=headers, json={"items": [{"item_id": item["id"], "qty": "2"}]}
    )
    assert patched.status_code == 200, patched.text
    line = patched.json()["data"]["items"][0]
    assert "created_at" not in line and line["item_name"] == item["item_name"]
    assert (
        client.patch(url, headers=headers, json={"items": []}).json()["data"]["items"][0]["id"]
        == line["id"]
    )
    updated = client.patch(url, headers=headers, json={"items": [{"id": line["id"], "qty": "3"}]})
    assert updated.json()["data"]["items"][0]["qty"] == "3.000"
    submitted = client.patch(url + "/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    quotation_id = submitted.json()["data"]["quotation_id"]
    quotation = client.get(f"/api/v1/quotations/{quotation_id}").json()["data"]
    assert quotation["ref_id"] == created["ref_id"]
    assert quotation["items"][0]["price"] == "0.00"
    assert client.patch(url, headers=headers, json={}).status_code == 409
    assert (
        client.patch(url + "/cancel", headers=headers, json={"reason": "test"}).status_code == 409
    )
    detail = client.get(url).json()
    assert detail["data"]["customer_name"] == customer["customer_name"]
    assert "reference" not in detail["data"]
    assert detail["meta"]["pagination"]["total_items"] == 1
    assert client.get(url + "/items").status_code == 404


def test_failed_creation_rolls_back_reference_and_scope_checks(admin_client):
    client, headers, company = admin_client
    customer, _, user = seed(client, headers, company)
    with create_session() as db:
        before = db.scalar(select(func.count()).select_from(SalesReference))
    response = client.post(
        "/api/v1/enquiries",
        headers=headers,
        params={"company_id": company},
        json={
            "customer_id": customer["id"],
            "sales_executive_id": user,
            "enquiry_date": "2026-12-19",
            "items": [{"item_id": str(uuid4()), "qty": "1"}],
        },
    )
    assert response.status_code == 422
    with create_session() as db:
        assert db.scalar(select(func.count()).select_from(SalesReference)) == before
    assert client.post("/api/v1/enquiries", headers=headers, json={}).status_code == 422
    assert client.get("/api/v1/enquiries").status_code == 422


def test_worker_order_matching_final_quantity_and_stale_lease(admin_client, monkeypatch):
    client, headers, company = admin_client
    customer, item, user = seed(client, headers, company)
    created = enquiry(client, headers, company, customer, user)
    files = upload(client, headers, created["id"], monkeypatch, 2)
    url = f"/api/v1/enquiries/{created['id']}"
    assert client.patch(url + "/submit", headers=headers).status_code == 409
    assert (
        client.patch(url + "/cancel", headers=headers, json={"reason": "test"}).status_code == 409
    )
    job = claim_job()
    assert str(job["id"]) == files[0]["id"]
    assert claim_job() is None
    parsed = [
        ExtractedItem(sku_code=item["item_code"], sku_name="Extracted name", qty=Decimal("8"))
    ]
    assert complete_job(job, parsed)
    assert not complete_job(job, parsed)
    assert process_once(
        fetch=lambda _: b"data",
        extract=lambda *_: [
            ExtractedItem(sku_code=None, sku_name=item["item_name"], qty=Decimal("2"))
        ],
    )
    rows = client.get(url).json()["data"]["items"]
    assert [row["line_number"] for row in rows] == [1, 2]
    assert all(row["qty"] is None and row["match_status"] == "matched" for row in rows)
    assert rows[0]["extracted_qty"] == "8.000"
    assert rows[0]["extracted_item_name"] == "Extracted name"
    assert client.patch(url + "/submit", headers=headers).status_code == 422


def test_three_attempts_and_manual_retry_preserve_lifetime_count(admin_client, monkeypatch):
    client, headers, company = admin_client
    customer, _, user = seed(client, headers, company)
    created = enquiry(client, headers, company, customer, user)
    row = upload(client, headers, created["id"], monkeypatch)[0]
    for attempt in range(3):
        with create_session() as db:
            record = db.get(Extraction, UUID(row["id"]))
            record.next_attempt_at = None
            db.commit()
        job = claim_job()
        assert job is not None
        fail_job(job, "Example failure")
    status = client.get(f"/api/v1/extractions/{row['id']}").json()["data"]
    assert status["status"] == "failed" and status["attempt_count"] == 3
    retried = client.post(f"/api/v1/extractions/{row['id']}/retry", headers=headers)
    assert retried.status_code == 202
    job = claim_job()
    with create_session() as db:
        record = db.get(Extraction, UUID(row["id"]))
        assert record.attempt_count == 4 and record.cycle_attempts == 1
        record.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    recovered = claim_job()
    assert recovered["token"] != job["token"]
    assert complete_job(job, []) is False
    assert complete_job(recovered, []) is True


def test_quotation_discount_tax_and_submission_lock(admin_client):
    client, headers, company = admin_client
    customer, item, user = seed(client, headers, company)
    response = client.post(
        "/api/v1/quotations",
        headers=headers,
        params={"company_id": company},
        json={
            "customer_id": customer["id"],
            "sales_executive_id": user,
            "quotation_date": "2026-12-19",
            "items": [{"item_id": item["id"], "qty": "10", "price": "100"}],
        },
    )
    assert response.status_code == 201, response.text
    q = response.json()["data"]
    assert q["tax_amount"] == "180.00"
    url = f"/api/v1/quotations/{q['id']}"
    patched = client.patch(url, headers=headers, json={"discount_amount": "100"})
    assert patched.status_code == 200, patched.text
    data = patched.json()["data"]
    assert data["taxable_amount"] == "900.00" and data["tax_amount"] == "162.00"
    assert data["order_value"] == "1062.00"
    assert client.patch(url, headers=headers, json={"discount_amount": "1001"}).status_code == 422
    assert client.get(url).json()["data"]["discount_amount"] == "100.00"
    assert client.patch(url + "/submit", headers=headers).status_code == 200
    assert client.patch(url, headers=headers, json={"discount_amount": "0"}).status_code == 409
    assert (
        client.patch(url + "/cancel", headers=headers, json={"reason": "test"}).status_code == 409
    )


def test_reference_direct_superior_backup_visibility_without_module_permissions(admin_client):
    client, headers, company = admin_client
    customer, _, _ = seed(client, headers, company)
    with create_session() as db:
        subordinate = Role(role_name=uuid4().hex, company_id=UUID(company), status="active")
        superior = Role(role_name=uuid4().hex, company_id=UUID(company), status="active")
        db.add_all([subordinate, superior])
        db.flush()
        db.execute(
            role_superiors.insert().values(role_id=subordinate.id, superior_role_id=superior.id)
        )
        users = [
            User(
                user_id=uuid4().hex,
                name=f"Executive {i}",
                password_hash="unused",
                role_id=role.id,
                status="active",
                token_version=0,
            )
            for i, role in enumerate([subordinate, superior, subordinate, subordinate])
        ]
        db.add_all(users)
        db.flush()
        for user in users:
            db.add(UserCompanyMembership(user_id=user.id, company_id=UUID(company)))
        db.commit()
        executive_id, superior_id, backup_id, outsider_id = [u.id for u in users]
    payload = {
        "customer_id": customer["id"],
        "sales_executive_id": str(executive_id),
        "backup_executive_id": [str(backup_id)],
        "enquiry_date": "2026-12-19",
    }
    response = client.post(
        "/api/v1/enquiries", headers=headers, params={"company_id": company}, json=payload
    )
    assert response.status_code == 201, response.text
    ref_id = response.json()["data"]["ref_id"]
    from app.api.auth_dependencies import get_current_user
    from app.api.dependencies import get_db
    from fastapi import Depends

    for user_id, allowed in [
        (executive_id, True),
        (superior_id, True),
        (backup_id, True),
        (outsider_id, False),
    ]:

        def actor(db=Depends(get_db), selected=user_id):
            return db.get(User, selected)

        client.app.dependency_overrides[get_current_user] = actor
        listed = client.get("/api/v1/references", params={"company_id": company})
        assert listed.status_code == 200, listed.text
        assert (ref_id in [r["id"] for r in listed.json()["data"]]) == allowed
        assert client.get(f"/api/v1/references/{ref_id}").status_code == (200 if allowed else 404)
    client.app.dependency_overrides.clear()


def test_lead_and_temp_quotation_submission_validation_and_foreign_lines(admin_client):
    from test_masters_integration import CUSTOMER_LEAD, ITEM_TEMP, create_company

    client, headers, company = admin_client
    customer = create_record(client, headers, "customers", company, CUSTOMER_LEAD)
    item = create_record(client, headers, "items", company, ITEM_TEMP)
    user = decode_access_token(client.cookies["lt_access"])["sub"]
    response = client.post(
        "/api/v1/quotations",
        headers=headers,
        params={"company_id": company},
        json={
            "customer_id": customer["id"],
            "sales_executive_id": user,
            "quotation_date": "2026-12-19",
            "items": [{"item_id": item["id"], "qty": "1"}],
        },
    )
    assert response.status_code == 201, response.text
    url = f"/api/v1/quotations/{response.json()['data']['id']}"
    assert client.patch(url + "/submit", headers=headers).status_code == 422
    assert client.get(url).json()["data"]["status"] == "draft"
    first = enquiry(client, headers, company, customer, user, [{"item_id": item["id"], "qty": "1"}])
    second = enquiry(client, headers, company, customer, user)
    other_company = create_company(client, headers)
    outside_item = create_record(client, headers, "items", other_company, ITEM_TEMP)
    second_url = f"/api/v1/enquiries/{second['id']}"
    assert (
        client.patch(
            second_url,
            headers=headers,
            json={"items": [{"id": first["items"][0]["id"], "qty": "3"}]},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            second_url,
            headers=headers,
            json={"items": [{"item_id": outside_item["id"], "qty": "3"}]},
        ).status_code
        == 422
    )
    assert client.get(second_url).json()["data"]["items"] == []


def test_mixed_gst_discount_before_tax_and_detail_pagination(admin_client):
    client, headers, company = admin_client
    customer, first, user = seed(client, headers, company)
    second = create_record(
        client, headers, "items", company, {**ITEM_MAIN, "item_code": uuid4().hex, "gst": "5"}
    )
    response = client.post(
        "/api/v1/quotations",
        headers=headers,
        params={"company_id": company},
        json={
            "customer_id": customer["id"],
            "sales_executive_id": user,
            "quotation_date": "2026-12-19",
            "items": [
                {"item_id": first["id"], "qty": "1", "price": "600"},
                {"item_id": second["id"], "qty": "1", "price": "400"},
            ],
        },
    )
    assert response.status_code == 201, response.text
    url = f"/api/v1/quotations/{response.json()['data']['id']}"
    result = client.patch(url, headers=headers, json={"discount_amount": "100"})
    assert result.status_code == 200, result.text
    data = result.json()["data"]
    assert [r["taxable_amount"] for r in data["items"]] == ["540.00", "360.00"]
    assert data["tax_amount"] == "115.20" and data["order_value"] == "1015.20"
    detail = client.get(url, params={"page": 2, "page_size": 1}).json()
    assert len(detail["data"]["items"]) == 1
    assert detail["meta"]["pagination"]["total_items"] == 2
    assert client.get(url + "/items").json()["meta"]["pagination"]["total_items"] == 2


def test_upload_failure_cleans_objects_and_preserves_database(admin_client, monkeypatch):
    from app.services import extraction_service as routes

    client, headers, company = admin_client
    customer, _, user = seed(client, headers, company)
    created = enquiry(client, headers, company, customer, user)
    deleted = []
    monkeypatch.setattr(
        routes, "upload_requirement", lambda *args: ("uploaded-key", "https://example.com/file")
    )
    monkeypatch.setattr(routes, "delete_requirement", deleted.append)
    response = client.post(
        f"/api/v1/enquiries/{created['id']}/extractions",
        headers=headers,
        files=[
            ("files", ("valid.txt", b"Cable", "text/plain")),
            ("files", ("invalid.exe", b"invalid", "application/octet-stream")),
        ],
    )
    assert response.status_code == 422
    assert deleted == ["uploaded-key"]
    assert client.get(f"/api/v1/enquiries/{created['id']}/extractions").json()["data"] == []


def test_concurrent_workers_do_not_claim_same_enquiry(admin_client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    client, headers, company = admin_client
    customer, _, user = seed(client, headers, company)
    created = enquiry(client, headers, company, customer, user)
    rows = upload(client, headers, created["id"], monkeypatch, 2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = list(pool.map(lambda _: claim_job(), range(2)))
    claimed = [job for job in jobs if job is not None]
    assert len(claimed) == 1 and str(claimed[0]["id"]) == rows[0]["id"]
    complete_job(claimed[0], [])
    second = claim_job()
    assert str(second["id"]) == rows[1]["id"]
    complete_job(second, [])


def test_overflowing_line_amount_is_validation_error(admin_client):
    client, headers, company = admin_client
    customer, item, user = seed(client, headers, company)
    response = client.post(
        "/api/v1/quotations",
        headers=headers,
        params={"company_id": company},
        json={
            "customer_id": customer["id"],
            "sales_executive_id": user,
            "quotation_date": "2026-12-19",
            "items": [
                {"item_id": item["id"], "qty": "999999999999.999", "price": "9999999999999999.99"}
            ],
        },
    )
    assert response.status_code == 422, response.text


def test_quotation_splits_create_patch_and_detail(admin_client):
    client, headers, company = admin_client
    customer, item, user = seed(client, headers, company)
    created = client.post(
        "/api/v1/quotations",
        params={"company_id": company},
        headers=headers,
        json={
            "customer_id": customer["id"],
            "sales_executive_id": user,
            "quotation_date": "2026-12-19",
            "items": [
                {
                    "item_id": item["id"],
                    "qty": "5",
                    "price": "100",
                    "splits": [
                        {"split_key": "warehouse", "qty": "2"},
                        {"split_key": "store", "qty": "3"},
                    ],
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    quotation = created.json()["data"]
    line = quotation["items"][0]
    assert {s["split_key"] for s in line["splits"]} == {"store", "warehouse"}
    assert sum(Decimal(s["qty"]) for s in line["splits"]) == Decimal("5")
    url = f"/api/v1/quotations/{quotation['id']}"
    assert len(client.get(url).json()["data"]["items"][0]["splits"]) == 2
    assert len(client.get(url + "/items").json()["data"][0]["splits"]) == 2
    retained = client.patch(
        url, headers=headers, json={"items": [{"id": line["id"], "price": "120"}]}
    )
    assert retained.status_code == 200, retained.text
    assert len(retained.json()["data"]["items"][0]["splits"]) == 2
    duplicate = client.patch(
        url,
        headers=headers,
        json={
            "items": [
                {
                    "id": line["id"],
                    "splits": [
                        {"split_key": "store", "qty": "2"},
                        {"split_key": "store", "qty": "3"},
                    ],
                }
            ]
        },
    )
    assert duplicate.status_code == 422
    failed = client.patch(
        url,
        headers=headers,
        json={"items": [{"id": line["id"], "splits": [{"split_key": "warehouse", "qty": "4"}]}]},
    )
    assert failed.status_code == 422
    assert len(client.get(url).json()["data"]["items"][0]["splits"]) == 2
    updated = client.patch(
        url,
        headers=headers,
        json={"items": [{"id": line["id"], "splits": [{"split_key": "warehouse", "qty": "5"}]}]},
    )
    assert updated.status_code == 200, updated.text
    assert [s["split_key"] for s in updated.json()["data"]["items"][0]["splits"]] == ["warehouse"]
    assert (
        client.patch(
            url, headers=headers, json={"items": [{"id": line["id"], "qty": "6"}]}
        ).status_code
        == 422
    )
    cleared = client.patch(url, headers=headers, json={"items": [{"id": line["id"], "splits": []}]})
    assert cleared.status_code == 200 and cleared.json()["data"]["items"][0]["splits"] == []
