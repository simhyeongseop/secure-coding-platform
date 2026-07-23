# spec.md — Tiny Second-hand Shopping Platform (Secure Coding)

> **How to use this file:** Hand this to Claude CLI as the build spec. Example:
> `claude "Read spec.md and implement the whole project. Follow every requirement, especially the SECURITY section. Ask me before deleting files."`
>
> This is a WhiteHat School "Secure Coding" assignment. The grade depends heavily on **the absence of security weaknesses** and on a report that documents which weaknesses were found and how they were fixed. Correctness and security matter far more than fancy features.

---

## 1. Goal

Build **"a platform where second-hand trading is possible"** — a Tiny Second-hand Shopping Platform — as a single-server web app. It must satisfy **all** minimum functional requirements below, be free of common security weaknesses, and ship with a report + public GitHub repo.

Base it on the course starter repo: `https://github.com/ugonfor/secure-coding` (Flask + Flask-SocketIO + SQLite, single `app.py`, HTML templates, conda env). Extend it — do not throw the structure away.

---

## 2. Tech stack (fixed)

- **Language/Runtime:** Python 3.10+
- **Web framework:** Flask
- **Realtime:** Flask-SocketIO (WebSocket, for chat)
- **Database:** SQLite (single file, via parameterized SQL or SQLAlchemy — see §7)
- **Templating:** Jinja2 (Flask templates), server-rendered HTML
- **Auth/session:** Flask server-side sessions with signed cookies
- **Password hashing:** `bcrypt` or `argon2` (never plaintext, never fast unsalted hashes)
- **Env management:** conda (`environments.yaml`) — keep it compatible with the starter repo
- **Local tunnel (optional, dev only):** ngrok

Keep everything runnable with:
```
conda env create -f environments.yaml
python app.py
```

Do **not** introduce a heavy frontend framework. Server-rendered Jinja templates + minimal JS (Socket.IO client) only.

---

## 3. Roles

- **Guest** — not logged in. May view the landing page, register, and log in. Nothing else.
- **User** — logged in. Full use of the platform (profile, products, chat, report, transfer, search).
- **Admin** — a privileged account. Can manage every entity (users, products, reports). Seeded via a script/env var, never self-registerable through the normal signup form.

---

## 4. Functional requirements (ALL are minimum requirements — implement every one)

### 4.1 User accounts
- Registration page. Username (login id) must be **unique**; reject duplicates.
- Login page. Session-based auth.
- Logout.
- User profile view (public-ish: username, bio; never expose password hash or sensitive fields).
- **My page**: update bio (introduction) and change password.
- User data stored in the database.

### 4.2 Products
- Product registration page (logged-in users only).
- Manage my own products: list, edit, delete — **only the owner** may edit/delete.
- Each product shows: name, price, description, photo/image, seller.
- Product list is viewable by anyone logged in; list shows names, clicking opens a **detail page**.
- Product data stored in the database.

### 4.3 User communication (chat)
- **Global real-time chat** room all users share (Socket.IO).
- **1:1 private chat** between two users.
- Messages are validated and escaped (no stored XSS — see SECURITY).

### 4.4 Reporting & blocking malicious users/products
- Report a product or a user; the reporter must supply a **reason**.
- A product reported more than a threshold N times is **blocked/hidden**.
- A user reported more than a threshold N times is switched to a **dormant/suspended** state (cannot log in / act).
- Guard against report abuse (a single user spamming reports — see SECURITY, "report abuse prevention").

### 4.5 Money transfer between users
- A user can transfer a balance amount to another user.
- Each account has a balance. Transfers must be **atomic** (no negative balances, no race-condition double-spend). Use a DB transaction with row locking / balance check inside the transaction.
- Record every transfer (sender, receiver, amount, timestamp) for audit.
- Validate amount (positive, integer/decimal within range, sender has sufficient funds).

### 4.6 Product search
- Search products by name/keyword.
- Search must use **parameterized queries** (no SQL injection) and escape output (no XSS in results).

### 4.7 Admin management
- Admin page to view/manage all users, products, and reports.
- Admin can: suspend/reactivate users, delete products, resolve reports.
- Every admin-only route must enforce an authorization check (not just "hide the link").

---

## 5. Pages (routes)

