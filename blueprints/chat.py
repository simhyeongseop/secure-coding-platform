import logging
import time
from collections import defaultdict, deque

from flask import Blueprint, abort, render_template, session
from flask_socketio import emit, join_room, rooms

from extensions import db, socketio
from models import Message, User
from security import ValidationError, login_required, validate_message_content

logger = logging.getLogger("secure_coding")

chat_bp = Blueprint("chat", __name__)

GLOBAL_ROOM = "global"

# spec §7.8: 채팅 도배/스팸을 rate limit으로 제한한다. 단일 서버 프로세스
# 과제이므로 프로세스 내 메모리 기반 sliding window로 충분하다 (한계: 워커가
# 여러 개인 배포 환경에서는 Redis 같은 공유 저장소가 필요함 - 문서화된 제약).
_MESSAGE_WINDOW_SECONDS = 10
_MESSAGE_WINDOW_MAX = 8
_recent_sends = defaultdict(lambda: deque(maxlen=_MESSAGE_WINDOW_MAX))


def _dm_room(user_a, user_b):
    a, b = sorted([user_a, user_b])
    return f"dm_{a}_{b}"


def _rate_limited(user_id):
    now = time.time()
    q = _recent_sends[user_id]
    if len(q) == _MESSAGE_WINDOW_MAX and now - q[0] < _MESSAGE_WINDOW_SECONDS:
        return True
    q.append(now)
    return False


@chat_bp.route("/chat/<other_user_id>")
@login_required
def dm_chat(other_user_id):
    other = db.session.get(User, other_user_id)
    if other is None:
        abort(404)
    if other.id == session["user_id"]:
        abort(400)
    room = _dm_room(session["user_id"], other_user_id)
    history = (
        Message.query.filter_by(room=room)
        .order_by(Message.created_at.asc())
        .limit(200)
        .all()
    )
    senders = {u.id: u.username for u in User.query.all()}
    return render_template("chat.html", other=other, room=room, history=history, senders=senders, is_global=False)


@chat_bp.route("/chat")
@login_required
def global_chat():
    history = (
        Message.query.filter_by(room=GLOBAL_ROOM)
        .order_by(Message.created_at.asc())
        .limit(200)
        .all()
    )
    senders = {u.id: u.username for u in User.query.all()}
    return render_template("chat.html", other=None, room=GLOBAL_ROOM, history=history, senders=senders, is_global=True)


@socketio.on("connect")
def handle_connect():
    if "user_id" not in session:
        logger.info("Rejected unauthenticated socket connection")
        return False  # 연결 거부
    return True


@socketio.on("join")
def handle_join(data):
    if "user_id" not in session:
        return
    room = (data or {}).get("room", "")
    if room == GLOBAL_ROOM:
        join_room(room)
        return
    # 1:1 방 이름에는 자기 자신의 id가 반드시 포함되어야 한다. 그렇지 않으면
    # 임의의 DM 방에 join해서 남의 메시지를 읽을 수 있다 (HTTP 라우트의
    # spec §7.7 IDOR 방지와 동일한 원리를 웹소켓에도 적용한 것).
    if room.startswith("dm_") and session["user_id"] in room.split("_")[1:3]:
        join_room(room)
    else:
        logger.warning("Blocked unauthorized room join: user=%s room=%s", session.get("user_id"), room)


@socketio.on("send_message")
def handle_send_message(data):
    if "user_id" not in session:
        return
    user_id = session["user_id"]

    user = db.session.get(User, user_id)
    if user is None or user.status != "active":
        return

    room = (data or {}).get("room", "")
    if room != GLOBAL_ROOM and not (room.startswith("dm_") and user_id in room.split("_")[1:3]):
        logger.warning("Blocked send to unauthorized room: user=%s room=%s", user_id, room)
        return

    if _rate_limited(user_id):
        emit("chat_error", {"error": "You are sending messages too fast."})
        return

    try:
        content = validate_message_content((data or {}).get("content", ""))
    except ValidationError as e:
        emit("chat_error", {"error": str(e)})
        return

    receiver_id = None
    if room != GLOBAL_ROOM:
        ids = room.split("_")[1:3]
        receiver_id = ids[0] if ids[1] == user_id else ids[1]

    msg = Message(sender_id=user_id, receiver_id=receiver_id, room=room, content=content)
    db.session.add(msg)
    db.session.commit()

    # 서버는 원본 텍스트를 그대로 보내고, 클라이언트는 반드시 textContent로만
    # 렌더링해야 한다(innerHTML 금지) - 템플릿이 나중에 바뀌어도 안전하도록
    # Jinja 자동 이스케이프 위에 한 겹 더하는 심층 방어(defense in depth)다.
    emit(
        "receive_message",
        {
            "room": room,
            "sender": user.username,
            "content": content,
            "created_at": msg.created_at.isoformat(),
        },
        to=room,
    )
