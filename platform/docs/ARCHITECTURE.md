# Phase 0 — Proposed Architecture and Migration Plan

**Status:** Proposal only; no application code or infrastructure is created by this document. Approval is required before Phase 1.  
**Design principle:** Keep the existing visitor-facing information, images, URLs, and useful workflows while reducing duplicated services and avoiding unneeded infrastructure.

## System design

### Current verified shape

```mermaid
flowchart LR
  Visitor[Visitor browser] --> Legacy[Legacy HTML CSS JavaScript]
  Legacy -->|forms, event reads, selection check| API[FastAPI REST API]
  Admin[Admin browser at /admin] -->|cookie session + CSRF| API
  Legacy -->|/programs.html code submissions| External[Public Piston / Wandbox APIs]
  Next[Next.js app] -->|/ and catch-all redirects| Legacy
  Next -->|/code-lab only| LocalLab[Code catalog and editor; execution disabled]
  API --> SQL[(SQLite local or PostgreSQL)]
  API --> Redis[(Redis rate limit)]
  API --> Media[(Private MEDIA_DIR)]
  API --> Desktop[Windows Tkinter demo in development only]
```

### Proposed production target

```mermaid
flowchart LR
  Browser[Visitor / admin browser] --> Edge[HTTPS edge: DNS, TLS, headers, rate/size limits]
  Edge --> Web[Next.js App Router: all canonical visitor pages]
  Web --> API[Existing FastAPI REST service, versioned contract]
  Edge --> API
  API --> PG[(Managed PostgreSQL)]
  API --> Redis[(Authenticated TLS Redis: rate limits only)]
  API --> Media[(Private persistent media/object storage)]
  Admin[Admin UI, single configured admin unless approved otherwise] -->|HttpOnly session + CSRF + exact Origin| API
  Web -. no remote execution by default .-> Lab[Code Lab editor/catalog; local save only]
```

The target diagram intentionally does not include Express, GraphQL, MongoDB, OAuth accounts, WebSockets, Kafka, or a worker. No reviewed workflow currently requires them. Use one canonical public origin where feasible; keep API ingress private behind the edge and preserve current page paths as routes or explicit redirects only after comparison and approval.

## Data model proposal

| Entity | Current fields/behavior | Proposed treatment |
| --- | --- | --- |
| `Record` | `id`, public reference, kind/status, name/email, JSON payload, created/updated timestamps. Holds membership applications, registrations, contacts, events, projects, team and content. | Keep existing SQLAlchemy/Alembic model during migration to avoid data rewrite. Add explicit schema validation by kind and relational tables/constraints only when the owner approves a data migration with backup/restore proof. Do not silently drop fields. |
| Membership submission | Name/email plus payload fields: phone, class, section, stream, interest, portfolio, motivation. | Restrict collection and visibility; define retention/deletion and selection lookup privacy. Never expose a result based on guessable data. |
| Event registration | Name/email plus event title, class, section, stream in payload. | Use a stable event ID/foreign key, enforce registration-open status and idempotent/unique registration in a planned migration. |
| `Audit` | Actor, action, resource, reference, detail (bounded), timestamp. | Keep administrative audit trail in PostgreSQL with retention/access policy; avoid sending PII to general logs. |
| `AdminSession` | Hashed signed-token lookup, expiry, revoked flag. | Keep stateful/revocable secure cookie session while the product has a single configured admin; document rotation and revocation. No public refresh-token system without an approved accounts feature. |
| Media files | Random filenames, PNG/JPEG/WebP signatures and size-limited; stored in `MEDIA_DIR`, not a SQL blob. | Keep private; choose persistent volume/object storage and access control. Verify restore and image decoding limits before public use. |
| UI preferences/snippets | Theme and one Code Lab snippet saved in the browser. | Remain user-local and optional; no account sync or server-side personal profile unless approved. |

`test_itclub.db` exists in the repository directory but was not inspected. Its ownership and data class are unknown; migration must stop until the owner confirms whether it contains production/personal data and authorizes a tested, backed-up migration.

## API inventory and proposed contract

### Existing routes observed

