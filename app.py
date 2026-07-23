import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from config import Config
from extensions import csrf, db, limiter, socketio


def configure_logging(app):
    # spec §7.10: 보안 관련 이벤트는 비밀정보 노출 없이 로깅한다.
    # request.form/비밀번호/토큰 등은 어디에서도 절대 로그로 남기지 않는다.
    logger = logging.getLogger("secure_coding")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        os.makedirs(app.instance_path, exist_ok=True)
        handler = RotatingFileHandler(
            os.path.join(app.instance_path, "security.log"), maxBytes=1_000_000, backupCount=3
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
        if app.debug:
            logger.addHandler(logging.StreamHandler())
    return logger


def register_error_handlers(app):
    def render_error(code):
        return render_template(f"errors/{code}.html"), code

    @app.errorhandler(400)
    def bad_request(e):
        return render_error(400)

    @app.errorhandler(401)
    def unauthorized(e):
        flash("Please log in to continue.")
        return redirect(url_for("auth.login"))

    @app.errorhandler(403)
    def forbidden(e):
        return render_error(403)

    @app.errorhandler(404)
    def not_found(e):
        return render_error(404)

    @app.errorhandler(500)
    def server_error(e):
        # spec §7.10: 스택 트레이스나 내부 정보를 클라이언트에 노출하지 않는다.
        app.logger.getChild("secure_coding").error("Unhandled server error", exc_info=e)
        logging.getLogger("secure_coding").error("Unhandled server error: %s", repr(e))
        return render_error(500)


def register_security_headers(app):
    @app.after_request
    def set_security_headers(response):
        # spec §7.3/§7.12 및 체크리스트의 "보안 헤더 설정" 항목 대응.
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self' ws: wss:; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'"
        )
        return response


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    socketio.init_app(app, cors_allowed_origins=[], async_mode="threading")

    configure_logging(app)
    register_error_handlers(app)
    register_security_headers(app)

    from blueprints.auth import auth_bp
    from blueprints.profile import profile_bp
    from blueprints.products import products_bp
    from blueprints.search import search_bp
    from blueprints.reports import reports_bp
    from blueprints.transfers import transfers_bp
    from blueprints.admin import admin_bp
    from blueprints import chat as chat_module  # import 시점에 socketio 핸들러들이 등록된다

    app.register_blueprint(auth_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(transfers_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(chat_module.chat_bp)

    @app.route("/")
    def index():
        if "user_id" in session:
            return redirect(url_for("products.dashboard"))
        return render_template("index.html")

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    # spec §7.10: 공유/배포 환경에서는 반드시 debug=False. FLASK_DEBUG
    # 환경변수(config.py 참고)로만 제어하며 절대 코드에 True로 하드코딩하지 않는다.
    socketio.run(app, host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
