"""Create and structurally verify a PostgreSQL custom-format backup."""

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url

from scripts.backup_utils import publish_new_file


QUERY_ENVIRONMENT = {
    'application_name': 'PGAPPNAME',
    'channel_binding': 'PGCHANNELBINDING',
    'connect_timeout': 'PGCONNECT_TIMEOUT',
    'gssencmode': 'PGGSSENCMODE',
    'sslcert': 'PGSSLCERT',
    'sslkey': 'PGSSLKEY',
    'sslmode': 'PGSSLMODE',
    'sslrootcert': 'PGSSLROOTCERT',
    'target_session_attrs': 'PGTARGETSESSIONATTRS',
}


def connection_environment(database_url, inherited_environment=None):
    """Return libpq settings without placing database credentials in argv."""
    url = make_url(database_url)
    if url.get_backend_name() != 'postgresql':
        raise ValueError('DATABASE_URL must use PostgreSQL.')
    if not url.host or not url.database or not url.username:
        raise ValueError('DATABASE_URL must include a host, database, and username.')

    environment = dict(os.environ if inherited_environment is None else inherited_environment)
    environment.update({
        'PGHOST': url.host,
        'PGPORT': str(url.port or 5432),
        'PGDATABASE': url.database,
        'PGUSER': url.username,
    })
    if url.password is None:
        environment.pop('PGPASSWORD', None)
    else:
        environment['PGPASSWORD'] = url.password

    for key, raw_value in url.query.items():
        environment_key = QUERY_ENVIRONMENT.get(key)
        if environment_key is None:
            raise ValueError(f'Unsupported DATABASE_URL option: {key}')
        if isinstance(raw_value, tuple):
            if len(raw_value) != 1:
                raise ValueError(f'DATABASE_URL option {key} must occur once.')
            value = raw_value[0]
        else:
            value = raw_value
        environment[environment_key] = value
    return environment


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as backup_file:
        for chunk in iter(lambda: backup_file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(database_url, output_dir, *, age_recipient=None, runner=None, executable_lookup=None, created_at=None):
    """Dump and verify PostgreSQL, encrypt it for an age recipient, then publish it."""
    environment = connection_environment(database_url)
    if not isinstance(age_recipient, str) or not re.fullmatch(r'age1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{58}', age_recipient):
        raise ValueError('BACKUP_AGE_RECIPIENT must be a valid age public recipient.')
    runner = runner or subprocess.run
    executable_lookup = executable_lookup or shutil.which
    pg_dump = executable_lookup('pg_dump')
    pg_restore = executable_lookup('pg_restore')
    age = executable_lookup('age')
    if not pg_dump or not pg_restore:
        raise RuntimeError('Both pg_dump and pg_restore must be installed and available on PATH.')
    if not age:
        raise RuntimeError('The age encryption utility must be installed and available on PATH.')

    destination_dir = Path(output_dir).expanduser().resolve()
    destination_dir.mkdir(parents=True, exist_ok=True)
    if not destination_dir.is_dir():
        raise RuntimeError('The backup output path must be a directory.')

    descriptor, temporary_name = tempfile.mkstemp(prefix='.itclub-backup-', suffix='.partial', dir=destination_dir)
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    encrypted_path = None
    try:
        os.chmod(temporary_path, 0o600)
        encrypted_descriptor, encrypted_name = tempfile.mkstemp(
            prefix='.itclub-backup-encrypted-', suffix='.partial', dir=destination_dir,
        )
        os.close(encrypted_descriptor)
        encrypted_path = Path(encrypted_name)
        os.chmod(encrypted_path, 0o600)
        dump_args = [
            pg_dump, '--format=custom', '--no-owner', '--no-acl', '--no-password',
            '--file', str(temporary_path),
        ]
        dump_result = runner(dump_args, env=environment, capture_output=True, text=True, check=False)
        if dump_result.returncode != 0:
            raise RuntimeError(f'pg_dump failed with exit status {dump_result.returncode}.')
        if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
            raise RuntimeError('pg_dump did not produce a non-empty backup archive.')

        verify_result = runner(
            [pg_restore, '--list', str(temporary_path)],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if verify_result.returncode != 0:
            raise RuntimeError(f'pg_restore could not read the backup archive (exit status {verify_result.returncode}).')

        age_environment = dict(os.environ)
        for key in tuple(age_environment):
            if key.startswith('PG') or key in {'DATABASE_URL', 'APP_SECRET', 'ADMIN_PASSWORD', 'REDIS_URL'}:
                age_environment.pop(key, None)
        encrypt_result = runner(
            [age, '--encrypt', '--recipient', age_recipient, '--output', str(encrypted_path), str(temporary_path)],
            env=age_environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if encrypt_result.returncode != 0:
            raise RuntimeError(f'age could not encrypt the backup (exit status {encrypt_result.returncode}).')
        if not encrypted_path.is_file() or encrypted_path.stat().st_size == 0:
            raise RuntimeError('age did not produce a non-empty encrypted backup.')

        timestamp = (created_at or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        destination = destination_dir / f'itclub-postgres-{timestamp}-{secrets.token_hex(8)}.dump.age'
        if destination.exists():
            raise RuntimeError('A backup with the generated name already exists; retry the operation.')
        publish_new_file(encrypted_path, destination)
        return {'path': str(destination), 'size_bytes': destination.stat().st_size, 'sha256': sha256_file(destination)}
    finally:
        temporary_path.unlink(missing_ok=True)
        if encrypted_path is not None:
            encrypted_path.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Create, verify, and age-encrypt a PostgreSQL backup.')
    parser.add_argument('--output-dir', required=True, help='Private, access-controlled directory for the backup archive.')
    args = parser.parse_args(argv)
    database_url = os.environ.get('DATABASE_URL', '').strip()
    if not database_url:
        parser.error('DATABASE_URL must be supplied through the environment or a secret manager.')
    age_recipient = os.environ.get('BACKUP_AGE_RECIPIENT', '').strip()
    if not age_recipient:
        parser.error('BACKUP_AGE_RECIPIENT must contain the age public recipient.')
    try:
        result = create_backup(database_url, args.output_dir, age_recipient=age_recipient)
    except (OSError, RuntimeError, ValueError) as error:
        print(f'Backup failed: {error}', file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())