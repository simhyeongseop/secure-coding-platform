import os
import tempfile
import threading

from tests.conftest import register_and_login


def set_balance(app, username, amount):
    from extensions import db
    from models import User

    with app.app_context():
        user = User.query.filter_by(username=username).first()
        user.balance = amount
        db.session.commit()


def get_balance(app, username):
    from models import User

    with app.app_context():
        return User.query.filter_by(username=username).first().balance


def do_transfer(client, receiver, amount, password="password123"):
    return client.post(
        "/transfer",
        data={"receiver_username": receiver, "amount": str(amount), "current_password": password},
        follow_redirects=True,
    )


def test_negative_amount_rejected(client, app):
    register_and_login(client, "alice")
    register_and_login(app.test_client(), "bob")
    r = do_transfer(client, "bob", -50)
    assert "positive" in r.get_data(as_text=True).lower() or "whole number" in r.get_data(as_text=True).lower()


def test_zero_amount_rejected(client, app):
    register_and_login(client, "alice")
    register_and_login(app.test_client(), "bob")
    r = do_transfer(client, "bob", 0)
    assert "positive" in r.get_data(as_text=True).lower()


def test_self_transfer_rejected(client):
    register_and_login(client, "alice")
    set_balance(client.application, "alice", 1000)
    r = do_transfer(client, "alice", 10)
    assert "yourself" in r.get_data(as_text=True).lower()


def test_wrong_current_password_rejected(client, app):
    register_and_login(client, "alice")
    register_and_login(app.test_client(), "bob")
    set_balance(app, "alice", 1000)
    r = do_transfer(client, "bob", 10, password="wrongpassword")
    assert "incorrect" in r.get_data(as_text=True).lower()
    assert get_balance(app, "alice") == 1000


def test_insufficient_balance_rejected(client, app):
    register_and_login(client, "alice")
    register_and_login(app.test_client(), "bob")
    set_balance(app, "alice", 10)
    r = do_transfer(client, "bob", 1000)
    assert "Insufficient" in r.get_data(as_text=True)
    assert get_balance(app, "alice") == 10
    assert get_balance(app, "bob") == 0


def test_successful_transfer_moves_balance(client, app):
    register_and_login(client, "alice")
    register_and_login(app.test_client(), "bob")
    set_balance(app, "alice", 1000)
    r = do_transfer(client, "bob", 300)
    assert "Transferred" in r.get_data(as_text=True)
    assert get_balance(app, "alice") == 700
    assert get_balance(app, "bob") == 300


def test_concurrent_transfers_do_not_double_spend():
    """spec §4.5/§7.9: 동시에 여러 송금 요청이 들어와도 잔액이 음수가 되거나
    이중 지불이 발생하지 않아야 한다. 파일 기반 SQLite로 실제 스레드 동시성을
    재현한다 (in-memory DB는 스레드 간 연결이 공유되지 않아 이 시나리오를
    재현할 수 없다)."""
    from app import create_app
    from config import TestConfig
    from extensions import db

    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        class ConcurrencyConfig(TestConfig):
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{path}"

        app = create_app(ConcurrencyConfig)
        with app.app_context():
            db.create_all()

        c1 = app.test_client()
        c2 = app.test_client()
        register_and_login(c1, "alice")
        register_and_login(c2, "bob")
        set_balance(app, "alice", 100)

        results = []

        def attempt():
            r = do_transfer(c1, "bob", 80)
            results.append(r.get_data(as_text=True))

        threads = [threading.Thread(target=attempt) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        alice_balance = get_balance(app, "alice")
        bob_balance = get_balance(app, "bob")
        assert alice_balance >= 0, "balance went negative -> double-spend bug"
        assert alice_balance + bob_balance == 100, "money was created or destroyed"

        with app.app_context():
            db.engine.dispose()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass  # Windows는 아직 열려 있는 파일 핸들에 대해 삭제를 거부할 수 있음 (정리 실패는 테스트 결과에 무관)
