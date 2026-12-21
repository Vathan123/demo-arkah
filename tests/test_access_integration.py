"""Integration checks; TEST_DATABASE_URL must point to a disposable migrated PostgreSQL database."""
import os
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import create_session, get_engine
from app.models.access import Role, User, UserCompanyMembership
from app.models.company import Company
from app.models.permission import Permission


@pytest.fixture
def client_and_admin(monkeypatch):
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
        identity = "test-" + uuid4().hex
        user = User(user_id=identity, name="Test Admin",
                    role_id=role.id, password_hash=hash_password("correct-password"),
                    status="active", token_version=0)
        db.add(user)
        db.flush()
        db.add(UserCompanyMembership(user_id=user.id, company_id=company.id))
        db.commit()
        company_id = str(company.id)
    yield TestClient(app), company_id, identity
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


def role_payload(name, permission_code="users.view"):
    with create_session() as db:
        permission_id = db.scalar(select(Permission.id).where(Permission.code == permission_code))
    return {"role_name": name, "permission_ids": [str(permission_id)]}


def test_login_csrf_user_and_audit(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    assert login.status_code == 200
    assert str(UUID(login.json()["data"]["user"]["id"])) == login.json()["data"]["user"]["id"]
    permissions = login.json()["data"]["permissions"]
    assert "users.view" in permissions
    assert all(isinstance(code, str) for code in permissions)
    assert "permissions" not in login.json()["data"]["user"]
    login_user = login.json()["data"]["user"]
    assert {"id": company_id, "company_name": "Arkah"} in login_user["companies"]
    assert login_user["company_name"] == login_user["companies"][0]["company_name"]
    assert "HttpOnly" in login.headers["set-cookie"]
    from app.core.security import decode_access_token
    claims = decode_access_token(client.cookies["lt_access"])
    assert claims["id"] == login.json()["data"]["user"]["id"]
    assert claims["role"] == "super-admin"
    token = client.cookies["lt_csrf"]
    assert client.post(f"/api/v1/roles?company_id={company_id}", json=role_payload("blocked")).status_code == 403
    role_name = "role-" + uuid4().hex
    role = client.post(f"/api/v1/roles?company_id={company_id}", headers={"X-CSRF-Token": token},
                       json=role_payload(role_name))
    assert role.status_code == 201
    created = client.post(f"/api/v1/users?company_id={company_id}", headers={"X-CSRF-Token": token}, json={
        "user_id": "u-" + uuid4().hex, "name": "Test User",
        "password": "user-password", "role_id": role.json()["data"]["id"],
        "permission_ids": []})
    assert created.status_code == 201
    assert created.json()["data"]["company_id"] == company_id
    assert "password_hash" not in created.text and "user-password" not in created.text
    assert client.get("/api/v1/permissions").status_code == 200
    assert client.get(f"/api/v1/logins?company_id={company_id}").json()["data"][0]["daily_login_count"] >= 1
    assert client.get(f"/api/v1/logins/first?company_id={company_id}").status_code == 200


def test_failed_login_rate_limit(client_and_admin):
    client, company_id, identity = client_and_admin
    payload = {"user_id": identity, "password": "wrong"}
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json=payload).status_code == 401
    blocked = client.post("/api/v1/auth/login", json=payload)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert int(blocked.headers["Retry-After"]) > 0


def test_ip_limit_is_independent(client_and_admin, monkeypatch):
    client, company_id, identity = client_and_admin
    monkeypatch.setenv("JWT_SECRET", "other-test-" + uuid4().hex)
    monkeypatch.setenv("LOGIN_IP_REQUESTS", "2")
    get_settings.cache_clear()
    for suffix in ("first", "second"):
        result = client.post("/api/v1/auth/login", json={"user_id": identity + suffix, "password": "wrong"})
        assert result.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    assert blocked.status_code == 429


def test_company_scope_and_permission_enforcement(client_and_admin):
    client, company_id, identity = client_and_admin
    client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    csrf = client.cookies["lt_csrf"]
    headers = {"X-CSRF-Token": csrf}
    role = client.post(f"/api/v1/roles?company_id={company_id}", headers=headers,
                       json=role_payload("restricted-" + uuid4().hex)).json()["data"]
    permissions = client.get("/api/v1/permissions").json()["data"]
    view = next(item["id"] for item in permissions if item["code"] == "users.view")
    uid = "restricted-" + uuid4().hex
    created = client.post(f"/api/v1/users?company_id={company_id}", headers=headers, json={
        "user_id": uid, "name": "Restricted",
        "password": "restricted-password", "role_id": role["id"], "permission_ids": [view]})
    assert created.status_code == 201
    company = client.post("/api/v1/companies", headers=headers,
                          json={"company_name": "other-" + uuid4().hex}).json()["data"]
    other_role = client.post("/api/v1/roles", params={"company_id": company["id"]}, headers=headers,
                             json=role_payload("other-role-" + uuid4().hex)).json()["data"]
    with create_session() as db:
        other_user = User(user_id="other-" + uuid4().hex, name="Other",
                          password_hash=hash_password("other-password"), role_id=UUID(other_role["id"]),
                          status="active", token_version=0)
        db.add(other_user)
        db.flush()
        db.add(UserCompanyMembership(user_id=other_user.id, company_id=UUID(company["id"])))
        db.commit()
        other_id = str(other_user.id)
    restricted = TestClient(client.app)
    restricted_login = restricted.post("/api/v1/auth/login", json={"user_id": uid, "password": "restricted-password"})
    assert restricted_login.status_code == 200
    assert restricted_login.json()["data"]["permissions"] == ["users.view"]
    assert "permissions" not in restricted_login.json()["data"]["user"]
    assert restricted.get(f"/api/v1/users/{other_id}").status_code == 404
    assert restricted.get(f"/api/v1/roles?company_id={company_id}").status_code == 403
    assert [item["id"] for item in restricted.get("/api/v1/companies").json()["data"]] == [company_id]


