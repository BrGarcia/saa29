# security_summary
# checked against app/ on 2026-12-24

session:
- access_token: jwt_hs256, 15 min, type=access, jti, password fingerprint (pwd); header Bearer first, then cookie saa29_token
- refresh_token: 7 days, stored in token_refresh, swapped at each use; reuse within 30 s = 409 (another tab); later = all sessions revoked
- logout: public route; blacklists the access token, revokes the refresh token, clears cookies (204)
- password: bcrypt over sha256; minimum 6; changing it ends the access at once and revokes the refresh tokens
- lockout: 5 failures, 15 min, same 401 as a wrong password; off with APP_ENV=development
- cookies: HttpOnly, SameSite=Lax; Secure only with FORCE_SECURE_COOKIES=true
- users: cannot disable oneself; the last active admin cannot be disabled or lose the role

request:
- middleware_order: security headers -> CORS -> trusted host (only if ALLOWED_HOSTS is not *) -> CSRF
- csrf: every POST, PUT, PATCH, DELETE, also with Bearer and on login
- cors: ALLOWED_ORIGINS=* falls back to localhost
- rate_limits: see api.ctx; key is the connection IP (LC-18)
- roles: dependency on each route (app/bootstrap/dependencies.py, app/modules/auth/roles.py)
- errors: the page shows the reason; no traceback; APP_DEBUG=true refused in production

browser:
- csp: script-src 'self', no inline, no eval, no blob: in script-src; sent in every response, errors included
- frames: X-Frame-Options DENY; SAMEORIGIN only for /manuais, the pdf.js viewer and the login that returns to /manuais
- others: nosniff, Referrer-Policy, Permissions-Policy; HSTS in production or with secure cookies
- xss: escapeHtml in js, autoescape in jinja2; csv/xlsx cells protected against formulas

files:
- attachments: jpg, jpeg, png, heic, heif, pdf; extension and real content must match; random name; served only with login
- limits: MAX_UPLOAD_SIZE_MB (default 5, checked before the photo is compressed), PUBLICACOES_AVULSAS_MAX_UPLOAD_MB (50), sheet up to 50 MB unpacked
- manuals: path, size, PDF signature and declared MD5 checked before the swap; one operation at a time (OS lock)

sensitive_env (never print or copy values):
- APP_SECRET_KEY, DEFAULT_ADMIN_PASSWORD, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY

files_of_interest:
- app/modules/auth/security.py, service.py, router.py, roles.py
- app/bootstrap/dependencies.py, app/bootstrap/main.py, app/bootstrap/config/__init__.py
- app/shared/middleware/csrf.py, security.py
- app/shared/core/file_validators.py, storage.py, limiter.py
- app/modules/manuais/atualizacao.py, origem.py; app/shared/core/trava.py

open_issues:
- LC-106: closed for the keys; git history cleanup only before the final launch
- LC-05, LC-17, LC-18, LC-19: fixed in code, still to be checked on a real server (docs/backlog/oficinas/ROTEIRO_SERVIDOR.md)
- LC-09: mobile photo preview uses blob: (postponed)
- details: docs/backlog/achados_leitura_completa_2026-12.md, docs/backlog/revisao_dos_achados_2026-12-23.md

docs:
- docs/guides/SECURITY.md, docs/methodology/CSP.md, docs/architecture/RBAC.md
- do_not_open_public_issue_for_vulnerability
