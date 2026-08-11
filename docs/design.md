# Design

An open dataset of Basic Fantasy RPG monsters, extracted from the official
ODT source documents and published as a versioned primitive that other people
can build applications on top of.

**The dataset is the product.** Schema design, provenance, and
reproducibility are the actual deliverables — not the parsers, which are
disposable and regenerated against each upstream release.

## Principles

1. **No hand-written data.** Every record is produced by a parser from an
   official ODT. When a parser can't handle something, that becomes a patch
   entry with a documented reason — never a stat block typed in by hand.
2. **`data/raw/` is generated, committed, and never hand-edited.** It is
   regenerated wholesale on every upstream release. Corrections live in
   `data/patches/`, keyed by monster id and overlaid at build time. The
   build fails when a patch stops applying cleanly — that is the signal an
   upstream release fixed the underlying data.
3. **The Monster Index is the test oracle.** It is parsed first
   (`data/index.json`), and "every index entry resolves to a record" is a CI
   failure condition, not a nice-to-have. Drift between the index and the
   books (renames, additions, removals) is resolved explicitly in
   `data/index-aliases.toml`, never silently.
4. **Lossy parsing is auditable.** Every parsed field keeps the exact
   printed string in `raw` alongside the structured value. Source text is
   never discarded; when a value resists structuring, the parsed fields are
   null and `raw` remains authoritative.
5. **IDs are permanent.** Once published, an id is never reissued or
   renamed. Wrong ids get an entry in `data/aliases.json`, and the release
   pipeline fails if an id disappears without one — downstream apps store
   these ids in user data.
6. **Files, not an API.** Static artifacts, immutable versioned URLs, no
   server to run or depend on.

## Repository layout

```
bfrpg-data/
├── LICENSE.data          # per-source-book licensing (CC BY-SA 4.0 + OGL 1.0a)
├── LICENSE.code          # MIT
├── ATTRIBUTION.md
├── sources/
│   ├── manifest.toml     # per book: title, release, sha256, verified license
│   └── odt/              # provided manually, never committed
├── schemas/
│   ├── v1/{monster,provenance,dice}.json
│   └── CHANGELOG.md
├── extract/              # ODT → data/
│   ├── verify.py         # sources match the manifest hashes
│   ├── odt.py            # shared: zip → styles/paragraphs/tables
│   ├── index.py          # Monster Index → data/index.json (the oracle)
│   ├── parsers.py        # printed stat strings → structured values
│   └── monsters.py       # stat blocks → data/raw/monsters/*.json
├── build/                # raw + patches → dist, validation gates, packaging
├── data/
│   ├── index.json        # oracle: name → book, page
│   ├── index-aliases.toml# documented index↔book drift
│   ├── aliases.json      # published-id permanence registry
│   ├── raw/monsters/     # generated, committed, never hand-edited
│   └── patches/monsters/ # hand corrections, overlaid by id
├── dist/                 # gitignored, attached to releases
├── examples/             # consumers of the published artifacts
└── docs/
```

## Data model

One record per statistically distinct monster — one stat-table column.
Multi-variant printed entries (Wolf Normal/Dire) become flat records linked
by `family` grouping metadata, because downstream apps overwhelmingly want a
flat list they can filter. Naming follows the printed sources, arbitrated by
the index; each record carries provenance down to the printed heading and
table column it came from. Full rationale in [schema-notes.md](schema-notes.md);
document-level findings in [source-analysis.md](source-analysis.md).

Every published file is `{"meta": ..., "data": ...}`, where `meta` carries
the dataset version, schema version, build timestamp, and the exact source
releases (with hashes) used for the build.

## Sources

Source documents are downloaded manually from the official downloads page
and pinned in `sources/manifest.toml` by release and sha256. License terms
are verified per document front matter and recorded in the manifest — they
differ between books and between editions of the same book, so upgrading a
source is always a reviewed, deliberate manifest change.

## Build and validation

`build/build.py` overlays patches on raw records, validates, and emits
`dist/`: `bestiary.json`, `bestiary.ndjson`, per-record `monsters/<id>.json`,
and `bfrpg.sqlite` with an FTS5 index over names and descriptions so
consumers get search for free. Gates, all wired into CI:

- JSON Schema validation on every record
- index oracle in both directions (with documented exceptions only)
- every patch applies cleanly
- no duplicate ids; no id disappears vs. the previous release without an alias

## Releases

Tag-triggered GitHub Actions. The dataset version is semver over the *data
contract* (major = field removed/renamed, minor = anything added, patch =
value corrections) and is independent of source book releases — the mapping
lives in `meta.sources`. Each release diffs against the previous one and
ships `diff.json` plus generated release notes, `SHA256SUMS`, a
`datapackage.json` descriptor, and packages: `bfrpg-data` on npm (data +
generated `.d.ts`, zero runtime deps, jsDelivr CDN comes free) and
`bfrpg-data` on PyPI (data + generated pydantic models). Types are always
generated from the schema, never hand-written. SQLite stays on GitHub
Releases — it doesn't belong in node_modules.

## Future work

Items and spells are v2 extensions. Nothing monster-specific leaks into the
shared schema files or the ODT helper, so `extract/items.py`,
`schemas/v1/item.json`, and `data/raw/items/` slot in without restructuring.
