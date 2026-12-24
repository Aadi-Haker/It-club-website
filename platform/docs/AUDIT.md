# Phase 0 — Existing Website Audit

**Audit date:** 2026-12-24  
**Scope:** Repository contents currently present in the worktree; no application files were changed for this audit.  
**Approval gate:** Phase 0 only. Do not begin the rebuild until the owner reviews this audit and `ARCHITECTURE.md`.

## Executive summary

This is an IT Club public website with nine legacy HTML routes, a browser-local/remote Code Lab, a separate administrator console, and a FastAPI API for member/event/contact records. The repository also contains an incremental Next.js frontend, but its homepage and catch-all routes redirect to the legacy site; `/code-lab` is its main standalone page. Current backend code has useful controls (origin allow-listing, CSRF checks for admin writes, request limits, rate limits, secure cookie options, and a restricted development-only native-terminal launcher), but the combined website is not yet demonstrated production-ready.

Highest-priority owner review items are: the public selection-check endpoint reveals a selection state for a match on name/class/section; the legacy Code Lab sends arbitrary source to public compiler services for several languages; public forms collect personal/student details without a visible privacy/retention notice; and the public registration API does not verify that the submitted event is a published, open event. These are findings to triage and address in the new application, not edits to existing files.

## Repository languages and frameworks

| Area | Observed technology | Current role |
| --- | --- | --- |
| Public pages | HTML, CSS, browser JavaScript | Nine visitor-facing legacy pages, shared `styles.css`/`script.js`, local theme and interactive behavior. |
| Backend | Python 3, FastAPI, Pydantic, SQLAlchemy, Alembic | REST API, request validation, persistence, administrator authentication, audit, rate limiting, media, and migrations. |
| Native local demo | Python, Tkinter | GHOST Terminal desktop demo, launched only by a loopback development API request on Windows. |
| Incremental frontend | TypeScript, TSX, React 19, Next.js App Router | A partially built app; current root/catch-all routes redirect to the legacy server, while `/code-lab` is a standalone editor/catalog. |
| Frontend data/UI libraries | TanStack React Query, Axios, Zod, Zustand, CodeMirror | Query handling for new home/events components, API wrapper, response validation, persisted theme store, and Code Lab editor. Zustand is present but its store is not used by the legacy pages. |
| Styling/build | Hand-written CSS; Tailwind/PostCSS packages in frontend dependencies | `styles.css` is the primary public-site styling. Tailwind is installed but the reviewed page styles do not use Tailwind utility classes. |
| Persistence | SQLite for local defaults/tests; PostgreSQL for Compose/production configuration; Redis | SQLAlchemy records/audit/session tables; Redis-backed production rate limiting. The repository also contains `test_itclub.db`; its contents were not opened or evaluated. |
| Tooling/CI | npm, TypeScript compiler, ESLint, Vitest, pytest, GitHub Actions, Docker Compose | Lint/type/unit checks, dependency audits, API image build, and frontend production build in CI. |
| Other declared formats | JSON, YAML, environment templates, Markdown | Package/config/compose files, environment variable templates, and operational documentation. |

No Express, GraphQL server, Prisma, MongoDB, JWT/OAuth identity service, WebSocket service, Kafka consumer, Playwright suite, Newman collection, Nginx config, Vercel deployment config, AWS Terraform, or frontend Docker service was found in the reviewed structure. `backend/requirements.txt` and `frontend/package-lock.json` provide locked/pinned dependencies; no claim about current vulnerability status is made without running the repository's audits.

## Pages, routes, and visitor features

| Route/source | Current purpose and behavior |
| --- | --- |
| `/`, `index.html` | IT Club home, hero and join/event calls to action, team preview, project/technology card, featured event fetched from API, contact form, theme switch, responsive navigation, and GHOST Terminal demo/launcher. |
| `/community.html` | Developer-community information page. The source is one minified HTML line, so its full section-by-section text inventory is deferred to a source-preserving page comparison in Phase 2. |
| `/events.html` | Upcoming/past filter, events loaded from API, registration modal/form, loading/empty/error states. |
| `/projects.html` | Static project cards and Code Lab link; it does not contain a complete project portfolio API workflow. The primary navigation on this page omits the Code Lab item found on several other pages. |
| `/programs.html` | Legacy Code Lab: language starter cards, editor, copy/run, output, local Python/JavaScript execution, limited SQL demo, and remote compiler fallback for other languages. |
| `/team.html` | Team roster/photos/roles, browser-side group filter, profile modal, event registration modal, and a member-add flow that only changes the current browser view (not centrally persisted). |
| `/results.html` | Public selection checker using name/class/section plus a static “no verified results” section and links to events/projects. |
| `/join.html` | Membership application form with contact, school/class, interest, portfolio, and motivation fields. |
| `/terminal.html` | Standalone simulated “Cyber Ops Desktop” page with a full-screen visual desktop and interactive panels; it is a simulation, not an actual operations console. |
| `/admin/` | Separate administrator sign-in and management console for overview, membership applications, event registrations, events, projects, team, contact, content, audit records, exports, and media. Requires the API. |
| Next.js `/code-lab` | Catalog/search/filter for the requested language showcase, CodeMirror editing, starter code, local save/load/download/copy, practice tasks/hints, and language/security metadata. Execution is explicitly disabled in this new page. |
| Next.js `/` and catch-all | Currently redirect to configured legacy-site origin; these are not rebuilt Next.js visitor pages. |
| API `/` | API service discovery response; separate from the public site. |

