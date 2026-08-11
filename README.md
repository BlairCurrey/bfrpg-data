<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.png">
    <img src="docs/assets/logo-light.png" width="280" alt="Line-art dragon — the bfrpg-data logo">
  </picture>
</p>

# bfrpg-data

[![npm](https://img.shields.io/npm/v/bfrpg-data?label=npm)](https://www.npmjs.com/package/bfrpg-data)
[![PyPI](https://img.shields.io/pypi/v/bfrpg-data?label=PyPI)](https://pypi.org/project/bfrpg-data/)

An open dataset of **Basic Fantasy RPG monsters**, extracted from the official
ODT source documents and published as versioned, immutable artifacts that
applications can build on. 638 monsters from the Core Rules (4th Edition),
Field Guide vol. 1, and Field Guide vol. 2, cross-checked against the BFRPG
Monster Index.

> This is an unofficial community project, not affiliated with or endorsed by
> the Basic Fantasy Project or Chris Gonnerman.

## Pick your format

| You are building…          | Use                                                                                           | Where                                                                  |
| -------------------------- | --------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| A static site or SPA       | `bestiary.json` — everything in one envelope-wrapped file                                     | CDN: `https://cdn.jsdelivr.net/npm/bfrpg-data@<version>/bestiary.json` |
| A VTT module or mobile app | `bfrpg.sqlite` — normalized tables **plus FTS5 full-text search** over names and descriptions | [GitHub Releases](https://github.com/BlairCurrey/bfrpg-data/releases)  |
| A data pipeline            | `bestiary.ndjson` — one record per line                                                       | CDN or [Releases](https://github.com/BlairCurrey/bfrpg-data/releases)  |
| A single-monster lookup    | `monsters/<id>.json` — per-record files                                                       | CDN: `…/bfrpg-data@<version>/monsters/goblin.json`                     |
| A JS/TS app                | `npm install bfrpg-data` — data + generated `.d.ts`, zero deps                                | [npm](https://www.npmjs.com/package/bfrpg-data)                        |
| A Python app               | `pip install bfrpg-data` — data + generated pydantic models                                   | [PyPI](https://pypi.org/project/bfrpg-data/)                           |

```js
import bestiary from "bfrpg-data"; // { meta, data }
import goblin from "bfrpg-data/monsters/goblin.json";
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

The dataset carries the licenses of its sources (verified in each document's
front matter): records from the Core Rules 4th Edition are **CC BY-SA 4.0**,
records from the Field Guides are Open Game Content under the **OGL v1.0a**.
A record's `provenance.book` tells you which applies. If you redistribute the
data, include [`LICENSE.data`](LICENSE.data) with your product and use this
snippet:

```
This product uses monster data from the bfrpg-data project
(https://github.com/BlairCurrey/bfrpg-data), derived from the Basic Fantasy
Role-Playing Game Core Rules, 4th Edition (© 2006-2025 Chris Gonnerman,
CC BY-SA 4.0), the Basic Fantasy Field Guide volumes 1 and 2 (© 2010-2023
Chris Gonnerman, R. Kevin Smoot, James Lemon, and Contributors, OGL 1.0a),
and the BFRPG Monster Index (© 2018-2020 James Lemon, OGL 1.0a). The full
licenses, including the OGL's required Section 15 copyright notice, are
included with this product.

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
      "modes": [
        { "type": "walk", "feet": 50.0, "encounter_feet": null, "note": null }
      ]
    },
    "hit_dice": {
      "raw": "4",
      "value": 4,
      "special_ability_stars": 0,
      "...": "..."
    }
  },
  "provenance": {
    "book": "core",
    "book_release": 142,
    "page": 127,
    "...": "..."
  }
}
```

`raw` is always authoritative; parsed fields are `null` when the printed value
resists structuring. Schema: [`schemas/v1/monster.json`](schemas/v1/monster.json),
design rationale in [`docs/schema-notes.md`](docs/schema-notes.md).

## Versioning

The dataset version is independent of the source book releases. Semver
applies to the _data contract_:

- **major** — a field is removed or renamed
- **minor** — anything added (new monsters, new parsed fields, new books)
- **patch** — value corrections only

Which book releases a version was built from lives in `meta.sources` (e.g.
`0.1.0` = core r142 + fg1 r45 + fg2 r49 + index r7). IDs are permanent: once
published, an id is never renamed or reissued; corrections produce an alias
in [`data/aliases.json`](data/aliases.json), and releases fail if an id
disappears without one. `dist/diff.json` on every release tells apps exactly
what changed.

## Licenses

- **The code** (`extract/`, `build/`, `tests/`, `examples/`) is MIT —
  [`LICENSE.code`](LICENSE.code).
- **The data** carries its sources' licenses, per record by source book:
  core records are CC BY-SA 4.0, Field Guide records are Open Game Content
  under OGL v1.0a. [`LICENSE.data`](LICENSE.data) spells this out and
  reproduces the OGL text with the Section 15 chain extracted from the
  source documents themselves.

The parsers are disposable; the dataset carries upstream's licenses. When a source book changes license terms between
editions, `sources/manifest.toml` records the verified license per release.

## How it's built

```
sources/manifest.toml     each book pinned by release + sha256
extract/index.py          Monster Index → data/index.json (the coverage oracle)
extract/monsters.py       ODT stat blocks → data/raw/monsters/*.json (one per record)
data/patches/monsters/    hand corrections, overlaid by id at build time
build/build.py            raw + patches → validated dist/ artifacts
```

Ground rules enforced by CI on every build:

1. **No hand-written data.** Every record comes from a parser; corrections are
   patches with reasons, overlaid at build time. The build fails when a patch
   stops applying, which usually means upstream fixed the underlying value.
2. **The index is the test oracle.** All 632 index entries must resolve to a
   record (or be documented as removed upstream), and every record must be in
   the index or documented in
   [`data/index-aliases.toml`](data/index-aliases.toml).
3. **Schema validation on every record**, duplicate-id checks, and id-
   permanence checks against the previous release.

Reproduce locally: the source documents are provided manually. Download
them from the [official downloads page](https://www.basicfantasy.org/downloads.html)
(the exact files are listed in `sources/manifest.toml`) into `sources/odt/`,
then:

```sh
uv sync
uv run python extract/verify.py     # sources match the manifest hashes
uv run python extract/index.py
uv run python extract/monsters.py
uv run pytest
uv run python build/build.py        # → dist/
```

When upstream publishes a new release, the manifest is updated by hand with
the new file, release number, hash, and re-verified license.

Releases are tag-triggered GitHub Actions only (`git tag v<VERSION>`), never
local builds. Two complete consumers that read the published CDN artifact
live in `examples/`: [`bestiary-cli`](examples/bestiary-cli) (Node CLI) and
[`bestiary-web`](examples/bestiary-web) (single-file web viewer with
sortable/filterable list and detail views, **[live on GitHub Pages](https://blaircurrey.github.io/bfrpg-data/)**).

## Status and caveats

- Sources are the current official releases (core 4th Edition r142, Field
  Guide 1 r45, Field Guide 2 r49). The Monster Index r7 predates them: its
  page numbers target earlier releases (recorded per record as
  `page_valid_for_release`), and monsters added since the index appear in
  [`data/index-aliases.toml`](data/index-aliases.toml) as documented gaps.
  See [`docs/source-analysis.md`](docs/source-analysis.md) for the details.
- Items and spells are future work; the repo layout (`schemas/v1/item.json`,
  `extract/items.py`, `data/raw/items/`) is designed to take them without
  restructuring.