| Method and route | Purpose / access |
| --- | --- |
| `GET /` | API discovery; explains the website/API boundary. |
| `GET /api/health` | Database/cache health check. |
| `POST /api/local/ghost-terminal` | Development-only, local Windows desktop demo launcher; not a production feature endpoint. |
| `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` | Configured administrator session; logout requires CSRF and origin checks. |
| `POST /api/public/memberships` | Public membership form submission. |
| `POST /api/public/registrations` | Public event registration. |
| `POST /api/public/contacts` | Public contact form. |
| `POST /api/public/selection-check` | Public membership/selection lookup; redesign before production due to privacy risk. |
| `GET /api/public/events?limit=…` | Published/completed event list, limited to 50. |
| `GET /api/public/content/{slug}` | Published text content lookup. |
| `GET /api/admin/overview` | Counts and latest records; administrator-only. |
| `GET /api/admin/records/{kind}`, `POST /api/admin/records/{kind}` | List/create supported records; administrator-only; writes require CSRF/origin. |
| `PATCH /api/admin/records/{record_id}`, `DELETE /api/admin/records/{record_id}` | Update/delete record; administrator-only; writes require CSRF/origin. |
| `GET /api/admin/audit` | Administrator audit list. |
| `GET /api/admin/export/{kind}` | Administrator CSV export. |
| `POST /api/admin/media`, `GET /api/admin/media/{filename}` | Administrator image upload/download. |

### Contract direction

- Keep REST as the public/admin API and introduce `/api/v1` for new contract work only after a compatibility plan exists. Preserve current `/api/...` endpoints through adapters/redirect-free compatibility during migration; do not break forms or existing page URLs in one cutover.
- Make Pydantic validation authoritative at the existing Python API boundary. If the frontend needs generated types, generate them from OpenAPI; use Zod for client-side form/API payload parsing where useful, not as a second inconsistent source of truth.
- Use consistent JSON errors, explicit pagination for admin record lists/exports, stable event IDs, idempotency/uniqueness for writes, and bounded fields. Do not publish GraphQL in parallel without a demonstrated client/query requirement.
- Keep health checks separate from user data endpoints. Define liveness/readiness semantics for production orchestration and verify database/cache dependencies appropriately.
- Keep public event/home content accessible to crawlers (server-rendered or statically generated as suitable). Do not require the browser to execute an API call for essential page titles, copy, navigation, or metadata.

## Stack fit: real job, recommendation, and alternatives

