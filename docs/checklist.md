# 보안 체크리스트 (spec §7 / §8 기준)

스타터의 `secure_coding_checklist.csv` 항목 구성을 따르되, spec §7 번호를 함께 표기했다.
"검증 방법" 열은 대응하는 자동화 테스트(`tests/`) 또는 수동 확인 절차를 가리킨다.

## 1. 회원가입 및 프로필 관리

| 항목 | 설명 | spec | 검증 방법 | 결과 |
|---|---|---|---|---|
| 서버측 입력 검증 | username/password 길이·문자셋·형식을 서버에서 검증 | §7.1 | `test_auth.py::test_weak_password_rejected`, `test_invalid_username_rejected` | Pass |
| CSRF 보호 | 회원가입/로그인/프로필 수정 등 모든 폼에 CSRF 토큰 | §7.4 | `test_security.py::test_csrf_protection_rejects_missing_token` | Pass |
| 비밀번호 보안 | bcrypt + per-user salt로 해싱, 평문 미저장 | §7.5 | `blueprints/auth.py` bcrypt 사용 코드 리뷰, DB에 `password_hash`만 저장 확인 | Pass |
| 세션 쿠키 설정 | HttpOnly / SameSite=Lax / (HTTPS 시) Secure | §7.6 | `config.py` 설정값, `test_security.py::test_security_headers_present` | Pass |
| 세션 만료 및 재인증 | 30분 유휴 타임아웃, 비밀번호 변경·송금 시 현재 비밀번호 재확인 | §7.6 | `blueprints/profile.py`, `blueprints/transfers.py` 재인증 로직 | Pass |
| 실패 로그인 방어 | 5회 실패 시 계정 잠금(5분) + IP 기준 rate limit | §7.8 | `test_auth.py::test_account_lockout_after_repeated_failures` | Pass |
| 오류 메시지 | 내부 스택트레이스/DB 오류 미노출, 커스텀 에러 페이지 | §7.10 | `templates/errors/*.html`, 수동으로 500 유발 후 확인 | Pass |

## 2. 상품 등록 및 관리

| 항목 | 설명 | spec | 검증 방법 | 결과 |
|---|---|---|---|---|
| 폼 입력 검증 | 제목/설명/가격 서버측 검증, 가격 숫자·범위 확인 | §7.1 | `test_products.py::test_negative_price_rejected`, `test_non_numeric_price_rejected`, `test_oversized_title_rejected` | Pass |
| XSS 방어 | 상품 제목/설명 저장 후 렌더링 시 자동 이스케이프 | §7.3 | `test_products.py::test_xss_in_title_is_escaped` | Pass |
| 인증된 사용자만 등록 | 로그인하지 않으면 상품 등록/수정/삭제 불가 | §7.7 | `login_required` 데코레이터 전 라우트 적용 | Pass |
| 소유자 확인 | 수정/삭제 시 소유자만 허용 (IDOR 방지) | §7.7 | `test_products.py::test_only_owner_can_edit`, `test_only_owner_can_delete` | Pass |
| 업로드 파일 안전성 | 랜덤 파일명, 확장자/매직바이트 검증, templates 밖에 저장 | §7.2 | `uploads.py` 코드 리뷰, 위조 확장자 업로드 수동 테스트 | Pass |
| 데이터 무결성 | 필수 항목 누락/형식 오류 시 저장 거부 | §7.1 | 위 입력 검증 테스트와 동일 | Pass |

## 3. 실시간 채팅 및 메시징

| 항목 | 설명 | spec | 검증 방법 | 결과 |
|---|---|---|---|---|
| 메시지 내용 검증 | 길이 제한(500자), 서버측 검증 | §7.1 | `security.py::validate_message_content`, 소켓 핸들러 내 검증 | Pass |
| 사용자 인증 | 소켓 연결 시 세션 인증 확인, 미인증 연결 거부 | §7.7 | `blueprints/chat.py::handle_connect` (미인증 시 `return False`) | Pass |
| 메시지 검증 | 방(room) 소속 검증으로 1:1 채팅 IDOR 방지 | §7.7 | `blueprints/chat.py::handle_join`/`handle_send_message` 방 검증 로직 | Pass |
| Rate Limiting | 동일 사용자가 짧은 시간에 과도한 메시지 전송 시 차단 | §7.8 | `blueprints/chat.py::_rate_limited` (10초당 8개 초과 시 차단) | Pass |
| 연결 암호화 | 운영 환경에서 WSS 사용 | §7.12 | README에 ngrok/HTTPS 배포 안내, CSP `connect-src`에 `wss:` 허용 | Pass (문서화, 실제 운영망 배포 시 확인 필요) |
| XSS 방어 | 채팅 메시지 렌더링 시 이스케이프 (서버 템플릿 + 클라이언트 textContent) | §7.3 | `templates/chat.html`, `static/js/chat.js` (innerHTML 미사용) | Pass |

