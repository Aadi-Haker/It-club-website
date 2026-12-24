import hashlib
import io
import json
import os
import stat
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import scripts.backup_utils as backup_utils
from scripts.backup_media import MAX_MEDIA_FILE_BYTES, create_backup, main


AGE_RECIPIENT = 'age1' + 'a' * 58


def media_file(directory, name='a' * 32 + '.png', content=b'\x89PNG\r\n\x1a\nexample-image'):
    path = directory / name
    path.write_bytes(content)
    return path, content


def _fake_age_runner(args, **kwargs):
    plaintext = Path(args[-1]).read_bytes()
    Path(args[args.index('--output') + 1]).write_bytes(b'age-ciphertext:' + plaintext)
    return SimpleNamespace(returncode=0, stderr='')


def create_encrypted_backup(media_directory, output_dir, **kwargs):
    kwargs.setdefault('age_recipient', AGE_RECIPIENT)
    kwargs.setdefault('runner', _fake_age_runner)
    kwargs.setdefault('executable_lookup', lambda name: name)
    return create_backup(media_directory, output_dir, **kwargs)


def test_backup_archives_media_with_verified_manifest_and_digest(tmp_path):
    source = tmp_path / 'media'
    source.mkdir()
    image_path, image = media_file(source)
    output = tmp_path / 'private-backups'
    timestamp = datetime(2026, 12, 24, 16, 29, tzinfo=timezone.utc)

    result = create_encrypted_backup(source, output, created_at=timestamp)

    archive_path = Path(result['path'])
    assert archive_path.parent == output.resolve()
    assert archive_path.name.startswith('itclub-media-20261224T162900Z-')
    assert archive_path.suffixes == ['.tar', '.gz', '.age']
    encrypted_bytes = archive_path.read_bytes()
    archive_bytes = encrypted_bytes.removeprefix(b'age-ciphertext:')
    assert result['size_bytes'] == len(encrypted_bytes)
    assert result['sha256'] == hashlib.sha256(encrypted_bytes).hexdigest()
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode='r:gz') as archive:
        assert archive.getnames() == ['media/' + image_path.name, 'itclub-media-manifest.json']
        assert archive.extractfile('media/' + image_path.name).read() == image
        manifest = json.load(archive.extractfile('itclub-media-manifest.json'))
    assert manifest == {
        'created_at': '2026-12-24T16:29:00Z',
        'files': [{
            'name': image_path.name,
            'size_bytes': len(image),
            'sha256': hashlib.sha256(image).hexdigest(),
        }],
        'format_version': 1,
    }
    assert not list(output.glob('*.partial'))
    if os.name != 'nt':
        assert stat.S_IMODE(archive_path.stat().st_mode) == 0o600


def test_backup_does_not_overwrite_destination_created_during_publish(tmp_path, monkeypatch):
    source = tmp_path / 'media'
    source.mkdir()
    media_file(source)
    output = tmp_path / 'private-backups'
    output.mkdir()
    planted_paths = []
    original_link = backup_utils.os.link

    def plant_collision(source_path, destination):
        destination = Path(destination)
        if destination.parent == output.resolve() and destination.name.startswith('itclub-media-') and destination.name.endswith('.tar.gz.age'):
            destination.write_bytes(b'operator-owned file')
            planted_paths.append(destination)
        return original_link(source_path, destination)

    monkeypatch.setattr(backup_utils.os, 'link', plant_collision)

    with pytest.raises(RuntimeError, match='already exists'):
        create_encrypted_backup(source, output)

    assert len(planted_paths) == 1
    assert planted_paths[0].read_bytes() == b'operator-owned file'
    assert not list(output.glob('*.partial'))


def test_backup_encrypts_verified_archive_and_reports_ciphertext_digest(tmp_path, monkeypatch):
    source = tmp_path / 'media'
    source.mkdir()
    media_file(source)
    calls = []
    monkeypatch.setenv('DATABASE_URL', 'postgresql://backup-secret')
    monkeypatch.setenv('PGPASSWORD', 'database-password')
    monkeypatch.setenv('APP_SECRET', 'application-secret')
    monkeypatch.setenv('BACKUP_AGE_RECIPIENT', AGE_RECIPIENT)

    def runner(args, **kwargs):
        calls.append((args, kwargs))
        plaintext = Path(args[-1]).read_bytes()
        Path(args[args.index('--output') + 1]).write_bytes(b'age-ciphertext:' + plaintext)
        return SimpleNamespace(returncode=0, stderr='')

    result = create_backup(
        source, tmp_path / 'private-backups', age_recipient=AGE_RECIPIENT,
        runner=runner, executable_lookup=lambda name: name,
        created_at=datetime(2026, 12, 24, 16, 29, tzinfo=timezone.utc),
    )

    archive_path = Path(result['path'])
    assert archive_path.name.startswith('itclub-media-20261224T162900Z-')
    assert archive_path.suffixes == ['.tar', '.gz', '.age']
    assert archive_path.read_bytes().startswith(b'age-ciphertext:')
    assert result['sha256'] == hashlib.sha256(archive_path.read_bytes()).hexdigest()
    assert calls[0][0][:4] == ['age', '--encrypt', '--recipient', AGE_RECIPIENT]
    assert 'DATABASE_URL' not in calls[0][1]['env']
    assert 'PGPASSWORD' not in calls[0][1]['env']
    assert 'APP_SECRET' not in calls[0][1]['env']
    assert 'BACKUP_AGE_RECIPIENT' not in calls[0][1]['env']
    assert not list(archive_path.parent.glob('*.partial'))
    assert not list(archive_path.parent.glob('.itclub-media-*.partial'))