def test_shared_permissions_and_membership_changes_take_effect_in_existing_sessions(client_and_admin):
    admin, company_id, identity = client_and_admin
    assert admin.post("/api/v1/auth/login", json={
        "user_id": identity, "password": "correct-password",
    }).status_code == 200
    admin_headers = {"X-CSRF-Token": admin.cookies["lt_csrf"]}
    second_company_name = f"Alpha-{uuid4()}"
    second_company = admin.post("/api/v1/companies", headers=admin_headers,
                                json={"company_name": second_company_name}).json()["data"]["id"]
    assert admin.get("/api/v1/users", params={"company_id": second_company}).status_code == 200
    role = admin.post(f"/api/v1/roles?company_id={company_id}", headers=admin_headers,
                      json=role_payload(f"Multi-company-{uuid4()}")).json()["data"]
    permissions = {p["code"]: p["id"] for p in admin.get("/api/v1/permissions").json()["data"]}
    login_id = f"multi-company-{uuid4()}"
    created = admin.post("/api/v1/users", params={"company_id": company_id}, headers=admin_headers, json={
        "user_id": login_id, "name": "Multi-company User", "password": "correct-password",
        "role_id": role["id"], "permission_ids": [
            permissions["users.view"], permissions["users.manage"], permissions["logins.view"],
        ],
    })
    assert created.status_code == 201
    user_id = created.json()["data"]["id"]
    role_b = admin.post("/api/v1/roles", params={"company_id": second_company}, headers=admin_headers,
                        json=role_payload(f"Second-company-role-{uuid4()}")).json()["data"]
    second_user = admin.post("/api/v1/users", params={"company_id": second_company},
                             headers=admin_headers, json={
        "user_id": f"second-only-{uuid4()}", "name": "Second Company Only",
        "password": "correct-password", "role_id": role_b["id"],
    }).json()["data"]["id"]
    detail = f"/api/v1/users/{user_id}"
    second_detail = f"/api/v1/users/{second_user}"
    membership = f"{detail}/memberships"
    restricted = TestClient(admin.app)
    credentials = {"user_id": login_id, "password": "correct-password"}
    login = restricted.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    arkah = {"id": company_id, "company_name": "Arkah"}
    assert login.json()["data"]["user"]["companies"] == [arkah]
    assert restricted.get(second_detail).status_code == 404
    assert restricted.get("/api/v1/users", params={"company_id": second_company}).status_code == 404
    restricted_headers = {"X-CSRF-Token": restricted.cookies["lt_csrf"]}
    assert restricted.put(membership, params={"company_id": company_id}, headers=restricted_headers,
                          json={"status": "active"}).status_code == 403
    assert restricted.patch(detail, headers=restricted_headers,
                            json={"company_ids": [company_id]}).status_code == 403
    for _ in range(2):
        grant = admin.put(membership, params={"company_id": second_company}, headers=admin_headers,
                          json={"status": "active"})
        assert grant.status_code == 200
        assert grant.json()["data"]["status"] == "active"
    assert restricted.get(second_detail).status_code == 200
    assert restricted.patch(second_detail, headers=restricted_headers, json={"name": "Updated"}).status_code == 200
    login = restricted.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    user_data = login.json()["data"]["user"]
    assert user_data["companies"] == [{"id": second_company, "company_name": second_company_name}, arkah]
    assert user_data["company_id"] == second_company
    assert user_data["company_name"] == second_company_name
    restricted_headers = {"X-CSRF-Token": restricted.cookies["lt_csrf"]}
    companies = restricted.get(detail).json()["data"]["companies"]
    assert {company["id"] for company in companies} == {company_id, second_company}
    for scope in (company_id, second_company):
        params = {"company_id": scope}
        users = restricted.get("/api/v1/users", params=params)
        assert users.status_code == 200
        assert next(user for user in users.json()["data"] if user["id"] == user_id)["company_id"] == scope
        audit = restricted.get("/api/v1/logins/first", params={**params, "page_size": 100})
        assert audit.status_code == 200
        assert any(row["user_id"] == user_id for row in audit.json()["data"])
    assert restricted.patch(f"{detail}/permissions", headers=restricted_headers,
                            json={"permission_ids": []}).status_code == 403
    assert restricted.patch(detail, headers=restricted_headers,
                            json={"permission_ids": []}).status_code == 403
    revoke_permissions = admin.patch(f"{detail}/permissions", headers=admin_headers,
                                     json={"permission_ids": [permissions["users.manage"]]})
    assert revoke_permissions.status_code == 200
    for scope in (company_id, second_company):
        assert restricted.get("/api/v1/users", params={"company_id": scope}).status_code == 403
    assert admin.put(membership, params={"company_id": second_company}, headers=admin_headers,
                     json={"status": "inactive"}).status_code == 200
    assert restricted.get(second_detail).status_code == 404
    assert restricted.get("/api/v1/users", params={"company_id": second_company}).status_code == 404
    login = restricted.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    assert login.json()["data"]["user"]["companies"] == [arkah]
    assert admin.put(membership, params={"company_id": company_id}, headers=admin_headers,
                     json={"status": "inactive"}).status_code == 200
    login = restricted.post("/api/v1/auth/login", json=credentials)
    user_data = login.json()["data"]["user"]
    assert user_data["companies"] == []
    assert user_data["company_id"] is None
    assert user_data["company_name"] is None


