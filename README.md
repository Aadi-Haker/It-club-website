# IT Club Management Platform — v12 foundation

This upgrade preserves the original public multi-page website and adds a FastAPI backend, PostgreSQL-ready persistence, an administrator console, public form APIs, audit logging, CSV exports, upload handling and deployment scaffolding.

## Project overview and folder structure

This repository contains the original multi-page IT Club site, a FastAPI API and an incremental Next.js frontend. The root `index.html` is the canonical public home page; the Next.js root forwards to it, and unmatched routes fall back to it without replacing the existing feature pages.

- `index.html`, `community.html`, `events.html`, `projects.html`, `team.html`, `results.html`, `join.html`, `programs.html`, `terminal.html`: public pages.
- `styles.css`, `script.js`, `assets/`: shared legacy styling, browser interactions and images.
- `ghost_terminal_v2.py`: the supplied native Tkinter GHOST Terminal program, launched only by local development API requests.
- `admin/`: administrator sign-in and management console.
- `backend/app/`: FastAPI application, SQLAlchemy models, authentication and persistence.
- `backend/alembic/`, `backend/tests/`: database migrations and API regression tests.
- `frontend/app/`, `frontend/components/`, `frontend/lib/`: Next.js App Router pages, reusable UI and client-side helpers, including the `/code-lab` workspace.
- `docs/`: Code Lab, testing, and deployment/recovery notes; architecture, API, security, database, and migration guides remain incomplete.
- `docker-compose.yml`: PostgreSQL, Redis rate-limit cache, and API services.

## Prerequisites

- Python 3.11 or newer for the backend; use Python 3.12 for deployment. The pinned FastAPI version requires Python 3.11+, so Python 3.10 can serve the static pages but cannot install the backend dependencies.
- Node.js 20.9 or newer and npm for the Next.js frontend.
- PostgreSQL or Docker Desktop only if you choose the PostgreSQL/Docker setup. A local SQLite database is sufficient for direct development.
- A modern browser. The static pages and Code Lab should be opened through a local HTTP server, not with a `file://` URL.

## How to run the website locally

The site has three separate local services when all features are enabled: static legacy pages on port `8080`, FastAPI on port `18000`, and Next.js on port `3000`. Start the static site first if you want to use Next.js `/` or its forwarded legacy pages: Next.js redirects those routes to the static-site origin configured in `frontend/.env.local`. The `/code-lab` route can run without the legacy site or API. Run each long-lived service in a separate PowerShell terminal; `serve.py` defaults to its own project directory even if launched from another working directory.

### 1. Serve the original HTML website

```powershell
python --version
python serve.py --bind 127.0.0.1 --port 8080
```

Open `http://127.0.0.1:8080/` or `http://127.0.0.1:8080/index.html`; both return the same canonical homepage. Unknown routes such as `/clubs/future` also serve that page. Existing pages such as `/events.html` and `/programs.html`, assets, and `/admin/` remain available; missing asset requests return 404 rather than HTML. This static-only option renders the frontend, but form submissions and API-managed event data need the FastAPI service below.

### Canonical entry point and route behavior

- `index.html` is the canonical public homepage. Its root-relative base keeps its styles, scripts, images, and navigation correct when it is returned for a nested fallback URL.
- `serve.py` serves existing files and falls back to the exact `index.html` response for unknown document routes; its default site directory is the folder containing `serve.py` (override with `--directory` if needed). `/favicon.ico` uses the existing PNG logo, while other missing static assets remain 404.
- `frontend/app/page.tsx` forwards the Next.js `/` route to the legacy site, and `frontend/app/[...path]/page.tsx` forwards other unimplemented Next.js routes while retaining their path and query string. `/code-lab` remains its explicit Next.js page.
- `admin/index.html` is the separate administrator console, not an alternate public home page. Public pages (`community.html`, `events.html`, `projects.html`, `team.html`, `results.html`, `join.html`, `programs.html`, and `terminal.html`) remain dedicated routes. The Results page checks membership selection using a case-insensitive, whitespace-trimmed match on name, class, and section.

### 2. (Optional) Start the FastAPI API for forms and admin data

