# Deployment and recovery operations

This document covers deployment boundaries and operator-run PostgreSQL/media backup and staging-restore procedures. It does not claim that a production host, managed database, TLS endpoint, or cloud account has been configured for this repository.

## Production service boundary

- The API image includes the allowlisted canonical public site and serves it at `/` alongside `/api/*`; a separate static host or Next.js deployment remains optional. Do not expose Python's `serve.py` as the production web server.
- Use managed PostgreSQL and authenticated TLS Redis, set production secrets through the platform's secret manager, and restrict API/database/cache ingress to required services.
- Set `FORWARDED_ALLOW_IPS` to the exact reverse-proxy IPs or the narrowest necessary CIDRs. Uvicorn uses this allowlist to honor `X-Forwarded-For` and derive the client address used by API rate limits; production startup rejects missing, malformed, wildcard, or all-address trust. Ensure the edge proxy overwrites or safely appends `X-Forwarded-For`, and block direct access that bypasses it. Never trust arbitrary client-supplied forwarding headers.
- Build the image from the repository root with `docker build --file backend/Dockerfile .`; the Docker Compose and CI configurations use this same root context. It runs migrations before starting Uvicorn. Review and apply migrations through a controlled release process, not ad-hoc production schema edits.
- Configure monitored HTTPS health checks against `/api/health`. Keep the API, database, Redis, and media volume off public networks except for the intended HTTPS entry point.
- The API enforces request-body caps before parsing: 16 KiB for public form submissions, 4 KiB for admin login, 64 KiB for other API mutation requests, and 5 MiB plus multipart overhead for media uploads. Configure reverse-proxy limits as an additional ingress safeguard, and test that its limits permit the documented API caps.
- Cookie-authenticated admin writes and logout require a valid double-submit CSRF token and an exact `Origin` present in `CORS_ORIGINS`; configure that variable with every trusted browser admin origin and do not weaken the check to accept missing origins.
- The `0002_rbac_accounts` migration adds database-backed Admin/Member accounts and owner-scoped Member drafts; `0003_argon2id_password_hashes` widens the account hash column. Back up first and run `alembic upgrade head` through the controlled migration step before serving new code. New account passwords use Argon2id; legacy PBKDF2 hashes upgrade on successful login. Account suspension/password reset revokes sessions.
- Keep `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and a 64+ hexadecimal-character random `APP_SECRET` in the platform secret manager. The Super Admin account is environment-managed rather than a database role; Admin and Member permissions are server-enforced allowlists, and global settings/deployment controls are intentionally not exposed through website sessions. MFA/TOTP is not implemented; place an enforced identity-provider control in front of privileged access until it is.

## PostgreSQL backup creation

`backend/scripts/backup_postgres.py` uses the `DATABASE_URL` already provided by the process environment or secret manager. It requires PostgreSQL client tools (`pg_dump` and `pg_restore`) and the `age` encryption utility on `PATH`, plus an age public recipient in `BACKUP_AGE_RECIPIENT`. It accepts the SQLAlchemy PostgreSQL URL used by the API. Database passwords are passed to libpq through the child process environment, never as command-line arguments or printed output; the age subprocess does not inherit database credentials.

Create an age identity on a protected operator machine and store its private identity separately from the backup destination. Keep the private identity offline or in an approved secrets vault; only the public recipient is supplied to the backup process. Losing the private identity makes backups encrypted to it unrecoverable.

```powershell
age-keygen -o 'D:\restricted\backup-identity.txt'
$env:BACKUP_AGE_RECIPIENT = (& age-keygen -y 'D:\restricted\backup-identity.txt').Trim()
```

Run the command from the project root using an environment that already has the production database URL securely injected and `BACKUP_AGE_RECIPIENT` set:

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python 'backend\scripts\backup_postgres.py' '--output-dir' 'D:\restricted\itclub-backups'
```

