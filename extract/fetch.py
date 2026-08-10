"""Fetch source ODTs listed in sources/manifest.toml and verify their sha256.

Usage: uv run python extract/fetch.py

Skips files already present with a matching hash. Fails loudly on any
mismatch — upstream republishes silently, and a changed hash must be a
deliberate manifest update, never a surprise at parse time.
"""

from __future__ import annotations

import hashlib
import sys
import tomllib
import urllib.request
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
    ODT_DIR.mkdir(parents=True, exist_ok=True)
    failures = []
    for key, book in books.items():
        dest = ODT_DIR / book["file"]
        if dest.exists():
            actual = sha256_of(dest)
            if actual == book["sha256"]:
                print(f"ok        {key}: {book['file']}")
                continue
            failures.append(
                f"{key}: {dest.name} exists but sha256 mismatch\n"
                f"  expected {book['sha256']}\n  actual   {actual}"
            )
            continue
        print(f"fetching  {key}: {book['url']}")
        req = urllib.request.Request(book["url"], headers={"User-Agent": "bfrpg-data-fetch"})
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = resp.read()
        actual = hashlib.sha256(data).hexdigest()
        if actual != book["sha256"]:
            failures.append(
                f"{key}: downloaded file sha256 mismatch (upstream republished?)\n"
                f"  expected {book['sha256']}\n  actual   {actual}"
            )
            continue
        dest.write_bytes(data)
        print(f"fetched   {key}: {dest.name} ({len(data)} bytes)")
    if failures:
        print("\nFETCH FAILURES:", file=sys.stderr)
        for f in failures:
            print(f, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