| Page | Route (suggested) | Access |
|---|---|---|
| Landing / home | `/` | all |
| Register | `/register` | guest |
| Login | `/login` | guest |
| Logout | `/logout` | user |
| Product list + global chat | `/dashboard` | user |
| New product | `/product/new` | user |
| Product detail | `/product/<id>` | user |
| My page (bio, password) | `/profile` | user |
| Other user profile | `/user/<id>` | user |
| 1:1 chat | `/chat/<user_id>` | user |
| Report | `/report` | user |
| Transfer funds | `/transfer` | user |
| Search | `/search` | user |
| Admin console | `/admin` | admin |

Adjust names as needed, but keep all of these capabilities.

---

## 6. Database schema (minimum — extend as needed)

Follow the slide's design and add the fields security requires (status flags, balance, timestamps).

**user**
- `id` (PK, UUID or autoincrement)
- `username` (unique, indexed)
- `password_hash` (bcrypt/argon2 — never plaintext)
- `bio` (text, nullable)
- `balance` (integer, default 0)
- `status` (enum: `active` / `dormant` / `suspended`, default `active`)
- `is_admin` (bool, default false)
- `created_at`

**product**
- `id` (PK)
- `title`
- `description`
- `price` (integer, validated >= 0)
- `image_path` (nullable; store safe server-side filename only)
- `seller_id` (FK → user.id)
- `status` (enum: `active` / `blocked`, default `active`)
- `created_at`

**report**
- `id` (PK)
- `reporter_id` (FK → user.id)
- `target_type` (enum: `user` / `product`)
- `target_id`
- `reason` (text, required)
- `created_at`
- Constraint/logic: prevent a reporter from inflating counts by repeatedly reporting the same target.

**message**
- `id` (PK)
- `sender_id` (FK → user.id)
- `receiver_id` (FK → user.id, nullable for global room)
- `room` (global vs. 1:1 room id)
- `content`
- `created_at`

**transfer**
- `id` (PK)
- `sender_id` (FK → user.id)
- `receiver_id` (FK → user.id)
- `amount` (integer > 0)
- `created_at`

---

## 7. SECURITY REQUIREMENTS (the graded core — do all of these)

Treat this as the checklist the instructor will grade against. Implement each, and keep notes on what was insecure "before" so the report can show the before→after fix.

### 7.1 Input validation (server-side, every endpoint)
- Validate length, allowed charset, format, and type of **every** field: username, password, bio, product title/description/price, report reason, transfer amount, search query, message content.
- Reject/normalize out-of-range or malformed input. Never trust client-side validation alone.

### 7.2 Injection
- **SQL injection:** use parameterized queries / bound parameters everywhere (or SQLAlchemy ORM). Never build SQL with f-strings or string concatenation of user input.
- **Command injection / path traversal:** never pass user input to the shell; for uploaded images, generate a server-side random filename, restrict extension/MIME, store outside the templates dir, and never use the user-supplied filename directly.

### 7.3 XSS
- Auto-escape all user-generated content rendered in templates (Jinja autoescaping ON; never use `|safe` on user input).
- Escape/sanitize chat messages, bios, product fields, search results before display.

### 7.4 CSRF
- CSRF token on **all** state-changing POST forms (register, login, product create/edit/delete, profile update, report, transfer). Use Flask-WTF or an equivalent per-session token.