Open a second PowerShell terminal anywhere inside this Git checkout and run the following. Resolving the Git root first avoids accidentally nesting into `backend\backend` when the terminal was already opened in `backend/`:

```powershell
$repoRoot = (git rev-parse --show-toplevel).Trim()
& (Join-Path $repoRoot 'backend\scripts\setup-local.ps1')
Set-Location (Join-Path $repoRoot 'backend')
$env:APP_SECRET = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
$secureAdminPassword = Read-Host "Choose a local admin password (14+ characters)" -AsSecureString
$env:ADMIN_PASSWORD = [System.Net.NetworkCredential]::new("", $secureAdminPassword).Password
$env:APP_ENV = "development"
$env:ADMIN_USERNAME = "admin"
$env:DATABASE_URL = "sqlite:///./itclub-local.db"
$env:COOKIE_SECURE = "false"
$env:CORS_ORIGINS = "http://127.0.0.1:8080,http://localhost:8080,http://127.0.0.1:3000,http://localhost:3000"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 18000
```

`backend/scripts/setup-local.ps1` resolves paths from its own location, uses Python 3.11+ from `python` or the Windows `py` launcher, upgrades pip, and installs the complete pinned `backend/requirements.txt` into `backend/.venv`. If that environment was made with an older Python or is incomplete, the helper preserves it as `.venv-incompatible-<timestamp>` and creates a fresh one. Do not install only `uvicorn` with a global or unrelated `pip`: Alembic and the rest of the API dependencies come from `requirements.txt`. The API reads configuration from the current shell environment; values set in that terminal remain available while it is running. The generated `APP_SECRET` and selected admin password are local development credentials—use separate secrets for other environments. The SQLite database is created under `backend/` and is ignored by Git. The administrator username is `admin`; the password is the one you entered.

On Windows, the homepage's Terminal button can launch the bundled, unchanged `ghost_terminal_v2.py` in a separate native desktop window while this API is running. The selected Python installation must include Tkinter; check it with ` .\.venv\Scripts\python.exe -m tkinter` from `backend` (this opens Tk's sample window). Tkinter is a desktop GUI toolkit, so this exact program cannot render inside a browser modal. The launcher accepts no script path or code from the browser, requires a loopback client and an allowed local website origin, and is disabled outside `APP_ENV=development`; it will not work from a production deployment or headless Docker container. The terminal program's security-themed output is synthetic display text and does not access network targets or files; close its window with `Esc`, toggle fullscreen with `F11`, mute with `M`, restart with `Space`, or open demo panels with `0`–`9`.

### 3. (Optional) Run the Next.js frontend and Code Lab

Open another PowerShell terminal at the project root. For `/` and legacy routes, leave the static server from Step 1 running at the URL configured by `NEXT_PUBLIC_LEGACY_SITE_URL` (the clean-setup default is `http://127.0.0.1:8080`):

```powershell
if (-not (Test-Path frontend\.env.local)) { Copy-Item frontend\.env.example frontend\.env.local }
$env:NEXT_PUBLIC_SITE_URL = "http://127.0.0.1:3000"
$env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:18000"
$env:NEXT_PUBLIC_LEGACY_SITE_URL = "http://127.0.0.1:8080"
npm --prefix frontend ci
npm --prefix frontend run dev
```

The PowerShell values above override stale environment variables for this terminal; set the matching values in `frontend/.env.local` instead if you prefer persistent local settings. Next.js reads URL settings when it starts, so stop and restart it after changing them. If `frontend/.env.local` already exists, the conditional copy does not overwrite it. Visit `http://127.0.0.1:3000/` to reach the canonical legacy homepage and `http://127.0.0.1:3000/code-lab` for the Next.js CodeMirror workspace. Next.js forwards its other paths to the configured legacy site, where known HTML pages stay intact and unmatched paths use `index.html`. The supplied `frontend/.env.example` uses matching IPv4 loopback origins for these default ports. The Code Lab is syntax-only and does not require the API.

