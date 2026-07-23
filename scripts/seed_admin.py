"""관리자 계정을 생성(또는 재설정)한다. 수동으로 실행:

    python scripts/seed_admin.py

환경변수(또는 .env)에서 ADMIN_USERNAME / ADMIN_PASSWORD를 읽는다. 관리자
계정은 공개 /register 폼으로는 절대 생성할 수 없으며(spec §3), is_admin=True를
설정하는 경로는 이 스크립트뿐이다.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt

from app import create_app
from extensions import db
from models import User
from security import ValidationError, validate_password, validate_username


def main():
    username = os.environ.get("ADMIN_USERNAME")
    password = os.environ.get("ADMIN_PASSWORD")

    if not username or not password:
        print("ADMIN_USERNAME and ADMIN_PASSWORD must be set in the environment (see .env.example).")
        sys.exit(1)

    try:
        validate_username(username)
        validate_password(password)
    except ValidationError as e:
        print(f"Refusing to seed admin: {e}")
        sys.exit(1)

    app = create_app()
    with app.app_context():
        user = User.query.filter_by(username=username).first()
        password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        if user is None:
            user = User(username=username, password_hash=password_hash, bio="", balance=0, status="active", is_admin=True)
            db.session.add(user)
            print(f"Created admin user '{username}'.")
        else:
            user.password_hash = password_hash
            user.is_admin = True
            user.status = "active"
            print(f"Updated existing user '{username}' to admin and reset its password.")
        db.session.commit()


if __name__ == "__main__":
    main()
