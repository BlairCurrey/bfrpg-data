# Project brief: `bfrpg-data`

Build an open dataset of Basic Fantasy RPG monsters, extracted from the official
ODT source documents, published as a versioned primitive that other people can
build applications on top of.

The dataset is the product. Treat schema design, provenance, and reproducibility
as the actual deliverables — not the parsers, which are disposable.

---

## Ground rules

1. **Do not hand-write any data.** Every record must be produced by a parser from
   an official ODT. If a parser can't handle something, that's a patch entry, not
   an excuse to type a stat block in by hand.
2. **Never edit files under `data/raw/`.** They are generated and committed, and
   regenerated wholesale on every upstream release. Corrections live in
   `data/patches/` and are overlaid at build time, keyed by monster id.
3. **The beast index is the test oracle.** Parse it first. "Every index entry
   resolved to exactly one record" is a CI failure condition, not a nice-to-have.
4. **Lossy parsing must be auditable.** Every parsed field keeps the original
   printed string alongside the structured value. Never discard the source text.
5. **IDs are permanent.** Once published, an id is never reissued or renamed.
   Wrong ids get an alias entry. Downstream apps store these in user data.
6. **Publish files, not an API.** Static artifacts, immutable URLs, no server.

---

## Target structure

```
bfrpg-data/
├── LICENSE.data          # CC BY-SA, matching upstream
├── LICENSE.code          # MIT
├── ATTRIBUTION.md
├── sources/
│   ├── manifest.toml     # per book: title, release, url, sha256
│   └── odt/              # fetched by script, not committed
├── schemas/
│   ├── v1/{monster,provenance,dice}.json
│   └── CHANGELOG.md
├── extract/              # ODT → data/raw
│   ├── odt.py            # shared: doc → paragraphs/tables/styles
│   ├── index.py          # beast index → expected-monster manifest
│   └── monsters.py
├── build/                # raw + patches → dist
├── data/
│   ├── index.json        # name → book, page (ground truth)
│   ├── raw/monsters/     # generated, committed, never hand-edited
│   └── patches/monsters/ # hand corrections, overlaid by id
├── dist/                 # gitignored, attached to releases
│   ├── bestiary.json / .ndjson
│   ├── bfrpg.sqlite
│   └── monsters/<id>.json
├── examples/             # one tiny consumer app
└── docs/
```

Python 3.11+, `uv` for dependency management, `ruff` for lint/format, `pytest`
for tests. Keep runtime dependencies minimal — `lxml` for ODT parsing,
`jsonschema` for validation, stdlib `sqlite3`. No frameworks.

---

## Milestone 1 — Reconnaissance (do this before writing a parser)

Fetch the ODTs listed in `sources/manifest.toml`: Core Rules, Field Guide vol. 1,
Field Guide vol. 2, and the beast index. Record title, release/revision, source
URL, and sha256 for each.

Then **inspect the documents and write up what you find** in
`docs/source-analysis.md` before building anything:

- ODT is a zip; `content.xml` and `styles.xml` are what matter.
- Are stat blocks tables, styled paragraphs, or a mix? Does it differ per book?
- What named styles mark a monster heading vs. body text? Style-driven parsing is
  far more robust than regex over flattened text — use it wherever possible.
- Which fields appear in every stat block, and which are optional?
- What does the beast index actually contain — names, page numbers, book codes?
- Collect the weird cases explicitly: multi-variant entries (dragons, the various
  human types), monsters appearing in more than one book, inverted names like
  `Ape, Carnivorous`, sub-tables inside an entry.

Stop and report findings before proceeding. The schema depends on this.

---

## Milestone 2 — Index oracle

`extract/index.py` produces `data/index.json`: every monster the index claims
exists, with its book and page. This is ground truth for coverage checks
thereafter. Include a count in the output so drift is obvious.

---

## Milestone 3 — Schema

Write `schemas/v1/monster.json` (JSON Schema, draft 2020-12). Design decisions to
resolve explicitly and document in `docs/schema-notes.md`:

**Naming.** Three separate fields, because they genuinely differ:
`name` (display, as printed: `Ape, Carnivorous`), `sort_name` (index ordering),
and `id` (stable slug: `ape-carnivorous`).

**Entries vs. variants.** Dragons are one conceptual entry with many statistically
distinct sub-types. Decide whether variants are separate top-level records with a
`parent` pointer, or nested — and be able to defend it. Downstream apps mostly
want a flat list they can filter, which argues for flat records plus grouping
metadata.

**Raw-alongside-parsed** for every field that gets interpreted:

```json
"movement": {
  "raw": "40' (10') / Fly 120' (40')",
  "modes": [
    {"type": "walk", "feet": 40, "encounter_feet": 10},
    {"type": "fly",  "feet": 120, "encounter_feet": 40}
  ]
}
```

