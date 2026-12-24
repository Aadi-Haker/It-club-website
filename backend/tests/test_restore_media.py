import hashlib
import io
import json
import os
import stat
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.backup_media import create_backup
from scripts.restore_media import restore_backup


AGE_RECIPIENT = 'age1' + 'a' * 58


def fake_age_runner(args, **kwargs):
    if '--encrypt' in args:
        plaintext = Path(args[-1]).read_bytes()
        Path(args[args.index('--output') + 1]).write_bytes(b'age-ciphertext:' + plaintext)
    else:
        ciphertext = kwargs['stdin'].read()
        kwargs['stdout'].write(ciphertext.removeprefix(b'age-ciphertext:'))
    return SimpleNamespace(returncode=0, stderr=b'')


def build_archive(path, files, *, manifest_files=None, extra_members=()):
    records = manifest_files
    if records is None:
        records = [
            {'name': name, 'size_bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
            for name, content in files
        ]
    manifest = {
        'created_at': '2026-12-24T16:29:00Z',
        'files': records,
        'format_version': 1,
    }
    with tarfile.open(path, 'w:gz') as archive:
        for name, content in files:
            member = tarfile.TarInfo(f'media/{name}')
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
        for member in extra_members:
            archive.addfile(*member)
        content = json.dumps(manifest).encode()
        member = tarfile.TarInfo('itclub-media-manifest.json')
        member.size = len(content)
        archive.addfile(member, io.BytesIO(content))


def archive_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_restore_verifies_archive_and_manifest_before_returning_staged_media(tmp_path):
    archive_path = tmp_path / 'media.tar.gz'
    image = b'\x89PNG\r\n\x1a\nverified-image'
    filename = 'a' * 32 + '.png'
    build_archive(archive_path, [(filename, image)])
    destination = tmp_path / 'staging' / 'restored-media'

    result = restore_backup(archive_path, destination, expected_sha256=archive_digest(archive_path))

    assert result == {'path': str(destination.resolve()), 'file_count': 1, 'size_bytes': len(image)}
    assert (destination / filename).read_bytes() == image
    assert list(destination.iterdir()) == [destination / filename]
    if os.name != 'nt':
        assert stat.S_IMODE(destination.stat().st_mode) == 0o700
        assert stat.S_IMODE((destination / filename).stat().st_mode) == 0o600


def test_backup_archive_restores_with_recorded_digest(tmp_path):
    source = tmp_path / 'media-source'
    source.mkdir()
    filename = 'f' * 32 + '.webp'
    image = b'RIFFxxxxWEBPverified-image'
    (source / filename).write_bytes(image)
    backup = create_backup(
        source, tmp_path / 'private-backups', age_recipient=AGE_RECIPIENT,
        runner=fake_age_runner, executable_lookup=lambda name: name,
    )
    identity = tmp_path / 'backup-identity.txt'
    identity.write_text('AGE-SECRET-KEY-TEST-ONLY')
    destination = tmp_path / 'staging' / 'restored-media'

    result = restore_backup(
        backup['path'], destination, expected_sha256=backup['sha256'], identity_file=identity,
        runner=fake_age_runner, executable_lookup=lambda name: name,
    )

    assert result['file_count'] == 1
    assert (destination / filename).read_bytes() == image


def test_restore_decrypts_only_after_ciphertext_digest_verification(tmp_path, monkeypatch):
    plaintext_archive = tmp_path / 'media.tar.gz'
    filename = '9' * 32 + '.png'
    image = b'\x89PNG\r\n\x1a\nverified-image'
    build_archive(plaintext_archive, [(filename, image)])
    encrypted_archive = tmp_path / 'media.tar.gz.age'
    encrypted_archive.write_bytes(b'age-ciphertext:' + plaintext_archive.read_bytes())
    identity = tmp_path / 'backup-identity.txt'
    identity.write_text('AGE-SECRET-KEY-TEST-ONLY')
    temporary_directory = tmp_path / 'private-decrypt-temp'
    temporary_directory.mkdir()
    calls = []
    monkeypatch.setenv('DATABASE_URL', 'postgresql://backup-secret')
    monkeypatch.setenv('PGPASSWORD', 'database-password')
    monkeypatch.setenv('BACKUP_AGE_RECIPIENT', AGE_RECIPIENT)

    def runner(args, **kwargs):
        calls.append((args, kwargs))
        ciphertext = kwargs['stdin'].read()
        kwargs['stdout'].write(ciphertext.removeprefix(b'age-ciphertext:'))
        return SimpleNamespace(returncode=0, stderr=b'')

    destination = tmp_path / 'staging' / 'restored-media'
    result = restore_backup(
        encrypted_archive, destination, expected_sha256=archive_digest(encrypted_archive),
        identity_file=identity, temporary_directory=temporary_directory,
        runner=runner, executable_lookup=lambda name: name,
    )

    assert result['file_count'] == 1
    assert (destination / filename).read_bytes() == image
    assert calls[0][0] == ['age', '--decrypt', '--identity', str(identity)]
    assert 'DATABASE_URL' not in calls[0][1]['env']
    assert 'PGPASSWORD' not in calls[0][1]['env']
    assert 'BACKUP_AGE_RECIPIENT' not in calls[0][1]['env']
    assert not list(temporary_directory.iterdir())


def test_restore_rejects_encrypted_digest_mismatch_without_decrypting(tmp_path):
    encrypted_archive = tmp_path / 'media.tar.gz.age'
    encrypted_archive.write_bytes(b'not decrypted')
    identity = tmp_path / 'backup-identity.txt'
    identity.write_text('AGE-SECRET-KEY-TEST-ONLY')
    destination = tmp_path / 'restored-media'

    with pytest.raises(ValueError, match='SHA-256'):
        restore_backup(
            encrypted_archive, destination, expected_sha256='0' * 64,
            identity_file=identity, executable_lookup=lambda name: name,
        )

    assert not destination.exists()


def test_restore_requires_identity_and_cleans_up_after_decryption_failure(tmp_path):
    encrypted_archive = tmp_path / 'media.tar.gz.age'
    encrypted_archive.write_bytes(b'age-ciphertext')
    identity = tmp_path / 'backup-identity.txt'
    identity.write_text('AGE-SECRET-KEY-TEST-ONLY')
    destination = tmp_path / 'restored-media'

    with pytest.raises(ValueError, match='identity file is required'):
        restore_backup(
            encrypted_archive, destination, expected_sha256=archive_digest(encrypted_archive),
            executable_lookup=lambda name: name,
        )

    def failed_decrypt(args, **kwargs):
        kwargs['stdout'].write(b'partial plaintext')
        return SimpleNamespace(returncode=1, stderr=b'private decryption detail')

    with pytest.raises(RuntimeError, match='age could not decrypt'):
        restore_backup(
            encrypted_archive, destination, expected_sha256=archive_digest(encrypted_archive),
            identity_file=identity, runner=failed_decrypt, executable_lookup=lambda name: name,
        )

    assert not destination.exists()
    assert not list(tmp_path.glob('.itclub-media-restore-*.partial'))


def test_restore_rejects_wrong_archive_digest_before_creating_destination(tmp_path):
    archive_path = tmp_path / 'media.tar.gz'
    build_archive(archive_path, [])
    destination = tmp_path / 'restored-media'

    with pytest.raises(ValueError, match='SHA-256'):
        restore_backup(archive_path, destination, expected_sha256='0' * 64)

    assert not destination.exists()


def test_restore_never_overwrites_existing_destination(tmp_path):
    archive_path = tmp_path / 'media.tar.gz'
    build_archive(archive_path, [])
    destination = tmp_path / 'existing-media'
    destination.mkdir()
    sentinel = destination / 'keep.txt'
    sentinel.write_text('leave unchanged')

    with pytest.raises(ValueError, match='must not already exist'):
        restore_backup(archive_path, destination, expected_sha256=archive_digest(archive_path))

    assert sentinel.read_text() == 'leave unchanged'
    assert list(destination.iterdir()) == [sentinel]


def test_restore_rejects_invalid_image_signature_and_cleans_partial_output(tmp_path):
    archive_path = tmp_path / 'media.tar.gz'
    filename = 'b' * 32 + '.png'
    build_archive(archive_path, [(filename, b'<html>not a png</html>')])
    destination = tmp_path / 'restored-media'

    with pytest.raises(ValueError, match='signature'):
        restore_backup(archive_path, destination, expected_sha256=archive_digest(archive_path))

    assert not destination.exists()


def test_restore_rejects_archive_path_traversal_and_cleans_partial_output(tmp_path):
    archive_path = tmp_path / 'media.tar.gz'
    filename = 'c' * 32 + '.png'
    image = b'\x89PNG\r\n\x1a\nvalid'
    build_archive(archive_path, [(filename, image)], extra_members=[
        (tarfile.TarInfo('../outside'), io.BytesIO(b'not allowed')),
    ])
    destination = tmp_path / 'restored-media'

    with pytest.raises(ValueError, match='unexpected'):
        restore_backup(archive_path, destination, expected_sha256=archive_digest(archive_path))

    assert not destination.exists()
    assert not (tmp_path / 'outside').exists()


def test_restore_rejects_manifest_digest_mismatch_and_cleans_partial_output(tmp_path):
    archive_path = tmp_path / 'media.tar.gz'
    filename = 'd' * 32 + '.png'
    image = b'\x89PNG\r\n\x1a\nvalid'
    build_archive(archive_path, [(filename, image)], manifest_files=[
        {'name': filename, 'size_bytes': len(image), 'sha256': '0' * 64},
    ])
    destination = tmp_path / 'restored-media'

    with pytest.raises(ValueError, match='manifest'):
        restore_backup(archive_path, destination, expected_sha256=archive_digest(archive_path))

    assert not destination.exists()


def test_restore_rejects_duplicate_archive_members(tmp_path):
    archive_path = tmp_path / 'media.tar.gz'
    filename = 'e' * 32 + '.png'
    image = b'\x89PNG\r\n\x1a\nvalid'
    build_archive(archive_path, [(filename, image), (filename, image)])
    destination = tmp_path / 'restored-media'

    with pytest.raises(ValueError, match='duplicate'):
        restore_backup(archive_path, destination, expected_sha256=archive_digest(archive_path))

    assert not destination.exists()


def test_restore_cli_requires_operator_supplied_archive_digest():
    from scripts.restore_media import main

    with pytest.raises(SystemExit) as error:
        main(['--archive', 'backup.tar.gz', '--destination', 'restore'])

    assert error.value.code == 2