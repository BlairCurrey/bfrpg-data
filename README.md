# bfrpg-data

An open dataset of **Basic Fantasy RPG monsters**, extracted from the official
ODT source documents and published as versioned, immutable artifacts that
applications can build on. 605 monsters from the Core Rules, Field Guide
vol. 1, and Field Guide vol. 2, cross-checked against the BFRPG Monster Index.

No server, no API — just files.

## Pick your format

| You are building… | Use | Where |
|---|---|---|
| A static site or SPA | `bestiary.json` — everything in one envelope-wrapped file | CDN: `https://cdn.jsdelivr.net/npm/@bfrpg/data@<version>/bestiary.json` |
| A VTT module or mobile app | `bfrpg.sqlite` — normalized tables **plus FTS5 full-text search** over names and descriptions | GitHub Releases |
| A data pipeline | `bestiary.ndjson` — one record per line | CDN or Releases |
| A single-monster lookup | `monsters/<id>.json` — per-record files | CDN: `…/@bfrpg/data@<version>/monsters/goblin.json` |
| A JS/TS app | `npm install @bfrpg/data` — data + generated `.d.ts`, zero deps | npm |
| A Python app | `pip install bfrpg-data` — data + generated pydantic models | PyPI |

```js
import bestiary from "@bfrpg/data";              // { meta, data }
import goblin from "@bfrpg/data/monsters/goblin.json";
```

```python
from bfrpg_data import load_monsters

dragons = [m for m in load_monsters() if m.family and m.family.id == "dragon"]
```

Every published file is `{"meta": {...}, "data": ...}`; `meta` records the
dataset version, schema version, build timestamp, and the exact source book
releases (with sha256) it was built from. A `datapackage.json` (Frictionless
descriptor) ships with each release for generic data tooling.

## Attribution — copy this

The dataset is Open Game Content under the **Open Game License v1.0a**
(matching the source documents — see below). If you redistribute it, include
[`LICENSE.data`](LICENSE.data) with your product and use this snippet:

```
This product uses monster data from the bfrpg-data project
(https://github.com/bfrpg-data/bfrpg-data), derived from the Basic Fantasy
Role-Playing Game Core Rules (© 2006-2016 Chris Gonnerman), the Basic Fantasy
Field Guide volumes 1 and 2 (© 2010-2023 Chris Gonnerman, R. Kevin Smoot,
James Lemon, and Contributors), and the BFRPG Monster Index (© 2018-2020
James Lemon), distributed under the Open Game License v1.0a. The full
license, including the required Section 15 copyright notice, is included
with this product.

Basic Fantasy RPG: https://www.basicfantasy.org
```

More detail in [`ATTRIBUTION.md`](ATTRIBUTION.md).

## What a record looks like

One record per statistically distinct monster (a multi-variant printed entry
like Wolf Normal/Dire becomes two records linked by `family`). Every parsed
stat keeps the exact printed string:

```json
{
  "id": "wolf-dire",
  "name": "Wolf, Dire",
  "sort_name": "wolf dire",
  "family": { "id": "wolf", "name": "Wolf" },
  "stats": {
    "movement": {
      "raw": "50'",
      "modes": [{ "type": "walk", "feet": 50.0, "encounter_feet": null, "note": null }]
    },
    "hit_dice": { "raw": "4", "value": 4, "special_ability_stars": 0, "...": "..." }
  },
  "provenance": { "book": "core", "book_release": 107, "page": 127, "...": "..." }
}
```

`raw` is always authoritative; parsed fields are `null` when the printed value
resists structuring. Schema: [`schemas/v1/monster.json`](schemas/v1/monster.json),
design rationale in [`docs/schema-notes.md`](docs/schema-notes.md).

## Versioning

**The dataset version is independent of the source book releases.** Semver
applies to the *data contract*:

- **major** — a field is removed or renamed
- **minor** — anything added (new monsters, new parsed fields, new books)
- **patch** — value corrections only

Which book releases a version was built from lives in `meta.sources` (e.g.
`0.1.0` = core r107 + fg1 r42 + fg2 r49 + index r7). IDs are permanent: once
published, an id is never renamed or reissued — corrections produce an alias
in [`data/aliases.json`](data/aliases.json), and releases fail if an id
disappears without one. `dist/diff.json` on every release tells apps exactly
what changed.

## Two licenses

- **The code** (`extract/`, `build/`, `tests/`, `examples/`) is MIT —
  [`LICENSE.code`](LICENSE.code).
- **The data** (everything under `data/` and all published artifacts) is Open
  Game Content under OGL v1.0a — [`LICENSE.data`](LICENSE.data), whose
  Section 15 chain was extracted from the source documents themselves.

These differ deliberately: the parsers are disposable; the dataset carries
upstream's license. Note: the current sources are the OGL-era releases; the
4th Edition Core Rules changed licenses, and rebuilding from it requires
re-verifying `LICENSE.data` first (see `sources/manifest.toml`).

## How it's built

```
sources/manifest.toml     each book pinned by release + sha256; fetch verifies
extract/index.py          Monster Index → data/index.json (the coverage oracle)
extract/monsters.py       ODT stat blocks → data/raw/monsters/*.json (one per record)
data/patches/monsters/    hand corrections, overlaid by id at build time
build/build.py            raw + patches → validated dist/ artifacts
```

Ground rules enforced by CI on every build:

1. **No hand-written data.** Every record comes from a parser; corrections are
   patches with reasons, overlaid at build time. The build fails when a patch
   stops applying — that's the signal upstream fixed it.
2. **The index is the test oracle.** All 632 index entries must resolve to a
   record, and every record must be in the index or documented in
   [`data/index-aliases.toml`](data/index-aliases.toml).
3. **Schema validation on every record**, duplicate-id checks, and id-
   permanence checks against the previous release.

Reproduce locally:

```sh
uv sync
uv run python extract/fetch.py      # downloads ODTs, verifies sha256
uv run python extract/index.py
uv run python extract/monsters.py
uv run pytest
uv run python build/build.py        # → dist/
```

Releases are tag-triggered GitHub Actions only (`git tag v<VERSION>`), never
local builds. Two complete consumers that read the published CDN artifact
live in `examples/`: [`bestiary-cli`](examples/bestiary-cli) (Node CLI) and
[`bestiary-web`](examples/bestiary-web) (single-file web viewer with
sortable/filterable list and detail views).

## Status and caveats

- Sources are currently Wayback Machine captures of official releases
  (basicfantasy.org blocks scripted downloads); the core rules are the
  3rd Edition r107 that the Monster Index r7 is keyed to. See
  [`docs/source-analysis.md`](docs/source-analysis.md) for the document
  archaeology, including known index↔book drift.
- Items, spells, and the 4th Edition core are future work; the repo layout
  (`schemas/v1/item.json`, `extract/items.py`, `data/raw/items/`) is designed
  to take them without restructuring.
