# IT Club Website

The IT Club project is a multi-page public website with a FastAPI backend, a browser-based Admin Console, and an optional Next.js frontend. The API serves the canonical website and API from one local origin, so the public pages and backend work together without a separate web server.

## What’s included

- Public pages for the club, community, events, projects, team, results, membership, programs, and the GHOST Terminal showcase.
- Public membership, event registration, contact, and results-check flows backed by the API.
- An Admin Console with server-enforced Super Admin, Admin, and Member boundaries, permission management, session handling, and audit history.
- A Next.js Code Lab with a language catalog, editor, and guided exercises. It is not a server-side code execution service.
- A FastAPI/SQLAlchemy backend, Alembic migrations, SQLite for direct local development, and PostgreSQL/Redis services in Docker Compose.

## Repository map

- `index.html`, other root `*.html` files, `styles.css`, `script.js`, and `assets/` — public site.
- `admin/` — Super Admin/Admin Console and Member workspace.
- `backend/app/`, `backend/alembic/`, `backend/tests/` — API, database migrations, and backend tests.
- `frontend/` — optional Next.js app and `/code-lab`.
- `docs/` — testing, deployment/recovery, Code Lab, and GHOST Terminal documentation.
- `docker-compose.yml` — local API, PostgreSQL, and Redis stack.

## Prerequisites

- Python 3.11 or newer for the API and backend tests.
- Node.js 20.9 or newer and npm only if you want to run the optional Next.js frontend.
- Docker Desktop only for the Docker Compose setup.
- A modern browser. Use the local HTTP URLs below rather than opening HTML files with `file://`.

## Run locally (Windows / PowerShell)

Run the API from a PowerShell terminal opened anywhere inside the Git checkout. It serves the public site, Admin Console, and API on the same origin.

```powershell
$repoRoot = (git rev-parse --show-toplevel).Trim()
& (Join-Path $repoRoot 'backend\scripts\setup-local.ps1')
Set-Location (Join-Path $repoRoot 'backend')
$env:APP_SECRET = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
$secureAdminPassword = Read-Host "Choose a local Super Admin password (14+ characters)" -AsSecureString
$env:ADMIN_PASSWORD = [System.Net.NetworkCredential]::new("", $secureAdminPassword).Password
$env:APP_ENV = "development"
$env:ADMIN_USERNAME = Read-Host "Choose a unique Super Admin sign-in ID"
$env:DATABASE_URL = "sqlite:///./itclub-local.db"
$env:COOKIE_SECURE = "false"
$env:CORS_ORIGINS = "http://127.0.0.1:8080,http://localhost:8080,http://127.0.0.1:3000,http://localhost:3000"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 18000
```

Open `http://127.0.0.1:18000/` for the website and `http://127.0.0.1:18000/admin/index.html` for the Admin Console. Sign in with the Super Admin ID and password you entered above. The backend verifies the password; do not put credentials in browser code or commit `.env` files. The setup script installs backend dependencies into `backend/.venv`. Keep each server running in its own terminal and stop it with `Ctrl+C`.

The API reads environment variables from the terminal where it starts. The generated secret, password, and local SQLite data are for development only; use unique values for each real environment. For local console-only static serving, run `python serve.py --bind 127.0.0.1 --port 8080` from the repository root, but keep the API running on port `18000` for forms and admin features.

The homepage's GHOST Terminal overlay runs a browser-native port with local visuals and an allowlisted set of built-in controls. It does not execute `ghost_terminal_v2.py` (which requires Tkinter), arbitrary Python, shell commands, or host/network actions; see [`docs/GHOST_TERMINAL.md`](docs/GHOST_TERMINAL.md).

## Optional Next.js frontend and Code Lab

Start the API first using the steps above. In a second PowerShell terminal at the repository root, run:

```powershell
if (-not (Test-Path frontend\.env.local)) { Copy-Item frontend\.env.example frontend\.env.local }
$env:NEXT_PUBLIC_SITE_URL = "http://127.0.0.1:3000"
$env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:18000"
$env:NEXT_PUBLIC_LEGACY_SITE_URL = "http://127.0.0.1:18000"
npm --prefix frontend ci
npm --prefix frontend run dev
```

