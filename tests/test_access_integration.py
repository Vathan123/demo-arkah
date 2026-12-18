"""Integration checks; TEST_DATABASE_URL must point to a disposable migrated PostgreSQL database."""
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import create_session, get_engine
from app.models.access import Role, User
from app.models.company import Company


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
        user = User(company_id=company.id, user_id=identity, name="Test Admin",
                    role_id=role.id, password_hash=hash_password("correct-password"),
                    status="active", token_version=0)
        db.add(user)
        db.commit()
        company_id = str(company.id)
    yield TestClient(app), company_id, identity
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


def test_login_csrf_user_and_audit(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    assert login.status_code == 200
    from uuid import UUID
    assert str(UUID(login.json()["data"]["user"]["id"])) == login.json()["data"]["user"]["id"]
    assert "HttpOnly" in login.headers["set-cookie"]
    from app.core.security import decode_access_token
    claims = decode_access_token(client.cookies["access_token"])
    assert claims["id"] == login.json()["data"]["user"]["id"]
    assert claims["role"] == "super-admin"
    token = login.json()["data"]["csrf_token"]
    assert client.post("/api/v1/roles", json={"role_name": "blocked"}).status_code == 403
    role_name = "role-" + uuid4().hex
    role = client.post("/api/v1/roles", headers={"X-CSRF-Token": token},
                       json={"role_name": role_name})
    assert role.status_code == 201
    created = client.post("/api/v1/users", headers={"X-CSRF-Token": token}, json={
        "user_id": "u-" + uuid4().hex, "name": "Test User",
        "password": "user-password", "role_id": role.json()["data"]["id"],
        "permission_ids": []})
    assert created.status_code == 201
    assert created.json()["data"]["company_id"] == company_id
    assert "password_hash" not in created.text and "user-password" not in created.text
    assert client.get("/api/v1/permissions").status_code == 200
    assert client.get("/api/v1/logins").json()["data"][0]["daily_login_count"] >= 1
    assert client.get("/api/v1/logins/first").status_code == 200


def test_failed_login_rate_limit(client_and_admin):
    client, company_id, identity = client_and_admin
    payload = {"company_id": company_id, "user_id": identity, "password": "wrong"}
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
        result = client.post("/api/v1/auth/login", json={"company_id": company_id,
                             "user_id": identity + suffix, "password": "wrong"})
        assert result.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"company_id": company_id,
                          "user_id": identity, "password": "correct-password"})
    assert blocked.status_code == 429


def test_company_scope_and_permission_enforcement(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    csrf = login.json()["data"]["csrf_token"]
    headers = {"X-CSRF-Token": csrf}
    role = client.post("/api/v1/roles", headers=headers,
                       json={"role_name": "restricted-" + uuid4().hex}).json()["data"]
    permissions = client.get("/api/v1/permissions").json()["data"]
    view = next(item["id"] for item in permissions if item["code"] == "users.view")
    uid = "restricted-" + uuid4().hex
    created = client.post("/api/v1/users", headers=headers, json={
        "user_id": uid, "name": "Restricted",
        "password": "restricted-password", "role_id": role["id"], "permission_ids": [view]})
    assert created.status_code == 201
    company = client.post("/api/v1/companies", headers=headers,
                          json={"company_name": "other-" + uuid4().hex}).json()["data"]
    from uuid import UUID
    with create_session() as db:
        other_user = User(company_id=UUID(company["id"]), user_id=uid, name="Other",
                          password_hash=hash_password("other-password"), role_id=UUID(role["id"]),
                          status="active", token_version=0)
        db.add(other_user)
        db.commit()
        other_id = str(other_user.id)
    restricted = TestClient(client.app)
    assert restricted.post("/api/v1/auth/login", json={"company_id": company_id,
                           "user_id": uid, "password": "restricted-password"}).status_code == 200
    assert restricted.get(f"/api/v1/users/{other_id}").status_code == 404
    assert restricted.get("/api/v1/roles").status_code == 403


def test_multipart_user_with_image(client_and_admin, monkeypatch):
    import io
    from PIL import Image
    from app.integrations import supabase_storage

    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": login.json()["data"]["csrf_token"]}
    role = client.post("/api/v1/roles", headers=headers,
                       json={"role_name": "photo-role-" + uuid4().hex}).json()["data"]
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
            "name": "Photo User", "password": "photo-password", "role_id": str(role["id"])}
    response = client.post("/api/v1/users/with-profile", headers=headers, data=form,
                           files={"image": ("avatar.png", content.getvalue(), "image/png")})
    assert response.status_code == 201, response.text
    url = response.json()["data"]["profile_url"]
    assert url.startswith(f"https://project.supabase.co/storage/v1/object/public/avatars/profiles/{company_id}/")
    assert calls[0][1]["headers"]["apikey"] == "sb_secret_test_only"
    assert "Authorization" not in calls[0][1]["headers"]
    assert client.get(f"/api/v1/users/{response.json()['data']['id']}").json()["data"]["profile_url"] == url

    form["user_id"] = "invalid-" + uuid4().hex
    invalid = client.post("/api/v1/users/with-profile", headers=headers, data=form,
                          files={"image": ("fake.png", b"not an image", "image/png")})
    assert invalid.status_code == 422
    assert len(calls) == 1
    form["user_id"] = "no-photo-" + uuid4().hex
    no_image = client.post("/api/v1/users/with-profile", headers=headers, data=form)
    assert no_image.status_code == 201
    assert no_image.json()["data"]["profile_url"] is None


