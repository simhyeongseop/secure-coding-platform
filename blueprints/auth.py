import logging
from datetime import datetime, timedelta, timezone

import bcrypt
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from extensions import db, limiter
from models import User
from security import ValidationError, validate_password, validate_username

logger = logging.getLogger("secure_coding")

auth_bp = Blueprint("auth", __name__)

# 존재하지 않는 아이디로 로그인 시도해도 동일하게 bcrypt 비교를 수행하기 위한
# 고정 더미 해시. 응답 시간 차이로 계정 존재 여부가 새어나가는 것을 막는다.
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password-for-timing", bcrypt.gensalt())


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("products.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        try:
            validate_username(username)
            validate_password(password)
        except ValidationError as e:
            flash(str(e))
            return redirect(url_for("auth.register"))

        if password != confirm:
            flash("Passwords do not match.")
            return redirect(url_for("auth.register"))

        if User.query.filter_by(username=username).first() is not None:
            # spec §4.1: 중복 아이디는 거부한다. 회원가입 시점의 존재 여부
            # 노출은 정상적인 UX이며, 로그인 시점의 사용자 열거(enumeration)
            # 문제와는 다르다.
            flash("That username is already taken.")
            return redirect(url_for("auth.register"))

        password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        user = User(username=username, password_hash=password_hash, bio="", balance=0, status="active", is_admin=False)
        db.session.add(user)
        db.session.commit()
        logger.info("New user registered: %s", username)
        flash("Registration complete. Please log in.")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if "user_id" in session:
        return redirect(url_for("products.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "").encode("utf-8")

        user = User.query.filter_by(username=username).first()

        now = datetime.now(timezone.utc)
        if user and user.locked_until and user.locked_until.replace(tzinfo=timezone.utc) > now:
            logger.warning("Login blocked (locked out): %s", username)
            flash("Too many failed attempts. Try again later.")
            return redirect(url_for("auth.login"))

        if user is None:
            bcrypt.checkpw(password, _DUMMY_HASH)  # 타이밍 노출 방지용 더미 비교
            ok = False
        else:
            ok = bcrypt.checkpw(password, user.password_hash.encode("utf-8"))

        if not ok:
            if user is not None:
                user.failed_login_count = (user.failed_login_count or 0) + 1
                if user.failed_login_count >= current_app.config["LOGIN_MAX_ATTEMPTS"]:
                    user.locked_until = now + timedelta(seconds=current_app.config["LOGIN_LOCKOUT_SECONDS"])
                    logger.warning("Account locked out after repeated failures: %s", username)
                db.session.commit()
            logger.info("Failed login attempt for username=%s", username)
            # spec §7.5: 아이디 존재 여부를 알려주지 않는 일반적인 오류 메시지.
            flash("Invalid username or password.")
            return redirect(url_for("auth.login"))

        if user.status != "active":
            logger.info("Login rejected for %s account: %s", user.status, username)
            flash(f"This account is {user.status} and cannot log in.")
            return redirect(url_for("auth.login"))

        user.failed_login_count = 0
        user.locked_until = None
        db.session.commit()

        # spec §7.6: 세션 고정(fixation) 공격을 막기 위해 로그인 시 세션을
        # 재발급한다 - 인증 정보를 쓰기 전에 기존 세션 데이터를 모두 지워서,
        # 공격자가 로그인 전에 미리 심어둔 쿠키 값이 로그인 후에도 그대로
        # 재사용되는 일이 없도록 한다.
        session.clear()
        session.permanent = True
        session["user_id"] = user.id
        session["username"] = user.username
        session["is_admin"] = bool(user.is_admin)
        logger.info("Login success: %s", username)
        flash("Logged in successfully.")
        return redirect(url_for("products.dashboard"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    logger.info("Logout: %s", session.get("username"))
    session.clear()
    flash("Logged out.")
    return redirect(url_for("index"))