def test_patch_user_updates_profile_companies_and_permissions_atomically(client_and_admin):
    admin, first_company, login_id = client_and_admin
    assert admin.post("/api/v1/auth/login", json={
        "user_id": login_id, "password": "correct-password",
    }).status_code == 200
    headers = {"X-CSRF-Token": admin.cookies["lt_csrf"]}
    second_company = admin.post("/api/v1/companies", headers=headers, json={
        "company_name": f"Patch test {uuid4()}",
    }).json()["data"]["id"]
    role_a_payload = role_payload(f"First role {uuid4()}")
    role_a = admin.post("/api/v1/roles", params={"company_id": first_company}, headers=headers,
                        json=role_a_payload).json()["data"]["id"]
    role_b = admin.post("/api/v1/roles", params={"company_id": second_company}, headers=headers,
                        json=role_payload(f"Second role {uuid4()}")).json()["data"]["id"]
    create = admin.post("/api/v1/users", params={"company_id": first_company}, headers=headers, json={
        "user_id": f"patch-target-{uuid4()}", "name": "Original", "password": "correct-password",
        "role_id": role_a,
    })
    assert create.status_code == 201
    original = create.json()["data"]
    path = f"/api/v1/users/{original['id']}"
    permission_ids = role_a_payload["permission_ids"]
    update = {
        "user_id": f"updated-{uuid4()}", "name": "Updated",
        "phone_number": "+919876543210", "profile_url": "https://example.com/profile.jpg",
        "company_ids": [second_company], "role_id": role_b,
        "permission_ids": permission_ids, "status": "inactive",
    }
    for invalid, expected in (
        ({"company_ids": [second_company, second_company]}, 422),
        ({"company_ids": [str(uuid4())]}, 422),
        ({"permission_ids": [str(uuid4())]}, 422),
        ({"role_id": role_a}, 422),
        ({"user_id": login_id}, 409),
    ):
        response = admin.patch(path, headers=headers, json={**update, **invalid})
        assert response.status_code == expected, response.text
        assert admin.get(path).json()["data"] == original
    for _ in range(2):
        response = admin.patch(path, headers=headers, json=update)
        assert response.status_code == 200, response.text
        user = response.json()["data"]
        assert [company["id"] for company in user["companies"]] == [second_company]
        assert [permission["id"] for permission in user["permissions"]] == permission_ids
        assert user["role"]["id"] == role_b
        for field in ("user_id", "name", "phone_number", "profile_url", "status"):
            assert user[field] == update[field]
    cleared = admin.patch(path, headers=headers, json={
        "phone_number": None, "profile_url": None, "company_ids": [], "permission_ids": [],
    })
    assert cleared.status_code == 200
    user = cleared.json()["data"]
    assert user["phone_number"] is None and user["profile_url"] is None
    assert user["companies"] == [] and user["permissions"] == []
    with create_session() as db:
        memberships = list(db.scalars(select(UserCompanyMembership).where(
            UserCompanyMembership.user_id == UUID(original["id"]),
        )))
        assert len(memberships) == 2
        assert all(membership.status == "inactive" for membership in memberships)


def test_multipart_user_with_image(client_and_admin, monkeypatch):
    import io
    from PIL import Image
    from app.integrations import supabase_storage

    client, company_id, identity = client_and_admin
    client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    role = client.post(f"/api/v1/roles?company_id={company_id}", headers=headers,
                       json=role_payload("photo-role-" + uuid4().hex)).json()["data"]
    second_company = client.post("/api/v1/companies", headers=headers,
                                 json={"company_name": f"Photo test {uuid4()}"}).json()["data"]["id"]
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_BUCKET", "avatars")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_test_only")
    get_settings.cache_clear()
    calls = []

    class Result:
        def raise_for_status(self):
            pass

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return Result()

    monkeypatch.setattr(supabase_storage.httpx, "post", fake_post)
    content = io.BytesIO()
    Image.new("RGB", (2, 2), "red").save(content, format="PNG")
    form = {"user_id": "photo-" + uuid4().hex,
            "name": "Photo User", "password": "photo-password", "role_id": role["id"],
            "company_ids": [second_company, company_id]}
    response = client.post(f"/api/v1/users/with-profile?company_id={company_id}", headers=headers, data=form,
                           files={"image": ("avatar.png", content.getvalue(), "image/png")})
    assert response.status_code == 201, response.text
    url = response.json()["data"]["profile_url"]
    assert [company["id"] for company in response.json()["data"]["companies"]] == [company_id, second_company]
    assert url.startswith(f"https://project.supabase.co/storage/v1/object/public/avatars/profiles/{company_id}/")
    assert calls[0][1]["headers"]["apikey"] == "sb_secret_test_only"
    assert "Authorization" not in calls[0][1]["headers"]
    assert client.get(f"/api/v1/users/{response.json()['data']['id']}").json()["data"]["profile_url"] == url

    form["user_id"] = "invalid-" + uuid4().hex
    invalid = client.post(f"/api/v1/users/with-profile?company_id={company_id}", headers=headers, data=form,
                          files={"image": ("fake.png", b"not an image", "image/png")})
    assert invalid.status_code == 422
    assert len(calls) == 1
    form["user_id"] = "no-photo-" + uuid4().hex
    no_image = client.post(f"/api/v1/users/with-profile?company_id={company_id}", headers=headers, data=form)
    assert no_image.status_code == 201
    assert no_image.json()["data"]["profile_url"] is None


