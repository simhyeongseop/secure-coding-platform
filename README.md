# Tiny Second-hand Shopping Platform (Secure Coding)

WhiteHat School 4기 Secure Coding 과제. Flask + Flask-SocketIO + SQLite(SQLAlchemy) 기반의 중고거래 플랫폼으로,
[ugonfor/secure-coding](https://github.com/ugonfor/secure-coding) 스타터 코드를 확장해서 만들었다.

전체 요구사항/보안 요구사항은 [`spec.md`](spec.md)에, 개발 과정과 보안 취약점 Before→After 기록은
[`docs/report.md`](docs/report.md)에 있다.

## 주요 기능

- 회원가입/로그인/로그아웃, 세션 기반 인증 (bcrypt 해싱)
- 마이페이지: 소개글 수정, 비밀번호 변경(현재 비밀번호 재인증)
- 상품 등록/수정/삭제(소유자만), 목록/상세, 이미지 업로드(안전한 파일 처리)
- 전체 실시간 채팅 + 1:1 채팅 (Flask-SocketIO)
- 신고(사용자/상품), 임계치 초과 시 자동 차단/휴면 처리
- 잔액 기반 송금, 원자적 트랜잭션 처리(이중 지불 방지)
- 상품 검색 (파라미터라이즈드 쿼리)
- 관리자 콘솔 (유저/상품/신고 관리)

## 환경 설정

### 1) conda 환경 생성

```bash
git clone https://github.com/simhyeongseop/secure-coding-platform.git
cd secure-coding
conda env create -f environments.yaml
conda activate secure_coding
```

conda가 없다면 `requirements.txt`로 pip/venv를 사용해도 된다:

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2) 환경변수 설정

`.env.example`을 복사해 `.env`를 만들고 값을 채운다 (`.env`는 절대 커밋하지 않는다 — `.gitignore`에 포함되어 있음).

```bash
cp .env.example .env
```

`.env`에서 반드시 채워야 하는 값:

- `SECRET_KEY`: 세션/CSRF 서명에 쓰이는 랜덤 키. `python -c "import secrets; print(secrets.token_hex(32))"`로 생성.
- `ADMIN_USERNAME`, `ADMIN_PASSWORD`: 관리자 계정 시드용 (아래 3번 참고).
- 배포 시 HTTPS(ngrok 등) 뒤에서 서비스한다면 `SESSION_COOKIE_SECURE=true`로 설정.

### 3) 관리자 계정 시드

관리자 계정은 `/register` 폼으로는 만들 수 없다(스펙 §3). 아래 스크립트로 한 번만 생성한다:

```bash
python scripts/seed_admin.py
```

`.env`의 `ADMIN_USERNAME`/`ADMIN_PASSWORD`로 관리자 계정을 생성(이미 있으면 비밀번호를 갱신하고 관리자 권한을 부여)한다.

## 실행

```bash
python app.py
```

`http://127.0.0.1:5000` 에서 접속한다. 최초 실행 시 SQLite DB(`market.db`)와 테이블이 자동 생성된다.

### (선택) ngrok으로 외부 접속

```bash
ngrok http 5000
```

ngrok이 제공하는 HTTPS 주소로 접속하면 실제 배포 환경과 유사하게 TLS 종단 간 암호화를 확인할 수 있다.
이 경우 `.env`의 `SESSION_COOKIE_SECURE=true`로 설정해야 세션 쿠키에 `Secure` 플래그가 붙는다.

## 테스트

```bash
pip install pytest pytest-flask   # environments.yaml/requirements.txt에 이미 포함됨
pytest -q
```

인증, 소유권(IDOR) 검사, 송금 원자성(동시성 포함), 입력 검증(XSS/SQLi/음수/과대 입력), 신고 임계치, 보안 헤더/CSRF 등을 검증한다.
자세한 테스트 케이스는 [`docs/checklist.md`](docs/checklist.md)를 참고.

## 프로젝트 구조

```
app.py               # Flask 앱 팩토리 + 실행 엔트리포인트
config.py             # 환경변수 기반 설정
extensions.py         # db/socketio/csrf/limiter 공용 인스턴스
models.py             # SQLAlchemy 모델 (User/Product/Report/Message/Transfer)
security.py           # 인증/권한 데코레이터 + 입력 검증 함수
uploads.py            # 이미지 업로드 안전 처리
blueprints/           # 기능별 라우트 (auth/profile/products/chat/reports/transfers/search/admin)
templates/            # Jinja2 템플릿
static/               # CSS/JS/업로드 이미지
scripts/seed_admin.py # 관리자 계정 시드 스크립트
tests/                # pytest 테스트
docs/report.md        # 개발 보고서 (제출용 PDF의 원본)
docs/checklist.md     # 보안 체크리스트
```

## 보안 설계 요약

전체 내용은 [`docs/report.md`](docs/report.md) §4 및 [`docs/checklist.md`](docs/checklist.md) 참고. 핵심만 요약하면:

- 모든 SQL은 SQLAlchemy ORM/바인드 파라미터로만 작성 (문자열 결합 금지)
- Jinja2 자동 이스케이프 유지, `|safe` 미사용, 채팅은 클라이언트에서도 `textContent`로만 렌더링
- 모든 상태 변경 POST 폼에 CSRF 토큰 적용 (Flask-WTF `CSRFProtect`)
- 비밀번호는 bcrypt + 개별 salt로 해싱, 평문/로그 노출 없음
- 세션 쿠키 `HttpOnly`/`SameSite=Lax`(+ HTTPS 환경에서 `Secure`), 로그인 시 세션 재발급
- 모든 라우트에서 로그인/권한/소유권 검사 (IDOR 방지), 관리자 라우트는 `is_admin` 서버측 재검증
- 로그인 실패 잠금(계정 단위) + IP 기반 로그인/채팅/신고 rate limiting
- 송금은 단일 원자적 `UPDATE ... WHERE balance >= amount` 패턴으로 이중 지불 방지
- 신고는 (신고자, 대상) 단위 유니크 제약으로 남용 방지, 임계치 초과 시 자동 차단/휴면
- 커스텀 400/403/404/500 에러 페이지, `debug=False` 강제, 보안 이벤트 로깅(민감정보 제외)
- `SECRET_KEY`는 환경변수로만 관리, DB/비밀정보는 `.gitignore` 처리
