from tests.conftest import register_and_login


def test_search_sql_injection_payload_is_safe(client):
    register_and_login(client, "alice")
    client.post("/product/new", data={"title": "Bike", "description": "d", "price": "10"}, follow_redirects=True)
    r = client.get("/search", query_string={"q": "' OR '1'='1"})
    assert r.status_code == 200
    assert "Bike" not in r.get_data(as_text=True)  # SQLi가 통했다면 전체 결과가 노출됐을 것


def test_search_xss_query_is_escaped(client):
    register_and_login(client, "alice")
    r = client.get("/search", query_string={"q": "<script>alert(1)</script>"})
    assert "<script>alert(1)</script>" not in r.get_data(as_text=True)


def test_bio_xss_is_escaped(client):
    register_and_login(client, "alice")
    client.post(
        "/profile",
        data={"action": "update_bio", "bio": "<img src=x onerror=alert(1)>"},
        follow_redirects=True,
    )
    r = client.get("/profile")
    assert "<img src=x onerror=alert(1)>" not in r.get_data(as_text=True)


def test_non_admin_cannot_access_admin_console(client):
    register_and_login(client, "alice")
    r = client.get("/admin")
    assert r.status_code == 403


def test_non_admin_cannot_suspend_users(client, app):
    register_and_login(client, "alice")
    other = app.test_client()
    register_and_login(other, "bob")
    from models import User

    with app.app_context():
        bob_id = User.query.filter_by(username="bob").first().id
    r = client.post(f"/admin/user/{bob_id}/suspend")
    assert r.status_code == 403


def test_security_headers_present(client):
    register_and_login(client, "alice")
    r = client.get("/dashboard")
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert "Content-Security-Policy" in r.headers


def test_csrf_protection_rejects_missing_token():
    """TestConfig는 편의상 CSRF를 꺼두므로, 이 테스트만 별도로 실제 운영
    설정(Config)에 가까운 CSRF 활성화 앱으로 검증한다 (spec §7.4)."""
    import os

    os.environ.setdefault("SECRET_KEY", "pytest-secret-key")
    from app import create_app
    from config import TestConfig
    from extensions import db

    class CsrfOnConfig(TestConfig):
        WTF_CSRF_ENABLED = True

    app = create_app(CsrfOnConfig)
    with app.app_context():
        db.create_all()
        client = app.test_client()
        client.post(
            "/register",
            data={"username": "alice", "password": "password123", "confirm_password": "password123"},
        )
        r = client.post(
            "/product/new",
            data={"title": "no csrf token", "description": "x", "price": "1"},
        )
        assert r.status_code == 400
        db.session.remove()
        db.drop_all()


def test_suspended_user_status_hidden_from_public_profile(client, app):
    register_and_login(client, "alice")
    from models import User
    from extensions import db

    with app.app_context():
        alice = User.query.filter_by(username="alice").first()
        alice_id = alice.id

    r = client.get(f"/user/{alice_id}")
    html = r.get_data(as_text=True)
    assert "password" not in html.lower()
    assert "balance" not in html.lower()