Visit `http://127.0.0.1:3000/code-lab` for the Next.js editor. Its language catalog and guided checks are syntax-only; they do not compile or execute snippets. The legacy `programs.html` page has separate browser-runner and third-party compiler behavior; read [`docs/CODE_LAB.md`](docs/CODE_LAB.md) before using it, and do not send private code or secrets to public compiler services. The Next.js root and legacy routes forward to the configured site origin.

For a production frontend build, configure the three `NEXT_PUBLIC_*` values as real public HTTPS origins before running `npm --prefix frontend run build`; they are embedded at build time and local/example origins are rejected. This is build guidance only, not evidence of a deployed frontend.

## Optional Docker Compose setup

Docker Compose runs the API with PostgreSQL and Redis. From the repository root, create local environment files from the examples only if they do not already exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
notepad .env
notepad backend\.env
```

Set unique URL-safe `POSTGRES_DB` and `POSTGRES_USER` values plus a URL-safe strong `POSTGRES_PASSWORD` in the root `.env`. For an existing local database volume, keep its existing database user and database name; changing them requires a planned database-role migration. Set a random `APP_SECRET` (at least 32 characters locally; production requires 64+ diverse random hex characters), a unique `ADMIN_USERNAME`, and a local `ADMIN_PASSWORD` (at least 14 characters) in `backend/.env`. Keep both files private and untracked. Then start Docker Desktop and run:

```powershell
docker compose config --quiet
docker compose up --build
```

Open `http://127.0.0.1:18000/` or `http://127.0.0.1:18000/api/health`. Compose applies database migrations and stores PostgreSQL data and media in named volumes; Redis is internal to the Compose network. This is a local development configuration bound to loopback, not a public production deployment. Stop it with `Ctrl+C` or `docker compose down`; do not remove volumes unless you intend to delete local database/media data.

## Troubleshooting

- Port `18000` serves the canonical website and API; `3000` is the optional Next.js app; `8080` is the optional static-only server.
- Check `http://127.0.0.1:18000/api/health` before restarting the API. If a port is already in use, reuse the existing service or stop it from the terminal that started it; do not terminate an unidentified process.
- If you change the browser-facing site origin or port, update `CORS_ORIGINS` and the relevant `NEXT_PUBLIC_*` values, then restart the affected service.
- Run `backend/scripts/setup-local.ps1` again if the virtual environment is incomplete; it installs the pinned backend requirements. Use `npm --prefix frontend ci` for frontend dependencies.
- Do not open the site with `file://`; use the HTTP URLs above. Check the browser console and the terminal running the service for errors.

## Deployment

### Production deployment boundary

The repository does not include a production host, domain, TLS certificate, production database, or cloud credentials, so no remote deployment can be performed or verified here. Before deploying FastAPI, copy `backend/.env.production.example` to the secret-managed `backend/.env` (or configure the equivalent environment variables in the hosting platform), replace every `REPLACE_...` value, and set the real PostgreSQL URL, authenticated TLS Redis URL, exact HTTPS browser origins, and trusted proxy IPs/CIDRs in `FORWARDED_ALLOW_IPS`. Production startup fails closed unless `APP_ENV=production`, cookies are secure, PostgreSQL and authenticated TLS Redis are configured, the administrator identity is not the local default, CORS origins are valid public HTTPS origins, and `FORWARDED_ALLOW_IPS` is a valid explicit proxy allowlist; wildcard or all-address trust is rejected. Uvicorn uses the trusted proxy allowlist to set the client address used for rate limiting, so the edge proxy must safely set `X-Forwarded-For` and direct API access must be blocked. Swagger, ReDoc, and the OpenAPI schema are disabled in production. `/api/health` checks database and Redis readiness, and production responses include HSTS. For a self-hosted Next.js release, configure the three public URL variables above to deployed HTTPS origins, build with `npm --prefix frontend run build`, and start with `npm --prefix frontend run start`. The root route intentionally redirects to the separately hosted legacy website; host the root HTML pages and assets on a proper static web host with the required route fallback (do not expose `serve.py` as the production web server). Deploy the FastAPI image behind an HTTPS reverse proxy with managed PostgreSQL and Redis, secure secrets, backups, and monitoring; the included Compose file alone is not a production deployment recipe. See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for PostgreSQL and media backup plus checksum-verified staging restore procedures; neither a live restore drill nor remote deployment has been completed.