For a production build, first set `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_API_BASE_URL`, and `NEXT_PUBLIC_LEGACY_SITE_URL` to the real public HTTPS origins in the deployment environment, then run `npm --prefix frontend run build` and `npm --prefix frontend run start`. Each value must be an origin only (no credentials, path, query, or fragment); localhost, IP literals, and reserved example domains are rejected. These public values are embedded at build time, and production builds fail clearly if a value is missing or unsafe instead of silently publishing localhost URLs. Frontend checks are `npm --prefix frontend run lint`, `npm --prefix frontend run typecheck`, and `npm --prefix frontend test`.

### 4. Verify the pages and API

- Confirm the root page shows the IT Club navigation, hero and page content at `http://127.0.0.1:8080/` and through `http://127.0.0.1:3000/` (with the static server running).
- Open `http://127.0.0.1:8080/programs.html` to verify the legacy editor, and `http://127.0.0.1:3000/code-lab` to verify the new editor, numbered source lines, tasks and language picker (when Next.js is running).
- Open `http://127.0.0.1:8080/results.html` to use the selection checker; the FastAPI service must be running to look up membership records.
- On Windows, click the homepage's Terminal button while the API is running to launch the original Tkinter program in a separate desktop window; the launcher modal reports unavailable API/Tkinter states.
- Open `http://127.0.0.1:18000/api/health` for the API health response and `http://127.0.0.1:18000/docs` for interactive API documentation (when FastAPI is running).
- Check the browser developer console if a page is blank; use the terminal running the corresponding server for Python, npm or API errors.

### PostgreSQL with Docker Compose (optional)

Docker Compose is an alternative to the local SQLite API setup. In PowerShell from the project root, copy the safe templates only when the real files do not already exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
notepad .env
notepad backend\.env
```

Set a strong `POSTGRES_PASSWORD` in the root `.env`; set a random `APP_SECRET` of at least 32 characters and an `ADMIN_PASSWORD` of at least 14 characters in `backend/.env`. Do not commit either `.env` file. After saving them, validate and start the services:

```powershell
docker compose config
docker compose up --build
```

Start Docker Desktop first. The API is then available on `127.0.0.1:18000`; serve the static website separately as described above. The container applies Alembic migrations and stores PostgreSQL data and uploaded media in persistent volumes. Redis is internal to the Compose network and is not published to the host; its local rate-limit data is intentionally ephemeral. This Compose file is a local-development setup (the API binds to loopback), not a public production deployment configuration.

### Ports and troubleshooting

- Port `8080` serves the original static pages through `serve.py` with the `index.html` fallback; `18000` is the FastAPI API; `3000` is Next.js. These are separate processes and can run together.
- If Uvicorn reports `[WinError 10013]` or that the address is already in use on port `18000`, check whether this API is already running with `http://127.0.0.1:18000/api/health` and reuse it if it returns `200`. To restart it, stop it with `Ctrl+C` in the terminal that owns it, then rerun the documented Uvicorn command. If port `18000` is owned by another application, identify the listener with `$listener = Get-NetTCPConnection -State Listen -LocalPort 18000 -ErrorAction SilentlyContinue | Select-Object -First 1; if ($listener) { Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" | Select-Object ProcessId,ExecutablePath,CommandLine }`; do not terminate an unidentified process. If you choose another API port, update `NEXT_PUBLIC_API_BASE_URL` and `window.ITCLUB_API_BASE` accordingly. `CORS_ORIGINS` lists browser-facing frontend origins, so it does not need to include the API port.
- The static server deliberately does not rewrite `/api/*`; locally, the admin console and legacy forms call FastAPI on port `18000` by default. Configure a same-origin `/api` reverse proxy in production, or set `window.ITCLUB_API_BASE` before loading `admin/admin.js` if the API has a separate origin.
- If port `3000` is occupied, identify the listener before stopping anything: `$listener = Get-NetTCPConnection -State Listen -LocalPort 3000 -ErrorAction SilentlyContinue | Select-Object -First 1; if ($listener) { Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)" | Select-Object ProcessId,ExecutablePath,CommandLine }`. Reuse the existing Next.js server or stop it in its own terminal with `Ctrl+C`; Next.js allows only one dev server per project directory, so changing ports does not fix a duplicate server/lock. If a different application owns port `3000`, run `npm --prefix frontend run dev -- --port 3001` instead, set `NEXT_PUBLIC_SITE_URL` to `http://127.0.0.1:3001`, and allow that exact origin in FastAPI's `CORS_ORIGINS`. If you change the static port, update `NEXT_PUBLIC_LEGACY_SITE_URL` and restart Next.js; if you change the API port, update `NEXT_PUBLIC_API_BASE_URL` (and `window.ITCLUB_API_BASE` for the static admin page). `CORS_ORIGINS` lists browser-facing frontend origins, so change it when a frontend port/origin changes, not merely because the API port changed. Restart each service after changing its configuration; use `Ctrl+F5` if a browser continues using a cached admin script.
- If `python` is not recognized or is older than 3.11, install Python 3.11+ (3.12+ for deployment) or use the Windows `py` launcher; `backend/scripts/setup-local.ps1` checks both options. The setup helper safely renames an old/incomplete `backend/.venv` instead of deleting it. If `requirements.txt` is reported missing or startup says `No module named alembic`/`uvicorn`, resolve the repository root with `git rev-parse --show-toplevel`, run the helper again, and do not install Uvicorn separately—the pinned requirements install Alembic, Uvicorn and the rest of the backend dependencies together. If npm reports a Node version error, install Node.js 20.9+.
- If `npm ci` fails, run it from a network-enabled terminal in the project root and ensure `frontend/package-lock.json` is present; do not remove the lockfile or switch to an unconstrained install.
- A page opened as `file://` may fail to load assets or call the API; use the local HTTP server URL. API-backed forms will not work until FastAPI is running and the browser page's origin is listed in `CORS_ORIGINS`.
- Stop each server with `Ctrl+C` in its own terminal.

