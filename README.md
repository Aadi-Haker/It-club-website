# IT Club Management Platform — v12 foundation

This upgrade preserves the original public multi-page website and adds a FastAPI backend, PostgreSQL-ready persistence, an administrator console, public form APIs, audit logging, CSV exports, upload handling and deployment scaffolding.

## Project layout

- `index.html`, `events.html`, `projects.html`, `team.html`, `join.html`, `donations.html`: preserved public pages.
- `styles.css`, `script.js`: existing design system and browser interactions; membership, event registration and donation pledge forms now submit to the API.
- `admin/`: administrator sign-in and management console.
- `backend/app/main.py`: API, SQLAlchemy models, authentication and persistence.
- `backend/alembic/`: database migration setup.
- `docker-compose.yml`: PostgreSQL + API services.

## Run locally

1. Install Python 3.12+ and PostgreSQL, or Docker Desktop.
2. Copy `backend/.env.example` to `backend/.env`. Set a unique `APP_SECRET` (32+ characters) and `ADMIN_PASSWORD` (14+ characters). Never commit secrets.
3. For Docker, create a root `.env` containing `POSTGRES_PASSWORD=your-long-random-database-password`, then run `docker compose up --build`.
4. Serve the website folder from a static web server, for example `python -m http.server 8080`, then open `http://localhost:8080` and `http://localhost:8080/admin/`.
5. Configure a reverse proxy so `/api/*` routes to the API on `127.0.0.1:8000`, or set `window.ITCLUB_API_BASE` before the page scripts to the API origin and add that origin to `CORS_ORIGINS`.
6. The first administrator credentials are the values in `ADMIN_USERNAME` and `ADMIN_PASSWORD`.

For direct local Python development: `cd backend`, create/activate a virtual environment, `pip install -r requirements.txt`, set environment variables from `.env.example`, then run `alembic upgrade head` and `uvicorn app.main:app --reload --port 8000`.

## API overview

- `GET /api/health`
- `POST /api/public/memberships`
- `POST /api/public/registrations`
- `POST /api/public/donations` (pledge request only; **not a payment**)
- `POST /api/public/contacts`
- `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`
- `GET /api/admin/overview`
- `GET /api/admin/records/{membership|registration|donation_pledge|contact|event|project|team|content}`
- `POST/PATCH/DELETE /api/admin/records/...`
- `GET /api/admin/export/{kind}`
- `GET /api/admin/audit`
- `POST /api/admin/media`

Interactive API documentation is available at `/docs` when the API is running.

## Important implementation boundaries

This is a substantial functional foundation, not a claim of fully certified production readiness. The original ZIP did not include payment-provider credentials, SMTP credentials, hosting details, or an approved administrator directory. Accordingly:

- Donations are recorded as pledges only. No payment is taken, and no receipt is issued as proof of payment. Integrate and test a selected payment provider (for Nepal, choose an eligible provider and complete its merchant onboarding) before enabling online payments.
- Email delivery is not wired; application and contact records are stored and visible in the dashboard, but email notifications/replies need a configured SMTP/provider integration.
- Admin authentication currently uses one bootstrap administrator from environment variables. Multi-admin account lifecycle, granular roles, password reset and MFA are not yet implemented.
- The generic `records` table stores resource payloads as JSON. It provides real persistence and CRUD, but a mature deployment should split major domains into normalized tables and add explicit schema migrations as the data model stabilizes.
- The dashboard provides record review/status changes and creation for events/projects/team/content. Dedicated event editor fields, media gallery, rich content editor, member account lifecycle, advanced analytics and PDF reports remain future work.
- Uploads are stored in a private server directory. A production deployment must provide authenticated download/serving, malware scanning, backup and retention policy.
- The existing team add-member interaction is still a browser-local convenience; use the admin Team section for centralized records.

## Security and deployment checklist

- Set `COOKIE_SECURE=true` behind HTTPS.
- Set exact production origins in `CORS_ORIGINS`; do not use wildcard origins with credentials.
- Keep API behind HTTPS/reverse proxy and restrict direct network access.
- Use a strong unique secret and database password; rotate them securely.
- Add backup/restore drills, monitoring, log retention and dependency scanning.
- Add SMTP and payment-provider integrations only with verified credentials and webhook signature validation.
- Review local privacy requirements and retention/consent wording before collecting student data.

## Tests

From `backend/`: `pytest -q`. These are initial API smoke tests, not exhaustive security, browser, load or end-to-end tests. Do not describe the system as production-ready until those tests and the integrations above are completed in the target environment.

## December 2026 UI and Code Lab update

- Event registration and membership forms collect Class, Section, and Stream (Science, Management, Law, Humanities); semester/year fields have been removed.
- The API validates these academic fields and restricts Stream to the four supported values.
- Public page footers link the creator name and `@aadi_32121` to the supplied Instagram profile.
- Code Lab includes 18 starter examples, an expanded editor, and an output panel. JavaScript and HTML run in a browser sandbox; SQL supports a simple `SELECT 'text' AS column_name` demonstration; other listed compiled/interpreted languages use the external Piston execution API. Internet access is required for that service. Do not submit secrets or private data to a third-party compiler.
- The fullscreen multi-terminal effect is a harmless local visual simulation. It does not access external systems or perform security testing.

## Code Lab runtime notes (updated)

- JavaScript executes in a sandboxed browser iframe; HTML is rendered in a sandboxed preview.
- Python runs client-side using the Pyodide WebAssembly runtime (loaded from jsDelivr on first run).
- SQL includes a small starter-query demonstration.
- Other compiled/interpreted languages try the configured Piston endpoint and then a public Wandbox compiler fallback. Public compiler availability and browser CORS policies can vary; these services are not guaranteed uptime.
- The editor supports paired brackets/quotes, closing-pair skip, indentation on Enter, and four-space Tab indentation.
- The fullscreen Cyber Operations panel is a fictional visual simulation only. It does not run malware, brute-force attempts, scans, or network actions.
- Footer Instagram links are attached only to the creator name; no public handle label is displayed.
