import logging

import bcrypt
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import update

from extensions import db, limiter
from models import Transfer, User
from security import ValidationError, login_required, validate_transfer_amount

logger = logging.getLogger("secure_coding")

transfers_bp = Blueprint("transfers", __name__)


@transfers_bp.route("/transfer", methods=["GET", "POST"])
@login_required
@limiter.limit("20 per minute")
def transfer():
    user = db.session.get(User, session["user_id"])

    if request.method == "POST":
        receiver_username = request.form.get("receiver_username", "").strip()
        current_password = request.form.get("current_password", "").encode("utf-8")

        try:
            amount = validate_transfer_amount(request.form.get("amount", ""))
        except ValidationError as e:
            flash(str(e))
            return redirect(url_for("transfers.transfer"))

        # spec §7.6: 민감한 작업(송금) 전에는 현재 비밀번호로 재인증한다.
        if not bcrypt.checkpw(current_password, user.password_hash.encode("utf-8")):
            flash("Current password is incorrect.")
            return redirect(url_for("transfers.transfer"))

        receiver = User.query.filter_by(username=receiver_username).first()
        if receiver is None:
            flash("Recipient not found.")
            return redirect(url_for("transfers.transfer"))
        if receiver.id == user.id:
            flash("You cannot transfer funds to yourself.")
            return redirect(url_for("transfers.transfer"))
        if receiver.status != "active":
            flash("Recipient account cannot receive funds.")
            return redirect(url_for("transfers.transfer"))

        # spec §4.5/§7.9: 원자적이고 race condition에 안전한 잔액 이동.
        # 아래 UPDATE 한 문장이 "잔액 확인"과 "차감"을 동시에 수행하므로,
        # 동시 요청이 "확인"과 "쓰기" 사이의 오래된 잔액값을 보고 잘못 처리하는
        # 전형적인 TOCTOU 이중 지불(double-spend) 문제가 발생하지 않는다.
        # WHERE 조건에 맞는 행이 없으면(잔액 부족) rowcount가 0이 되어 중단한다.
        result = db.session.execute(
            update(User)
            .where(User.id == user.id, User.balance >= amount)
            .values(balance=User.balance - amount)
        )
        if result.rowcount != 1:
            db.session.rollback()
            logger.warning("Transfer rejected (insufficient funds): %s -> %s amount=%s", user.username, receiver_username, amount)
            flash("Insufficient balance.")
            return redirect(url_for("transfers.transfer"))

        db.session.execute(
            update(User).where(User.id == receiver.id).values(balance=User.balance + amount)
        )
        db.session.add(Transfer(sender_id=user.id, receiver_id=receiver.id, amount=amount))
        db.session.commit()
        logger.info("Transfer committed: %s -> %s amount=%s", user.username, receiver_username, amount)
        flash(f"Transferred {amount} to {receiver_username}.")
        return redirect(url_for("transfers.transfer"))

    history = (
        Transfer.query.filter(
            (Transfer.sender_id == user.id) | (Transfer.receiver_id == user.id)
        )
        .order_by(Transfer.created_at.desc())
        .limit(50)
        .all()
    )
    users_by_id = {u.id: u.username for u in User.query.all()}
    return render_template("transfer.html", user=user, history=history, users_by_id=users_by_id)