def test_multipart_removes_uploaded_image_when_database_commit_fails(client_and_admin, monkeypatch):
    from app.api.v1 import users

    client, company_id, identity = client_and_admin
    client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    role = client.post(f"/api/v1/roles?company_id={company_id}", headers=headers,
                       json=role_payload("cleanup-" + uuid4().hex)).json()["data"]
    deleted = []
    monkeypatch.setattr(users, "upload_profile_image", lambda image, company: (
        "https://example.test/image.png", "profiles/test.png"))
    monkeypatch.setattr(users, "delete_profile_image", deleted.append)

    def fail_commit(db):
        raise RuntimeError("simulated database failure")

    monkeypatch.setattr(users.service, "commit", fail_commit)
    failing = TestClient(client.app, raise_server_exceptions=False)
    failing.cookies.update(client.cookies)
    response = failing.post(f"/api/v1/users/with-profile?company_id={company_id}", headers=headers, data={
        "user_id": "cleanup-" + uuid4().hex,
        "name": "Cleanup", "password": "cleanup-password", "role_id": str(role["id"])},
        files={"image": ("avatar.png", b"mock image", "image/png")})
    assert response.status_code == 500
    assert deleted == ["profiles/test.png"]


def test_status_defaults_validation_and_inactive_login(client_and_admin):
    client, company_id, identity = client_and_admin
    client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    role = client.post(f"/api/v1/roles?company_id={company_id}", headers=headers,
                       json=role_payload("status-" + uuid4().hex)).json()["data"]
    assert role["status"] == "active"
    uid = "inactive-" + uuid4().hex
    user = client.post(f"/api/v1/users?company_id={company_id}", headers=headers, json={
        "user_id": uid, "name": "Inactive",
        "password": "test-password", "role_id": role["id"], "status": "inactive"})
    assert user.status_code == 201
    assert user.json()["data"]["status"] == "inactive"
    assert client.post("/api/v1/auth/login", json={"user_id": uid, "password": "test-password"}).status_code == 401
    bad = client.patch(f"/api/v1/users/{user.json()['data']['id']}", headers=headers,
                       json={"status": True})
    assert bad.status_code == 422


def test_user_create_requires_company_query_and_rejects_company_in_payload(client_and_admin):
    client, company_id, identity = client_and_admin
    client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    role = client.post(f"/api/v1/roles?company_id={company_id}", headers=headers,
                       json=role_payload("session-" + uuid4().hex)).json()["data"]
    payload = {"user_id": "scoped-" + uuid4().hex, "name": "Scoped",
               "password": "secure-password", "role_id": role["id"]}
    assert client.post("/api/v1/users", headers=headers, json=payload).status_code == 422
    assert client.post("/api/v1/users?company_id=invalid", headers=headers, json=payload).status_code == 422
    created = client.post(f"/api/v1/users?company_id={company_id}", headers=headers, json=payload)
    assert created.status_code == 201
    assert created.json()["data"]["company_id"] == company_id
    assert client.post(f"/api/v1/users?company_id={company_id}", headers=headers,
                       json={**payload, "company_id": str(uuid4())}).status_code == 422
    form = {**payload, "user_id": "form-" + uuid4().hex}
    created_form = client.post(f"/api/v1/users/with-profile?company_id={company_id}", headers=headers, data=form)
    assert created_form.status_code == 201
    assert created_form.json()["data"]["company_id"] == company_id
    assert client.post(f"/api/v1/users/with-profile?company_id={company_id}", headers=headers,
                       data={**form, "company_id": str(uuid4())}).status_code == 422
    assert TestClient(client.app).post(f"/api/v1/users?company_id={company_id}", json=payload).status_code == 401


