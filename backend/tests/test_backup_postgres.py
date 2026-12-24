import hashlib
import os
import stat
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import scripts.backup_utils as backup_utils
from scripts.backup_postgres import connection_environment, create_backup


DATABASE_URL = 'postgresql+psycopg://backup-user:p%40ss%3Aword@db.example.org:5433/itclub?sslmode=verify-full'
AGE_RECIPIENT = 'age1' + 'a' * 58


def fake_tools(*, dump_status=0, verify_status=0, age_status=0, age_installed=True):
    calls = []

    def runner(args, **kwargs):
        calls.append((args, kwargs))
        if args[0] == 'pg_dump' and dump_status == 0:
            Path(args[args.index('--file') + 1]).write_bytes(b'custom-format test archive')
            return SimpleNamespace(returncode=0, stderr='')
        if args[0] == 'pg_dump':
            return SimpleNamespace(returncode=dump_status, stderr='sensitive server detail')
        if args[0] == 'pg_restore':
            return SimpleNamespace(returncode=verify_status, stderr='')
        if age_status == 0:
            source = Path(args[-1]).read_bytes()
            Path(args[args.index('--output') + 1]).write_bytes(b'encrypted:' + source)
        return SimpleNamespace(returncode=age_status, stderr='')

    def lookup(name):
        return None if name == 'age' and not age_installed else name

    return calls, runner, lookup


def test_connection_environment_keeps_password_out_of_pg_dump_arguments():
    environment = connection_environment(DATABASE_URL, {'PATH': 'test-path', 'PGPASSWORD': 'old-value'})

    assert environment['PGHOST'] == 'db.example.org'
    assert environment['PGPORT'] == '5433'
    assert environment['PGDATABASE'] == 'itclub'
    assert environment['PGUSER'] == 'backup-user'
    assert environment['PGPASSWORD'] == 'p@ss:word'
    assert environment['PGSSLMODE'] == 'verify-full'


@pytest.mark.parametrize('database_url', ['sqlite:///./itclub.db', 'postgresql+psycopg:///itclub'])
def test_backup_rejects_non_postgresql_or_incomplete_url_before_writing(tmp_path, database_url):
    with pytest.raises(ValueError):
        create_backup(database_url, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_backup_dumps_verifies_encrypts_and_reports_ciphertext_hash(tmp_path, monkeypatch):
    calls, runner, lookup = fake_tools()
    created_at = datetime(2026, 12, 24, 16, 22, tzinfo=timezone.utc)
    monkeypatch.setenv('PGPASSWORD', 'inherited-db-secret')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://inherited-db-secret')

    result = create_backup(
        DATABASE_URL, tmp_path, age_recipient=AGE_RECIPIENT,
        runner=runner, executable_lookup=lookup, created_at=created_at,
    )

    backup = Path(result['path'])
    assert backup.parent == tmp_path.resolve()
    assert backup.name.startswith('itclub-postgres-20261224T162200Z-')
    assert backup.suffixes == ['.dump', '.age']
    assert backup.read_bytes() == b'encrypted:custom-format test archive'
    assert result['size_bytes'] == len(backup.read_bytes())
    assert result['sha256'] == hashlib.sha256(backup.read_bytes()).hexdigest()
    assert len(calls) == 3
    dump_args, dump_options = calls[0]
    assert dump_args[:2] == ['pg_dump', '--format=custom']
    assert '--no-password' in dump_args
    assert 'p@ss:word' not in ' '.join(dump_args)
    assert dump_options['env']['PGPASSWORD'] == 'p@ss:word'
    assert calls[1][0][:2] == ['pg_restore', '--list']
    age_args = calls[2][0]
    assert age_args[:4] == ['age', '--encrypt', '--recipient', AGE_RECIPIENT]
    assert '--output' in age_args
    assert 'PGPASSWORD' not in calls[2][1]['env']
    assert 'DATABASE_URL' not in calls[2][1]['env']
    assert not Path(dump_args[dump_args.index('--file') + 1]).exists()
    assert not list(tmp_path.glob('*.partial'))
    if os.name != 'nt':
        assert stat.S_IMODE(backup.stat().st_mode) == 0o600


def test_backup_does_not_overwrite_destination_created_during_publish(tmp_path, monkeypatch):
    calls, runner, lookup = fake_tools()
    output = tmp_path / 'backups'
    output.mkdir()
    planted_paths = []
    original_link = backup_utils.os.link

    def plant_collision(source, destination):
        destination = Path(destination)
        if destination.parent == output.resolve() and destination.name.startswith('itclub-postgres-') and destination.name.endswith('.dump.age'):
            destination.write_bytes(b'operator-owned file')
            planted_paths.append(destination)
        return original_link(source, destination)

    monkeypatch.setattr(backup_utils.os, 'link', plant_collision)

    with pytest.raises(RuntimeError, match='already exists'):
        create_backup(
            DATABASE_URL, output, age_recipient=AGE_RECIPIENT,
            runner=runner, executable_lookup=lookup,
        )

    assert len(planted_paths) == 1
    assert planted_paths[0].read_bytes() == b'operator-owned file'
    assert not list(output.glob('*.partial'))


@pytest.mark.parametrize(('dump_status', 'verify_status'), [(2, 0), (0, 1)])
def test_failed_dump_or_archive_verification_never_publishes_backup(tmp_path, dump_status, verify_status):
    _, runner, lookup = fake_tools(dump_status=dump_status, verify_status=verify_status)

    with pytest.raises(RuntimeError, match='pg_dump failed|pg_restore could not read'):
        create_backup(DATABASE_URL, tmp_path, age_recipient=AGE_RECIPIENT, runner=runner, executable_lookup=lookup)

    assert list(tmp_path.iterdir()) == []


def test_failed_encryption_never_publishes_or_leaves_plaintext(tmp_path):
    _, runner, lookup = fake_tools(age_status=1)

    with pytest.raises(RuntimeError, match='age could not encrypt'):
        create_backup(DATABASE_URL, tmp_path, age_recipient=AGE_RECIPIENT, runner=runner, executable_lookup=lookup)

    assert list(tmp_path.iterdir()) == []


def test_backup_requires_age_and_valid_public_recipient_before_creating_output(tmp_path):
    _, runner, lookup = fake_tools(age_installed=False)

    with pytest.raises(RuntimeError, match='age encryption utility must be installed'):
        create_backup(DATABASE_URL, tmp_path, age_recipient=AGE_RECIPIENT, runner=runner, executable_lookup=lookup)
    assert list(tmp_path.iterdir()) == []

    with pytest.raises(ValueError, match='valid age public recipient'):
        create_backup(DATABASE_URL, tmp_path, age_recipient='--bad', runner=runner, executable_lookup=lookup)
    assert list(tmp_path.iterdir()) == []

    with pytest.raises(ValueError, match='valid age public recipient'):
        create_backup(DATABASE_URL, tmp_path, age_recipient='age1short', runner=runner, executable_lookup=lookup)
    assert list(tmp_path.iterdir()) == []