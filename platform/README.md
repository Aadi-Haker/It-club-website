# IT Club platform foundation

This workspace is the isolated Phase 1 foundation. It does not replace the current public site; visitor routes and content are migration work for a later approved phase. The existing FastAPI service is reused without modifying its source, and the TypeScript web app currently exposes a health endpoint only.

## Start the local stack

From this directory, copy `.env.example` to `.env` if needed and set a random `PLATFORM_APP_SECRET` (32+ characters), a unique `PLATFORM_ADMIN_USERNAME`, a unique `PLATFORM_ADMIN_PASSWORD` (14+ characters), a URL-safe `PLATFORM_POSTGRES_USER`, and a URL-safe random `PLATFORM_POSTGRES_PASSWORD` (letters/numbers only because both are embedded in `DATABASE_URL`). The Compose file has no fallback credentials.

Then run:

```powershell
docker compose up --build -d
```

The web health endpoint is available at `http://127.0.0.1:13000/api/health`; the API health endpoint is at `http://127.0.0.1:18080/api/health`. PostgreSQL, Redis, and uploaded media use named volumes and are not published to host ports. These are local-only values; never reuse them outside local development.

The API image uses the repository root build context so its Dockerfile can copy the backend and public site assets. `.env.example` lists variable names only; secrets must be set locally and are ignored by Git.

MongoDB has no current application consumer and is excluded from the default stack. It can be started only for an explicitly approved activity-log design with:

```powershell
docker compose --profile optional-mongo-activity-logs up --build -d
```

## Checks

Install the JavaScript workspace dependencies with `npm ci`, then run `npm run lint`, `npm run typecheck`, `npm test`, `npm run format:check`, and `npm run build`. The Compose API health check waits for database and Redis readiness; the web health check exercises its Next.js health route.

To stop containers without deleting the local database/media volumes, run `docker compose down` from this directory. Do not use `docker compose down --volumes` if you need to keep local data.