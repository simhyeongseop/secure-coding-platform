import os

os.environ.setdefault("SECRET_KEY", "pytest-secret-key")

import pytest

from app import create_app
from config import TestConfig
from extensions import db


@pytest.fixture()
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, username, password="password123"):
    return client.post(
        "/register",
        data={"username": username, "password": password, "confirm_password": password},
        follow_redirects=True,
    )


def login(client, username, password="password123"):
    return client.post(
        "/login", data={"username": username, "password": password}, follow_redirects=True
    )


def register_and_login(client, username, password="password123"):
    register(client, username, password)
    return login(client, username, password)
