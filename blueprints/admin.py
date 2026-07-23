import logging

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from extensions import db
from models import Product, Report, User
from security import admin_required

logger = logging.getLogger("secure_coding")

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin")
@admin_required
def console():
    users = User.query.order_by(User.created_at.desc()).all()
    products = Product.query.order_by(Product.created_at.desc()).all()
    reports = Report.query.order_by(Report.created_at.desc()).all()
    return render_template("admin.html", users=users, products=products, reports=reports)


@admin_bp.route("/admin/user/<user_id>/suspend", methods=["POST"])
@admin_required
def suspend_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == session["user_id"]:
        flash("You cannot suspend your own account.")
        return redirect(url_for("admin.console"))
    user.status = "suspended"
    db.session.commit()
    logger.warning("Admin %s suspended user %s", session["user_id"], user_id)
    flash(f"{user.username} suspended.")
    return redirect(url_for("admin.console"))


@admin_bp.route("/admin/user/<user_id>/reactivate", methods=["POST"])
@admin_required
def reactivate_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    user.status = "active"
    user.failed_login_count = 0
    user.locked_until = None
    db.session.commit()
    logger.info("Admin %s reactivated user %s", session["user_id"], user_id)
    flash(f"{user.username} reactivated.")
    return redirect(url_for("admin.console"))


@admin_bp.route("/admin/product/<product_id>/delete", methods=["POST"])
@admin_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    db.session.delete(product)
    db.session.commit()
    logger.warning("Admin %s deleted product %s", session["user_id"], product_id)
    flash("Product deleted.")
    return redirect(url_for("admin.console"))


@admin_bp.route("/admin/product/<product_id>/unblock", methods=["POST"])
@admin_required
def unblock_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    product.status = "active"
    db.session.commit()
    logger.info("Admin %s unblocked product %s", session["user_id"], product_id)
    flash("Product unblocked.")
    return redirect(url_for("admin.console"))


@admin_bp.route("/admin/report/<report_id>/resolve", methods=["POST"])
@admin_required
def resolve_report(report_id):
    from datetime import datetime, timezone

    rpt = db.session.get(Report, report_id)
    if rpt is None:
        abort(404)
    rpt.resolved = True
    rpt.resolved_by = session["user_id"]
    rpt.resolved_at = datetime.now(timezone.utc)
    db.session.commit()
    logger.info("Admin %s resolved report %s", session["user_id"], report_id)
    flash("Report marked resolved.")
    return redirect(url_for("admin.console"))