@pytest.mark.parametrize("multipart", [False, True], ids=["json", "multipart"])
def test_create_user_can_assign_multiple_companies(client_and_admin, multipart):
    admin, selected_company, identity = client_and_admin
    assert admin.post("/api/v1/auth/login", json={
        "user_id": identity, "password": "correct-password",
    }).status_code == 200
    headers = {"X-CSRF-Token": admin.cookies["lt_csrf"]}
    second_company = admin.post("/api/v1/companies", headers=headers,
                                json={"company_name": f"Create test {uuid4()}"}).json()["data"]["id"]
    inactive_company = admin.post("/api/v1/companies", headers=headers, json={
        "company_name": f"Inactive test {uuid4()}", "status": "inactive",
    }).json()["data"]["id"]
    role_payload_data = role_payload(f"Create role {uuid4()}", "users.manage")
    role = admin.post("/api/v1/roles", params={"company_id": selected_company}, headers=headers,
                      json=role_payload_data).json()["data"]
    path = "/api/v1/users/with-profile" if multipart else "/api/v1/users"
    params = {"company_id": selected_company}
    payload = {
        "user_id": f"multi-create-{uuid4()}", "name": "New multi-company user",
        "password": "correct-password", "role_id": role["id"],
        "permission_ids": role_payload_data["permission_ids"],
    }

    def submit(client, request_headers, data):
        if multipart:
            fields = [
                (field, (None, item))
                for field, value in data.items()
                for item in (value if isinstance(value, list) else [value])
            ]
            return client.post(path, params=params, headers=request_headers, files=fields)
        return client.post(path, params=params, headers=request_headers, json=data)

    for invalid in (
        [second_company], [selected_company, selected_company], [selected_company, inactive_company],
        [selected_company, str(uuid4())], [selected_company, "invalid"],
    ):
        assert submit(admin, headers, {**payload, "company_ids": invalid}).status_code == 422
    created = submit(admin, headers, {**payload, "company_ids": [second_company, selected_company]})
    assert created.status_code == 201, created.text
    user = created.json()["data"]
    assert user["company_id"] == selected_company
    assert [company["id"] for company in user["companies"]] == [selected_company, second_company]
    result = admin.get("/api/v1/users", params={"company_id": second_company}).json()["data"]
    assert [account["id"] for account in result] == [user["id"]]

    manager = TestClient(admin.app)
    assert manager.post("/api/v1/auth/login", json={
        "user_id": payload["user_id"], "password": payload["password"],
    }).status_code == 200
    manager_headers = {"X-CSRF-Token": manager.cookies["lt_csrf"]}
    payload["user_id"] = f"single-create-{uuid4()}"
    assert submit(manager, manager_headers, {
        **payload, "company_ids": [selected_company, second_company],
    }).status_code == 403
    assert submit(manager, manager_headers, {**payload, "company_ids": [selected_company]}).status_code == 201