Same treatment for hit dice (`1+1`, `1-1`, `1hp`, `½`), damage, number appearing
(wandering vs. lair vs. wilderness), save-as class and level, treasure type,
morale, armor class, and XP.

**Provenance per record**: which book, which release of that book, page number,
and whether the entry is duplicated across books. Consumers must be able to
filter to core-only.

**Envelope**: every published file is `{"meta": {...}, "data": ...}` where `meta`
carries the dataset version, build timestamp, schema version, and the exact
source releases used. This is the MTGJSON convention and it works.

---

## Milestone 4 — Extraction and build

`extract/monsters.py` writes one JSON file per monster to `data/raw/monsters/`.
`build/` reads raw + patches, validates against the schema, and emits to `dist/`:

- `bestiary.json` — everything, envelope-wrapped
- `bestiary.ndjson` — one record per line, for pipelines
- `monsters/<id>.json` — per-record, for CDN point lookups
- `bfrpg.sqlite` — normalized tables **plus an FTS5 index over name and
  description**, built at package time so consumers get search for free

Patch format: partial JSON keyed by monster id, deep-merged over the raw record,
each patch carrying a short `reason` field. The build fails if a patch no longer
applies cleanly — that's the signal an upstream release fixed something.

Validation gate (all must pass, all wired into CI):

- schema validation on every record
- index oracle: every `data/index.json` entry has a record, and vice versa
- every patch applies
- no duplicate ids, no id changes vs. the previous release without an alias

---

## Milestone 5 — Release pipeline

Tag-triggered GitHub Actions, no local builds ever:

1. Fetch ODTs; **verify sha256 against the manifest** and fail loudly on
   mismatch — upstream does republish silently.
2. Extract → build → validate.
3. **Diff against the previous release** and generate release notes from the
   diff: monsters added/removed, field-level value changes, schema additions.
   Emit both `dist/diff.json` (machine-readable, so apps can show "what changed")
   and a human-readable summary.
4. Attach artifacts plus `SHA256SUMS` to a GitHub Release.
5. Publish `@bfrpg/data` to npm (JSON + generated `.d.ts`, zero runtime deps,
   `exports` subpaths so `@bfrpg/data/monsters` works) and `bfrpg-data` to PyPI
   (data files + generated pydantic models + a `load_monsters()` helper).

npm publication also gets a free versioned CDN via jsDelivr —
`cdn.jsdelivr.net/npm/@bfrpg/data@1.2.0/bestiary.json` — so don't build separate
CDN hosting. Keep the SQLite on Releases only; it doesn't belong in `node_modules`.

**Types are always generated from the schema**, never hand-written, in both
languages. They cannot be allowed to drift.

**Dataset version is independent of book releases.** `1.2.0` might be built from
`core r140 + fg1 r7 + fg2 r3`; that mapping lives in `meta`. Semver applies to the
data contract: major = field removed or renamed, minor = anything added, patch =
value corrections. Document this in the README or people will guess wrong.

---

## Milestone 6 — Consumer experience

`README.md` leads with a **pick-your-format table**: static site → `bestiary.json`;
VTT or mobile app → `bfrpg.sqlite`; data pipeline → `.ndjson`; single lookup →
per-record JSON on the CDN. Then a copy-pasteable attribution snippet — share-alike
is a real obligation on consumers and most will comply if it's a copy button
rather than a research task.

`examples/` gets exactly one small app that **consumes the published artifact from
the CDN, not local files**. It's the integration test for the whole publish path.

Also emit a `datapackage.json` descriptor — cheap, and makes the dataset legible
to generic data tooling.

---

## Licensing — verify, don't assume

Before writing `LICENSE.data` or `ATTRIBUTION.md`, **check the actual current
license terms in each ODT's front matter.** Basic Fantasy has changed licensing
over its history and the terms differ between older and newer printings. Record
the exact license name and version per book in `sources/manifest.toml`, and make
`ATTRIBUTION.md` reflect what the documents actually say. Share-alike terms
constrain how the compiled dataset may be redistributed — get this right before
anything is published, not after.

Code stays MIT (`LICENSE.code`); the data carries whatever upstream requires
(`LICENSE.data`). Say plainly in the README that the two differ.

---

## Sequencing

Get monsters end-to-end — index oracle, schema, extraction, build, published
release, working example app — **before touching items**, even if half the fields
are still unparsed raw strings at that point. The schema is the real product, and
nothing pressure-tests it like writing the first consumer.

Items are a v2 extension. Design the repo so adding `extract/items.py`,
`schemas/v1/item.json`, and `data/raw/items/` requires no restructuring, but do
not build them yet.

---

## Working style

- After each milestone, stop and summarize what changed and what you found.
- Commit generated data separately from code changes so diffs stay reviewable.
- When the source documents are ambiguous, surface the ambiguity rather than
  picking silently — the answer usually affects the schema.
