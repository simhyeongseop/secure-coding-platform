"""여러 블루프린트에 걸쳐 쓰이는 보안 헬퍼: 인증/권한 데코레이터와 입력 검증 함수.

각 블루프린트마다 검증 로직을 따로 만들지 않고 여기 모아두는 이유는
spec §7.1("모든 엔드포인트")을 감사(audit)하기 쉽게 만들기 위함이다 —
특정 필드를 다루는 모든 라우트가 동일한 validator를 import해서 쓴다.
"""
import logging
import re
from functools import wraps

from flask import abort, session

logger = logging.getLogger("secure_coding")

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
# 영문자+숫자 최소 1개씩 포함, 8~64자. 특수문자 강제는 의도적으로 넣지 않았다
# (OWASP ASVS 2.1 가이드는 강제 복잡도보다 길이를 우선하도록 권장) — 다만
# spec §7.5가 요구하는 최소 기준으로 영문+숫자 혼합은 강제한다.
PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,64}$")


class ValidationError(Exception):
    """입력값이 유효하지 않을 때 발생시킨다. 호출부에서 flash+redirect 또는 400으로 변환한다."""


def validate_username(value):
    if not value or not USERNAME_RE.match(value):
        raise ValidationError("Username must be 3-20 characters: letters, numbers, underscore only.")
    return value


def validate_password(value):
    if not value or not PASSWORD_RE.match(value):
        raise ValidationError("Password must be 8-64 characters and include both letters and numbers.")
    return value


def validate_bio(value):
    value = (value or "").strip()
    if len(value) > 500:
        raise ValidationError("Bio must be 500 characters or fewer.")
    return value


def validate_product_title(value):
    value = (value or "").strip()
    if not value or len(value) > 100:
        raise ValidationError("Title is required and must be 100 characters or fewer.")
    return value


def validate_product_description(value):
    value = (value or "").strip()
    if not value or len(value) > 2000:
        raise ValidationError("Description is required and must be 2000 characters or fewer.")
    return value


def validate_price(value):
    try:
        price = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValidationError("Price must be a whole number.")
    if price < 0 or price > 1_000_000_000:
        raise ValidationError("Price must be between 0 and 1,000,000,000.")
    return price


def validate_reason(value):
    value = (value or "").strip()
    if not value or len(value) > 500:
        raise ValidationError("Reason is required and must be 500 characters or fewer.")
    return value


def validate_transfer_amount(value):
    try:
        amount = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValidationError("Amount must be a whole number.")
    if amount <= 0:
        raise ValidationError("Amount must be positive.")
    if amount > 1_000_000_000:
        raise ValidationError("Amount is too large.")
    return amount


def validate_search_query(value):
    value = (value or "").strip()
    if len(value) > 100:
        raise ValidationError("Search query must be 100 characters or fewer.")
    return value


def validate_message_content(value):
    value = (value or "").strip()
    if not value:
        raise ValidationError("Message cannot be empty.")
    if len(value) > 500:
        raise ValidationError("Message must be 500 characters or fewer.")
    return value


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            abort(401)
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            abort(401)
        if not session.get("is_admin"):
            logger.warning("Non-admin user %s attempted admin route", session.get("user_id"))
            abort(403)
        return view(*args, **kwargs)

    return wrapped