Shared behaviors include dark/light theme preference, sticky/hide-on-scroll navigation, mobile menu, event registration modal, result status messages, toast feedback, and team/profile controls. URLs and content must be preserved while the frontend is migrated; the legacy and new Code Lab execution semantics differ and need an explicit owner decision.

## Forms, state, and stored data

| Workflow | Captured or changed data | Persistence and current boundary |
| --- | --- | --- |
| Membership application | Name, email, phone, class, section, stream, interest, optional portfolio URL, motivation | `POST /api/public/memberships`; stored as a generic record with name/email and JSON payload. |
| Event registration | Name, email, event title, class, section, stream | `POST /api/public/registrations`; stored as a generic record. API checks duplicate email/event pairs but does not check the event exists or is open. |
| Contact | Name, email, subject, message | `POST /api/public/contacts`; stored as a generic record. |
| Selection check | Name, class, section | `POST /api/public/selection-check`; queries membership records and returns not-found, pending, selected, or not-selected status. |
| Administrator sign-in | Configured username/password | API verifies a configured password hash in process memory; creates an eight-hour signed session token with a hashed, revocable database session record and a separate CSRF cookie. This is a single configured administrator, not public member accounts. |
| Administrator management | Record status/data, content, events/projects/team, audit actions, export requests, image uploads | Authenticated API; records/audit persisted in the SQL database, media files in `MEDIA_DIR`. |
| Team “Add Member / Role” on public team page | Name, role, group | DOM-only/browser-session change; not an API submission or persistent team record. |
| Theme and Code Lab draft | Theme preference; editor snippet | Browser local storage only. New Code Lab does not upload source; legacy runner may send code to third parties for selected languages. |

The current SQL model is deliberately generic: `Record` stores a public reference, kind/status, name/email, JSON payload, and timestamps; `Audit` stores actor/action/resource/detail/time; `AdminSession` stores a hash of the signed token, expiry, and revocation state. Uploaded media is separate from SQL and named with random IDs. Do not migrate `test_itclub.db` or any other local database until the owner confirms whether it contains real personal data, its source, retention requirements, and an approved migration/backup plan.

## Bugs, security, privacy, and integrity findings

Severity here is a proposed triage level based on source review, not a penetration-test result.

| Priority | Finding and evidence | Recommendation for the new application |
| --- | --- | --- |
| High — privacy | The unauthenticated selection checker matches guessable name/class/section data and returns distinct selection outcomes. Rate limiting reduces request volume but does not make these attributes secret. This can disclose application/selection information by guessing. | Replace with a high-entropy private reference or a verified contact channel; return indistinguishable responses for unknown/pending where appropriate; minimize stored/queryable identifiers and assess abuse controls. Do not expose a status lookup by low-entropy personal attributes. |
| High — privacy / third party | Legacy `programs.html` sends user-entered source to external Piston/Wandbox compilation APIs for many languages; a user-facing note warns not to enter secrets, but source still leaves the site. New `/code-lab` explicitly disables execution, so behavior is inconsistent across the two URLs. | Keep code execution disabled unless the owner approves a threat model and isolated execution service. If any external compiler remains, disclose destination/data handling before submission and obtain explicit consent; never send secrets or personal data. Preserve or formally deprecate the legacy URL only with owner approval. |
| High — data protection | Membership and event forms collect contact and school/class data, potentially including young applicants, but the reviewed forms do not show a privacy/retention/consent notice. Team names and portrait images are public personal data, with no consent/license record visible in the repository. | Owner must verify lawful basis/consent and accuracy for every named person/photo, publish collection purpose/retention/contact information, minimize fields, and set deletion/retention procedures before accepting real submissions. |
| Medium — data integrity | `POST /api/public/registrations` accepts any non-empty `event` string without confirming a published event or `registration_open`; duplicate checking is a read-before-write without a database uniqueness constraint, so concurrent duplicates may race. | Resolve event by stable ID, verify published/open status, and add an appropriate database uniqueness constraint/idempotency mechanism in a reviewed migration. |
| Medium — server validation | Membership server-side validation requires class, section, and stream but does not enforce the rest of the advertised form fields (for example phone, interest, and motivation). Browser `required` attributes alone do not protect direct API requests. | Define and test a versioned server-side schema for each form; make required/optional fields and length/format limits explicit. |
| Medium — route/SEO correctness | `serve.py` deliberately serves `index.html` with HTTP success for unknown non-asset document paths, creating soft-404/duplicate-home URLs. Next.js catch-all redirects to the legacy origin; its current sitemap contains only the Next.js root, not all public legacy routes. | Implement genuine 404s for unknown routes, canonical URL policy, and a complete sitemap for the one canonical site origin. Keep asset misses as 404s. |
| Medium — accessibility | Legacy UI has some labels, live regions, keyboard handlers, and focus styles, but modal markup/behavior is inconsistent: registration and member modals lack dialog semantics/focus management, and several controls/pages omit `aria-current`, explicit button types, or consistent navigation labels. No WCAG audit or keyboard/screen-reader run is recorded. | Use semantic buttons/links, dialog semantics, focus trap/restore and Escape handling, visible focus, contrast and reduced-motion checks; run automated and manual WCAG 2.2 AA verification. |
| Medium — correctness/consistency | Team creation on `team.html` is browser-only while the admin has centrally managed team records. Legacy `programs.html` executes code while `/code-lab` does not. Navigation and metadata are not uniform (for example `projects.html` omits Code Lab navigation). | Establish a single source of truth for team data and one clearly documented Code Lab execution policy; preserve existing visitor content/URLs in the migration and verify each page against the original. |
| Medium — deployment readiness | `docker-compose.yml` runs PostgreSQL, Redis, and API only; it has no web service. Required root and backend `.env` files must first be provisioned; production web hosting/reverse proxy, frontend container, TLS edge, cloud resources, and live deployment are not configured. | Decide and document deployment topology/provider, secret management, network policies, media persistence, migrations, monitoring, backups/restore, and rollback before launch. Do not expose `serve.py` as the production server. |
| Low/needs verification — uploads | Admin media uploads cap bytes, check declared MIME type and file signatures, use random filenames, and store outside source; signature checks do not decode/canonicalize images. | Keep uploads private and non-executable; decode/re-encode with pixel/dimension bounds if images are processed or publicly served; add malware/abuse policy only if appropriate. |
| Low/needs verification — security headers | Next.js config/API middleware set several security headers, but no Content Security Policy is configured; legacy static hosting/header behavior depends on an unimplemented hosting edge. | Set and test a deployment-level CSP compatible with the editor/fonts; apply a consistent header policy to legacy pages, frontend, API, and media. |