def test_backup_requires_age_and_valid_recipient_before_creating_output(tmp_path):
    source = tmp_path / 'media'
    source.mkdir()
    media_file(source)
    output = tmp_path / 'private-backups'

    with pytest.raises(RuntimeError, match='age encryption utility must be installed'):
        create_backup(source, output, age_recipient=AGE_RECIPIENT, executable_lookup=lambda name: None)
    assert not output.exists()

    with pytest.raises(ValueError, match='valid age public recipient'):
        create_backup(source, output, age_recipient='not-a-recipient', executable_lookup=lambda name: name)
    assert not output.exists()


def test_failed_media_encryption_does_not_publish_or_leave_plaintext(tmp_path):
    source = tmp_path / 'media'
    source.mkdir()
    media_file(source)

    def runner(args, **kwargs):
        Path(args[args.index('--output') + 1]).write_bytes(b'incomplete-ciphertext')
        return SimpleNamespace(returncode=1, stderr='private failure detail')

    output = tmp_path / 'private-backups'
    with pytest.raises(RuntimeError, match='age could not encrypt'):
        create_backup(
            source, output, age_recipient=AGE_RECIPIENT, runner=runner,
            executable_lookup=lambda name: name,
        )

    assert not output.exists()


def test_backup_cli_requires_public_age_recipient(tmp_path, monkeypatch):
    source = tmp_path / 'media'
    source.mkdir()
    monkeypatch.delenv('BACKUP_AGE_RECIPIENT', raising=False)

    with pytest.raises(SystemExit) as error:
        main(['--media-dir', str(source), '--output-dir', str(tmp_path / 'private-backups')])

    assert error.value.code == 2
    assert not (tmp_path / 'private-backups').exists()


@pytest.mark.parametrize('bad_entry', ['unexpected.txt', 'nested'])
def test_backup_rejects_unmanaged_entries_without_publishing(tmp_path, bad_entry):
    source = tmp_path / 'media'
    source.mkdir()
    if bad_entry == 'nested':
        (source / bad_entry).mkdir()
    else:
        (source / bad_entry).write_text('not a managed media object')
    output = tmp_path / 'private-backups'

    with pytest.raises(ValueError):
        create_encrypted_backup(source, output)

    assert not output.exists()


def test_backup_rejects_symlink_entries_without_following_them(tmp_path):
    source = tmp_path / 'media'
    source.mkdir()
    outside = tmp_path / 'outside.png'
    outside.write_bytes(b'private external file')
    link = source / ('b' * 32 + '.png')
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip('Symlink creation is not permitted in this environment')

    with pytest.raises(ValueError):
        create_encrypted_backup(source, tmp_path / 'private-backups')


def test_backup_rejects_oversized_media_and_overlapping_output(tmp_path):
    source = tmp_path / 'media'
    source.mkdir()
    media_file(source, content=b'x' * (MAX_MEDIA_FILE_BYTES + 1))
    output = tmp_path / 'private-backups'

    with pytest.raises(ValueError, match='size limit'):
        create_encrypted_backup(source, output)
    assert not output.exists()

    (source / ('a' * 32 + '.png')).unlink()
    with pytest.raises(ValueError, match='outside the media directory'):
        create_encrypted_backup(source, source / 'backups')


def test_backup_rejects_missing_media_directory(tmp_path):
    with pytest.raises(ValueError, match='must be an existing directory'):
        create_encrypted_backup(tmp_path / 'missing-media', tmp_path / 'backups')


def test_backup_rejects_image_signature_mismatch_without_publishing(tmp_path):
    source = tmp_path / 'media'
    source.mkdir()
    media_file(source, content=b'<html>not an image</html>')
    output = tmp_path / 'private-backups'

    with pytest.raises(ValueError, match='image extension'):
        create_encrypted_backup(source, output)

    assert not output.exists()
