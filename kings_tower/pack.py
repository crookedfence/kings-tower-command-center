"""Build kings-tower.zip with one top-level folder.

Unzipping in a home directory must create ~/kings-tower and nothing else.
"""

from __future__ import annotations

import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

PREFIX = "kings-tower/"
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", "verify-out"}
SKIP_FILES = {".env"}


class PackError(Exception):
    """The archive would not survive `cd ~ && unzip && cd kings-tower`."""


def iter_files(root: Path):
    root = root.resolve()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.name in SKIP_FILES or path.suffix == ".pyc":
            continue
        yield path


def assert_zip(path: Path) -> None:
    """Reject an archive that would spill into the directory it is unzipped in."""
    with ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name and not name.endswith("/")]
    if not names:
        raise PackError(f"{path} is empty")
    tops = {name.split("/", 1)[0] for name in names}
    if tops != {"kings-tower"}:
        raise PackError(f"{path} must contain only the kings-tower/ folder, found {sorted(tops)}")
    if "kings-tower/install.sh" not in names:
        raise PackError(f"{path} is missing kings-tower/install.sh")
    leaked = [
        name
        for name in names
        if name.endswith("/.env")
        or "/.git/" in f"/{name}"
        or "/.venv/" in f"/{name}"
    ]
    if leaked:
        raise PackError(f"{path} contains secrets or tooling: {leaked[0]}")


def write_zip(root: Path, dest: Path) -> Path:
    root = root.resolve()
    dest = dest.resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(dest, "w", compression=ZIP_DEFLATED) as archive:
        for path in iter_files(root):
            if path.resolve() == dest:
                continue
            rel = path.relative_to(root).as_posix()
            info = ZipInfo.from_file(path, PREFIX + rel)
            with path.open("rb") as handle:
                archive.writestr(info, handle.read())
    assert_zip(dest)
    return dest


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    dest = Path(args[0] if args else "kings-tower.zip")
    root = Path(__file__).resolve().parent.parent
    try:
        write_zip(root, dest)
    except PackError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
