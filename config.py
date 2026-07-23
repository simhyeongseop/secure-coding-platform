import os
import secrets

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name, default=False):
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


class Config:
    # spec §7.11: SECRET_KEY는 반드시 환경변수에서 읽고 코드에 하드코딩하지 않는다.
    # 랜덤 fallback은 빠른 로컬 스모크 테스트가 가능하도록 두는 것일 뿐이며,
    # 재시작마다 값이 바뀌어 기존 세션이 모두 무효화되므로 실제 배포 시에는
    # 반드시 SECRET_KEY를 명시적으로 설정해야 한다.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///market.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DEBUG = _env_bool("FLASK_DEBUG", False)

    # spec §7.6: HttpOnly + SameSite는 항상 켜두고, Secure는 실제로 HTTPS로
    # 서비스할 때만 켠다 (ngrok/TLS 뒤에서는 SESSION_COOKIE_SECURE=true로 설정).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)
    PERMANENT_SESSION_LIFETIME = 1800  # 세션 유휴 타임아웃 30분 (spec §7.6)

    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 업로드 용량 상한 5MB

    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    # 비즈니스 로직 임계치 (spec §4.4)
    REPORT_BLOCK_THRESHOLD = int(os.environ.get("REPORT_BLOCK_THRESHOLD", 3))

    # spec §7.8: 로그인 실패 잠금 정책
    LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", 5))
    LOGIN_LOCKOUT_SECONDS = int(os.environ.get("LOGIN_LOCKOUT_SECONDS", 300))

    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    RATELIMIT_ENABLED = False