Replace the example directory with a private destination on a separate backup volume or controlled operator host. Do not place backups in the repository, the web root, or the database/media container volumes. The command creates a PostgreSQL custom-format archive, verifies it with `pg_restore --list`, encrypts it to the configured age recipient, then atomically publishes a `.dump.age` file without replacing an existing destination and prints its path, byte size, and SHA-256 digest of the ciphertext. Plaintext and partial files are removed on success or failure; on Windows, the backup directory's inherited ACL must still restrict access while the temporary dump exists. The script does not upload, retain, or automatically delete backups; keep the private age identity separate from the archive and apply an approved retention policy. The archive contains personal submissions and administrator session/audit data, so treat it as sensitive production data.

For deployment, install PostgreSQL client tools compatible with the database server. Use a least-privilege backup account with read access to the application database and required sequences; do not use the database superuser merely for convenience. Supply connection options such as `sslmode=verify-full` in the secret-managed URL where supported by the provider.

For a staging restore, compare the encrypted archive's SHA-256 with the independently recorded backup output, decrypt into a restricted staging directory, and use only a newly created disposable database. Configure `PGHOST`, `PGPORT`, `PGUSER`, and `PGPASSWORD` for the staging database through the operator's secret mechanism before running `pg_restore`:

```powershell
$backup = 'D:\restricted\itclub-backups\itclub-postgres-<timestamp>-<id>.dump.age'
$recordedSha256 = '<independently-recorded-ciphertext-sha256>'
if ((Get-FileHash -LiteralPath $backup -Algorithm SHA256).Hash.ToLowerInvariant() -ne $recordedSha256) { throw 'Backup digest mismatch.' }
$plainDump = 'D:\restricted\restore-drills\itclub.dump'
try {
    age --decrypt --identity 'D:\restricted\backup-identity.txt' --output $plainDump $backup
    if ($LASTEXITCODE -ne 0) { throw 'age decryption failed.' }
    pg_restore --list $plainDump
    if ($LASTEXITCODE -ne 0) { throw 'The decrypted PostgreSQL archive is unreadable.' }
    pg_restore --exit-on-error --no-owner --no-acl --dbname 'itclub_restore' $plainDump
    if ($LASTEXITCODE -ne 0) { throw 'The staging restore failed.' }
} finally {
    Remove-Item -LiteralPath $plainDump -Force -ErrorAction SilentlyContinue
}
```

Create the restore directory with restrictive ACLs on an encrypted or otherwise protected staging volume. File deletion is not guaranteed secure erasure on modern filesystems; never decrypt onto a shared or production volume. Confirm expected tables, row counts, application health, and a representative read-only workflow before disposing of the staging database.

## Media archive creation

`backend/scripts/backup_media.py` archives and age-encrypts the FastAPI upload directory. It requires `age` on `PATH` and the `BACKUP_AGE_RECIPIENT` public recipient used for the PostgreSQL backups. Supply the actual directory through `--media-dir` or `MEDIA_DIR` and choose an access-controlled `--output-dir` outside the media volume. Set the public recipient in the operator shell (do not put the private identity in the backup environment):

```powershell
$env:BACKUP_AGE_RECIPIENT = (& age-keygen -y 'D:\restricted\backup-identity.txt').Trim()
```

