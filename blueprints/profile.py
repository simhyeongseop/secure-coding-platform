import logging

import bcrypt
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from extensions import db
from models import User
from security import ValidationError, login_required, validate_bio, validate_password

logger = logging.getLogger("secure_coding")

profile_bp = Blueprint("profile", __name__)


@profile_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = db.session.get(User, session["user_id"])
    if user is None:
        abort(401)

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_bio":
            try:
                bio = validate_bio(request.form.get("bio", ""))
            except ValidationError as e:
                flash(str(e))
                return redirect(url_for("profile.profile"))
            user.bio = bio
            db.session.commit()
            flash("Profile updated.")
            return redirect(url_for("profile.profile"))

        if action == "change_password":
            # spec §7.6: 민감한 작업 전에는 현재 비밀번호로 재인증한다.
            current_password = request.form.get("current_password", "").encode("utf-8")
            new_password = request.form.get("new_password", "")
            confirm = request.form.get("confirm_password", "")

            if not bcrypt.checkpw(current_password, user.password_hash.encode("utf-8")):
                logger.warning("Password change rejected: bad current password for %s", user.username)
                flash("Current password is incorrect.")
                return redirect(url_for("profile.profile"))

            try:
                validate_password(new_password)
            except ValidationError as e:
                flash(str(e))
                return redirect(url_for("profile.profile"))

            if new_password != confirm:
                flash("New passwords do not match.")
                return redirect(url_for("profile.profile"))

            user.password_hash = bcrypt.hashpw(new_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
            db.session.commit()
            logger.info("Password changed for %s", user.username)
            flash("Password changed.")
            return redirect(url_for("profile.profile"))

        abort(400)

    return render_template("profile.html", user=user)


@profile_bp.route("/user/<user_id>")
@login_required
def user_profile(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    # 공개용 뷰: 아이디와 소개글만 노출한다 (password_hash/balance/status 등
    # 민감 필드는 절대 렌더링하지 않는다).
    return render_template("user_profile.html", profile_user=user)