### 7.5 Authentication & passwords
- Hash passwords with bcrypt/argon2 + per-user salt. Never store or log plaintext passwords.
- Enforce a minimum password policy (length + complexity).
- Generic error messages on login failure (don't reveal whether username exists).

### 7.6 Session & cookies
- `HttpOnly`, `SameSite=Lax` (or Strict) on session cookies; `Secure` flag when served over HTTPS.
- Regenerate the session id on login (prevent session fixation).
- Session timeout / re-auth for sensitive actions (password change, transfer).

### 7.7 Authorization (access control)
- Every route checks the session and the required role.
- Ownership checks: only a product's seller can edit/delete it; only the account owner can change their profile; admin routes require `is_admin`.
- Prevent IDOR: never trust an `id` in the URL without verifying the current user may access it.

### 7.8 Brute-force / rate limiting
- Limit repeated failed logins (lockout or delay).
- Rate-limit chat messages (anti-spam/flood) and report submissions.

### 7.9 Business-logic safety
- **Transfers:** perform inside a single DB transaction; check sufficient balance atomically; forbid negative or zero amounts and self-transfer edge cases; no double-spend under concurrent requests.
- **Reports:** dedupe per (reporter, target); apply threshold logic server-side; log admin review.

### 7.10 Error handling & logging
- No stack traces, SQL errors, or internal paths leaked to users (custom 400/403/404/500 pages; `debug=False` in any shared/deployed run).
- Log security-relevant events (login failures, transfers, reports, admin actions) without logging secrets.

### 7.11 Secrets & config
- Flask `SECRET_KEY` from an environment variable, not hardcoded in the repo.
- `.gitignore` the DB file, secrets, and virtualenv. No credentials committed.

### 7.12 Transport
- Assume deployment behind HTTPS (ngrok gives TLS). For Socket.IO, use WSS in any shared environment.

---

## 8. Testing & checklist (deliverable)

Produce two things and keep them in the repo:

1. **Security checklist** (`docs/checklist.md` or CSV, mirroring the starter `secure_coding_checklist.csv`): for each section (signup/profile, product, chat, transfer, report, admin) list the checklist item, its description, and Pass/Fail after review. Base it on §7.
2. **Functional test cases**: for each requirement in §4, list test inputs (including malicious ones — SQLi strings, XSS payloads, oversized input, unauthorized-access attempts, negative transfer, duplicate report) and the expected safe behavior. Confirm each passes.

Add automated tests where practical (`pytest`) covering auth, ownership checks, transfer atomicity, and input validation.

---

## 9. Deliverables

1. **Public GitHub repository** containing all source.
2. **`README.md`** with: project description, environment setup, and run instructions (conda env create, `python app.py`, optional ngrok). Include the admin-seed step.
3. **Report (PDF)** covering the full lifecycle — requirements analysis, system design, implementation, checklist + testing, maintenance — and a dedicated section: **"Security weaknesses found and how they were fixed"** (before → after, referencing §7 items and KISA/OWASP guidance).
   - Report filename format (no spaces at all): `[WHS][secure-coding][XX반]이름(전화번호뒷자리).pdf`
   - The PDF must include the GitHub repository link.
4. Submit the PDF to LMS. **Deadline: 2026-07-24 (Fri) 23:59:59.**

---

## 10. Build order (suggested for Claude CLI)

1. Clone/adapt the starter repo; set up `environments.yaml`, `app.py`, `templates/`, `.gitignore`, `SECRET_KEY` via env.
2. DB layer + schema (§6) with parameterized access or SQLAlchemy.
3. Auth (register/login/logout/session) with hashing, CSRF, session hardening (§7.4–7.7).
4. Products (CRUD + ownership + image upload safety) and detail/list pages.
5. Global + 1:1 chat via Socket.IO with validation/escaping and rate limiting.
6. Reporting + threshold blocking/dormancy with abuse prevention.
7. Transfers with atomic balance logic.
8. Search with parameterized queries.
9. Admin console with authorization checks.
10. Error pages, logging, rate limiting, final hardening.
11. Checklist + tests (§8), README, and content for the report.

**Constraints for the coding agent:** minimize security weaknesses above all; do not leave any endpoint without input validation and authorization; never commit secrets or the DB; keep it runnable with the two commands in §2.

---

## 11. Write the report AS YOU GO (important)

A file **`docs/report.md`** already exists as a scaffold. **Do not leave the report for the end.** After finishing each build step in §10, immediately fill in the matching part of `docs/report.md` while the details are fresh. This report is the primary graded deliverable (it becomes the submitted PDF), so it must clearly convey the core of the assignment: **what security weaknesses existed and how they were fixed.**

For every feature you implement, record in `docs/report.md`:
- **Requirements analysis** — which requirement (§4) it satisfies and any assumptions/changes.
- **Design** — routes, DB tables, and data flow you chose.
- **Implementation** — key decisions and libraries.
- **Security weaknesses found → fixed** — this is the heart of the report. For each weakness use a **Before → After** format:
  - *Weakness:* e.g. "search built SQL via f-string → SQL injection possible"
  - *Risk:* what an attacker could do
  - *Fix:* what you changed (parameterized query), referencing the §7 item and KISA/OWASP guidance
  - Ideally a short code snippet before/after.
- **Testing** — the checklist item(s) and test case(s) that confirm it (incl. the malicious inputs tried).

Keep entries concise but concrete. When a vibe-coded first draft contains an insecure pattern (very common with AI-generated code), that is exactly the kind of Before→After the report should highlight — it demonstrates the point of the whole exercise (that security must be reviewed by a human).

At the end, `docs/report.md` should be complete enough to export directly to the submission PDF with only formatting/cover-page work left.
