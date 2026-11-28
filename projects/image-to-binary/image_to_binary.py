#!/usr/bin/env python3
"""Turn an original image file into a deterministic, one-way SHA-256 fingerprint."""

import argparse
import base64
import hashlib
import os
from pathlib import Path
import stat
import sys


def fingerprint(path: Path) -> bytes:
    """Hash file contents only, using bounded memory. Do not decode the image."""
    if not path.is_file():
        raise ValueError("input must be an existing regular file")
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("input must be a regular file")
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    if not size:
        raise ValueError("input file is empty")
    return digest.digest()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a stable, one-way SHA-256 fingerprint from an image file. "
            "Default: 256 binary digits. No image decoding or network access."
        ),
        epilog=(
            "Keep the original file: re-encoding or metadata changes alter the result. "
            "Anyone with an identical file can generate the same password."
        ),
    )
    parser.add_argument("image", type=Path, help="path to the original image file")
    parser.add_argument(
        "--format", choices=("binary", "base64"), default="binary",
        help="binary: 256 digits (default); base64: 43 URL-safe characters",
    )
    parser.add_argument(
        "-o", "--output", type=Path,
        help="save to a NEW file instead of stdout; existing files are never overwritten",
    )
    parser.add_argument("--version", action="version", version="image-to-binary 1.0.0")
    args = parser.parse_args(argv)

    try:
        digest = fingerprint(args.image)
        if args.format == "binary":
            value = "".join(f"{byte:08b}" for byte in digest)
        else:
            value = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        if args.output is None:
            print(value, flush=True)
        else:
            # Exclusive creation also prevents accidentally overwriting the input.
            # Restrict password-file access to the owner on POSIX systems.
            fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii", newline="\n") as output:
                output.write(value + "\n")
    except BrokenPipeError:
        # Avoid another failed stdout flush during interpreter shutdown.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    except (OSError, ValueError) as exc:
        parser.exit(1, f"image-to-binary: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