def test_multipart_removes_uploaded_image_when_database_commit_fails(client_and_admin, monkeypatch):
    from app.api.v1 import users

    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": login.json()["data"]["csrf_token"]}
    role = client.post("/api/v1/roles", headers=headers,
                       json={"role_name": "cleanup-" + uuid4().hex}).json()["data"]
    deleted = []
    monkeypatch.setattr(users, "upload_profile_image", lambda image, company: (
        "https://example.test/image.png", "profiles/test.png"))
    monkeypatch.setattr(users, "delete_profile_image", deleted.append)

    def fail_commit(db):
        raise RuntimeError("simulated database failure")

    monkeypatch.setattr(users.service, "commit", fail_commit)
    failing = TestClient(client.app, raise_server_exceptions=False)
    failing.cookies.update(client.cookies)
    response = failing.post("/api/v1/users/with-profile", headers=headers, data={
        "user_id": "cleanup-" + uuid4().hex,
        "name": "Cleanup", "password": "cleanup-password", "role_id": str(role["id"])},
        files={"image": ("avatar.png", b"mock image", "image/png")})
    assert response.status_code == 500
    assert deleted == ["profiles/test.png"]


def test_status_defaults_validation_and_inactive_login(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": login.json()["data"]["csrf_token"]}
    role = client.post("/api/v1/roles", headers=headers,
                       json={"role_name": "status-" + uuid4().hex}).json()["data"]
    assert role["status"] == "active"
    uid = "inactive-" + uuid4().hex
    user = client.post("/api/v1/users", headers=headers, json={
        "user_id": uid, "name": "Inactive",
        "password": "test-password", "role_id": role["id"], "status": "inactive"})
    assert user.status_code == 201
    assert user.json()["data"]["status"] == "inactive"
    assert client.post("/api/v1/auth/login", json={"company_id": company_id,
                       "user_id": uid, "password": "test-password"}).status_code == 401
    bad = client.patch(f"/api/v1/users/{user.json()['data']['id']}", headers=headers,
                       json={"status": True})
    assert bad.status_code == 422


def test_user_create_uses_session_company_and_rejects_supplied_scope(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": login.json()["data"]["csrf_token"]}
    role = client.post("/api/v1/roles", headers=headers,
                       json={"role_name": "session-" + uuid4().hex}).json()["data"]
    payload = {"user_id": "scoped-" + uuid4().hex, "name": "Scoped",
               "password": "secure-password", "role_id": role["id"]}
    created = client.post("/api/v1/users", headers=headers, json=payload)
    assert created.status_code == 201
    assert created.json()["data"]["company_id"] == company_id
    assert client.post("/api/v1/users", headers=headers,
                       json={**payload, "company_id": str(uuid4())}).status_code == 422
    form = {**payload, "user_id": "form-" + uuid4().hex}
    created_form = client.post("/api/v1/users/with-profile", headers=headers, data=form)
    assert created_form.status_code == 201
    assert created_form.json()["data"]["company_id"] == company_id
    assert client.post("/api/v1/users/with-profile", headers=headers,
                       data={**form, "company_id": str(uuid4())}).status_code == 422
    assert TestClient(client.app).post("/api/v1/users", json=payload).status_code == 401


def test_roles_manage_permission_controls_create_and_update(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    admin_headers = {"X-CSRF-Token": login.json()["data"]["csrf_token"]}
    manager_role = client.post("/api/v1/roles", headers=admin_headers,
                               json={"role_name": "manager-" + uuid4().hex}).json()["data"]
    permissions = client.get("/api/v1/permissions").json()["data"]
    manage_id = next(p["id"] for p in permissions if p["code"] == "roles.manage")
    manager_id = "manager-" + uuid4().hex
    created_user = client.post("/api/v1/users", headers=admin_headers, json={
        "user_id": manager_id, "name": "Role Manager", "password": "manager-password",
        "role_id": manager_role["id"], "permission_ids": [manage_id]})
    assert created_user.status_code == 201
    manager = TestClient(client.app)
    manager_login = manager.post("/api/v1/auth/login", json={"company_id": company_id,
                                 "user_id": manager_id, "password": "manager-password"})
    headers = {"X-CSRF-Token": manager_login.json()["data"]["csrf_token"]}
    created = manager.post("/api/v1/roles", headers=headers,
                           json={"role_name": "managed-" + uuid4().hex})
    assert created.status_code == 201
    role_id = created.json()["data"]["id"]
    assert manager.patch(f"/api/v1/roles/{role_id}", headers=headers,
                         json={"status": "inactive"}).status_code == 200
    assert manager.get("/api/v1/roles").status_code == 403  # roles.view is separate
    super_id = login.json()["data"]["user"]["role"]["id"]
    assert manager.patch(f"/api/v1/roles/{super_id}", headers=headers,
                         json={"role_name": "changed"}).status_code == 403
    user = client.post("/api/v1/users", headers=admin_headers, json={
        "user_id": "no-role-manage-" + uuid4().hex, "name": "No role access",
        "password": "user-password", "role_id": manager_role["id"], "permission_ids": []})
    no_access = TestClient(client.app)
    login_no_access = no_access.post("/api/v1/auth/login", json={"company_id": company_id,
        "user_id": user.json()["data"]["user_id"], "password": "user-password"})
    denied_headers = {"X-CSRF-Token": login_no_access.json()["data"]["csrf_token"]}
    assert no_access.post("/api/v1/roles", headers=denied_headers,
                          json={"role_name": "forbidden"}).status_code == 403
    assert no_access.patch(f"/api/v1/roles/{role_id}", headers=denied_headers,
                           json={"status": "active"}).status_code == 403


def test_update_superior_roles_and_reject_cycles(client_and_admin):
    client, company_id, identity = client_and_admin
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
    headers = {"X-CSRF-Token": login.json()["data"]["csrf_token"]}
    def make_role():
        result = client.post("/api/v1/roles", headers=headers,
                             json={"role_name": "hierarchy-" + uuid4().hex})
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


def test_system_token_and_daily_session_cutoff(client_and_admin, monkeypatch):
    from datetime import UTC, datetime, timedelta
    import jwt
    from app.core.security import session_cutoff

    client, company_id, identity = client_and_admin
    monkeypatch.setenv("SYSTEM_TOKEN", "system-test-" + uuid4().hex)
    get_settings.cache_clear()
    login = client.post("/api/v1/auth/login", json={"company_id": company_id,
                        "user_id": identity, "password": "correct-password"})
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
    assert client.get("/api/v1/users").status_code == 200  # recent login stays valid
    user = login.json()["data"]["user"]
    cutoff = session_cutoff(datetime.now(UTC))
    old_claims = {"sub": user["id"], "ver": 0, "iat": cutoff - timedelta(seconds=1),
                  "exp": datetime.now(UTC) + timedelta(hours=1)}
    old_token = jwt.encode(old_claims, get_settings().jwt_secret, algorithm="HS256")
    old_client = TestClient(client.app)
    old_client.cookies.set("access_token", old_token)
    assert old_client.get("/api/v1/users").status_code == 401
    monkeypatch.setenv("SYSTEM_TOKEN", "")
    get_settings.cache_clear()
    assert client.post("/api/v1/system/expire-access-tokens", headers=system_headers).status_code == 503