def test_roles_manage_permission_controls_create_and_update(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    admin_headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    manager_role = client.post(f"/api/v1/roles?company_id={company_id}", headers=admin_headers,
                               json=role_payload("manager-" + uuid4().hex)).json()["data"]
    permissions = client.get("/api/v1/permissions").json()["data"]
    manage_id = next(p["id"] for p in permissions if p["code"] == "roles.manage")
    manager_id = "manager-" + uuid4().hex
    created_user = client.post(f"/api/v1/users?company_id={company_id}", headers=admin_headers, json={
        "user_id": manager_id, "name": "Role Manager", "password": "manager-password",
        "role_id": manager_role["id"], "permission_ids": [manage_id]})
    assert created_user.status_code == 201
    manager = TestClient(client.app)
    manager.post("/api/v1/auth/login", json={"user_id": manager_id, "password": "manager-password"})
    headers = {"X-CSRF-Token": manager.cookies["lt_csrf"]}
    created = manager.post(f"/api/v1/roles?company_id={company_id}", headers=headers,
                           json=role_payload("managed-" + uuid4().hex, "roles.manage"))
    assert created.status_code == 201
    role_id = created.json()["data"]["id"]
    assert manager.patch(f"/api/v1/roles/{role_id}", headers=headers,
                         json={"status": "inactive"}).status_code == 200
    assert manager.get(f"/api/v1/roles?company_id={company_id}").status_code == 403  # roles.view is separate
    super_id = login.json()["data"]["user"]["role"]["id"]
    assert manager.patch(f"/api/v1/roles/{super_id}", headers=headers,
                         json={"role_name": "changed"}).status_code == 403
    user = client.post(f"/api/v1/users?company_id={company_id}", headers=admin_headers, json={
        "user_id": "no-role-manage-" + uuid4().hex, "name": "No role access",
        "password": "user-password", "role_id": manager_role["id"], "permission_ids": []})
    no_access = TestClient(client.app)
    no_access.post("/api/v1/auth/login", json={"user_id": user.json()["data"]["user_id"], "password": "user-password"})
    denied_headers = {"X-CSRF-Token": no_access.cookies["lt_csrf"]}
    assert no_access.post(f"/api/v1/roles?company_id={company_id}", headers=denied_headers,
                          json=role_payload("forbidden")).status_code == 403
    assert no_access.patch(f"/api/v1/roles/{role_id}", headers=denied_headers,
                           json={"status": "active"}).status_code == 403


def test_update_superior_roles_and_reject_cycles(client_and_admin):
    client, company_id, identity = client_and_admin
    client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    def make_role():
        result = client.post(f"/api/v1/roles?company_id={company_id}", headers=headers,
                             json=role_payload("hierarchy-" + uuid4().hex))
        assert result.status_code == 201
        return result.json()["data"]["id"]
    a, b, c = make_role(), make_role(), make_role()
    result = client.patch(f"/api/v1/roles/{a}", headers=headers,
                          json={"superior_role_ids": [b]})
    assert result.status_code == 200
    assert result.json()["data"]["superior_role_ids"] == [b]
    assert client.patch(f"/api/v1/roles/{b}", headers=headers,
                        json={"superior_role_ids": [c]}).status_code == 200
    for role_id, ids in [(c, [a]), (a, [a]), (a, [b, b]), (a, [str(uuid4())])]:
        assert client.patch(f"/api/v1/roles/{role_id}", headers=headers,
                            json={"superior_role_ids": ids}).status_code == 422
    assert client.patch(f"/api/v1/roles/{a}", headers=headers,
                        json={"superior_role_ids": None}).status_code == 422
    cleared = client.patch(f"/api/v1/roles/{a}", headers=headers,
                           json={"superior_role_ids": []})
    assert cleared.status_code == 200
    assert cleared.json()["data"]["superior_role_ids"] == []


def test_roles_are_company_scoped_and_super_admin_is_global(client_and_admin):
    admin, company_id, identity = client_and_admin
    login = admin.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    built_in = login.json()["data"]["user"]["role"]
    assert built_in["company_id"] is None
    headers = {"X-CSRF-Token": admin.cookies["lt_csrf"]}
    company_a = {"company_id": company_id}
    created_company = admin.post("/api/v1/companies", headers=headers,
                                 json={"company_name": f"Roles test {uuid4()}"})
    company_b = {"company_id": created_company.json()["data"]["id"]}
    payload = role_payload(f"Company A role {uuid4()}")
    assert admin.post("/api/v1/roles", headers=headers, json=payload).status_code == 422
    assert admin.get("/api/v1/roles", params={"company_id": "invalid"}).status_code == 422
    assert admin.post("/api/v1/roles", params=company_a, headers=headers,
                      json={**payload, "company_id": company_b["company_id"]}).status_code == 422
    role_a = admin.post("/api/v1/roles", params=company_a, headers=headers,
                        json={**payload, "superior_role_ids": [built_in["id"]]}).json()["data"]
    role_b_payload = role_payload(f"Company B role {uuid4()}")
    assert admin.post("/api/v1/roles", params=company_b, headers=headers,
                      json={**role_b_payload, "superior_role_ids": [role_a["id"]]}).status_code == 422
    role_b = admin.post("/api/v1/roles", params=company_b, headers=headers, json=role_b_payload).json()["data"]
    assert role_a["company_id"] == company_id
    assert role_b["company_id"] == company_b["company_id"]
    listed = admin.get("/api/v1/roles", params={**company_b, "page_size": 100}).json()
    assert {role["id"] for role in listed["data"]} == {role_b["id"], built_in["id"]}
    assert listed["meta"]["pagination"]["total_items"] == 2
    assert admin.patch(f"/api/v1/roles/{role_a['id']}", headers=headers,
                       json={"superior_role_ids": [role_b["id"]]}).status_code == 422
    permission_ids = [role_payload("unused", code)["permission_ids"][0] for code in ("roles.view", "roles.manage")]
    username = f"role-manager-{uuid4()}"
    user_payload = {"user_id": username, "name": "Company A role manager", "password": "correct-password",
                    "role_id": role_a["id"], "permission_ids": permission_ids}
    assert admin.post("/api/v1/users", params=company_b, headers=headers, json=user_payload).status_code == 422
    user = admin.post("/api/v1/users", params=company_a, headers=headers, json=user_payload)
    assert user.status_code == 201
    user_url = f"/api/v1/users/{user.json()['data']['id']}"
    assert admin.patch(user_url, headers=headers, json={"role_id": role_b["id"]}).status_code == 422
    manager = TestClient(admin.app)
    assert manager.post("/api/v1/auth/login", json={"user_id": username,
                        "password": "correct-password"}).status_code == 200
    manager_headers = {"X-CSRF-Token": manager.cookies["lt_csrf"]}
    assert manager.get("/api/v1/roles", params=company_b).status_code == 404
    assert manager.post("/api/v1/roles", params=company_b, headers=manager_headers,
                        json=role_b_payload).status_code == 404
    foreign_url = f"/api/v1/roles/{role_b['id']}"
    assert manager.get(foreign_url).status_code == 404
    assert manager.get(f"{foreign_url}/default-permissions").status_code == 404
    assert manager.patch(foreign_url, headers=manager_headers, json={"status": "inactive"}).status_code == 404
    assert manager.get(f"/api/v1/roles/{role_a['id']}").status_code == 200
    assert admin.put(f"{user_url}/memberships", params=company_b, headers=headers,
                     json={"status": "active"}).status_code == 200
    assert manager.patch(f"/api/v1/roles/{role_a['id']}", headers=manager_headers,
                         json={"status": "inactive"}).status_code == 403
    assert admin.patch(user_url, headers=headers, json={"role_id": role_b["id"]}).status_code == 200


def test_system_token_and_daily_session_cutoff(client_and_admin, monkeypatch):
    from datetime import UTC, datetime, timedelta
    import jwt
    from app.core.security import session_cutoff

    client, company_id, identity = client_and_admin
    monkeypatch.setenv("SYSTEM_TOKEN", "system-test-" + uuid4().hex)
    get_settings.cache_clear()
    login = client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    assert login.status_code == 200
    secret = get_settings().system_token
    assert client.post("/api/v1/system/expire-access-tokens").status_code == 401
    assert client.post("/api/v1/system/expire-access-tokens",
                       headers={"Authorization": "Bearer wrong"}).status_code == 401
    system_headers = {"Authorization": "Bearer " + secret}
    first = client.post("/api/v1/system/expire-access-tokens", headers=system_headers)
    second = client.post("/api/v1/system/expire-access-tokens", headers=system_headers)
    assert first.status_code == second.status_code == 200
    assert first.json()["data"] == second.json()["data"]
    assert client.get(f"/api/v1/users?company_id={company_id}").status_code == 200  # recent login stays valid
    user = login.json()["data"]["user"]
    cutoff = session_cutoff(datetime.now(UTC))
    old_claims = {"sub": user["id"], "ver": 0, "iat": cutoff - timedelta(seconds=1),
                  "exp": datetime.now(UTC) + timedelta(hours=1)}
    old_token = jwt.encode(old_claims, get_settings().jwt_secret, algorithm="HS256")
    old_client = TestClient(client.app)
    old_client.cookies.set("lt_access", old_token)
    assert old_client.get(f"/api/v1/users?company_id={company_id}").status_code == 401
    monkeypatch.setenv("SYSTEM_TOKEN", "")
    get_settings.cache_clear()
    assert client.post("/api/v1/system/expire-access-tokens", headers=system_headers).status_code == 503


def test_global_user_id_uniqueness_and_login_contract(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"user_id": identity,
                        "password": "correct-password"})
    assert login.status_code == 200
    assert client.post("/api/v1/auth/login", json={"company_id": company_id,
                       "user_id": identity, "password": "correct-password"}).status_code == 422
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    new_company = client.post("/api/v1/companies", headers=headers,
                              json={"company_name": "global-" + uuid4().hex}).json()["data"]
    role_id = login.json()["data"]["user"]["role"]["id"]
    duplicate = client.post("/api/v1/users", params={"company_id": new_company["id"]}, headers=headers,
                            json={"user_id": identity, "name": "Duplicate", "password": "correct-password",
                                  "role_id": role_id})
    assert duplicate.status_code == 409
    assert client.get("/api/v1/users", params={"company_id": new_company["id"]}).json()["data"] == []


