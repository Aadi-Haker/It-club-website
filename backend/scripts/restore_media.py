"""Verify a media archive and restore it into a new private staging directory."""

import argparse
import hashlib
import hmac
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zlib
from pathlib import Path

from scripts.backup_media import (
    MANIFEST_NAME,
    MAX_MEDIA_FILE_BYTES,
    MAX_MEDIA_FILES,
    MAX_MEDIA_TOTAL_BYTES,
    MEDIA_FILENAME,
    media_signature_matches,
)


MAX_MANIFEST_BYTES = 2 * 1024 * 1024
MAX_ARCHIVE_BYTES = MAX_MEDIA_TOTAL_BYTES + 16 * 1024 * 1024
MAX_ENCRYPTED_ARCHIVE_BYTES = MAX_ARCHIVE_BYTES + 64 * 1024
SHA256_PATTERN = re.compile(r'[0-9a-f]{64}\Z')


def _hash_stream(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(chunk)
    return digest.hexdigest()


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('The media archive manifest contains duplicate keys.')
        result[key] = value
    return result


def _manifest_records(content):
    try:
        manifest = json.loads(content.decode('utf-8'), object_pairs_hook=_reject_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError('The media archive manifest is not valid UTF-8 JSON.') from error
    if (not isinstance(manifest, dict)
            or set(manifest) != {'created_at', 'files', 'format_version'}
            or type(manifest.get('format_version')) is not int
            or manifest['format_version'] != 1
            or not isinstance(manifest.get('created_at'), str)
            or not isinstance(manifest.get('files'), list)):
        raise ValueError('The media archive manifest has an unsupported format.')
    if len(manifest['files']) > MAX_MEDIA_FILES:
        raise ValueError('The media archive manifest exceeds the file-count limit.')

    records = {}
    total_size = 0
    for record in manifest['files']:
        if not isinstance(record, dict) or set(record) != {'name', 'size_bytes', 'sha256'}:
            raise ValueError('The media archive manifest contains an invalid file record.')
        name = record['name']
        size = record['size_bytes']
        digest = record['sha256']
        if (not isinstance(name, str) or not MEDIA_FILENAME.fullmatch(name)
                or type(size) is not int or size < 0 or size > MAX_MEDIA_FILE_BYTES
                or not isinstance(digest, str) or not SHA256_PATTERN.fullmatch(digest)
                or name in records):
            raise ValueError('The media archive manifest contains an invalid or duplicate file record.')
        total_size += size
        if total_size > MAX_MEDIA_TOTAL_BYTES:
            raise ValueError('The media archive exceeds the total restored-size limit.')
        records[name] = {'name': name, 'size_bytes': size, 'sha256': digest}
    return records


def _new_output_directory(destination):
    requested = Path(destination).expanduser().absolute()
    if requested.exists() or requested.is_symlink():
        raise ValueError('The restore destination must not already exist.')
    if not requested.name or requested.name in {'.', '..'}:
        raise ValueError('The restore destination must be a new directory path.')
    resolved = requested.parent.resolve() / requested.name
    if resolved.exists() or resolved.is_symlink():
        raise ValueError('The restore destination must not already exist.')
    resolved.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        resolved.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError as error:
        raise ValueError('The restore destination must not already exist.') from error
    return resolved


def _age_environment():
    environment = dict(os.environ)
    for key in tuple(environment):
        if (key.startswith('PG') or key in {
                'DATABASE_URL', 'APP_SECRET', 'ADMIN_PASSWORD', 'REDIS_URL',
                'BACKUP_AGE_RECIPIENT', 'AGE_PASSPHRASE',
        }):
            environment.pop(key, None)
    return environment


def _verify_source_snapshot(source_file, expected_sha256, opened_stat):
    source_file.seek(0)
    if not hmac.compare_digest(_hash_stream(source_file), expected_sha256):
        raise ValueError('The media archive changed while it was being restored.')
    final_stat = os.fstat(source_file.fileno())
    if (final_stat.st_size, final_stat.st_mtime_ns, final_stat.st_ctime_ns) != (
            opened_stat.st_size, opened_stat.st_mtime_ns, opened_stat.st_ctime_ns):
        raise ValueError('The media archive changed while it was being restored.')


def _restore_verified_archive(archive_file, destination_directory, source_file, expected_sha256, source_stat):
    destination = _new_output_directory(destination_directory)
    created_files = []
    try:
        archive_file.seek(0)
        try:
            with tarfile.open(fileobj=archive_file, mode='r|gz') as archive:
                total_size, file_count = _restore_members(archive, destination, created_files)
        except (tarfile.TarError, EOFError, zlib.error) as error:
            raise ValueError('The media archive is invalid or truncated.') from error

        _verify_source_snapshot(source_file, expected_sha256, source_stat)
        return {'path': str(destination), 'file_count': file_count, 'size_bytes': total_size}
    except BaseException:
        for path in created_files:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            destination.rmdir()
        except OSError:
            pass
        raise


def _read_manifest_member(archive, member):
    if (not member.isfile() or member.size < 0 or member.size > MAX_MANIFEST_BYTES
            or member.pax_headers or getattr(member, 'sparse', None)):
        raise ValueError('The media archive manifest member is invalid.')
    stream = archive.extractfile(member)
    if stream is None:
        raise ValueError('The media archive manifest cannot be read.')
    content = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(content) != member.size or len(content) > MAX_MANIFEST_BYTES:
        raise ValueError('The media archive manifest is truncated or oversized.')
    return _manifest_records(content)


def _restore_members(archive, destination, created_files):
    names = set()
    actual_records = {}
    total_size = 0
    manifest_records = None
    manifest_seen = False
    for member in archive:
        if len(names) >= MAX_MEDIA_FILES + 1:
            raise ValueError('The media archive exceeds the member-count limit.')
        if member.name in names:
            raise ValueError('The media archive contains duplicate members.')
        names.add(member.name)
        if manifest_seen:
            raise ValueError('The manifest must be the final archive member.')
        if member.name == MANIFEST_NAME:
            manifest_records = _read_manifest_member(archive, member)
            manifest_seen = True
            continue
        if (not member.name.startswith('media/')
                or not MEDIA_FILENAME.fullmatch(member.name[6:])
                or not member.isfile()
                or member.pax_headers
                or getattr(member, 'sparse', None)):
            raise ValueError('The media archive contains an unexpected or unsafe member.')
        filename = member.name[6:]
        if filename in actual_records:
            raise ValueError('The media archive contains duplicate media files.')
        if member.size < 0 or member.size > MAX_MEDIA_FILE_BYTES:
            raise ValueError('A media archive file exceeds the per-file size limit.')
        if len(actual_records) >= MAX_MEDIA_FILES:
            raise ValueError('The media archive exceeds the file-count limit.')
        total_size += member.size
        if total_size > MAX_MEDIA_TOTAL_BYTES:
            raise ValueError('The media archive exceeds the total restored-size limit.')
        stream = archive.extractfile(member)
        if stream is None:
            raise ValueError('A media archive file cannot be read.')

        output_path = destination / filename
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
        try:
            descriptor = os.open(output_path, flags, 0o600)
        except OSError as error:
            raise ValueError('Could not safely create a restored media file.') from error
        created_files.append(output_path)
        digest = hashlib.sha256()
        remaining = member.size
        prefix = bytearray()
        with os.fdopen(descriptor, 'wb') as output:
            while remaining:
                chunk = stream.read(min(64 * 1024, remaining))
                if not chunk:
                    raise ValueError('A media archive file is truncated.')
                if len(prefix) < 12:
                    prefix.extend(chunk[:12 - len(prefix)])
                output.write(chunk)
                digest.update(chunk)
                remaining -= len(chunk)
            output.flush()
            os.fsync(output.fileno())
        if not media_signature_matches(filename, bytes(prefix)):
            raise ValueError('A media archive file does not match its image signature.')
        actual_records[filename] = {
            'name': filename,
            'size_bytes': member.size,
            'sha256': digest.hexdigest(),
        }

    if manifest_records is None:
        raise ValueError('The media archive is missing its manifest.')
    if actual_records != manifest_records:
        raise ValueError('Restored media content does not match the archive manifest.')
    return total_size, len(actual_records)


def restore_backup(archive_path, destination_directory, *, expected_sha256, identity_file=None,
                   temporary_directory=None, runner=None, executable_lookup=None):
    """Restore a verified media archive; decrypt age archives only after digest validation."""
    if not isinstance(expected_sha256, str) or not SHA256_PATTERN.fullmatch(expected_sha256):
        raise ValueError('Supply the expected archive SHA-256 as 64 lowercase hexadecimal characters.')
    try:
        source = Path(archive_path).expanduser().resolve(strict=True)
        source_stat = source.stat()
    except OSError as error:
        raise ValueError('The media archive must be an existing regular file.') from error
    encrypted = source.suffix.lower() == '.age'
    size_limit = MAX_ENCRYPTED_ARCHIVE_BYTES if encrypted else MAX_ARCHIVE_BYTES
    if not stat.S_ISREG(source_stat.st_mode):
        raise ValueError('The media archive must be an existing regular file.')
    if source_stat.st_size > size_limit:
        raise ValueError('The media archive exceeds the compressed archive size limit.')
    if temporary_directory is None:
        temporary_parent = source.parent
    else:
        try:
            temporary_parent = Path(temporary_directory).expanduser().resolve(strict=True)
            if not temporary_parent.is_dir():
                raise ValueError('The decrypted archive temporary directory must already exist.')
        except OSError as error:
            raise ValueError('The decrypted archive temporary directory must already exist.') from error

    age = None
    resolved_identity = None
    if encrypted:
        if not identity_file:
            raise ValueError('An age identity file is required to restore an encrypted media archive.')
        try:
            resolved_identity = Path(identity_file).expanduser().resolve(strict=True)
            if not stat.S_ISREG(resolved_identity.stat().st_mode):
                raise ValueError('The age identity must be an existing regular file.')
        except OSError as error:
            raise ValueError('The age identity must be an existing regular file.') from error
        executable_lookup = executable_lookup or shutil.which
        age = executable_lookup('age')
        if not age:
            raise RuntimeError('The age decryption utility must be installed and available on PATH.')
        runner = runner or subprocess.run

    try:
        archive_file = source.open('rb')
    except OSError as error:
        raise RuntimeError('Could not read the media archive.') from error
    temporary_path = None
    with archive_file:
        opened_stat = os.fstat(archive_file.fileno())
        if not stat.S_ISREG(opened_stat.st_mode) or opened_stat.st_size > size_limit:
            raise ValueError('The media archive must be an existing regular file within the size limit.')
        if (source_stat.st_ino and
                (opened_stat.st_dev, opened_stat.st_ino) != (source_stat.st_dev, source_stat.st_ino)):
            raise ValueError('The media archive changed before verification.')
        actual_sha256 = _hash_stream(archive_file)
        if not hmac.compare_digest(actual_sha256, expected_sha256):
            raise ValueError('The supplied archive SHA-256 does not match the media archive.')

        try:
            if not encrypted:
                return _restore_verified_archive(
                    archive_file, destination_directory, archive_file, expected_sha256, opened_stat,
                )

            descriptor, temporary_name = tempfile.mkstemp(
                prefix='.itclub-media-restore-', suffix='.partial', dir=temporary_parent,
            )
            temporary_path = Path(temporary_name)
            os.chmod(temporary_path, 0o600)
            archive_file.seek(0)
            with os.fdopen(descriptor, 'w+b') as plaintext_file:
                decrypt_result = runner(
                    [age, '--decrypt', '--identity', str(resolved_identity)],
                    stdin=archive_file,
                    stdout=plaintext_file,
                    stderr=subprocess.PIPE,
                    env=_age_environment(),
                    check=False,
                )
                plaintext_file.flush()
                os.fsync(plaintext_file.fileno())
                if decrypt_result.returncode != 0:
                    raise RuntimeError(f'age could not decrypt the media backup (exit status {decrypt_result.returncode}).')
                plaintext_stat = os.fstat(plaintext_file.fileno())
                if not stat.S_ISREG(plaintext_stat.st_mode) or plaintext_stat.st_size == 0:
                    raise RuntimeError('age did not produce a non-empty decrypted media archive.')
                if plaintext_stat.st_size > MAX_ARCHIVE_BYTES:
                    raise ValueError('The decrypted media archive exceeds the compressed archive size limit.')
                _verify_source_snapshot(archive_file, expected_sha256, opened_stat)
                plaintext_file.seek(0)
                return _restore_verified_archive(
                    plaintext_file, destination_directory, archive_file, expected_sha256, opened_stat,
                )
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Verify and restore media into a new staging directory.')
    parser.add_argument('--archive', required=True, help='path to an encrypted .tar.gz.age media backup (or legacy .tar.gz)')
    parser.add_argument('--sha256', required=True, help='expected 64-character SHA-256 reported by the backup command')
    parser.add_argument('--destination', required=True, help='new private staging directory; it must not already exist')
    parser.add_argument('--identity', help='private age identity file for decrypting an encrypted archive')
    parser.add_argument('--temporary-dir', help='existing private writable directory for temporary decrypted data')
    args = parser.parse_args(argv)
    try:
        result = restore_backup(
            args.archive, args.destination, expected_sha256=args.sha256, identity_file=args.identity,
            temporary_directory=args.temporary_dir,
        )
    except (OSError, RuntimeError, ValueError) as error:
        print(f'Media restore failed: {error}', file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())