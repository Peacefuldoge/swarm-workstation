"""Offline install, update and packaging of the native-swarm skill (Python 3.10+)."""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

NAME = "native-swarm"
SOURCE = Path(__file__).resolve().parent / NAME
FILES = (
    "SKILL.md",
    "agents/openai.yaml",
    "assets/panel/index.html",
    "assets/panel/panel.css",
    "assets/panel/panel.js",
    "references/coordination.md",
    "references/panel.md",
    "references/verification.md",
    "scripts/swarm_data.py",
    "scripts/swarm_view.py",
)


def payload(source=SOURCE):
    """Include only known runtime files, never developer artifacts or user notes."""
    if source.is_symlink():
        raise ValueError("Refusing a linked skill directory")
    parts = {}
    for name in FILES:
        path = source / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(source.resolve()):
            raise ValueError(f"Missing or unsafe source file: {name}")
        parts[name] = path.read_bytes()
    header = parts["SKILL.md"].split(b"---", 2)
    if len(header) != 3 or b"name: native-swarm" not in header[1].splitlines():
        raise ValueError("Unexpected skill name")
    return parts


def make_zip(destination, parts):
    """Create a reproducible, ready-to-copy archive with one top-level directory."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as output:
        with zipfile.ZipFile(output, "w") as archive:
            for name, data in parts.items():
                item = zipfile.ZipInfo(f"{NAME}/{name}", date_time=(1980, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                archive.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None or any(archive.read(f"{NAME}/{n}") != b for n, b in parts.items()):
            raise OSError("Archive validation failed")


def install(home, parts, update=False):
    skills = home / "skills"
    target = skills / NAME
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise ValueError(f"Refusing to replace a link or non-directory: {target}")
    if target.exists() and not update:
        raise FileExistsError(f"{target} already exists. Use --update to back it up and replace it.")
    if target.exists():
        marker = target / "SKILL.md"
        if (not marker.is_file() or marker.is_symlink()
                or "name: native-swarm" not in marker.read_text("utf-8-sig").splitlines()):
            raise ValueError(f"Existing directory does not look like native-swarm: {target}")
    skills.mkdir(parents=True, exist_ok=True)
    backup = None
    with tempfile.TemporaryDirectory(prefix=".swarm-install-", dir=home) as temp:
        prepared = Path(temp) / NAME
        for name, data in parts.items():
            dst = prepared / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        if payload(prepared) != parts:
            raise OSError("Staged skill verification failed")
        if target.exists():
            if not update:
                raise FileExistsError(target)
            suffix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            backup = home / "backups" / f"{NAME}-{suffix}"
            backup.parent.mkdir(parents=True, exist_ok=True)
            target.rename(backup)
        try:
            prepared.rename(target)
        except OSError:
            if backup and not target.exists():
                backup.rename(target)
            raise
    return target, backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--update", action="store_true", help="back up and replace an existing installation")
    action.add_argument("--zip", metavar="FILE", type=Path, help="build a skill ZIP instead of installing")
    args = parser.parse_args()
    parts = payload()
    if args.zip:
        make_zip(args.zip, parts)
        print(f"Created {args.zip}")
        return
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    installed, backup = install(home, parts, args.update)
    if backup:
        print(f"Backup: {backup}")
    print(f"Installed: {installed}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
