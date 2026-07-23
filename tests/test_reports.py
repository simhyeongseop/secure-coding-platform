import re

from tests.conftest import register_and_login


def get_product_id(html):
    m = re.search(r"/product/([0-9a-f-]{36})", html)
    return m.group(1) if m else None


def create_product(client, title="Reportable"):
    client.post(
        "/product/new", data={"title": title, "description": "desc", "price": "10"}, follow_redirects=True
    )
    r = client.get("/dashboard")
    return get_product_id(r.get_data(as_text=True))


def submit_report(client, target_type, target_id, reason="bad listing"):
    return client.post(
        "/report",
        data={"target_type": target_type, "target_id": target_id, "reason": reason},
        follow_redirects=True,
    )


def test_report_requires_reason(client):
    register_and_login(client, "alice")
    product_id = create_product(client)
    r = submit_report(client, "product", product_id, reason="")
    assert "required" in r.get_data(as_text=True).lower()


def test_duplicate_report_rejected(client, app):
    register_and_login(client, "alice")
    product_id = create_product(client)
    reporter = app.test_client()
    register_and_login(reporter, "reporter1")
    submit_report(reporter, "product", product_id)
    r = submit_report(reporter, "product", product_id, reason="reporting again")
    assert "already reported" in r.get_data(as_text=True)


def test_cannot_report_self(client):
    register_and_login(client, "alice")
    from extensions import db
    from models import User

    with client.application.app_context():
        alice_id = User.query.filter_by(username="alice").first().id
    r = submit_report(client, "user", alice_id)
    assert "yourself" in r.get_data(as_text=True).lower()


def test_product_blocked_after_threshold(client, app):
    app.config["REPORT_BLOCK_THRESHOLD"] = 2
    register_and_login(client, "seller1")
    product_id = create_product(client)

    for i in range(2):
        reporter = app.test_client()
        register_and_login(reporter, f"reporter{i}")
        submit_report(reporter, "product", product_id)

    from extensions import db
    from models import Product

    with app.app_context():
        product = db.session.get(Product, product_id)
        assert product.status == "blocked"


def test_user_suspended_after_threshold(client, app):
    app.config["REPORT_BLOCK_THRESHOLD"] = 2
    register_and_login(client, "victim")
    from models import User
    from extensions import db

    with app.app_context():
        victim_id = User.query.filter_by(username="victim").first().id

    for i in range(2):
        reporter = app.test_client()
        register_and_login(reporter, f"ureporter{i}")
        submit_report(reporter, "user", victim_id)

    with app.app_context():
        victim = User.query.filter_by(username="victim").first()
        assert victim.status == "suspended"

    fresh = app.test_client()
    r = fresh.post("/login", data={"username": "victim", "password": "password123"}, follow_redirects=True)
    assert "suspended" in r.get_data(as_text=True).lower()