## API overview

- `GET /api/health` — service health/readiness.
- `GET /api/public/events`, `GET /api/public/content/{slug}` — public content.
- `POST /api/public/memberships`, `/api/public/registrations`, `/api/public/contacts`, `/api/public/selection-check` — public forms and results check.
- `/api/auth/*` — sign-in, session identity, and sign-out.
- `/api/super-admin/*` — account/permission administration, view-as, and Super Admin audit.
- `/api/admin/*` — authorized dashboard records, exports, audit, and media.
- `/api/member/*` — published workspace and owner-scoped drafts.
- `WS /api/local/ghost-terminal/session` — standalone finite fictional stream; not used by the homepage app and does not execute commands or code.

Interactive API documentation is available at `/docs` in development and test environments; it is disabled in production.

## Roles and security

`ADMIN_USERNAME` and `ADMIN_PASSWORD` configure the environment-managed Super Admin identity; no application or dashboard default ID/password is supplied. The Super Admin password is Argon2id-verified at startup. Database-backed account passwords use Argon2id; existing PBKDF2 hashes are upgraded on successful login. Only the Super Admin can create, modify, suspend, reset, or delete Admin and Member accounts; password resets and suspensions revoke account sessions. Super Admin view-as is visibly indicated and audited.

Admin permissions are server-enforced and limited to allowlisted site-operation tasks. Admins cannot manage accounts, alter global security settings, or control deployments. Members have read-only published workspace access by default; optional draft permissions are limited to their own drafts. Members cannot gain Admin or Super Admin privileges. Migration `0002_rbac_accounts` adds these database-backed accounts and drafts; `0003_argon2id_password_hashes` widens the hash column. The local setup command above runs Alembic migrations.

Cookie-authenticated writes require CSRF validation and an exact allowed browser `Origin`; cookies use `HttpOnly`, `SameSite=Strict`, and production `Secure`. The API applies per-route controls plus a shared global limit when Redis is configured. Production deployment must use HTTPS, secure cookies, a secret manager, exact public origins, PostgreSQL, authenticated TLS Redis, and narrowly trusted proxy addresses. Review [`backend/.env.production.example`](backend/.env.production.example) and [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md). No live production deployment or recovery drill is claimed here.

## Tests and checks

From PowerShell at the repository root:

```powershell
$repoRoot = (git rev-parse --show-toplevel).Trim()
& (Join-Path $repoRoot 'backend\scripts\setup-local.ps1') -ForTests
Set-Location $repoRoot
.\backend\.venv\Scripts\python.exe -m pytest -q backend\tests
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
```

The backend tests use isolated temporary SQLite storage, not the repository's `test_itclub.db`. The GitHub Actions workflow also runs dependency audits and builds the API image. These checks do not replace browser end-to-end, load, or production-environment testing. See [`docs/TESTING.md`](docs/TESTING.md).

## Documentation

- [Testing and CI](docs/TESTING.md)
- [Security audit and hardening report](backend/docs/SECURITY_AUDIT.md)
- [Deployment and recovery](docs/DEPLOYMENT.md)
- [Code Lab behavior and privacy](docs/CODE_LAB.md)
- [GHOST Terminal browser demo](docs/GHOST_TERMINAL.md)

## Current limitations

- No production host, domain, cloud account, mail provider, or production secrets are configured by this repository. MFA/TOTP and PostgreSQL RLS policies are not implemented; privileged production accounts need an external MFA/identity control. Failed logins are throttled by client IP and a hashed-username bucket, but there is no long-term account lockout.
- The dashboard supports the existing records and bounded account workflows; global branding/security changes and deployment controls are intentionally not available as website actions.
- The legacy `programs.html` page uses a limited browser sandbox and may send snippets to public compiler services. It is not a robust sandbox for hostile code. The newer Next.js Code Lab does not execute code or upload snippets.
- The public selection check reveals a membership decision to a high-entropy private reference; legacy 12-character references remain accepted for compatibility. Rotate/reissue legacy references before production and review privacy, consent, and retention requirements before collecting real student data.
