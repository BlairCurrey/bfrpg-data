"""Verify the source ODTs in sources/odt/ against sources/manifest.toml.

Usage: uv run python extract/verify.py

The source documents are provided manually: download them from the official
downloads page, https://www.basicfantasy.org/downloads.html, and place them
in sources/odt/. This script confirms every manifest entry is present with
the exact expected sha256 — a mismatch means either a stray file or a new
upstream release, and a new release must be a deliberate manifest update
(with its license fields re-verified), never a surprise at parse time.
"""

from __future__ import annotations

import hashlib
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "sources" / "manifest.toml"
ODT_DIR = ROOT / "sources" / "odt"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    books = tomllib.loads(MANIFEST.read_text())["books"]
    failures = []
    for key, book in books.items():
        path = ODT_DIR / book["file"]
        if not path.exists():
            failures.append(
                f"{key}: missing {path.relative_to(ROOT)}\n"
                f"  Download it from https://www.basicfantasy.org/downloads.html\n"
                f"  and place it at sources/odt/{book['file']}"
            )
            continue
        actual = sha256_of(path)
        if actual != book["sha256"]:
            failures.append(
                f"{key}: {path.name} sha256 mismatch (newer upstream release?)\n"
                f"  expected {book['sha256']}\n  actual   {actual}"
            )
            continue
        print(f"ok  {key}: {book['file']}")
    if failures:
        print("\nSOURCE VERIFICATION FAILED:", file=sys.stderr)
        for f in failures:
            print(f, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
