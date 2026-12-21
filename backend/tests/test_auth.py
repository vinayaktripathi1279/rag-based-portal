from tests.conftest import make_admin_user, register_and_login


def test_register_login_and_me(client):
    headers, user = register_and_login(client, "alice@example.com", full_name="Alice")
    assert user["email"] == "alice@example.com"
    assert user["role"] == "user"

    # Duplicate registration rejected
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "AnotherPassword123!"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login works
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert ok_login.status_code == 200
    assert "access_token" in ok_login.json()

    # /me returns authenticated profile
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alice"


def test_protected_routes_require_auth(client):
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/chat/sessions").status_code == 401
    assert client.get("/api/dashboard/stats").status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_rbac_admin_endpoint(client, db_session):
    user_headers, _ = register_and_login(client, "regular@example.com")
    assert client.get("/api/admin/overview", headers=user_headers).status_code == 403

    make_admin_user(db_session, "boss@example.com", "AdminPass123!")
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "boss@example.com", "password": "AdminPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}
    overview = client.get("/api/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json()["total_users"] == 2