For a host-mounted production media directory, run from the project root:

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python 'backend\scripts\backup_media.py' '--media-dir' 'D:\private\itclub-media' '--output-dir' 'D:\restricted\itclub-backups'
```

The path `D:\private\itclub-media` is an example; it must be the same persistent directory used by the API, not an empty substitute. The API image installs the `age` CLI for these operator-run backups. For the repository's Docker Compose volume, the following command mounts a separate host backup directory at `/backups`:

```powershell
$backupDir = 'D:\restricted\itclub-backups'
docker compose run --rm --no-deps --env BACKUP_AGE_RECIPIENT --volume "${backupDir}:/backups" api python 'scripts/backup_media.py' '--media-dir' '/app/media' '--output-dir' '/backups'
```

The command accepts only regular files with the API's generated 32-character lowercase-hex names and `.png`, `.jpg`, or `.webp` extensions, rejects symlinks, subdirectories, unexpected entries, invalid image signatures, files over 5 MiB, more than 10,000 files, or more than 1 GiB total, and refuses an output directory inside the media directory. It writes and verifies a temporary `media/` tar archive plus a JSON manifest, encrypts it to the configured public recipient, then atomically publishes an `.tar.gz.age` ciphertext without replacing an existing destination and reports its size and SHA-256. Plaintext and partial files are removed on success or failure; the digest is of the ciphertext and should be recorded independently. A newly created output directory and temporary files use restrictive Unix permissions; on Windows, configure and verify restrictive ACLs on the backup directory because the plaintext archive exists there briefly. Keep the private identity separate from the backup destination. Archives are not uploaded, retained, or automatically deleted.

Pause media uploads during the backup or use a consistent storage snapshot: this command detects changes to files it is reading, but it does not coordinate a snapshot with new uploads or the database backup. Store the reported archive digest separately from the archive.

## Media restore staging

`backend/scripts/restore_media.py` verifies the encrypted archive against the independently recorded ciphertext SHA-256 before running `age --decrypt` with the supplied private identity. It then checks the complete manifest and each file digest, rejects unsafe tar members and image-signature mismatches, and writes only to a new directory. It refuses to overwrite an existing destination and removes the files and directory it created if validation fails. Legacy unencrypted `.tar.gz` archives remain readable. The supported bounds are 10,000 files, 5 MiB per file, 1 GiB total uncompressed media, a 1 GiB plus 16 MiB decrypted archive, and a further 64 KiB ciphertext overhead. Windows operators must protect both the archive and staging directory with appropriate ACLs; decrypted temporary data is created beside the encrypted archive and removed when restore finishes.

Use the digest obtained independently from the backup output or a separately protected record; do not copy it from an untrusted archive location. Restore to a new, isolated staging path, never directly to the live `MEDIA_DIR`. Create the temporary directory first with restrictive ACLs; it holds the decrypted archive briefly:

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
$archive = 'D:\restricted\itclub-backups\itclub-media-20261224T162900Z-<id>.tar.gz.age'
$expectedSha256 = Read-Host 'Enter the independently recorded archive SHA-256'
$staging = 'D:\restricted\restore-drills\media-restore-20261224'
$temporaryDirectory = 'D:\restricted\restore-drills\decrypted-temp-20261224'
New-Item -ItemType Directory -Path $temporaryDirectory | Out-Null
& $python 'backend\scripts\restore_media.py' '--archive' $archive '--sha256' $expectedSha256 '--identity' 'D:\restricted\backup-identity.txt' '--temporary-dir' $temporaryDirectory '--destination' $staging
```

The destination must not already exist. Review the returned path and file count, confirm the restored media against the relevant database backup, and use the deployment's controlled process to promote files only after the staging drill passes. The utility does not replace live media, modify database rows, or perform automatic promotion. For Docker deployments, mount the ciphertext and identity read-only, and mount separate restricted writable directories for decrypted temporary data and staging output; pass the temporary directory with `--temporary-dir`. Do not mount the live media volume as the restore destination.

## Restore and recovery drill

Archive listing verifies format/readability, **not** that a complete restore works. Schedule restore drills into an isolated, disposable staging PostgreSQL instance using the same major PostgreSQL version (or a planned upgrade target), and never point a drill at production. Use `pg_restore --exit-on-error --no-owner --no-acl` against a newly created empty staging database; verify expected tables, row counts, application health, and a representative read-only workflow before disposing of the drill database. Record the backup identifier, checksum, restore duration, and observed recovery-point/recovery-time objectives. Keep the original archive unchanged during a drill.

The media restore utility provides checksum-verified staging, not live promotion. Do not extract an unverified archive directly over a live media directory. Test restoring media and the database together; this repository does not yet provide automated backup retention, automatic live promotion, or a tested recovery-time guarantee.

## Release checks

- Run backend and frontend tests and build artifacts in CI before release.
- Validate production environment variables and exact public HTTPS origins; never commit `.env` files or backup archives.
- Apply database migrations in a controlled release and verify health after startup.
- Confirm database, Redis, and media backup policies, access controls, retention, alerting, and restore ownership before accepting real member data.
- No cloud deployment, live production backup, or restore drill was run as part of this repository change.