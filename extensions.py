"""확장(extension) 인스턴스를 여기서 생성한다 (app.py가 아니라).
블루프린트 모듈들이 app 팩토리로 되돌아가는 순환 import 없이
이 인스턴스들을 그대로 import 해서 쓸 수 있도록 하기 위함이다."""
from flask_sqlalchemy import SQLAlchemy
from flask_socketio import SocketIO
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db = SQLAlchemy()
socketio = SocketIO()
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=[])