| Proposed technology | Real job for this website | Recommendation |
| --- | --- | --- |
| Next.js App Router | Render the canonical site and Code Lab, route pages, provide metadata/sitemap, integrate with React. A partial Next app already exists. | Use for the new `platform/apps/web` if owner approves; move all existing pages only after page-by-page content/design/URL comparison. |
| React | Reusable interactions for event listing, forms, admin-facing UI, and Code Lab. | Use within Next.js for interactive components; keep static copy server-rendered. |
| TypeScript strict | Catch UI/API integration and form-shape errors in frontend code. | Use; keep strict typecheck in CI. |
| Tailwind CSS | Utility styling consistency if the team wants it. | Optional. The current site uses hand-written CSS/tokens and visual preservation matters; keep the existing design system or adopt Tailwind only if it reduces, rather than duplicates, styling. |
| Zustand | Shared client-only UI preferences. | Optional. A theme preference is its only apparent use; React state/local storage is sufficient unless multiple app components truly share state. |
| TanStack React Query | Retry/cache/refetch for public event/home API data and admin data. | Keep for interactive client-side remote data; static page content should not require it. |
| Axios | Shared browser API client with timeout/error normalization. | Optional. A single API wrapper using Next/fetch may suffice; retain Axios if shared interceptors materially simplify admin/API calls. |
| Zod | Frontend validation/parsing of API responses and browser form inputs. | Use where client trust boundaries need it; backend Pydantic remains authoritative. Avoid claiming cross-language shared schemas. |
| Node.js | Next.js build and server runtime. | Required only for the Next.js app. |
| Express | Alternative Node API runtime. | Optional/not recommended while the existing FastAPI API is retained; a second API duplicates auth, validation, migrations, and operational work. Revisit only if the owner mandates a Node backend and approves migration. |
| REST `/api/v1` | Forms, events/content reads, and administrator CRUD. | Keep REST; version new API contracts after a compatibility plan. |
| GraphQL | Flexible client-specific data selection. | Optional/not justified for the small current API and site pages. Do not add merely to match a stack checklist. |
| JWT access/rotating refresh tokens | Multi-user API identity across clients. | Not currently needed for public accounts; current site has one configured admin and stateful revocable cookie sessions. Do not add a refresh-token system without an approved account product. |
| Google/GitHub OAuth | User account sign-in. | Optional/not justified: there is no public member account feature. Admin OAuth could be considered only if the owner chooses a supported identity provider. |
| bcrypt | Password hashing in a user-account database. | Current configured admin password uses PBKDF2 and is not stored in DB; bcrypt adds no current feature. If user accounts are approved, choose and parameterize a modern password-hashing library after reviewing migration needs. |
| CORS allow-list | Restrict cross-origin credentialed browser access to the API. | Required for current split-origin deployment; keep exact origins and no wildcard credentials. Same-origin hosting can reduce CORS needs. |
| Helmet | Express security-header middleware. | Not directly applicable to current FastAPI. Maintain tested security headers at FastAPI/edge; use Helmet only if Express is actually adopted. |
| Rate limiting | Slow login/form enumeration and abuse. | Keep; Redis-backed shared limits are useful when API has multiple replicas. Tune per endpoint, especially selection lookup and public forms. |
| CSRF protection | Protect cookie-authenticated admin writes/logout. | Keep double-submit token plus exact Origin checks or replace with an equally tested same-site defense. Public forms should have abuse controls independent of admin CSRF. |
| PostgreSQL | Durable relational persistence for applications, events, content, audit, and sessions. | Keep as production primary database; current API/Compose already supports it. |
| Prisma | ORM/migrations for Node services. | Optional/not a fit while data access remains Python SQLAlchemy/Alembic. Do not run two schema owners against one DB. |
| MongoDB | Separate activity/event document store. | Optional/not justified: the current audit trail fits SQL and a second datastore increases backup/retention burden. |
| Redis | Shared rate-limit/cache/session state. | Keep for production rate limits if horizontally scaled; current admin sessions are SQL-backed and no general cache is proven necessary. Optional locally. |
| WebSockets | Live updates/interactive real-time presence. | Optional/not justified; published events and admin screens are request/response. |
| Kafka | Durable asynchronous event stream and consumers. | Optional/not justified; no high-volume integrations or background consumer job is identified. |
| Vitest | Frontend unit/component/helper checks. | Keep; add meaningful feature coverage. |
| Jest | Node/Express backend unit tests. | Optional/not recommended for the current Python API; use pytest for FastAPI/Pydantic/SQLAlchemy service tests. |
| Playwright | Browser E2E across public routes, forms, admin, and responsive viewports. | Add as a release gate for the most important user journeys; currently absent. |
| Postman/Newman | Repeatable API collection smoke/contract checks. | Optional; useful only if the team adopts and maintains an API collection. Pytest/OpenAPI contract checks can be the primary API suite. |
| Git/GitHub Actions | Review history and automated quality/security checks. | Keep. Add coverage threshold and E2E/a11y checks after the baseline and workflows are stable. |
| Docker/Docker Compose | Reproducible local services and deployable API. | Keep, but target definition of done requires adding the web service and complete non-secret development config so a clean clone can start. Do not commit credentials. |
| Nginx | TLS-edge reverse proxy/routing/compression/cache limits/WebSocket upgrade. | A production edge/proxy is needed, but the specific Nginx product is optional; choose based on host. WebSocket config is unnecessary if WebSockets are not approved. |
| Vercel | Managed Next.js frontend hosting. | Optional; plausible for web only after canonical routes and API/legacy origins are consolidated. No Vercel config/deployment currently exists. |
| AWS | API/database/cache/media hosting. | Optional provider choice; no AWS account or live resource exists. Compare cost and operational complexity before selection. |
| Terraform | Repeatable cloud infrastructure provisioning. | Optional until a cloud provider and topology are approved; do not introduce Terraform for infrastructure that will not be deployed. |

## Security and operations baseline

