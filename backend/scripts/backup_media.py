"""Create and verify a private archive of application-managed media uploads."""

import argparse
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from scripts.backup_utils import publish_new_file


MAX_MEDIA_FILE_BYTES = 5 * 1024 * 1024
MAX_MEDIA_FILES = 10_000
MAX_MEDIA_TOTAL_BYTES = 1024 * 1024 * 1024
MEDIA_FILENAME = re.compile(r'[0-9a-f]{32}\.(?:png|jpg|webp)\Z')
AGE_RECIPIENT = re.compile(r'age1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{58}\Z')
MANIFEST_NAME = 'itclub-media-manifest.json'


def media_signature_matches(name, content):
    extension = name.rsplit('.', 1)[1]
    if extension == 'png':
        return content.startswith(b'\x89PNG\r\n\x1a\n')
    if extension == 'jpg':
        return content.startswith(b'\xff\xd8\xff')
    return content.startswith(b'RIFF') and content[8:12] == b'WEBP'


def _is_within(path, parent):
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _media_entries(media_directory):
    entries = []
    total_size = 0
    try:
        with os.scandir(media_directory) as directory_entries:
            for entry in directory_entries:
                if not MEDIA_FILENAME.fullmatch(entry.name):
                    raise ValueError('The media directory contains an unmanaged entry.')
                if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                    raise ValueError('Media backup accepts regular files only; symlinks and directories are rejected.')
                file_stat = entry.stat(follow_symlinks=False)
                if not stat.S_ISREG(file_stat.st_mode):
                    raise ValueError('Media backup accepts regular files only.')
                if file_stat.st_size > MAX_MEDIA_FILE_BYTES:
                    raise ValueError(f'Media file exceeds the {MAX_MEDIA_FILE_BYTES}-byte size limit.')
                if len(entries) >= MAX_MEDIA_FILES:
                    raise ValueError(f'Media directory exceeds the {MAX_MEDIA_FILES}-file limit.')
                total_size += file_stat.st_size
                if total_size > MAX_MEDIA_TOTAL_BYTES:
                    raise ValueError(f'Media directory exceeds the {MAX_MEDIA_TOTAL_BYTES}-byte total size limit.')
                entries.append((entry.name, file_stat))
    except OSError as error:
        raise RuntimeError('Could not inspect the configured media directory.') from error
    return sorted(entries, key=lambda item: item[0])


def _read_media_file(media_directory, name, expected_stat):
    path = media_directory / name
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    try:
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, 'rb') as media_file:
            opened_stat = os.fstat(media_file.fileno())
            identity = (opened_stat.st_dev, opened_stat.st_ino)
            expected_identity = (expected_stat.st_dev, expected_stat.st_ino)
            if not stat.S_ISREG(opened_stat.st_mode):
                raise ValueError('Media directory changed while the backup was being created.')
            if expected_stat.st_ino:
                if identity != expected_identity:
                    raise ValueError('Media directory changed while the backup was being created.')
                if (opened_stat.st_size, opened_stat.st_mtime_ns, opened_stat.st_ctime_ns) != (
                        expected_stat.st_size, expected_stat.st_mtime_ns, expected_stat.st_ctime_ns):
                    raise ValueError('Media file changed while the backup was being created.')
            if opened_stat.st_size > MAX_MEDIA_FILE_BYTES:
                raise ValueError(f'Media file exceeds the {MAX_MEDIA_FILE_BYTES}-byte size limit.')
            content = media_file.read(MAX_MEDIA_FILE_BYTES + 1)
            if len(content) != opened_stat.st_size or media_file.read(1):
                raise ValueError('Media file changed while the backup was being created.')
            final_stat = os.fstat(media_file.fileno())
            stable_fields = ('st_size', 'st_mtime_ns', 'st_ctime_ns')
            if any(getattr(opened_stat, field) != getattr(final_stat, field) for field in stable_fields):
                raise ValueError('Media file changed while the backup was being created.')
            if not media_signature_matches(name, content):
                raise ValueError('Media file content does not match its image extension.')
            return content
    except OSError as error:
        raise RuntimeError('Could not read a media file safely.') from error


