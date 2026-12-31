#!/usr/bin/env python3
"""Remove only the known files from one private product-planning run."""

import os
import re
import stat
import sys
from collections.abc import Sequence
from contextlib import suppress

RUN_DIR = re.compile(r"/tmp/product-planning\.[a-zA-Z0-9]{10}")
FILES = ("source.md", "latest.md", "home.md", "message.txt")


def main(args: Sequence[str]) -> int:
    if len(args) != 1 or not RUN_DIR.fullmatch(args[0]):
        print("ERROR: expected one product-planning run directory", file=sys.stderr)
        return 1

    path = args[0]
    try:
        # Pin the directory we checked. unlink never follows file symlinks.
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(fd)
            if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise PermissionError(
                    "expected a private directory owned by the caller"
                )
            for name in FILES:
                with suppress(FileNotFoundError):
                    os.unlink(name, dir_fd=fd)
            os.rmdir(path)  # Fails closed if anything unexpected remains.
        finally:
            os.close(fd)
    except OSError as error:
        print(f"ERROR: planning cleanup failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