### Production deployment boundary

The repository does not include a production host, domain, TLS certificate, production database, or cloud credentials, so no remote deployment can be performed or verified here. Before deploying FastAPI, copy `backend/.env.production.example` to the secret-managed `backend/.env` (or configure the equivalent environment variables in the hosting platform), replace every `REPLACE_...` value, and set the real PostgreSQL URL, authenticated TLS Redis URL, exact HTTPS browser origins, and trusted proxy IPs/CIDRs in `FORWARDED_ALLOW_IPS`. Production startup fails closed unless `APP_ENV=production`, cookies are secure, PostgreSQL and authenticated TLS Redis are configured, the administrator identity is not the local default, CORS origins are valid public HTTPS origins, and `FORWARDED_ALLOW_IPS` is a valid explicit proxy allowlist; wildcard or all-address trust is rejected. Uvicorn uses the trusted proxy allowlist to set the client address used for rate limiting, so the edge proxy must safely set `X-Forwarded-For` and direct API access must be blocked. Swagger, ReDoc, and the OpenAPI schema are disabled in production. `/api/health` checks database and Redis readiness, and production responses include HSTS. For a self-hosted Next.js release, configure the three public URL variables above to deployed HTTPS origins, build with `npm --prefix frontend run build`, and start with `npm --prefix frontend run start`. The root route intentionally redirects to the separately hosted legacy website; host the root HTML pages and assets on a proper static web host with the required route fallback (do not expose `serve.py` as the production web server). Deploy the FastAPI image behind an HTTPS reverse proxy with managed PostgreSQL and Redis, secure secrets, backups, and monitoring; the included Compose file alone is not a production deployment recipe. See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for PostgreSQL and media backup plus checksum-verified staging restore procedures; neither a live restore drill nor remote deployment has been completed.

## API overview

- `GET /api/health`
- `POST /api/local/ghost-terminal` (Windows development only; launches the fixed bundled Tkinter program from an allowlisted loopback website origin)
- `GET /api/public/content/{slug}`, `GET /api/public/events`
- `POST /api/public/memberships`
- `POST /api/public/selection-check` (matches membership name, class, and section; rate limited)
- `POST /api/public/registrations`
- `POST /api/public/contacts`
- `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`
- `GET /api/admin/overview`
- `GET /api/admin/records/{membership|registration|contact|event|project|team|content}`
- `POST/PATCH/DELETE /api/admin/records/...`
- `GET /api/admin/export/{kind}`
- `GET /api/admin/audit`
- `POST /api/admin/media`, `GET /api/admin/media/{filename}` (authenticated upload and private attachment download)

