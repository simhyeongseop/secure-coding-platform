import re

from tests.conftest import register_and_login


def create_product(client, title="Old Bike", description="desc", price="1000"):
    r = client.post(
        "/product/new",
        data={"title": title, "description": description, "price": price},
        follow_redirects=True,
    )
    return r


def get_product_id(html):
    m = re.search(r"/product/([0-9a-f-]{36})", html)
    return m.group(1) if m else None


def test_create_and_view_product(client):
    register_and_login(client, "alice")
    r = create_product(client)
    assert "Old Bike" in r.get_data(as_text=True)


def test_negative_price_rejected(client):
    register_and_login(client, "alice")
    r = create_product(client, price="-10")
    assert "between 0 and" in r.get_data(as_text=True)


def test_non_numeric_price_rejected(client):
    register_and_login(client, "alice")
    r = create_product(client, price="abc")
    assert "whole number" in r.get_data(as_text=True)


def test_oversized_title_rejected(client):
    register_and_login(client, "alice")
    r = create_product(client, title="x" * 200)
    assert "100 characters" in r.get_data(as_text=True)


def test_xss_in_title_is_escaped(client):
    register_and_login(client, "alice")
    payload = "<script>alert(1)</script>"
    r = create_product(client, title=payload)
    html = r.get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_only_owner_can_edit(client, app):
    register_and_login(client, "alice")
    create_product(client)
    r = client.get("/dashboard")
    product_id = get_product_id(r.get_data(as_text=True))

    other = app.test_client()
    register_and_login(other, "bob")
    r = other.get(f"/product/{product_id}/edit")
    assert r.status_code == 403


def test_only_owner_can_delete(client, app):
    register_and_login(client, "alice")
    create_product(client)
    r = client.get("/dashboard")
    product_id = get_product_id(r.get_data(as_text=True))

    other = app.test_client()
    register_and_login(other, "bob")
    r = other.post(f"/product/{product_id}/delete")
    assert r.status_code == 403


def test_missing_product_returns_404(client):
    register_and_login(client, "alice")
    r = client.get("/product/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404


def test_owner_can_edit_own_product(client):
    register_and_login(client, "alice")
    create_product(client)
    r = client.get("/dashboard")
    product_id = get_product_id(r.get_data(as_text=True))
    r = client.post(
        f"/product/{product_id}/edit",
        data={"title": "New Title", "description": "updated", "price": "500"},
        follow_redirects=True,
    )
    assert "New Title" in r.get_data(as_text=True)
