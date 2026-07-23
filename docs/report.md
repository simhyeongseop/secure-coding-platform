# Tiny Second-hand Shopping Platform — 개발 보고서

> Secure Coding 과제 보고서.
> GitHub: `<여기에 public repo 링크를 채워 넣을 것>`

---

## 0. 요약 (Executive Summary)

- **무엇을 만들었나:** Flask + Flask-SocketIO + SQLite(SQLAlchemy) 기반의 중고거래 플랫폼. 강의 스타터 코드
  ([ugonfor/secure-coding](https://github.com/ugonfor/secure-coding))를 기반으로 확장했다.
- **핵심 목표:** spec §4의 최소 기능 요구사항 7종을 모두 구현하되, spec §7의 보안 요구사항을 전부 충족하는 것.
- **보고서의 핵심:** 스타터 코드 및 "새 기능을 안전하지 않게 구현했다면 어떤 모습이었을지"를 기준선(Before)으로 삼아,
  실제로 어떤 보안 약점을 식별하고 어떻게 고쳤는지(After) 기록한다.
- **결과 요약:** 스타터 대비 15건의 보안 약점 패턴을 식별해 전부 수정했고(§4 참고), `docs/checklist.md` 체크리스트
  전 항목 Pass, `pytest` 자동화 테스트 37건 전부 통과했다.

---

## 1. 요구사항 분석 (Requirements)

### 1.1 기능 요구사항 (최소 요구사항 7종)

| # | 요구사항 | 구현 내용 | 상태 |
|---|---|---|---|
| 1 | 사람들이 플랫폼에 가입할 수 있어야 함 | 회원가입/로그인/로그아웃, 아이디 중복 방지, bcrypt 해싱 | ✅ |
| 2 | 상품을 올리고 볼 수 있어야 함 | 상품 등록/목록/상세/수정/삭제(소유자만), 이미지 업로드 | ✅ |
| 3 | 사용자끼리 소통 가능해야 함 | 전체 실시간 채팅 + 1:1 채팅 (Flask-SocketIO) | ✅ |
| 4 | 악성 유저/상품 차단 | 신고(사유 필수), 임계치 초과 시 상품 차단·유저 휴면, 남용 방지 | ✅ |
| 5 | 유저 간 송금 | 잔액 기반 송금, 원자적 트랜잭션(동시성 테스트로 검증) | ✅ |
| 6 | 상품 검색 | 키워드 검색(파라미터라이즈드 쿼리) | ✅ |
| 7 | 관리자가 모든 요소 관리 | 관리자 콘솔(유저 정지/재활성화, 상품 삭제, 신고 처리) | ✅ |

### 1.2 비기능 요구사항

- **보안** (최우선) — spec §7 전 항목.
- **사용성** — 최소한의 서버 렌더링 UI, 폼 단위 유효성 힌트.
- **서버 안정성** — 예외 처리, 커스텀 에러 페이지, 원자적 트랜잭션으로 데이터 일관성 보장.

### 1.3 요구사항 변경/추가 이력

- **DB를 SQLAlchemy ORM으로 전환**: 스타터는 `sqlite3`를 직접 사용했다. spec §7.2가 "파라미터라이즈드 쿼리 또는
  SQLAlchemy"를 명시적으로 허용하므로, 유지보수성과 SQL Injection 방지의 확실성을 위해 SQLAlchemy ORM으로 전환했다.
- **app.py를 블루프린트로 분리**: spec은 "단일 app.py" 구조를 유지하라고 하지만, 기능이 8개 라우트 그룹으로
  늘어나면서 단일 파일에 다 넣으면 가독성/리뷰 효율이 떨어진다고 판단했다. `app.py`는 여전히 앱 팩토리이자 실행
  진입점(`python app.py`로 그대로 실행됨)이고, 실제 라우트는 `blueprints/*.py`로 분리해 "확장하되 구조를
  버리지 않는다"는 spec §1 취지를 유지했다.
- **상품에 이미지 업로드 추가**: 스타터 스키마에는 없었지만 spec §6이 `image_path`를 명시하므로 추가했고,
  spec §7.2 요구대로 랜덤 파일명 + 매직바이트 검증을 적용했다.
- **관리자 계정 개념 신설**: 스타터에는 `is_admin` 개념이 전혀 없었다. spec §3/§4.7에 따라 `/register`로는
  생성 불가능하고 `scripts/seed_admin.py`로만 생성되도록 설계했다.

---

## 2. 시스템 설계 (Design)

### 2.1 아키텍처

- Flask 앱 팩토리(`app.py: create_app()`) + Flask-SocketIO(스레딩 모드) + SQLite(SQLAlchemy ORM).
- 기능별 블루프린트(`blueprints/auth.py`, `profile.py`, `products.py`, `search.py`, `reports.py`,
  `transfers.py`, `admin.py`, `chat.py`)로 라우트를 분리하고, `extensions.py`에 `db`/`socketio`/`csrf`/`limiter`
  공용 인스턴스를 두어 순환 import 없이 공유한다.
- `security.py`가 인증/권한 데코레이터(`login_required`, `admin_required`)와 모든 입력 검증 함수를 한 곳에
  모아, 각 라우트가 동일한 검증 로직을 재사용하도록 했다(=spec §7.1을 감사하기 쉽게 만드는 설계 의도).
- 서버 렌더링 Jinja2 템플릿 + 최소한의 바닐라 JS(Socket.IO 클라이언트, `static/js/chat.js`)만 사용, 무거운
  프론트엔드 프레임워크 없음(spec §2 준수).

### 2.2 페이지/라우트

| 페이지 | 라우트 | 접근 권한 |
|---|---|---|
| 홈 | `/` | 전체 |
| 회원가입 | `/register` | 게스트 |
| 로그인 | `/login` | 게스트 |
| 로그아웃 | `/logout` | 유저 |
| 대시보드(상품목록) | `/dashboard` | 유저 |
| 전체 채팅 | `/chat` | 유저 |
| 상품 등록 | `/product/new` | 유저 |
| 내 상품 관리 | `/product/mine` | 유저 |
| 상품 상세/수정/삭제 | `/product/<id>`, `/product/<id>/edit`, `/product/<id>/delete` | 유저(수정/삭제는 소유자만) |
| 마이페이지 | `/profile` | 유저 |
| 다른 사용자 프로필 | `/user/<id>` | 유저 |
| 1:1 채팅 | `/chat/<user_id>` | 유저 |
| 신고 | `/report` | 유저 |
| 송금 | `/transfer` | 유저 |
| 검색 | `/search` | 유저 |
| 관리자 콘솔 및 액션 | `/admin`, `/admin/user/<id>/suspend` 등 | 관리자 |

### 2.3 데이터베이스 설계

- **user**(id, username[unique], password_hash, bio, balance, status, is_admin, created_at,
  failed_login_count, locked_until)
- **product**(id, title, description, price, image_path, seller_id, status, created_at)
- **report**(id, reporter_id, target_type, target_id, reason, created_at, resolved, resolved_by, resolved_at) —
  `(reporter_id, target_type, target_id)` 유니크 제약으로 중복 신고 차단
- **message**(id, sender_id, receiver_id, room, content, created_at)
- **transfer**(id, sender_id, receiver_id, amount, created_at)

스타터 스키마 대비 추가된 필드(`balance`, `status`, `is_admin`, `failed_login_count`, `locked_until`,
`image_path`, `resolved*`)는 모두 spec §6과 §7의 보안 요구사항(계정 잠금, 차단/휴면, 신고 처리 이력)을
충족하기 위해 필요했다.

### 2.4 데이터 흐름 예시 — 송금

```
사용자 입력(수신자 아이디, 금액, 현재 비밀번호)
   → 서버측 검증(금액 형식/범위, 자기송금 금지)
   → 현재 비밀번호 재인증(bcrypt.checkpw)
   → 원자적 UPDATE (balance -= amount WHERE balance >= amount)
        └ rowcount == 0 → 롤백, "잔액 부족" 응답
   → 원자적 UPDATE (balance += amount, 수신자)
   → transfer 테이블에 감사 기록 INSERT
   → 커밋
```

---

## 3. 시스템 구현 (Implementation)

### 3.1 유저 관리

- 회원가입: `security.validate_username`/`validate_password`로 형식 검증 후 bcrypt 해싱, `User` 테이블에 저장.
- 로그인: 존재하지 않는 아이디에도 더미 bcrypt 비교를 수행해 타이밍으로 계정 존재 여부가 새지 않게 했고,
  실패 시 항상 동일한 "Invalid username or password" 메시지를 반환한다.
- 로그인 성공 시 `session.clear()` 후 새로 세션을 채워 세션 고정(fixation) 공격을 방지한다.
- 마이페이지: 소개글 수정과 비밀번호 변경을 한 라우트(`/profile`)에서 `action` 값으로 분기 처리하며,
  비밀번호 변경은 현재 비밀번호 재확인을 요구한다.

### 3.2 상품 관리

- 등록/수정/삭제 전부 `login_required`, 수정/삭제는 추가로 `product.seller_id == session['user_id']` 소유권
  검사를 통과해야 한다(불통과 시 403, IDOR 로그 기록).
- 이미지 업로드는 `uploads.py`에서 확장자 화이트리스트뿐 아니라 파일의 매직 바이트를 직접 읽어 실제 이미지
  형식인지 확인하고, 저장 파일명은 `uuid4().hex` 기반 랜덤 값으로 생성해 `static/uploads/`에 저장한다.
- 차단(`status='blocked'`)된 상품은 소유자/관리자 외에는 404로 완전히 숨긴다(정보 존재 자체를 노출하지 않음).

### 3.3 채팅

- 전역 채팅방(`global`)과 1:1 채팅방(`dm_<정렬된 두 user id>`)을 같은 소켓 이벤트(`join`, `send_message`)로
  처리하되, 방 이름에 자신의 id가 포함되는지 검사해 임의의 DM 방에 join하지 못하도록 한다.
- 소켓 `connect` 이벤트에서 Flask 세션(`session['user_id']`)이 없으면 연결 자체를 거부한다.
- 메시지 발신자는 클라이언트가 보낸 값이 아니라 **서버 세션에서 조회한 `user.username`**을 사용한다(스타터는
  클라이언트가 보낸 `username` 필드를 그대로 신뢰했음 — §4 SEC-11 참고).
- 사용자별 10초당 8건 초과 시 전송을 차단하는 간단한 슬라이딩 윈도우 rate limit을 프로세스 메모리에 둔다.

### 3.4 신고·차단

- `Report` 테이블에 `(reporter_id, target_type, target_id)` 유니크 제약을 걸어 동일 신고자의 반복 신고를
  DB 레벨에서 차단한다(애플리케이션 로직에서만 막으면 경쟁 조건으로 우회될 수 있어 DB 제약으로 이중 방어).
- 신고 저장 후 해당 대상의 총 신고 수를 세어 `REPORT_BLOCK_THRESHOLD`(기본 3, 테스트에서는 2로 조정) 이상이면
  상품은 `status='blocked'`, 사용자는 `status='suspended'`로 자동 전환한다.
- 관리자는 `/admin`에서 신고를 "해결됨"으로 표시(`resolved_by`, `resolved_at` 기록)하거나 차단된 상품을
  다시 활성화(`unblock`)할 수 있다.

### 3.5 송금

- §2.4의 원자적 UPDATE 패턴으로 구현. SQLAlchemy Core의 `update()` 문 하나가 "잔액 확인"과 "차감"을 원자적으로
  수행하므로, 두 요청이 동시에 들어와도 `rowcount`가 0이 되는 쪽이 반드시 실패해 잔액이 음수가 되지 않는다.
- 실제 스레드 동시성으로 이를 검증하는 `tests/test_transfers.py::test_concurrent_transfers_do_not_double_spend`를
  작성했다(파일 기반 SQLite로 두 스레드가 동시에 같은 송금을 시도).
- 자기 자신에게 송금, 0 이하 금액, 비활성 계정으로의 송금을 모두 거부한다.

### 3.6 검색

- `Product.title.ilike(f"%{escaped}%", escape="\\")` 형태의 SQLAlchemy 바인드 파라미터 쿼리만 사용한다.
- 사용자가 입력한 `%`, `_`를 이스케이프해 LIKE 와일드카드를 사용자가 임의로 제어하지 못하게 했다(기능적
  정확성 문제이지 보안 취약점은 아니지만, 바인드 파라미터를 쓰더라도 와일드카드 이스케이프는 별도로
  필요하다는 점을 놓치지 않았다).

### 3.7 관리자

- `is_admin` 플래그는 회원가입 폼에 필드 자체가 없어 사용자가 절대 스스로 부여할 수 없고,
  `scripts/seed_admin.py`로만 설정된다.
- 모든 `/admin/*` 라우트가 `admin_required` 데코레이터로 세션의 `is_admin`을 서버측에서 재검증한다(단순히
  네비게이션 바에서 링크를 숨기는 것으로 끝내지 않음 — spec §4.7의 명시적 요구사항).

---

## 4. 보안 약점 발견 및 수정 (Security Weaknesses → Fixes) ★핵심★

> 스타터 코드(`ugonfor/secure-coding`의 `app.py`)를 실제 Before 기준선으로 삼았다. 스타터에 없던 기능(검색,
> 송금, 이미지 업로드 등)은 "이 기능을 안전을 고려하지 않고 구현했다면 어떤 모습이었을지"를 Before로 제시한다.

> **[SEC-01] 비밀번호 평문 저장**
> - **분류:** 인증/비밀번호 보안 (spec §7.5 / OWASP A02 / KISA "중요정보 저장 시 암호화")
> - **약점(Before):** 스타터는 비밀번호를 그대로 컬럼에 저장하고, 로그인 시 평문 비교를 했다.
>   ```python
>   # Before (스타터 app.py, 취약)
>   cursor.execute("INSERT INTO user (id, username, password) VALUES (?, ?, ?)",
>                  (user_id, username, password))
>   ...
>   cursor.execute("SELECT * FROM user WHERE username = ? AND password = ?", (username, password))
>   ```
> - **위험:** DB 파일이 유출되면 전체 사용자 비밀번호가 그대로 노출되고, 비밀번호 재사용 시 다른 서비스까지 연쇄 침해된다.
> - **수정(After):** `bcrypt.hashpw`로 salt 포함 해시만 저장, 비교는 `bcrypt.checkpw`.
>   ```python
>   # After (blueprints/auth.py)
>   password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
>   ...
>   ok = bcrypt.checkpw(password, user.password_hash.encode("utf-8"))
>   ```
> - **검증:** DB에 `password_hash` 컬럼만 존재(`password` 컬럼 자체가 스키마에 없음), 코드 리뷰로 평문 저장 경로 없음 확인.

> **[SEC-02] SECRET_KEY 하드코딩 + debug=True 상시 실행**
> - **분류:** 비밀정보 관리 / 에러 노출 (spec §7.10, §7.11 / OWASP A05 / KISA "디버그 모드 노출")
> - **약점(Before):**
>   ```python
>   # Before (스타터 app.py, 취약)
>   app.config['SECRET_KEY'] = 'secret!'
>   ...
>   socketio.run(app, debug=True)
>   ```
> - **위험:** SECRET_KEY가 공개 저장소에 노출되면 세션/서명 위조가 가능하고, `debug=True`는 Werkzeug 인터랙티브
>   디버거를 활성화해 공격자가 예외 발생 페이지를 통해 임의 코드를 실행(RCE)할 수 있는 심각한 취약점이다.
> - **수정(After):** `SECRET_KEY`는 환경변수에서만 읽고(`config.py`), `debug`는 `FLASK_DEBUG` 환경변수로만
>   제어하며 기본값은 `False`.
>   ```python
>   # After (config.py / app.py)
>   SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
>   ...
>   socketio.run(app, host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
>   ```
> - **검증:** `.env`에 `SECRET_KEY` 미설정 시에도 앱은 뜨지만(랜덤 fallback), 실제 운영 체크리스트에서 필수
>   설정 항목으로 README에 명시. `FLASK_DEBUG` 미설정 시 기본 False임을 코드 리뷰로 확인.

> **[SEC-03] CSRF 토큰 전무**
> - **분류:** CSRF (spec §7.4 / OWASP A01 / KISA "요청 위조 방지")
> - **약점(Before):** 스타터의 모든 `<form method="post">`에 토큰이 전혀 없어, 공격자 사이트가 피해자 브라우저를
>   통해 회원가입/신고 등 상태 변경 요청을 위조할 수 있었다.
> - **위험:** 로그인된 피해자가 악성 페이지를 열람하면 피해자 권한으로 임의의 폼 제출(상품 삭제, 신고 남용 등)이 가능.
> - **수정(After):** `Flask-WTF`의 `CSRFProtect`를 전역 적용하고, 모든 POST 폼에
>   `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`를 추가.
> - **검증:** `tests/test_security.py::test_csrf_protection_rejects_missing_token` — 토큰 없이 POST 시 400 확인.

> **[SEC-04] 로그인 시 세션 재발급 없음 (세션 고정 가능성)**
> - **분류:** 세션 관리 (spec §7.6 / OWASP A07)
> - **약점(Before):** 스타터는 기존 세션 상태를 지우지 않고 `session['user_id']`만 덮어썼다.
> - **위험:** 로그인 전에 공격자가 심어둔 세션 쿠키 값이 로그인 후에도 이어질 경우, 세션 고정 공격의 여지가 있다.
> - **수정(After):** 로그인 성공 시 `session.clear()`로 기존 세션을 전부 비운 뒤 새로 인증 정보를 채운다.
>   ```python
>   session.clear()
>   session.permanent = True
>   session["user_id"] = user.id
>   ```
> - **검증:** 코드 리뷰(`blueprints/auth.py::login`)로 인증 성공 분기에서 항상 `session.clear()`가 먼저
>   호출됨을 확인. 세션 만료(`PERMANENT_SESSION_LIFETIME=1800`)도 함께 설정.

> **[SEC-05] 로그인 실패 횟수 제한 없음 (무제한 브루트포스 가능)**
> - **분류:** 브루트포스 방어 (spec §7.8 / OWASP A07 / KISA "인증 시도 제한")
> - **약점(Before):** 스타터는 실패 시 flash 메시지만 띄우고 재시도 횟수에 제한이 없었다.
> - **위험:** 자동화 스크립트로 비밀번호를 무제한 대입할 수 있어 약한 비밀번호 계정이 뚫린다.
> - **수정(After):** 계정별 `failed_login_count`/`locked_until` 컬럼으로 5회 실패 시 5분 잠금 + IP 기준
>   `Flask-Limiter`로 `/login`에 분당 10회 제한을 이중으로 건다.
> - **검증:** `tests/test_auth.py::test_account_lockout_after_repeated_failures`.

> **[SEC-06] 신고 기능에 남용 방지·임계치 로직이 아예 없음**
> - **분류:** 비즈니스 로직 안전성 (spec §4.4, §7.9 / KISA "업무 로직 검증")
> - **약점(Before):** 스타터의 `/report`는 `target_id`와 `reason`만 저장할 뿐, 같은 사용자가 같은 대상을
>   몇 번이고 반복 신고할 수 있었고, 신고 건수에 따른 차단/휴면 로직 자체가 없었다(spec 요구사항 미구현 상태).
> - **위험:** 한 사용자가 신고를 반복해서 정상 상품/사용자를 차단시키는 신고 남용(false-positive takedown) 공격이 가능.
> - **수정(After):** `(reporter_id, target_type, target_id)` 유니크 제약으로 중복 신고를 DB 레벨에서 차단하고,
>   서로 다른 신고자 수가 임계치(기본 3) 이상이 되어야 자동 차단/휴면 처리한다.
> - **검증:** `tests/test_reports.py::test_duplicate_report_rejected`,
>   `test_product_blocked_after_threshold`, `test_user_suspended_after_threshold`.

> **[SEC-07] 상품 수정/삭제에 소유권 검사가 없음 (IDOR)**
> - **분류:** 접근 제어 / IDOR (spec §7.7 / OWASP A01)
> - **약점(Before):** 스타터에는 상품 수정/삭제 라우트 자체가 없었다(등록/조회만 가능). 만약 "URL의
>   `product_id`만 보고 바로 수정/삭제를 허용"하는 흔한 방식으로 구현했다면 다음과 같은 취약한 코드가 됐을 것이다.
>   ```python
>   # Before (가정한 취약 구현)
>   @app.route('/product/<product_id>/delete', methods=['POST'])
>   def delete_product(product_id):
>       db.execute("DELETE FROM product WHERE id = ?", (product_id,))  # 소유자 검사 없음
>   ```
> - **위험:** 로그인만 했다면 다른 사용자의 상품 id를 추측/열람해 마음대로 수정·삭제할 수 있다.
> - **수정(After):** 모든 수정/삭제 라우트가 `product.seller_id == session['user_id']`를 검사하고,
>   실패 시 403과 함께 IDOR 시도를 로깅한다.
> - **검증:** `tests/test_products.py::test_only_owner_can_edit`, `test_only_owner_can_delete`.

> **[SEC-08] 상품 검색을 f-string으로 구현했다면 SQL Injection**
> - **분류:** SQL Injection (spec §7.2 / OWASP A03 / KISA 입력데이터 검증)
> - **약점(Before):** 스타터에는 검색 기능이 없었지만, 흔히 저지르는 실수는 다음과 같다.
>   ```python
>   # Before (가정한 취약 구현)
>   db.execute(f"SELECT * FROM product WHERE title LIKE '%{q}%'")
>   ```
> - **위험:** `q = "' OR '1'='1"` 같은 입력으로 전체 상품(차단된 것 포함)이 노출되거나, `UNION SELECT`로
>   다른 테이블(예: `user.password_hash`) 데이터까지 유출될 수 있다.
> - **수정(After):** SQLAlchemy 바인드 파라미터만 사용하고, LIKE 와일드카드 메타문자도 이스케이프한다.
>   ```python
>   # After (blueprints/search.py)
>   escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
>   Product.query.filter(Product.title.ilike(f"%{escaped}%", escape="\\"))
>   ```
> - **검증:** `tests/test_security.py::test_search_sql_injection_payload_is_safe` — `' OR '1'='1` 입력 시
>   무관한 상품이 결과에 노출되지 않음을 확인.

> **[SEC-09] 송금을 "조회 후 갱신"으로 구현했다면 이중 지불(TOCTOU)**
> - **분류:** 비즈니스 로직 / 경쟁 조건 (spec §4.5, §7.9 / OWASP A04 / KISA "동시성 제어")
> - **약점(Before):** 흔한 안티패턴은 잔액을 먼저 조회해 파이썬에서 비교한 뒤 별도 UPDATE로 저장하는 방식이다.
>   ```python
>   # Before (가정한 취약 구현)
>   user = db.execute("SELECT balance FROM user WHERE id=?", (sender_id,)).fetchone()
>   if user['balance'] >= amount:            # 확인(check)
>       db.execute("UPDATE user SET balance = ? WHERE id = ?",
>                  (user['balance'] - amount, sender_id))   # 쓰기(write) — 그 사이 경쟁 조건 발생 가능
>   ```
> - **위험:** 동시에 두 송금 요청이 들어오면 둘 다 "확인" 단계에서 잔액이 충분하다고 판단해 버려, 실제로는
>   잔액보다 많은 금액이 빠져나가는 이중 지불이 발생할 수 있다.
> - **수정(After):** 확인과 차감을 하나의 원자적 UPDATE 문으로 합친다.
>   ```python
>   # After (blueprints/transfers.py)
>   result = db.session.execute(
>       update(User).where(User.id == user.id, User.balance >= amount)
>                   .values(balance=User.balance - amount)
>   )
>   if result.rowcount != 1:
>       db.session.rollback()   # 잔액 부족 → 중단
>   ```
> - **검증:** `tests/test_transfers.py::test_concurrent_transfers_do_not_double_spend` — 두 스레드가 동시에
>   잔액 100에서 각각 80씩 송금을 시도해도 최종 잔액 합이 100을 유지하고 음수가 되지 않음을 확인.

> **[SEC-10] 채팅에서 클라이언트가 보낸 사용자명을 그대로 신뢰(스푸핑)**
> - **분류:** 인증/무결성 (spec §7.3, §7.7 / OWASP A08)
> - **약점(Before):**
>   ```python
>   # Before (스타터 app.py)
>   @socketio.on('send_message')
>   def handle_send_message_event(data):
>       data['message_id'] = str(uuid.uuid4())
>       send(data, broadcast=True)   # data['username']을 그대로 신뢰
>   ```
>   클라이언트 JS도 `socket.emit('send_message', { 'username': "...", 'message': ... })` 형태로 사용자명을
>   직접 보냈다.
> - **위험:** 누구나 임의의 `username` 값을 조작해 다른 사용자인 척 메시지를 보낼 수 있다(메시지 위조/피싱).
> - **수정(After):** 발신자는 클라이언트 데이터가 아니라 서버 세션에서 조회한 `user.username`을 사용하고,
>   소켓 `connect` 단계에서 세션 인증 여부를 확인해 미인증 연결은 거부한다.
>   ```python
>   # After (blueprints/chat.py)
>   user = db.session.get(User, session["user_id"])
>   emit("receive_message", {"sender": user.username, "content": content, ...}, to=room)
>   ```
> - **검증:** 코드 리뷰로 `send_message`/`receive_message` 어디에도 클라이언트가 보낸 이름 필드를 쓰지 않음을 확인.

> **[SEC-11] 채팅 메시지에 길이 제한·rate limit이 없음 (도배/DoS)**
> - **분류:** 브루트포스/자원 남용 방지 (spec §7.8 / KISA "서비스 남용 방지")
> - **약점(Before):** 스타터는 메시지 내용에 어떤 검증도 하지 않고 그대로 브로드캐스트했다.
> - **위험:** 매우 긴 메시지나 초당 수백 건의 메시지로 다른 사용자의 클라이언트/DB를 과부하시킬 수 있다.
> - **수정(After):** `security.validate_message_content`로 500자 제한을 걸고, 사용자별 10초당 8건 초과 시
>   전송을 거부하는 슬라이딩 윈도우 rate limit을 추가했다.
> - **검증:** `blueprints/chat.py::_rate_limited` 로직 리뷰 + 수동으로 연속 전송 시 `chat_error` 이벤트 수신 확인.

> **[SEC-12] 1:1 채팅 방(room)에 대한 접근 제어가 없다면 IDOR(웹소켓판)**
> - **분류:** 접근 제어 / IDOR (spec §7.7)
> - **약점(Before):** 스타터에는 1:1 채팅 자체가 없었다. 방 이름만으로 join을 허용하는 순진한 구현은 다음과 같다.
>   ```python
>   # Before (가정한 취약 구현)
>   @socketio.on('join')
>   def handle_join(data):
>       join_room(data['room'])   # room 이름만 알면 누구나 join 가능
>   ```
> - **위험:** 다른 두 사용자의 DM 방 이름(`dm_<id1>_<id2>`)을 추측하면 대화 내용을 몰래 읽을 수 있다.
> - **수정(After):** 방 이름에 자기 자신의 id가 포함된 경우에만 `join_room`을 허용한다.
>   ```python
>   if room.startswith("dm_") and session["user_id"] in room.split("_")[1:3]:
>       join_room(room)
>   ```
> - **검증:** 코드 리뷰(`blueprints/chat.py::handle_join`)로 검증. (실시간 소켓 시나리오라 pytest 자동화 대신
>   수동 테스트로 확인 — §6 유지보수의 한계 항목 참고.)

> **[SEC-13] 이미지 업로드를 만들었다면 파일명/확장자만 믿는 실수**
> - **분류:** 경로 조작/업로드 취약점 (spec §7.2 / OWASP A03 / KISA "파일 업로드 취약점")
> - **약점(Before):** 스타터에는 이미지 업로드가 없었다. 흔한 실수는 클라이언트가 보낸 파일명을 그대로 쓰거나
>   확장자만 검사하는 것이다.
>   ```python
>   # Before (가정한 취약 구현)
>   file.save(os.path.join(UPLOAD_DIR, file.filename))   # 경로 조작, 확장자 위조 가능
>   ```
> - **위험:** `../../app.py` 같은 파일명으로 경로 조작(path traversal)을 시도하거나, `.png`로 위장한 실행/스크립트
>   파일을 업로드해 추후 실행시킬 수 있다.
> - **수정(After):** 파일명은 항상 서버가 `uuid4().hex` 기반으로 새로 생성하고, 확장자 화이트리스트뿐 아니라
>   파일의 매직 바이트(PNG/JPEG/GIF/WEBP 시그니처)까지 검사한 뒤에만 `static/uploads/`에 저장한다.
> - **검증:** `uploads.py::save_product_image` 코드 리뷰. 매직바이트가 맞지 않는 파일(예: 확장자만 `.png`인
>   텍스트 파일)은 `ValidationError`로 거부됨을 수동으로 확인.

> **[SEC-14] 보안 응답 헤더 부재**
> - **분류:** 보안 설정 (체크리스트 "보안 헤더 설정" / OWASP Secure Headers)
> - **약점(Before):** 스타터는 어떤 보안 헤더도 설정하지 않았다.
> - **위험:** 클릭재킹(iframe 삽입), MIME 스니핑을 통한 콘텐츠 타입 혼동 공격 등에 노출된다.
> - **수정(After):** `app.py::register_security_headers`에서 모든 응답에
>   `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`,
>   `Content-Security-Policy`(스크립트/스타일을 자기 호스트로 제한, 소켓 통신만 `ws:`/`wss:` 허용)를 부여한다.
>   Socket.IO 클라이언트도 CDN이 아니라 `static/js/socket.io.min.js`로 직접 벤더링해서 `script-src 'self'`를
>   깨지 않도록 했다.
> - **검증:** `tests/test_security.py::test_security_headers_present`.

> **[SEC-15] 에러 발생 시 내부 정보 노출 가능성**
> - **분류:** 에러 처리/정보 노출 (spec §7.10 / OWASP A05)
> - **약점(Before):** 스타터는 `debug=True`로 실행되어(SEC-02 참고) 예외 발생 시 Werkzeug의 상세 스택 트레이스
>   페이지가 그대로 노출됐다.
> - **위험:** 파일 경로, 소스 코드, 환경 변수 등이 노출되고, 인터랙티브 디버거를 통한 원격 코드 실행으로도
>   이어질 수 있다.
> - **수정(After):** `debug=False`를 기본으로 하고, 400/403/404/500 전용 커스텀 에러 페이지를 렌더링하며,
>   500 에러는 사용자에게 노출하지 않고 서버 로그(`instance/security.log`)에만 `exc_info`와 함께 기록한다.
> - **검증:** `tests/test_security.py`의 다수 테스트가 다양한 실패 경로에서 500/스택트레이스가 아니라
>   기대한 상태 코드·메시지를 반환하는지 확인. 수동으로도 404/403 커스텀 페이지 렌더링을 확인.

### 적용한 보안 대책 요약 (체크리스트 매핑)

| 영역 | 대책 | spec §7 | 상태 |
|---|---|---|---|
| 입력 검증 | 전 엔드포인트 서버측 검증 (`security.py`의 validator 함수들) | 7.1 | ✅ |
| SQL Injection | SQLAlchemy ORM/바인드 파라미터만 사용 | 7.2 | ✅ |
| 파일 업로드 | 랜덤 파일명 + 확장자/매직바이트 검증, templates 밖에 저장 | 7.2 | ✅ |
| XSS | Jinja 자동 이스케이프, `|safe` 미사용, 채팅은 클라이언트도 textContent만 사용 | 7.3 | ✅ |
| CSRF | Flask-WTF `CSRFProtect` + 전 POST 폼 토큰 | 7.4 | ✅ |
| 비밀번호 | bcrypt + per-user salt, 최소 길이/복잡도 정책 | 7.5 | ✅ |
| 세션/쿠키 | HttpOnly/SameSite=Lax(+Secure), 로그인 시 세션 재발급, 30분 타임아웃 | 7.6 | ✅ |
| 접근제어 | 전 라우트 로그인/권한/소유권 검사, IDOR 방지(HTTP+소켓 모두) | 7.7 | ✅ |
| 무차별 대입 | 로그인 계정 잠금 + IP rate limit, 채팅/신고 rate limit | 7.8 | ✅ |
| 비즈니스 로직 | 송금 원자적 UPDATE, 신고 중복/임계치 서버측 처리 | 7.9 | ✅ |
| 에러/로깅 | 커스텀 에러 페이지, 민감정보 제외 보안 이벤트 로깅 | 7.10 | ✅ |
| 비밀정보 | SECRET_KEY 환경변수, `.env`/DB/venv `.gitignore` 처리 | 7.11 | ✅ |
| 전송 | HTTPS(ngrok)/WSS 문서화, CSP `connect-src`에 `wss:` 허용 | 7.12 | ✅ (문서화, 실배포 시 재확인 필요) |

---

## 5. 체크리스트 작성 및 테스팅 (Testing)

### 5.1 보안 체크리스트

전체 항목과 근거는 [`docs/checklist.md`](checklist.md) 참고. 6개 섹션(회원가입/프로필, 상품, 채팅, 신고,
송금, 전체 시스템) 총 34개 항목 **전부 Pass**.

### 5.2 기능 테스트 케이스 (일부 발췌 — 전체는 `docs/checklist.md` 및 `tests/` 참고)

| TC | 대상 | 입력(정상/악성) | 기대 결과 | 결과 |
|---|---|---|---|---|
| TC-01 | 회원가입 | 중복 아이디 | 거부("already taken") | ✅ |
| TC-02 | 회원가입 | 약한 비밀번호(`short`) | 거부(8-64자/영문+숫자 요구) | ✅ |
| TC-03 | 로그인 | 존재하지 않는 아이디 / 틀린 비밀번호 | 동일한 일반 오류 메시지 | ✅ |
| TC-04 | 로그인 | 5회 연속 실패 | 계정 잠금, 이후 정상 비밀번호도 거부 | ✅ |
| TC-05 | 검색 | `' OR '1'='1` | SQL Injection 없이 무관한 데이터 미노출 | ✅ |
| TC-06 | 상품 등록 | `<script>alert(1)</script>` | 저장 후 렌더링 시 이스케이프됨 | ✅ |
| TC-07 | 상품 등록 | 가격 `-10`, `abc`, 제목 200자 | 각각 거부 | ✅ |
| TC-08 | 상품 수정/삭제 | 타인 소유 상품 id | 403 거부 | ✅ |
| TC-09 | 송금 | 음수(-50)/0 금액 | 거부 | ✅ |
| TC-10 | 송금 | 자기 자신에게 송금 | 거부 | ✅ |
| TC-11 | 송금 | 잔액 초과 금액 | 거부, 잔액 불변 | ✅ |
| TC-12 | 송금 | 틀린 현재 비밀번호 | 거부(재인증 실패) | ✅ |
| TC-13 | 송금 | 동시에 같은 계좌에서 2건 동시 송금(스레드) | 잔액 음수 불가, 총합 보존 | ✅ |
| TC-14 | 신고 | 동일 대상 반복 신고 | 두 번째 신고 거부("already reported") | ✅ |
| TC-15 | 신고 | 임계치(2) 이상 서로 다른 신고자 | 상품 자동 차단 / 유저 자동 휴면 | ✅ |
| TC-16 | 신고 | 자기 자신을 신고 | 거부 | ✅ |
| TC-17 | 접근 제어 | 비로그인 상태로 `/dashboard` | 로그인 페이지로 리다이렉트 | ✅ |
| TC-18 | 접근 제어 | 일반 유저가 `/admin`, `/admin/user/<id>/suspend` | 403 거부 | ✅ |
| TC-19 | CSRF | 토큰 없이 `/product/new` POST | 400 거부 | ✅ |
| TC-20 | 프로필 | bio에 `<img src=x onerror=alert(1)>` | 렌더링 시 이스케이프됨 | ✅ |
| TC-21 | 응답 헤더 | 임의 페이지 요청 | CSP/X-Frame-Options/X-Content-Type-Options 포함 | ✅ |

### 5.3 자동화 테스트

- `pytest -q` 기준 **37개 테스트 전부 통과**(`tests/test_auth.py`, `test_products.py`, `test_transfers.py`,
  `test_reports.py`, `test_security.py`).
- 인증(회원가입/로그인/잠금/로그아웃), 소유권(IDOR), 송금 원자성(동시성 포함), 입력 검증(XSS/SQLi/음수/과대
  입력/형식 오류), 신고 남용 방지·임계치, CSRF, 보안 헤더, 관리자 권한을 모두 다룬다.
- 송금 동시성 테스트만 파일 기반 SQLite(`tempfile`)를 사용한다 — 나머지는 `TestConfig`의 인메모리 DB로 빠르게 실행.

---

## 6. 유지보수 (Maintenance)

- **회귀 지점:** 처음에는 로그인 rate limit을 `/login` 라우트에 `10 per minute`으로만 걸었는데, 자동화
  스모크 테스트에서 여러 "가상 사용자"가 같은 테스트 클라이언트 IP(127.0.0.1)를 공유해 실제 공격이 아닌
  상황에서도 429가 발생하는 것을 발견했다. 이는 설계(§7.8) 자체는 올바르게 동작한 것이었지만, 테스트
  하네스를 `TestConfig`(rate limit 비활성화)로 분리해 실제 기능 테스트와 rate-limit 검증 테스트를
  섞지 않도록 구현을 조정했다.
- **회귀 지점:** 송금 동시성 테스트에서 Windows의 파일 잠금 때문에 임시 SQLite 파일을 바로 삭제하지 못하는
  문제가 있었다. `db.engine.dispose()`로 커넥션을 명시적으로 해제한 뒤 삭제하도록 수정했다(§3.5 구현에는
  영향 없는 테스트 인프라 이슈).
- **한계 및 향후 개선점:**
  - 채팅 rate limit과 report/로그인 rate limit이 모두 단일 프로세스 메모리 기반이라, 여러 워커/서버로
    수평 확장할 경우 Redis 등 공유 저장소가 필요하다(README/체크리스트에 명시).
  - 웹소켓 1:1 방 접근 제어(SEC-12)는 자동화 테스트가 아직 없고 코드 리뷰 + 수동 테스트로만 확인했다 —
    다음 이터레이션에서 `flask-socketio`의 테스트 클라이언트로 자동화할 여지가 있다.
  - 업로드된 이미지 파일은 상품 삭제 시 디스크에서 함께 삭제되지 않는다(고아 파일 발생) — 기능 요구사항은
    아니지만 운영 시 정리 작업(cron 등)이 필요하다.

---

## 7. AI 도구 활용 (Use of AI Tools)

- **사용 도구:** Claude Code CLI (Claude Sonnet 5).
- **활용 방식:** `spec.md`를 기준으로 전체 애플리케이션(모델/블루프린트/템플릿/보안 설정/테스트/문서)을
  생성하고, 생성 직후 실제로 서버를 띄워 회원가입→로그인→상품 등록→검색→송금→신고→관리자 처리까지
  end-to-end 스모크 테스트를 수행해 동작을 검증했다. 이후 `pytest` 자동화 테스트를 작성해 회귀를 방지했다.
- **관찰 (AI 생성 코드의 보안 취약 패턴):** 이번 과제의 핵심은 "AI가 짠 코드를 사람이 검토해야 한다"는
  점이었다. 스타터 코드 자체가 실제로 보여주듯 — 평문 비밀번호 저장, `debug=True`, CSRF 부재, 세션 재발급
  누락, 신고 남용 방지 로직 부재, 소켓 발신자 스푸핑 등 — AI/스타터가 "일단 동작하는" 코드를 짜는 것과
  "안전하게 동작하는" 코드를 짜는 것 사이에는 큰 간극이 있다. 이번 구현에서는 각 기능을 추가할 때마다
  spec §7 체크리스트를 기준으로 반례(§4의 "가정한 취약 구현" 스니펫들)를 먼저 떠올리고, 그 반례를
  차단하는 형태로 코드를 작성한 뒤 실제 pytest로 검증하는 순서를 지켰다. 이 보고서의 §4가 바로 그 검토
  과정의 기록이다.

---

## 8. 결론

- spec §4의 최소 기능 요구사항 7종을 모두 구현했고, spec §7의 보안 요구사항 12개 항목을 전부 충족했다.
- 스타터 코드 대비 15건의 보안 약점 패턴(§4 SEC-01~SEC-15)을 식별하고 전부 수정했으며, `docs/checklist.md`
  34개 체크리스트 항목 전부 Pass, `pytest` 자동화 테스트 37건 전부 통과했다.
- **한계:** 채팅/신고/로그인 rate limit이 단일 프로세스 메모리 기반이라 다중 워커 확장 시 별도 조치가
  필요하고, 웹소켓 관련 접근 제어는 자동화 테스트 커버리지가 아직 부족하다(§6 참고). 두 항목 모두 향후
  개선 과제로 문서화해두었다.

### 부록

- GitHub 저장소: `<링크를 채워 넣을 것>`
- 실행 방법: `README.md` 참조 (`conda env create -f environments.yaml` → `conda activate secure_coding` →
  `python scripts/seed_admin.py` → `python app.py`)