Interactive API documentation is available at `/docs` in development and test environments; it is disabled in production.

FastAPI rejects oversized request bodies before parsing them: public form submissions are limited to 16 KiB, admin login to 4 KiB, other API `POST`/`PATCH`/`PUT` requests to 64 KiB, and media uploads to 5 MiB plus 64 KiB multipart overhead. Limits apply to declared and streamed/chunked bodies; configure compatible request limits at the reverse proxy as an additional ingress safeguard.

Responses under `/api/admin/` and `/api/auth/` (including authentication failures) use `Cache-Control: no-store` so private records and session responses are not retained by browsers or shared caches.

Cookie-authenticated admin mutations require both the double-submit `X-CSRF-Token` and an exact `Origin` listed in `CORS_ORIGINS`; requests with a missing or unapproved browser origin are rejected. Keep this list aligned with the actual admin website origins.

## Important implementation boundaries

This is a substantial functional foundation, not a claim of fully certified production readiness. The original ZIP did not include SMTP credentials, hosting details, or an approved administrator directory. Accordingly:

- Email delivery is not wired; application and contact records are stored and visible in the dashboard, but email notifications/replies need a configured SMTP/provider integration.
- The public selection checker reports the latest membership application decision: approved records are selected, rejected records are not selected, and undecided applications are reported as pending. The endpoint is rate limited because it reveals an individual result.
- Admin authentication currently uses one bootstrap administrator from environment variables. Multi-admin account lifecycle, granular roles, password reset and MFA are not yet implemented.
- The generic `records` table stores resource payloads as JSON. It provides real persistence and CRUD, but a mature deployment should split major domains into normalized tables and add explicit schema migrations as the data model stabilizes.
- The dashboard provides record review/status changes and creation for events/projects/team/content. Dedicated event editor fields, media gallery, rich content editor, member account lifecycle, advanced analytics and PDF reports remain future work.
- Media uploads are limited to 5 MiB per file; the API also caps the raw multipart request at 5 MiB plus 64 KiB before parsing, including chunked requests. Uploads are stored outside the executable web root and can be retrieved only by an authenticated administrator through `GET /api/admin/media/{filename}`; downloads are attachments with private, no-store caching and are audit logged. `backend/scripts/backup_media.py` creates a manifest-verified archive of at most 10,000 files/1 GiB, encrypts it with `age` to `BACKUP_AGE_RECIPIENT`, and publishes only `.tar.gz.age` ciphertext; `backend/scripts/restore_media.py` verifies the independently recorded ciphertext SHA-256 before decryption and restores into a new staging directory without overwriting existing files. Legacy plaintext `.tar.gz` restores remain supported. See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for operator commands. Live promotion, a verified production recovery drill, malware scanning, retention, and a dedicated media gallery/workflow remain outstanding.
- PostgreSQL and media backups are encrypted to `BACKUP_AGE_RECIPIENT` with the `age` CLI before publication; the reported SHA-256 is for the ciphertext. Keep the private age identity separate and protected, and restrict access to backup directories because the temporary plaintext archive exists briefly during backup/restore. Consult [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for the staging restore procedures and remaining recovery requirements.
- The existing team add-member interaction is still a browser-local convenience; use the admin Team section for centralized records.

## Security and deployment checklist

- Set `COOKIE_SECURE=true` behind HTTPS.
- Set `APP_ENV=production`; startup rejects local SQLite, insecure cookies, the default administrator username, placeholder secrets, missing/insecure Redis configuration, non-public/non-HTTPS CORS origins, and missing or unsafe `FORWARDED_ALLOW_IPS`. See `backend/.env.production.example` for the variable contract.
- Keep FastAPI's `/docs`, `/redoc`, and `/openapi.json` development-only; these routes are disabled automatically in production.
- Set exact production origins in `CORS_ORIGINS`; do not use wildcard origins with credentials.
- Development and test runs without `REDIS_URL` use process-local rate limits. Production requires an authenticated TLS Redis URL, and rate-limit checks use an atomic Redis sliding window shared across API workers; Redis failures return `503` instead of silently disabling throttling. The API health check also verifies Redis readiness.
- Keep API behind HTTPS/reverse proxy and restrict direct network access.
- Set `FORWARDED_ALLOW_IPS` to trusted proxy IPs or narrow CIDRs only; never use `*`, and ensure the edge proxy strips or safely replaces untrusted incoming `X-Forwarded-For` values. This keeps Redis rate limits keyed to the real client without trusting caller-supplied headers.
- Use a strong unique secret and database password; rotate them securely.
- Run the operator PostgreSQL and media backup commands, use the media restore utility only into a new isolated staging directory, and schedule paired database/media recovery drills; see [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md). Monitoring, log retention, live media promotion, and verified recovery-point/recovery-time objectives remain deployment responsibilities.
- Add SMTP integrations only with verified credentials.
- Review local privacy requirements and retention/consent wording before collecting student data.

## Tests

For backend tests, run the setup helper from anywhere inside the Git checkout; it installs the development requirements into the same Python 3.11+ virtualenv used by the API:

```powershell
$repoRoot = (git rev-parse --show-toplevel).Trim()
& (Join-Path $repoRoot 'backend\scripts\setup-local.ps1') -ForTests
Set-Location $repoRoot
.\backend\.venv\Scripts\python.exe -m pytest -q backend\tests
```

The test suite creates an isolated temporary SQLite database and does not reuse the repository's `test_itclub.db`. Frontend checks are `npm --prefix frontend run lint`, `npm --prefix frontend run typecheck`, and `npm --prefix frontend test`; production build requires valid HTTPS `NEXT_PUBLIC_*` origins as described above. The GitHub Actions workflow at `.github/workflows/ci.yml` runs these checks, audits Python and npm dependencies, and builds the API image on pushes and pull requests. The current suites include API smoke tests and targeted security regressions, but are not exhaustive browser, load, or end-to-end coverage; the broader production integrations described above remain incomplete.

## December 2026 UI and Code Lab update

- Event registration and membership forms collect Class, Section, and Stream (Science, Management, Law, Humanities); semester/year fields have been removed.
- The API validates these academic fields and restricts Stream to the four supported values.
- Public page footers link the creator name and `@aadi_32121` to the supplied Instagram profile.
- The legacy `programs.html` Code Lab includes 18 starter examples and its existing output panel. JavaScript and Python run in dedicated workers inside a scripts-only opaque-origin iframe; HTML is previewed separately, and SQL supports a simple `SELECT 'text' AS column_name` demonstration. Other selected languages are sent to public Piston/Wandbox compiler services; do not submit secrets or private data to those third parties. The Next.js `/code-lab` provides CodeMirror line numbers, wrap-aware editing, guided tasks, hints, static checks and reset/save/download controls; it does not execute or upload code.
- The fullscreen multi-terminal effect is a harmless local visual simulation. It does not access external systems or perform security testing.

## Legacy `programs.html` runtime notes

- JavaScript and Python execute in dedicated workers inside an iframe sandbox with no `allow-same-origin`; its Content Security Policy limits runtime/network access to jsDelivr for Pyodide. The user-code worker has no host-page DOM or cookie access.
- Source is limited to 100 KB, execution to 20 seconds, and displayed output to 20 KB. Browser memory is not hard-capped, so this client-side runner is not a robust sandbox for hostile code.
- Python uses the Pyodide WebAssembly runtime (loaded from jsDelivr on first run); HTML is rendered in a separate sandboxed preview.
- SQL includes a small starter-query demonstration.
- Other compiled/interpreted languages try the configured Piston endpoint and then a public Wandbox compiler fallback. Public compiler availability and browser CORS policies can vary; these services are not guaranteed uptime.
- The editor supports paired brackets/quotes, closing-pair skip, indentation on Enter, and four-space Tab indentation.
- The fullscreen Cyber Operations panel is a fictional visual simulation only. It does not run malware, brute-force attempts, scans, or network actions.
- Footer Instagram links are attached only to the creator name; no public handle label is displayed.
