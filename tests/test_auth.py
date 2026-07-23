from tests.conftest import login, register, register_and_login


def test_register_and_login(client):
    r = register(client, "alice")
    assert r.status_code == 200
    r = login(client, "alice")
    assert r.status_code == 200
    assert b"Dashboard" in r.data or b"Products" in r.data


def test_duplicate_username_rejected(client):
    register(client, "alice")
    r = register(client, "alice")
    assert "already taken" in r.get_data(as_text=True)


def test_weak_password_rejected(client):
    r = client.post(
        "/register",
        data={"username": "bob", "password": "short", "confirm_password": "short"},
        follow_redirects=True,
    )
    assert "8-64 characters" in r.get_data(as_text=True)


def test_invalid_username_rejected(client):
    r = client.post(
        "/register",
        data={"username": "a b!", "password": "password123", "confirm_password": "password123"},
        follow_redirects=True,
    )
    assert "3-20 characters" in r.get_data(as_text=True)


def test_wrong_password_generic_error(client):
    register(client, "alice")
    r = login(client, "alice", password="wrongpassword")
    body = r.get_data(as_text=True)
    assert "Invalid username or password" in body
    # 존재하지 않는 아이디로 시도해도 동일한 메시지여야 한다 (사용자 열거 방지).
    r2 = login(client, "does-not-exist", password="whatever12")
    assert "Invalid username or password" in r2.get_data(as_text=True)


def test_account_lockout_after_repeated_failures(client, app):
    register(client, "alice")
    app.config["LOGIN_MAX_ATTEMPTS"] = 3
    for _ in range(3):
        login(client, "alice", password="wrongpassword")
    r = login(client, "alice", password="password123")
    assert "Too many failed attempts" in r.get_data(as_text=True)


def test_logout_clears_session(client):
    register_and_login(client, "alice")
    client.get("/logout")
    r = client.get("/dashboard", follow_redirects=True)
    assert "Login" in r.get_data(as_text=True) or "login" in r.request.path


def test_dashboard_requires_login(client):
    r = client.get("/dashboard", follow_redirects=True)
    assert "login" in r.request.path
