"""Helpers shared by operator-run backup commands."""

import os
from pathlib import Path


def publish_new_file(source, destination):
    """Atomically publish a same-filesystem file without replacing a destination."""
    source = Path(source)
    destination = Path(destination)
    try:
        os.link(source, destination)
    except FileExistsError as error:
        raise RuntimeError('A backup with the generated name already exists; retry the operation.') from error
    source.unlink()