def test_ngrok_origin_can_log_in(client_and_admin):
    client, _, identity = client_and_admin
    origin = "https://my-ui.ngrok-free.app"
    response = client.post("/api/v1/auth/login", headers={"Origin": origin},
                           json={"user_id": identity, "password": "correct-password"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    rejected = client.post("/api/v1/auth/login", headers={"Origin": "https://evil.com"},
                           json={"user_id": identity, "password": "correct-password"})
    assert rejected.status_code == 403


def test_refresh_rotation_and_cookie_security(client_and_admin):
    client, _, identity = client_and_admin
    response = client.post("/api/v1/auth/login", json={"user_id": identity,
                           "password": "correct-password"})
    assert response.status_code == 200
    assert "csrf_token" not in response.json()["data"]
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 3
    assert all("HttpOnly" in c for c in cookies if c.startswith(("lt_access=", "lt_refresh=")))
    assert all("HttpOnly" not in c for c in cookies if c.startswith("lt_csrf="))
    old_refresh = client.cookies["lt_refresh"]
    old_csrf = client.cookies["lt_csrf"]
    assert client.post("/api/v1/auth/refresh").status_code == 403
    client.cookies.delete("lt_access")  # Refresh works even after the access token is gone.
    refreshed = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf})
    assert refreshed.status_code == 200
    assert client.cookies["lt_refresh"] != old_refresh
    assert client.cookies["lt_csrf"] != old_csrf
    replay = TestClient(client.app)
    replay.cookies.set("lt_refresh", old_refresh)
    replay.cookies.set("lt_csrf", old_csrf)
    assert replay.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf}).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf}).status_code == 403
    csrf = client.cookies["lt_csrf"]
    changed = client.post("/api/v1/auth/change-password", headers={"X-CSRF-Token": csrf},
                          json={"current_password": "correct-password", "new_password": "new-password"})
    assert changed.status_code == 200
    assert client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf}).status_code == 401


def test_expired_refresh_session_rejected(client_and_admin):
    from datetime import UTC, datetime, timedelta
    import hashlib
    from app.models.access import RefreshSession

    client, _, identity = client_and_admin
    assert client.post("/api/v1/auth/login", json={"user_id": identity,
                       "password": "correct-password"}).status_code == 200
    token_hash = hashlib.sha256(client.cookies["lt_refresh"].encode()).hexdigest()
    with create_session() as db:
        session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
        session.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    result = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": client.cookies["lt_csrf"]})
    assert result.status_code == 401