def _archive_member(name, content, created_at):
    member = tarfile.TarInfo(name)
    member.size = len(content)
    member.mode = 0o600
    member.mtime = int(created_at.timestamp())
    member.uid = 0
    member.gid = 0
    member.uname = ''
    member.gname = ''
    return member


def _verify_archive(archive_path):
    try:
        with tarfile.open(archive_path, mode='r:gz') as archive:
            members = archive.getmembers()
            names = [member.name for member in members]
            if len(names) != len(set(names)) or MANIFEST_NAME not in names:
                raise ValueError('The generated media archive has invalid or duplicate entries.')
            manifest_member = archive.getmember(MANIFEST_NAME)
            if not manifest_member.isfile() or manifest_member.size > 2 * 1024 * 1024:
                raise ValueError('The generated media archive has an invalid manifest.')
            manifest_stream = archive.extractfile(manifest_member)
            manifest = json.load(manifest_stream)
            if (not isinstance(manifest, dict) or manifest.get('format_version') != 1
                    or not isinstance(manifest.get('created_at'), str)
                    or not isinstance(manifest.get('files'), list)):
                raise ValueError('The generated media archive has an invalid manifest.')

            expected_files = manifest['files']
            if len(expected_files) != len(members) - 1:
                raise ValueError('The generated media archive does not match its manifest.')
            for record in expected_files:
                if not isinstance(record, dict) or set(record) != {'name', 'size_bytes', 'sha256'}:
                    raise ValueError('The generated media archive has an invalid file record.')
                name = record['name']
                if not isinstance(name, str) or not MEDIA_FILENAME.fullmatch(name):
                    raise ValueError('The generated media archive has an unsafe file name.')
                member_name = f'media/{name}'
                if member_name not in names:
                    raise ValueError('The generated media archive is missing a media file.')
                member = archive.getmember(member_name)
                if not member.isfile() or member.size != record['size_bytes'] or member.size > MAX_MEDIA_FILE_BYTES:
                    raise ValueError('The generated media archive has an invalid media file.')
                stream = archive.extractfile(member)
                digest = hashlib.sha256()
                size = 0
                while True:
                    chunk = stream.read(64 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    digest.update(chunk)
                if size != record['size_bytes'] or digest.hexdigest() != record['sha256']:
                    raise ValueError('Media archive content does not match its manifest checksum.')
            if set(names) != {MANIFEST_NAME, *(f"media/{record['name']}" for record in expected_files)}:
                raise ValueError('The generated media archive contains unexpected entries.')
    except (OSError, tarfile.TarError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise RuntimeError('Could not verify the generated media archive.') from error


def _age_environment():
    environment = dict(os.environ)
    for key in tuple(environment):
        if (key.startswith('PG') or key in {
                'DATABASE_URL', 'APP_SECRET', 'ADMIN_PASSWORD', 'REDIS_URL',
                'BACKUP_AGE_RECIPIENT', 'AGE_PASSPHRASE',
        }):
            environment.pop(key, None)
    return environment


def create_backup(media_directory, output_dir, *, age_recipient=None, runner=None, executable_lookup=None, created_at=None):
    """Archive and verify application uploads, encrypt them for age, then publish atomically."""
    if not isinstance(age_recipient, str) or not AGE_RECIPIENT.fullmatch(age_recipient):
        raise ValueError('BACKUP_AGE_RECIPIENT must be a valid age public recipient.')
    runner = runner or subprocess.run
    executable_lookup = executable_lookup or shutil.which
    age = executable_lookup('age')
    if not age:
        raise RuntimeError('The age encryption utility must be installed and available on PATH.')

    try:
        source = Path(media_directory).expanduser().resolve(strict=True)
    except OSError as error:
        raise ValueError('MEDIA_DIR must be an existing directory.') from error
    if not source.is_dir():
        raise ValueError('MEDIA_DIR must be an existing directory.')

    destination_dir = Path(output_dir).expanduser().resolve()
    if _is_within(destination_dir, source):
        raise ValueError('The backup destination must be outside the media directory.')
    entries = _media_entries(source)

    try:
        destination_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
        destination_dir_created = True
    except FileExistsError:
        destination_dir_created = False
        if not destination_dir.is_dir():
            raise ValueError('The backup output path must be a directory.')

    timestamp = (created_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    timestamp_text = timestamp.strftime('%Y-%m-%dT%H:%M:%SZ')
    manifest_files = []
    try:
        descriptor, temporary_name = tempfile.mkstemp(prefix='.itclub-media-', suffix='.partial', dir=destination_dir)
    except BaseException:
        if destination_dir_created:
            try:
                destination_dir.rmdir()
            except OSError:
                pass
        raise
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    encrypted_path = None
    backup_completed = False
    try:
        os.chmod(temporary_path, 0o600)
        encrypted_descriptor, encrypted_name = tempfile.mkstemp(
            prefix='.itclub-media-encrypted-', suffix='.partial', dir=destination_dir,
        )
        os.close(encrypted_descriptor)
        encrypted_path = Path(encrypted_name)
        os.chmod(encrypted_path, 0o600)
        with tarfile.open(temporary_path, mode='w:gz', compresslevel=6) as archive:
            for name, file_stat in entries:
                content = _read_media_file(source, name, file_stat)
                digest = hashlib.sha256(content).hexdigest()
                manifest_files.append({'name': name, 'size_bytes': len(content), 'sha256': digest})
                archive.addfile(_archive_member(f'media/{name}', content, timestamp), io.BytesIO(content))

            manifest = {
                'created_at': timestamp_text,
                'files': manifest_files,
                'format_version': 1,
            }
            manifest_bytes = (json.dumps(manifest, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')
            archive.addfile(_archive_member(MANIFEST_NAME, manifest_bytes, timestamp), io.BytesIO(manifest_bytes))

        _verify_archive(temporary_path)
        encrypt_result = runner(
            [age, '--encrypt', '--recipient', age_recipient, '--output', str(encrypted_path), str(temporary_path)],
            env=_age_environment(),
            capture_output=True,
            text=True,
            check=False,
        )
        if encrypt_result.returncode != 0:
            raise RuntimeError(f'age could not encrypt the media backup (exit status {encrypt_result.returncode}).')
        if not encrypted_path.is_file() or encrypted_path.stat().st_size == 0:
            raise RuntimeError('age did not produce a non-empty encrypted media backup.')

        archive_name = f'itclub-media-{timestamp.strftime("%Y%m%dT%H%M%SZ")}-{secrets.token_hex(8)}.tar.gz.age'
        destination = destination_dir / archive_name
        if destination.exists():
            raise RuntimeError('A backup with the generated name already exists; retry the operation.')
        publish_new_file(encrypted_path, destination)
        digest = hashlib.sha256()
        with destination.open('rb') as archive_file:
            for chunk in iter(lambda: archive_file.read(1024 * 1024), b''):
                digest.update(chunk)
        result = {
            'path': str(destination),
            'size_bytes': destination.stat().st_size,
            'sha256': digest.hexdigest(),
            'file_count': len(entries),
        }
        backup_completed = True
        return result
    finally:
        temporary_path.unlink(missing_ok=True)
        if encrypted_path is not None:
            encrypted_path.unlink(missing_ok=True)
        if destination_dir_created and not backup_completed:
            try:
                destination_dir.rmdir()
            except OSError:
                pass


def main(argv=None):
    parser = argparse.ArgumentParser(description='Create, verify, and age-encrypt an archive of application-managed media uploads.')
    parser.add_argument('--media-dir', help='media upload directory; defaults to MEDIA_DIR when set')
    parser.add_argument('--output-dir', required=True, help='private directory outside MEDIA_DIR for the archive')
    args = parser.parse_args(argv)
    media_directory = args.media_dir or os.environ.get('MEDIA_DIR', '').strip()
    if not media_directory:
        parser.error('Specify --media-dir or set MEDIA_DIR to the API upload directory.')
    age_recipient = os.environ.get('BACKUP_AGE_RECIPIENT', '').strip()
    if not age_recipient:
        parser.error('BACKUP_AGE_RECIPIENT must contain the age public recipient.')
    try:
        result = create_backup(media_directory, args.output_dir, age_recipient=age_recipient)
    except (OSError, RuntimeError, ValueError) as error:
        print(f'Media backup failed: {error}', file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())