1. Keep the site/API origin policy narrow; use HTTPS, private database/cache ingress, secrets manager/environment injection, and explicit trusted proxy CIDRs. Keep `.env` files ignored and examples value-free.
2. Resolve selection-check privacy before production; protect submissions with field-level validation, abuse controls, data minimization, retention/deletion, and a clear notice.
3. Keep admin on a non-public role boundary with secure cookies, CSRF/Origin verification, revocation, login throttling, audit access restrictions, and credential rotation. Public member accounts are not in scope unless approved.
4. Do not run user code on the API. The new Code Lab should remain editor/catalog-only unless a separately threat-modeled execution service is approved and isolated with CPU/memory/time/network/file limits.
5. Add structured request-correlated logs without request bodies/secrets, readiness/liveness checks, graceful shutdown, metrics/alerting, DB migration review, encrypted backup, and a tested restore/rollback drill.
6. Configure upload validation, storage permissions, maximum dimensions/decoded pixels, content-type/nosniff handling, and safe private retrieval.
7. Assess dependency audits and secret scans in CI; never represent a clean result until the commands run against the committed lockfiles.

## Migration plan

| Phase | Deliverable and gate |
| --- | --- |
| 0 — Audit/plan (this phase) | Review `AUDIT.md` and this document. Owner approves page/content preservation, selection lookup remediation, Code Lab policy, data/consent handling, API strategy, admin model, provider/domain, and any design/content changes. No app implementation yet. |
| 1 — Foundation | Create only new `platform/` workspace files after approval. Establish strict TypeScript, lint/format, env schema, Docker Compose web/API/PostgreSQL/Redis health checks, shared API contract approach, and secure local defaults. Prove a fresh clone can start with documented non-secret setup; keep current app intact. |
| 2 — Frontend | Rebuild one canonical route at a time in Next.js; inventory text/images/links/URLs; preserve exact visitor content unless separately approved. Add responsive/accessibility/metadata/sitemap/robots. Compare old/new at 360, 768, and 1440 px, keyboard-check controls, and capture differences before route cutover. |
| 3 — API/data | Retain FastAPI/SQLAlchemy/Alembic initially; define versioned REST compatibility and explicit Pydantic schemas. Fix event integrity and selection privacy only in new code after approved migration/security design. Back up and test migrations on disposable data; no real-data migration without explicit owner approval. |
| 4 — Auth/security | Keep admin-only auth unless owner approves member accounts. Reassess admin identity provider/session implementation; test failure cases, CSRF, CORS, cookies, rate limits, access controls, upload validation, and privacy paths. No OAuth/JWT/member registration feature without demonstrated need/approval. |
| 5 — Realtime/edge | Do not add Kafka/WebSockets by default. Add only named, approved workload. Configure chosen reverse proxy/edge, compression, caching, header/body limits, TLS, and WebSocket upgrade only if WebSockets are approved. |
| 6 — Test | Add Vitest and pytest coverage for critical logic, Playwright for public/admin journeys and mobile viewport, a11y assertions plus manual keyboard checks, and optional maintained Newman collection. Run the exact suites and report real results/coverage; do not skip failures. |
| 7 — Ship | Add non-root multi-stage images and gated CI/security checks. Choose Vercel/AWS (or another provider) only after owner approval and cost review; configure Terraform only for approved cloud resources. Document secrets, backups, restore, rollback, and monitoring. No deployment without explicit approval. |
| 8 — Language showcase | Treat as an isolated educational artifact; it must not enter production bundles/images. Audit the requested catalog against existing `/code-lab` metadata before adding examples; mark each example `VERIFIED` only after a real run/parse/compile and state all `NOT VERIFIED` cases honestly. |
| 9 — Final review | Provide evidence-based PASS/FAIL/NOT VERIFIED table for all requested definition-of-done checks and verify only approved new files differ from the baseline after accounting for the pre-existing worktree. |

## Owner decisions required before implementation

- Confirm whether public selection lookup must remain, and if so which non-guessable verification mechanism is acceptable.
- Approve the Code Lab policy: editor-only (recommended default) or a separately designed sandbox; approve whether third-party compiler transmission is prohibited.
- Confirm accuracy and consent for team names/photos and project claims, and provide privacy/retention language for applications/contact submissions.
- Confirm whether any applicant/member needs a public account; current evidence supports admin-only management, not public accounts.
- Select canonical domain, hosting provider, database/cache/media ownership, budget, operator accounts, backup retention, and who approves deployment. No cloud account, paid service, real-data migration, or deployment is assumed.
- Review Git baseline caveat: this worktree already contained staged/unstaged changes before Phase 0. `original-baseline` points to the current commit only and does not snapshot those modifications; preserve them and review their diffs separately.