Positive controls observed: production API startup rejects weak/missing configuration and non-HTTPS/invalid origins, requires TLS Redis and explicit trusted proxy CIDRs; CORS disallows `*`; admin state-changing requests require CSRF token and allowed `Origin`; request body/upload limits and rate limits exist; sessions are revocable and HTTP-only/SameSite cookies are configured; audit records and CSV formula-injection protection exist; native terminal launch is development-only, loopback/origin-gated, fixed-script, no-shell, and disabled outside Windows development. These controls have not been independently penetration-tested.

## Accessibility, performance, and SEO evidence

- **Accessibility:** English document language and viewport metadata are present on reviewed pages; visible/nested labels and status regions appear on forms, and some custom cards have keyboard focus styles. Coverage is inconsistent, dialogs do not consistently implement accessible focus management, several legacy pages have weak/absent navigation semantics, and contrast, zoom/reflow, keyboard-only, and screen-reader behavior have not been measured. No WCAG 2.2 AA conformance claim is justified.
- **Performance:** Static pages share a large custom CSS/JS bundle; pages request Google Fonts from third parties. Images are local but do not consistently declare dimensions/lazy loading; the legacy runner may download Pyodide at run time and relies on remote compilers for other languages. No bundle, Core Web Vitals, or Lighthouse measurements have been run for this audit.
- **SEO:** Most static pages have unique titles and headings, but descriptions/canonical/OG metadata are inconsistent. The Next.js app has metadata, `robots.ts`, and a sitemap, but the sitemap lists only its root while the root/catch-all redirect elsewhere. The legacy fallback produces successful responses for unknown document paths. No search-console or crawl validation is available.
- **Content provenance:** Several project cards show named projects and star counts; public leadership names/roles/photos are hard-coded. Their truth, freshness, image consent, and owner-approved wording are not established by code review and must be confirmed without inventing replacement content.

## Tests and verification known at audit time

- Prior execution in this same session reported the focused API-root test passing and the backend suite at **97 passed, 1 skipped**. This audit did not rerun tests, start Docker, run a frontend build, run dependency audits, or launch a browser.
- `docs/TESTING.md` documents pytest, frontend ESLint/typecheck/Vitest/build, and CI dependency audits. The workflow does not define a coverage threshold, Playwright E2E journeys, accessibility automation, or Postman/Newman checks. The production database/cache and deployment behavior are explicitly outside current unit-test evidence.
- The repository's current worktree had many staged and unstaged changes before this audit. `original-baseline` was created at the current Git `HEAD` before the two audit documents; it does **not** capture those pre-existing worktree changes. Consequently, a diff against that tag will include pre-existing changed/deleted paths. They were preserved and must not be attributed to this Phase 0 work.
- The database file `test_itclub.db` was not opened. No committed-secret scan, vulnerability scan, Lighthouse run, browser test, production deployment, or live-data migration was performed.

## Phase 0 conclusion

The site has a viable starting point, but is **not verified production-ready** against the requested 10/10 definition. The proposed architecture and staged migration are in `ARCHITECTURE.md`. Owner approval is required for the privacy/selection-check design, Code Lab execution policy, public content/photo accuracy and consent, retention/notice, deployment provider/domain, and the architectural choices in that document before Phase 1.