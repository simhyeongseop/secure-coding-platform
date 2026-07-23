import uuid
from datetime import datetime, timezone

from extensions import db


def _uuid():
    return str(uuid.uuid4())


def _now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "user"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    username = db.Column(db.String(32), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    bio = db.Column(db.Text, nullable=True, default="")
    balance = db.Column(db.Integer, nullable=False, default=0)
    # active | dormant | suspended
    status = db.Column(db.String(16), nullable=False, default="active")
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_now)

    # spec §7.8: 로그인 실패 잠금 처리를 위한 상태값
    failed_login_count = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)

    def is_active_status(self):
        return self.status == "active"


class Product(db.Model):
    __tablename__ = "product"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Integer, nullable=False)
    image_path = db.Column(db.String(255), nullable=True)  # 서버가 생성한 파일명만 저장
    seller_id = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=False)
    # active | blocked
    status = db.Column(db.String(16), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=_now)

    seller = db.relationship("User", foreign_keys=[seller_id])


class Report(db.Model):
    __tablename__ = "report"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    reporter_id = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=False)
    target_type = db.Column(db.String(16), nullable=False)  # user | product
    target_id = db.Column(db.String(36), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_now)
    resolved = db.Column(db.Boolean, nullable=False, default=False)
    resolved_by = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        # spec §4.4 / §7.9: 같은 신고자가 동일 대상을 반복 신고해서
        # 신고 건수를 부풀리지 못하도록 유니크 제약으로 막는다.
        db.UniqueConstraint("reporter_id", "target_type", "target_id", name="uq_report_dedup"),
    )


class Message(db.Model):
    __tablename__ = "message"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    sender_id = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=False)
    receiver_id = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=True)  # null = global room
    room = db.Column(db.String(80), nullable=False, index=True)
    content = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_now)


class Transfer(db.Model):
    __tablename__ = "transfer"

    id = db.Column(db.String(36), primary_key=True, default=_uuid)
    sender_id = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=False)
    receiver_id = db.Column(db.String(36), db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_now)