def test_logout_revokes_only_current_session_and_clears_cookies(client_and_admin):
    client, company_id, identity = client_and_admin
    credentials = {"user_id": identity, "password": "correct-password"}
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
    other = TestClient(client.app)
    assert other.post("/api/v1/auth/login", json=credentials).status_code == 200
    saved_access = client.cookies["lt_access"]
    saved_refresh = client.cookies["lt_refresh"]
    csrf = client.cookies["lt_csrf"]
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert client.get(f"/api/v1/users?company_id={company_id}").status_code == 200
    response = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200
    assert response.json()["data"] is None
    assert all(name not in client.cookies for name in ("lt_access", "lt_refresh", "lt_csrf"))
    stolen = TestClient(client.app)
    stolen.cookies.set("lt_access", saved_access)
    assert stolen.get(f"/api/v1/users?company_id={company_id}").status_code == 401
    stolen.cookies.set("lt_refresh", saved_refresh)
    stolen.cookies.set("lt_csrf", csrf)
    assert stolen.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf}).status_code == 401
    assert other.get(f"/api/v1/users?company_id={company_id}").status_code == 200


def test_logout_works_without_access_cookie(client_and_admin):
    client, _, identity = client_and_admin
    assert client.post("/api/v1/auth/login", json={"user_id": identity,
                       "password": "correct-password"}).status_code == 200
    csrf = client.cookies["lt_csrf"]
    client.cookies.delete("lt_access")
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200


def test_role_default_permissions_are_validated_and_saved(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    assert login.status_code == 200
    headers = {"X-CSRF-Token": client.cookies["lt_csrf"]}
    payload = role_payload("defaults-" + uuid4().hex)
    permission_id = payload["permission_ids"][0]

    for invalid in ({"role_name": payload["role_name"]},
                    {**payload, "permission_ids": []},
                    {**payload, "permission_ids": [permission_id, permission_id]},
                    {**payload, "permission_ids": [str(uuid4())]}):
        assert client.post(f"/api/v1/roles?company_id={company_id}", headers=headers, json=invalid).status_code == 422

    created = client.post(f"/api/v1/roles?company_id={company_id}", headers=headers, json=payload)
    assert created.status_code == 201
    role_url = f"/api/v1/roles/{created.json()['data']['id']}"
    defaults = client.get(f"{role_url}/default-permissions")
    assert defaults.status_code == 200
    assert [permission["id"] for permission in defaults.json()["data"]] == [permission_id]
    listed = client.get(f"/api/v1/roles?company_id={company_id}&page_size=100")
    assert listed.status_code == 200
    role = next(role for role in listed.json()["data"] if role["id"] == created.json()["data"]["id"])
    assert role["default_permissions"] == defaults.json()["data"]

    updated = role_payload(payload["role_name"], "roles.view")["permission_ids"]
    assert client.patch(role_url, headers=headers, json={"permission_ids": updated}).status_code == 200
    assert [p["id"] for p in client.get(f"{role_url}/default-permissions").json()["data"]] == updated
    assert client.get(f"/api/v1/roles/{uuid4()}/default-permissions").status_code == 404


def test_super_admin_selects_new_module_permissions_and_lists_companies(client_and_admin):
    client, company_id, identity = client_and_admin
    suffix = uuid4().hex
    new_code = f"test-module-{suffix}.view"
    inactive_code = f"test-module-{suffix}.manage"
    with create_session() as db:
        company = Company(company_name=f"Test company {suffix}", status="inactive")
        db.add_all([
            company,
            Permission(code=new_code, display_name="View test module", is_visible=False),
            Permission(code=inactive_code, display_name="Manage test module", status="inactive"),
        ])
        db.commit()
        inactive_company_id = str(company.id)

    assert client.get("/api/v1/companies").status_code == 401
    login = client.post("/api/v1/auth/login", json={"user_id": identity, "password": "correct-password"})
    assert login.status_code == 200
    login_data = login.json()["data"]
    assert new_code in login_data["permissions"]
    assert inactive_code not in login_data["permissions"]
    role_id = login_data["user"]["role"]["id"]
    defaults = client.get(f"/api/v1/roles/{role_id}/default-permissions?page_size=100")
    assert defaults.status_code == 200
    assert {p["code"] for p in defaults.json()["data"]} == set(login_data["permissions"])
    with create_session() as db:
        role = db.get(Role, UUID(role_id))
        assert {permission.code for permission in role.default_permissions} == set(login_data["permissions"])
        permission = db.scalar(select(Permission).where(Permission.code == new_code))
        permission.status = "inactive"
        db.commit()
        db.expire(role, ["default_permissions"])
        assert new_code not in {item.code for item in role.default_permissions}
        permission.status = "active"
        db.commit()
        db.expire(role, ["default_permissions"])
        assert new_code in {item.code for item in role.default_permissions}
    roles = client.get(f"/api/v1/roles?company_id={company_id}&page_size=100").json()["data"]
    admin_role = next(role for role in roles if role["id"] == role_id)
    assert admin_role["default_permissions"] == defaults.json()["data"]

    companies = client.get("/api/v1/companies?status=inactive&page_size=100")
    assert companies.status_code == 200
    assert all(company["status"] == "inactive" for company in companies.json()["data"])
    assert any(company["id"] == inactive_company_id for company in companies.json()["data"])
    paginated = client.get("/api/v1/companies?page_size=1").json()
    assert len(paginated["data"]) == 1
    assert paginated["meta"]["pagination"]["page_size"] == 1
