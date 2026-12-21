#!/usr/bin/python3
"""Validate a Kuma v1 archive in an empty scratch directory."""
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath


def unpack(archive, destination):
    seen = set()
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle:
            path = PurePosixPath(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or path in seen
                or not (member.isfile() or member.isdir())
                or not (
                    path.as_posix() in {"kuma.sql", "image-id", "SHA256SUMS"}
                    or path.parts[:1] == ("assets",)
                )
                or path.parts[:2] in {("assets", "mariadb"), ("assets", "run")}
            ):
                raise ValueError("Unexpected archive member")
            seen.add(path)
            bundle.extract(member, destination, filter="data")

    required = {
        Path("kuma.sql"),
        Path("image-id"),
        Path("assets/db-config.json"),
    }
    files = {
        path.relative_to(destination)
        for path in destination.rglob("*")
        if path.is_file()
    } - {Path("SHA256SUMS")}
    if not required <= files:
        raise ValueError("Missing required archive files")

    # sha256sum escapes filenames containing newlines or backslashes. Generate
    # the manifest with the same tool as the backup and compare it byte for byte.
    manifest = subprocess.check_output(
        ["sha256sum", "--", *sorted(files, key=lambda file: bytes(file))],
        cwd=destination,
    )
    if manifest != (destination / "SHA256SUMS").read_bytes():
        raise ValueError("Archive checksums differ")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}\n", (destination / "image-id").read_text()):
        raise ValueError("Invalid image identifier")
    config = json.loads((destination / "assets/db-config.json").read_text())
    if config.get("type") != "embedded-mariadb":
        raise ValueError("Only embedded MariaDB archives are supported")
    if (destination / "kuma.sql").stat().st_size == 0:
        raise ValueError("Empty SQL dump")


if __name__ == "__main__":
    try:
        unpack(sys.argv[1], Path(sys.argv[2]))
    except (OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError):
        sys.exit(
            "Invalid Kuma v1 archive. For legacy archives, recover offline "
            "using the Uptime Kuma role instructions."
        )
