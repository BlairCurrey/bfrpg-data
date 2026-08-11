"""Extract monster records from the source books into data/raw/monsters/.

One JSON file per record (one record per stat-table column). All parsing is
style-driven; naming is arbitrated by the index oracle (data/index.json) so
display names follow the index's printed conventions without any hand-written
data. Records absent from the index keep composed names, a null page, and an
empty index_names — the build reports those as coverage gaps.

Usage: uv run python extract/monsters.py
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from odt import OdtDocument, Paragraph, Table  # noqa: E402
from parsers import STAT_PARSERS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "monsters"

BOOKS = {
    "core": {
        "heading_style": {"SubHeading"},
        "bounds": ("PART 6: MONSTERS", "PART 7: TREASURE"),
        "bounds_style": "MainHeading",
        "skip_headings": set(),
    },
    "fg1": {
        # some monsters ("Aranea") use plain SubHeading instead of the
        # dedicated monster-name style — accept both; non-monster SubHeadings
        # carry no stat table and drop out via the family rule
        "heading_style": {"SubHeading - Field Guide Monster Name", "SubHeading"},
        "bounds": None,
        "bounds_style": None,
        "skip_headings": {"Terms Used In This Work"},
    },
    "fg2": {
        "heading_style": {"SubHeading - Field Guide Monster Name", "SubHeading"},
        "bounds": None,
        "bounds_style": None,
        "skip_headings": {"Terms Used In This Work"},
    },
}

STAT_LABELS = set(STAT_PARSERS)


# ---------------------------------------------------------------- name utils


def norm(name: str) -> str:
    """Matching/sorting key: lowercase, asterisks dropped, punctuation → space."""
    s = name.lower().replace("*", " ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def sorted_tokens(name: str) -> str:
    return " ".join(sorted(norm(name).split()))


def slug(name: str) -> str:
    s = norm(name)
    return re.sub(r"\s+", "-", s)


def strip_and_clause(name: str) -> str:
    """'Aboleth (and Skum)' → 'Aboleth'; 'Bear, Grizzly (or Brown)' is kept."""
    return re.sub(r"\s*\(and [^)]*\)\s*", " ", name).strip()


def strip_conj_parens(name: str) -> str:
    """Drop parenthetical variant lists: '(and Skum)', '(Common and Giant)',
    '(Winter & Worg)', '(or Ferret, Giant)'."""
    return re.sub(r"\s*\((?:[^)]*(?:\band\b|\bor\b|&)[^)]*)\)\s*", " ", name).strip()


def first_part(name: str) -> str:
    """Leading name component: 'Monkey, Common & Baboon' → 'Monkey';
    'Otter (Common and Giant)' → 'Otter'."""
    return re.split(r"[,(/]", name, maxsplit=1)[0].strip()


def strip_asterisks(name: str) -> str:
    return name.replace("*", "").strip()


# ---------------------------------------------------------------- index oracle


@dataclass
class IndexEntry:
    name: str
    book: str
    page: int


class IndexOracle:
    """Matching keys over the alphabetical index. An index name produces:
    its normalized form; its sorted-token form; the same for its primary name
    with '(and X)' stripped; and 'X, A' / 'X, B' expansions of combined
    entries like 'Rat, Normal and Giant' (which map back to the one entry)."""

    def __init__(self, entries: list[IndexEntry]):
        self.entries = entries
        # key -> list of (entry, display_name_for_match)
        self.exact: dict[tuple[str, str], list[tuple[IndexEntry, str]]] = defaultdict(list)
        self.sorted: dict[tuple[str, str], list[tuple[IndexEntry, str]]] = defaultdict(list)
        self.weak: dict[tuple[str, str], list[tuple[IndexEntry, str]]] = defaultdict(list)
        for e in entries:
            self._add(e, e.name, e.name)
            primary = strip_and_clause(e.name)
            if primary != e.name:
                self._add(e, primary, primary)
            m = re.match(r"^.*\(and\s+([^)]+)\)\s*$", e.name)
            if m:
                # 'Mink (and Giant Mink)' also answers to 'Giant Mink'
                self._add(e, m.group(1), m.group(1))
            m = re.match(r"^(.*?),\s*(.+?)\s+and\s+(.+)$", e.name)
            if m:
                base, a, b = m.group(1), m.group(2), m.group(3)
                self._add(e, f"{base}, {a}", f"{base}, {a}")
                self._add(e, f"{base}, {b}", f"{base}, {b}")
            # weak tier: trailing-parenthetical-stripped key, consulted only
            # after full/primary keys failed for every candidate —
            # 'Skeletaire (Zombraire)' answers to 'Skeletaire', but 'Baboon
            # (Monkey)' must not shadow the full entry 'Monkey, Baboon'
            no_parens = re.sub(r"\s*\([^)]*\)\s*$", "", e.name).strip()
            if no_parens and no_parens != e.name and no_parens != primary:
                self.weak[(e.book, norm(no_parens))].append((e, no_parens))

    def _add(self, e: IndexEntry, key_name: str, display: str) -> None:
        self.exact[(e.book, norm(key_name))].append((e, display))
        self.sorted[(e.book, sorted_tokens(key_name))].append((e, display))

    def match(self, book: str, candidates: list[str]) -> tuple[IndexEntry, str, int] | None:
        """Returns (entry, display name, index of the winning candidate)."""
        for i, cand in enumerate(candidates):
            hits = self.exact.get((book, norm(cand)))
            if hits:
                return (*hits[0], i)
        for i, cand in enumerate(candidates):
            hits = self.sorted.get((book, sorted_tokens(cand)))
            if hits:
                e, _display = hits[0]
                # word order differed → the index's own form is the display name
                return e, strip_and_clause(e.name), i
        for i, cand in enumerate(candidates):
            hits = self.weak.get((book, norm(cand)))
            if hits:
                return (*hits[0], i)
        return None


def load_oracle() -> IndexOracle:
    data = json.loads((ROOT / "data" / "index.json").read_text())
    return IndexOracle([IndexEntry(e["name"], e["book"], e["page"]) for e in data["data"]])


# ---------------------------------------------------------------- segmentation


@dataclass
class Segment:
    heading: str
    blocks: list = field(default_factory=list)


def book_blocks(doc: OdtDocument, cfg: dict) -> list:
    blocks = doc.blocks()
    if cfg["bounds"]:
        lo_text, hi_text = cfg["bounds"]
        lo = hi = None
        for i, b in enumerate(blocks):
            if isinstance(b, Paragraph) and b.style == cfg["bounds_style"]:
                t = " ".join(b.text.split())
                if t == lo_text:
                    lo = i
                elif t == hi_text:
                    hi = i
        if lo is None or hi is None:
            raise ValueError(f"chapter bounds not found: {cfg['bounds']}")
        blocks = blocks[lo:hi]
    return blocks


def segment(blocks: list, cfg: dict) -> list[Segment]:
    segments: list[Segment] = []
    current: Segment | None = None
    for b in blocks:
        if isinstance(b, Paragraph) and b.style in cfg["heading_style"]:
            text = b.text.strip()
            if not text:
                continue
            current = Segment(heading=text)
            segments.append(current)
        elif current is not None:
            current.blocks.append(b)
    segments = [s for s in segments if s.heading not in cfg["skip_headings"]]
    return [part for s in segments for part in split_missed_headings(s)]


def split_missed_headings(seg: Segment) -> list[Segment]:
    """A few monsters have mis-styled headings (FG2's 'Wolpertinger' is a
    plain Text-body paragraph), which would glue two stat tables into one
    segment. Any second stat table in a segment therefore starts a new
    segment, headed by the nearest preceding non-empty paragraph."""
    parts: list[Segment] = [Segment(heading=seg.heading)]
    seen_stat_table = False
    for b in seg.blocks:
        if isinstance(b, Table) and is_stat_table(b):
            if seen_stat_table:
                prev = parts[-1]
                heading_par = None
                if prev.blocks and isinstance(prev.blocks[-1], Paragraph):
                    last = prev.blocks[-1]
                    if last.text.strip():
                        heading_par = prev.blocks.pop()
                if heading_par is not None:
                    parts.append(Segment(heading=" ".join(heading_par.text.split())))
                # two adjacent stat tables with no paragraph between them stay
                # together (a genuinely multi-table entry)
            seen_stat_table = True
        parts[-1].blocks.append(b)
    return parts


def is_stat_table(t: Table) -> bool:
    first_col = {r[0] for r in t.rows() if r}
    return len(first_col & STAT_LABELS) >= 3


# ------------------------------------------------------------- table parsing


def stat_column_groups(t: Table) -> list[tuple[list[str | None], dict[str, str]]]:
    """Split a stat table into blocks of (variant labels, {label: value per
    variant}). Handles single-column tables (labels [None]), multi-variant
    header rows, and vertically stacked blocks (Beasts of Burden)."""
    groups: list[tuple[list[str | None], dict[str, list[str]]]] = []
    labels: list[str | None] | None = None
    rows_acc: dict[str, list[str]] = {}

    def close() -> None:
        nonlocal labels, rows_acc
        if rows_acc:
            groups.append((labels if labels is not None else [None], rows_acc))
        labels, rows_acc = None, {}

    for row in t.rows():
        if not row or all(c == "" for c in row):
            close()
            continue
        first = row[0]
        if first == "" and any(c for c in row[1:]):
            close()
            labels = [c for c in row[1:] if c != ""]
            continue
        if first in STAT_LABELS:
            n = len(labels) if labels else max(1, len([c for c in row[1:] if c != ""]) or 1)
            values = row[1 : 1 + n]
            values += [""] * (n - len(values))
            rows_acc[first] = values
        # any other row (age-table fragments etc.) is ignored here; non-stat
        # tables never reach this function
    close()

    out = []
    for labs, rows in groups:
        per_variant: list[dict[str, str]] = [dict() for _ in labs]
        for label, values in rows.items():
            for i in range(len(labs)):
                per_variant[i][label] = values[i] if i < len(values) else ""
        # drop fully empty variant columns (trailing blanks in stacked tables)
        for lab, stats in zip(labs, per_variant, strict=True):
            if any(v.strip() for v in stats.values()):
                out.append((lab, stats))
    return out


def parse_stats(stat_rows: dict[str, str]) -> dict:
    stats: dict = {}
    for label, value in stat_rows.items():
        key, fn = STAT_PARSERS[label]
        stats[key] = fn(value)
    return stats


# ---------------------------------------------------------------- extraction


def extract_book(book: str, manifest: dict, oracle: IndexOracle) -> list[dict]:
    cfg = BOOKS[book]
    book_info = manifest["books"][book]
    doc = OdtDocument(ROOT / "sources" / "odt" / book_info["file"])
    segments = segment(book_blocks(doc, cfg), cfg)
    page_valid_for = manifest["books"]["monster-index"]["page_numbers_valid_for"][book]

    records: list[dict] = []
    family: dict | None = None  # {"id","name","base","prose":[...]}

    for seg in segments:
        stat_tables = [b for b in seg.blocks if isinstance(b, Table) and is_stat_table(b)]
        heading = seg.heading
        heading_clean = strip_asterisks(heading)
        heading_base = strip_asterisks(strip_and_clause(heading))
        heading_has_star = "*" in heading

        # does this segment continue the open family?
        if family is not None and not (
            heading_base.startswith(family["base"] + ",") or heading_base == family["base"]
        ):
            family = None

        prose, tables = collect_prose(seg)

        if not stat_tables:
            # family heading: prose applies to the variants that follow
            family = {
                "id": slug(heading_base),
                "name": heading_clean,
                "base": heading_base,
                "prose": prose,
            }
            continue

        groups: list[tuple[str | None, dict[str, str]]] = []
        for t in stat_tables:
            groups.extend(stat_column_groups(t))
        multi = len(groups) > 1

        if family is not None:
            fam = {"id": family["id"], "name": family["name"]}
            fam_prose = family["prose"]
        elif multi:
            fam = {"id": slug(heading_base), "name": heading_clean}
            fam_prose = []
        else:
            fam, fam_prose = None, []

        all_labels = [strip_asterisks(v) for v, _ in groups if v]
        base = strip_asterisks(strip_conj_parens(heading))
        head = first_part(heading_clean)

        prelim = []
        for variant_label, stat_rows in groups:
            variant_clean = strip_asterisks(variant_label) if variant_label else None
            if variant_clean:
                candidates = [
                    variant_clean,
                    f"{head}, {variant_clean}",
                    f"{base}, {variant_clean}",
                    f"{base} ({variant_clean})",
                    f"{heading_clean} ({variant_clean})",
                ]
                # variant-label substitution: heading 'Fish, Giant Barracuda'
                # with columns Giant/Huge → 'Fish, Huge Barracuda'
                for other in all_labels:
                    if other != variant_clean and other in heading_clean:
                        candidates.append(heading_clean.replace(other, variant_clean))
                # a variant label repeating a heading word means the heading
                # itself may name this variant ('Fish, Giant Barracuda' /
                # Giant) — but only as a last resort, after every composed
                # candidate has failed both exact and sorted-token matching
                fallback = [base, heading_clean] if variant_clean in heading_clean else []
            else:
                candidates, fallback = [base, heading_clean], []
            hit = oracle.match(book, candidates)
            if hit is None and fallback:
                fb = oracle.match(book, fallback)
                if fb:
                    hit = (fb[0], fb[1], len(candidates) + fb[2])
            prelim.append((variant_label, variant_clean, stat_rows, hit))

        # when siblings matched the index by bare column label ('Camel'),
        # unmatched siblings are also standalone names ('Mule', 'Horse, War')
        bare_label_entry = any(hit and hit[2] == 0 for _, v, _, hit in prelim if v)

        for variant_label, variant_clean, stat_rows, hit in prelim:
            has_star = heading_has_star or bool(variant_label and "*" in variant_label)
            if hit:
                entry, display, _rank = hit
                name = strip_asterisks(strip_and_clause(display))
                page = entry.page
                index_names = [entry.name]
            else:
                if variant_clean and (
                    bare_label_entry or norm(base).split()[0] in norm(variant_clean).split()
                ):
                    name = variant_clean
                elif variant_clean and variant_clean in heading_clean:
                    # the heading names this variant ('Fish, Giant Barracuda'
                    # for the Giant column)
                    name = base
                elif variant_clean:
                    name = f"{base}, {variant_clean}"
                else:
                    name = base
                page, index_names = None, []

            records.append(
                {
                    "id": slug(name),
                    "name": name,
                    "sort_name": norm(name),
                    "flags": {"special_weapon_required": has_star},
                    "family": fam,
                    "stats": parse_stats(stat_rows),
                    "description": fam_prose + prose,
                    "tables": tables,
                    "provenance": {
                        "book": book,
                        "book_release": book_info["release"],
                        "heading": heading,
                        "variant_label": variant_label,
                        "page": page,
                        "page_valid_for_release": page_valid_for if page is not None else None,
                        "index_names": index_names,
                        "duplicated_in": [],
                    },
                }
            )
    reconcile(book, records, oracle, page_valid_for)
    return records


def attach(record: dict, entry: IndexEntry, page_valid_for: int) -> None:
    prov = record["provenance"]
    if entry.name not in prov["index_names"]:
        prov["index_names"].append(entry.name)
    if prov["page"] is None:
        prov["page"] = entry.page
        prov["page_valid_for_release"] = page_valid_for


def reconcile(book: str, records: list[dict], oracle: IndexOracle, page_valid_for: int) -> None:
    """Attach index entries the candidate matcher missed.

    Two mechanical passes over still-unmatched entries:
    1. entry-level match: entry name equals a heading whose table has several
       variants ('Cu-Sidhe' → both cu-sidhe-common and cu-sidhe-special);
    2. token-subset match: the entry's tokens are a subset or superset of
       exactly one record's tokens in the same book ('Gellybone' →
       skeleton-gellybone; 'Malebranche (Infernal)' → the malebranche record).

    Whatever remains is resolved by data/index-aliases.toml or reported by
    the build as a coverage failure.
    """
    matched = {n for r in records for n in r["provenance"]["index_names"]}
    unmatched = [e for e in oracle.entries if e.book == book and e.name not in matched]

    by_heading: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_heading[norm(strip_conj_parens(r["provenance"]["heading"]))].append(r)

    still = []
    for e in unmatched:
        key = norm(strip_and_clause(e.name))
        if key in by_heading:
            for r in by_heading[key]:
                attach(r, e, page_valid_for)
            continue
        still.append(e)

    for e in still:
        etoks = set(norm(strip_and_clause(e.name)).split())
        cands = []
        for r in records:
            rtoks = set(norm(r["name"]).split())
            if etoks <= rtoks or rtoks <= etoks:
                cands.append(r)
        if len(cands) == 1:
            r = cands[0]
            # attaching to an already-matched record is only safe when the
            # entry adds no tokens (a cross-listing like 'Gellybone' or
            # 'Malebranche (Infernal)'); an entry with extra tokens naming an
            # already-matched record ('Dragophant, Alpha' vs the plain
            # Dragophant record) is index drift and needs a curated alias
            if not r["provenance"]["index_names"] or etoks <= set(norm(r["name"]).split()):
                attach(r, e, page_valid_for)


def load_index_aliases() -> dict:
    path = ROOT / "data" / "index-aliases.toml"
    if not path.exists():
        return {}
    return tomllib.loads(path.read_text()).get("aliases", {})


def apply_index_aliases(all_records: list[dict], oracle: IndexOracle, manifest: dict) -> list[str]:
    """Resolve curated aliases (index drift, index typos). Returns alias
    names that failed to apply — the build treats those as errors."""
    aliases = load_index_aliases()
    by_id = {r["id"]: r for r in all_records}
    entries = {e.name: e for e in oracle.entries}
    broken = []
    for index_name, spec in aliases.items():
        entry = entries.get(index_name)
        record = by_id.get(spec["record"])
        if entry is None or record is None:
            broken.append(index_name)
            continue
        page_valid_for = manifest["books"]["monster-index"]["page_numbers_valid_for"][entry.book]
        attach(record, entry, page_valid_for)
    return broken


def collect_prose(seg: Segment) -> tuple[list[str], list[dict]]:
    prose: list[str] = []
    tables: list[dict] = []
    pending_title: str | None = None
    for b in seg.blocks:
        if isinstance(b, Paragraph):
            t = " ".join(b.text.split())
            if not t:
                continue
            if "Table" in b.style or (len(t) < 60 and t.endswith("Table")):
                pending_title = t
                continue
            if pending_title:
                prose.append(pending_title)
                pending_title = None
            prose.append(t)
        elif isinstance(b, Table) and not is_stat_table(b):
            tables.append({"title": pending_title, "rows": b.rows()})
            pending_title = None
    return prose, tables


def main() -> int:
    manifest = tomllib.loads((ROOT / "sources" / "manifest.toml").read_text())
    oracle = load_oracle()

    all_records: list[dict] = []
    for book in BOOKS:
        records = extract_book(book, manifest, oracle)
        n_unmatched = sum(1 for r in records if not r["provenance"]["index_names"])
        print(f"{book}: {len(records)} records ({n_unmatched} not in index)")
        all_records.extend(records)

    broken_aliases = apply_index_aliases(all_records, oracle, manifest)
    for name in broken_aliases:
        print(f"BROKEN ALIAS: {name!r} in data/index-aliases.toml", file=sys.stderr)
    if broken_aliases:
        return 1

    # id uniqueness across books is a hard extraction failure
    by_id: dict[str, list[dict]] = defaultdict(list)
    for r in all_records:
        by_id[r["id"]].append(r)
    dupes = {k: v for k, v in by_id.items() if len(v) > 1}
    if dupes:
        for k, v in sorted(dupes.items()):
            locs = [(r["provenance"]["book"], r["provenance"]["heading"]) for r in v]
            print(f"DUPLICATE ID {k}: {locs}", file=sys.stderr)
        return 1

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for old in RAW_DIR.glob("*.json"):
        old.unlink()
    for r in all_records:
        path = RAW_DIR / f"{r['id']}.json"
        path.write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(all_records)} records to {RAW_DIR.relative_to(ROOT)}")

    # coverage summary against the oracle
    matched_names = {n for r in all_records for n in r["provenance"]["index_names"]}
    unmatched_index = [e.name for e in oracle.entries if e.name not in matched_names]
    if unmatched_index:
        print(f"\nindex entries with no record ({len(unmatched_index)}):")
        for n in unmatched_index:
            print(f"  {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
