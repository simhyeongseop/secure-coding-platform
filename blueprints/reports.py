import logging

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError

from extensions import db, limiter
from models import Product, Report, User
from security import ValidationError, login_required, validate_reason

logger = logging.getLogger("secure_coding")

reports_bp = Blueprint("reports", __name__)

VALID_TARGET_TYPES = {"user", "product"}


@reports_bp.route("/report", methods=["GET", "POST"])
@login_required
@limiter.limit("5 per minute")
def report():
    if request.method == "POST":
        target_type = request.form.get("target_type", "")
        target_id = request.form.get("target_id", "")

        if target_type not in VALID_TARGET_TYPES or not target_id:
            flash("Invalid report target.")
            return redirect(url_for("reports.report"))

        try:
            reason = validate_reason(request.form.get("reason", ""))
        except ValidationError as e:
            flash(str(e))
            return redirect(url_for("reports.report"))

        if target_type == "product":
            target = db.session.get(Product, target_id)
        else:
            target = db.session.get(User, target_id)
        if target is None:
            flash("Report target not found.")
            return redirect(url_for("reports.report"))

        if target_type == "user" and target_id == session["user_id"]:
            flash("You cannot report yourself.")
            return redirect(url_for("reports.report"))

        rpt = Report(reporter_id=session["user_id"], target_type=target_type, target_id=target_id, reason=reason)
        db.session.add(rpt)
        try:
            db.session.commit()
        except IntegrityError:
            # spec §4.4/§7.9: (reporter, target_type, target_id) 유니크 제약이
            # 같은 신고자의 반복 신고로 인한 카운트 부풀리기를 막아준다.
            db.session.rollback()
            flash("You have already reported this.")
            return redirect(url_for("reports.report"))

        logger.info("Report filed: reporter=%s type=%s target=%s", session["user_id"], target_type, target_id)

        threshold = current_app.config["REPORT_BLOCK_THRESHOLD"]
        count = Report.query.filter_by(target_type=target_type, target_id=target_id).count()
        if count >= threshold:
            if target_type == "product" and target.status == "active":
                target.status = "blocked"
                db.session.commit()
                logger.warning("Product auto-blocked after %d reports: %s", count, target_id)
            elif target_type == "user" and target.status == "active":
                target.status = "suspended"
                db.session.commit()
                logger.warning("User auto-suspended after %d reports: %s", count, target_id)

        flash("Report submitted.")
        return redirect(url_for("products.dashboard"))

    target_type = request.args.get("target_type", "")
    target_id = request.args.get("target_id", "")
    return render_template("report.html", target_type=target_type, target_id=target_id)
