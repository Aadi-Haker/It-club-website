# IT Club platform foundation

This workspace is the isolated Phase 1 foundation. It does not replace the current public site; visitor routes and content are migration work for a later approved phase. The existing FastAPI service is reused without modifying its source, and the TypeScript web app currently exposes a health endpoint only.

## Start the local stack

From this directory, run:

```powershell
docker compose up --build -d
```

The web health endpoint is available at `http://127.0.0.1:13000/api/health`; the API health endpoint is at `http://127.0.0.1:18080/api/health`. PostgreSQL, Redis, and uploaded media use named volumes and are not published to host ports. Default credentials and signing key are development-only values for loopback testing; never reuse them outside local development.

Copy `.env.example` to `.env` only if you need to override a port or a local development setting. The example contains variable names without values. The API's PostgreSQL password must use URL-safe characters when overridden because it is also included in `DATABASE_URL`.

MongoDB has no current application consumer and is excluded from the default stack. It can be started only for an explicitly approved activity-log design with:

```powershell
docker compose --profile optional-mongo-activity-logs up --build -d
```

## Checks

Install the JavaScript workspace dependencies with `npm ci`, then run `npm run lint`, `npm run typecheck`, `npm test`, `npm run format:check`, and `npm run build`. The Compose API health check waits for database and Redis readiness; the web health check exercises its Next.js health route.

To stop containers without deleting the local database/media volumes, run `docker compose down` from this directory. Do not use `docker compose down --volumes` if you need to keep local data.