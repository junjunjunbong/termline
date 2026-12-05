"""Replace a file on its own filesystem, preserving normal shared-file permissions."""

import os
import stat
from contextlib import contextmanager
from uuid import uuid4


@contextmanager
def atomic_open(path, mode="wb", **options):
    staged = path.with_name("." + uuid4().hex + ".tmp")
    # O_EXCL gives us a fresh file. The kernel applies the process umask on creation.
    fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        with os.fdopen(fd, mode, **options) as stream:
            try:
                existing_mode = stat.S_IMODE(path.stat().st_mode)
            except FileNotFoundError:
                pass
            else:
                os.fchmod(stream.fileno(), existing_mode)
            yield stream
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def restore_file(path, contents):
    if contents is None:
        path.unlink(missing_ok=True)
    else:
        with atomic_open(path) as stream:
            stream.write(contents)
