"""Parse the Monster Index ODT into data/index.json — the coverage oracle.

The index document has four text:sections: introduction, a by-Hit-Dice
listing, an alphabetical listing, and the OGL text. The alphabetical listing
is the oracle: every monster the index claims exists, with book and page.

Listing paragraphs use named style ``Page Listing``: printed name, a tab,
then ``<book-code><page>`` where C = Core Rules, F = Field Guide 1,
G = Field Guide 2. Names may end in literal dot-leader periods, which are
stripped for ``name`` but preserved in ``raw``.

Usage: uv run python extract/index.py
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from odt import OdtDocument, Paragraph  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LISTING_STYLE = "Page Listing"
REF_RE = re.compile(r"^([CFG])\s*(\d+)$")


def load_manifest() -> dict:
    return tomllib.loads((ROOT / "sources" / "manifest.toml").read_text())


def find_alphabetical_section(doc: OdtDocument):
    """The alphabetical section is the one whose sub-headings are the letters
    A..Z (the by-HD section's sub-headings are '1 Hit Die' etc.)."""
    best, best_score = None, 0
    letters = {chr(c) for c in range(ord("A"), ord("Z") + 1)}
    for sec in doc.sections():
        heads = {
            b.text.strip()
            for b in doc.section_blocks(sec)
            if isinstance(b, Paragraph) and b.style != LISTING_STYLE
        }
        score = len(heads & letters)
        if score > best_score:
            best, best_score = sec, score
    if best is None or best_score < 20:
        raise ValueError("could not locate alphabetical section in monster index")
    return best


def parse_listing(par: Paragraph) -> dict | None:
    raw = par.text
    if "\t" not in raw:
        return None
    name_part, _, ref_part = raw.partition("\t")
    name = " ".join(name_part.split()).rstrip(".").strip()
    ref = ref_part.replace("\t", "").strip()
    m = REF_RE.match(ref)
    if not m or not name:
        raise ValueError(f"unparseable index listing: {raw!r}")
    return {"name": name, "code": m.group(1), "page": int(m.group(2)), "raw": raw}


def extract_index() -> dict:
    manifest = load_manifest()
    books = manifest["books"]
    code_to_key = {b["code"]: key for key, b in books.items() if b.get("code")}

    doc = OdtDocument(ROOT / "sources" / "odt" / books["monster-index"]["file"])
    section = find_alphabetical_section(doc)

    entries = []
    for block in doc.section_blocks(section):
        if not isinstance(block, Paragraph) or block.style != LISTING_STYLE:
            continue
        parsed = parse_listing(block)
        if parsed is None:
            continue
        entries.append(
            {
                "name": parsed["name"],
                "book": code_to_key[parsed["code"]],
                "page": parsed["page"],
                "raw": parsed["raw"],
            }
        )

    names = [e["name"] for e in entries]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise ValueError(f"duplicate names in index: {sorted(dupes)}")

    counts = {key: sum(1 for e in entries if e["book"] == key) for key in code_to_key.values()}
    idx = books["monster-index"]
    return {
        "meta": {
            "source": {
                "title": idx["title"],
                "release": idx["release"],
                "sha256": idx["sha256"],
                "page_numbers_valid_for": idx["page_numbers_valid_for"],
            },
            "count": len(entries),
            "count_by_book": counts,
        },
        "data": entries,
    }


def main() -> int:
    result = extract_index()
    out = ROOT / "data" / "index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}: {result['meta']['count']} entries")
    print(f"  by book: {result['meta']['count_by_book']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