## 4. 안전 거래 및 신고

| 항목 | 설명 | spec | 검증 방법 | 결과 |
|---|---|---|---|---|
| 폼 입력 검증 | target_id/reason 서버측 검증, 길이 제한 | §7.1 | `test_reports.py::test_report_requires_reason` | Pass |
| 인증된 사용자 접근 | 신고 기능은 로그인 사용자만 | §7.7 | `login_required` 적용 | Pass |
| 데이터 무결성 및 로그 관리 | 신고 저장 시 올바른 형식만 허용, 관리자 조치 로깅 | §7.9/§7.10 | `blueprints/reports.py`, `blueprints/admin.py` logger 호출 | Pass |
| 신고 남용 방지 | 동일 (신고자,대상) 중복 신고 차단, 임계치 초과 시 자동 처리 | §4.4/§7.9 | `test_reports.py::test_duplicate_report_rejected`, `test_product_blocked_after_threshold`, `test_user_suspended_after_threshold` | Pass |
| 자기 자신 신고 금지 | 사용자가 스스로를 신고 대상으로 지정 불가 | §7.9 | `test_reports.py::test_cannot_report_self` | Pass |

## 5. 송금 (전체 시스템 중 비즈니스 로직)

| 항목 | 설명 | spec | 검증 방법 | 결과 |
|---|---|---|---|---|
| 입력 검증 | 금액은 1 이상 정수, 상한 검증 | §7.1 | `test_transfers.py::test_negative_amount_rejected`, `test_zero_amount_rejected` | Pass |
| 원자적 트랜잭션 | 잔액 확인+차감을 단일 UPDATE로 처리, 동시 요청에도 이중 지불 없음 | §4.5/§7.9 | `test_transfers.py::test_concurrent_transfers_do_not_double_spend` (실제 스레드 동시성 재현) | Pass |
| 잔액 부족/자기송금 거부 | 잔액 부족, 자기 자신에게 송금 시도 거부 | §4.5/§7.9 | `test_transfers.py::test_insufficient_balance_rejected`, `test_self_transfer_rejected` | Pass |
| 재인증 | 송금 실행 전 현재 비밀번호 확인 | §7.6 | `test_transfers.py::test_wrong_current_password_rejected` | Pass |
| 감사 기록 | 모든 송금을 `transfer` 테이블에 기록(송신자/수신자/금액/시각) | §4.5 | `models.py::Transfer`, `/transfer` 페이지의 송금 내역 표시 | Pass |

## 6. 전체 시스템

| 항목 | 설명 | spec | 검증 방법 | 결과 |
|---|---|---|---|---|
| ORM 및 파라미터 바인딩 | 모든 쿼리를 SQLAlchemy ORM/바인드 파라미터로 작성 | §7.2 | `test_security.py::test_search_sql_injection_payload_is_safe`, 전체 코드에서 f-string SQL 조합 없음 확인 | Pass |
| 데이터베이스 권한 | SQLite 단일 파일, OS 파일 권한으로 접근 제한 (별도 DB 계정 개념 없음) | 체크리스트 | 파일이 프로젝트 루트에만 존재, `.gitignore`로 저장소 노출 방지 | Pass (SQLite 특성상 DB 계정 최소권한 항목은 해당 없음) |
| 보안 헤더 설정 | CSP, X-Frame-Options, X-Content-Type-Options 등 | 체크리스트 | `test_security.py::test_security_headers_present`, `app.py::register_security_headers` | Pass |
| HTTPS 적용 | 운영 환경에서 HTTPS 사용 | §7.12 | README ngrok 안내, `SESSION_COOKIE_SECURE` 환경변수 | Pass (문서화, 실제 배포 시 ngrok/TLS 필요) |
| 에러 및 예외 처리 | 예외 시 민감정보 미노출, 로그에도 비밀정보 미기록 | §7.10 | `app.py::register_error_handlers`, `security.py`/`blueprints/*`에서 request.form 전체를 로깅하지 않음 | Pass |
| 라이브러리 및 의존성 관리 | 사용 라이브러리 버전 고정 및 최신 보안 패치 확인 | 체크리스트 | `environments.yaml`/`requirements.txt`에 버전 고정, 정기적 `pip list --outdated` 점검 필요 | Pass (지속 점검 필요 항목으로 문서화) |
| 관리자 권한 검사 | 모든 `/admin/*` 라우트가 `is_admin`을 서버측에서 재검증 | §7.7 | `test_security.py::test_non_admin_cannot_access_admin_console`, `test_non_admin_cannot_suspend_users` | Pass |
| 비밀정보 관리 | SECRET_KEY 환경변수화, DB/캐시/가상환경 `.gitignore` | §7.11 | `config.py`, `.gitignore`, `.env.example` | Pass |

---

자동화 테스트 전체 실행: `pytest -q` → 37 passed (2026-07-23 기준, 로컬 Python 3.13 가상환경에서 확인).
