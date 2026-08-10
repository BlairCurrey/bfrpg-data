# Source analysis

Findings from inspecting the four ODT source documents, written before any
parser. See `sources/manifest.toml` for exact releases and hashes.

## Documents inspected

| Document | Release | License | Notes |
|---|---|---|---|
| Core Rules | 3rd Ed. r107 | OGL 1.0a | Monsters are Part 6, pp. ~55–130 |
| Field Guide vol. 1 | r42 | OGL 1.0a | Newer than what the index covers (r31) |
| Field Guide vol. 2 | r49 | OGL 1.0a | Newer than what the index covers (r32) |
| Monster Index | r7 | OGL 1.0a | Explicitly keyed to core r107 / FG1 r31 / FG2 r32 |

**Licensing: all four documents are distributed under the Open Game License
v1.0a, not CC BY-SA.** The brief assumed CC BY-SA; that is true only of the
4th Edition core rules (2023+), which we do not have yet (basicfantasy.org
blocks non-interactive downloads; current ODTs must be fetched manually).
`LICENSE.data` and `ATTRIBUTION.md` must follow OGL 1.0a while the dataset is
built from these releases: the compiled dataset is a derivative Open Game
Content work and must carry the full OGL text and the complete Section 15
copyright chain (reproduced in each book's back matter and in the index's
Section3).

## ODT mechanics

- An ODT is a zip; `content.xml` holds the document body, `styles.xml` the
  named styles, `meta.xml` title/dates. Only `content.xml` is needed for
  parsing; named style definitions relevant to us also appear there.
- Paragraphs carry *automatic* style names (`P122`); each automatic style has a
  `style:parent-style-name` pointing at the named style (`SubHeading`).
  Parsers must resolve automatic → named styles before filtering; matching on
  literal `P122` would be release-specific.
- Body content nests inside `text:section` elements (the books use
  multi-column sections), so parsers must walk sections recursively, not just
  iterate the body's direct children.
- Page numbers are a *layout* artifact and do not exist in `content.xml`.
  Page provenance therefore comes from the Monster Index, not from the books.

## Stat block format (identical across all three books)

A monster entry is:

1. **Heading paragraph** — named style `SubHeading` (core) or
   `SubHeading - Field Guide Monster Name` (both field guides).
2. **Stat table** — a 10-row label/value table, one label column plus one
   value column *per variant*. Multi-variant tables have an extra first row:
   empty cell, then variant names (`Normal ┃ Giant`, `Staff ┃ Device ┃ Spell`).
3. **Prose paragraphs** (`Text body`) until the next heading. May include
   sub-tables (e.g. dragon age tables) introduced by `TableTitle` paragraphs.

Row labels, in fixed order (one FG1 table has typo `No of Attacks:`):

    Armor Class: / Hit Dice: / No. of Attacks: / Damage: / Movement: /
    No. Appearing: / Save As: / Morale: / Treasure Type: / XP:

Census: core 182 stat tables (165 single-variant, 17 multi), FG1 184, FG2 189.
One core table stacks two 10-row blocks vertically (rows 11–21 repeat the
labels); one FG2 dragon age table matches a naive "contains Armor Class"
search — parsers must key on the label *column*, not cell text anywhere.

### Family headings without tables

Some headings introduce a family with prose only, then per-variant headings
follow, each with its own table: `Dragon` → `Dragon, Black` …; `Elemental*` →
`Elemental, Air*` …; `Bear` → `Bear, Black` …. Rule: a heading with no stat
table before the next heading is grouping metadata, not a monster record.

### Non-monster headings in the monster style

FG1 r42 has `Terms Used In This Work` in the monster-name style. Core's
`SubHeading` style is used across the whole book, so core parsing must be
bounded to Part 6 (between main headings `Monster Descriptions` and
`PART 7: TREASURE`). Headings without stat tables fall out naturally via the
family rule, but explicit skip-lists may still be needed.

## Notation inside values (all needs raw-alongside-parsed)

- **Name asterisk** (`Wight*`, `Elemental, Air*`): monster can only be hit by
  special (silver/magical) weapons. Part of the printed name; semantically a
  flag.
- **Hit dice**: `4`, `1+1`, `1-1`, `1 Hit Point`, `1d4 Hit Points`, `½`,
  ranges (`18 to 20`), asterisks for XP special-ability bonus (`7**`,
  `8*`), explicit attack-bonus overrides (`12* (+10)`).
- **Armor class**: `† = hit only by silver or magical weapons`,
  `‡ = hit only by magical weapons`, parenthesized value = unarmored
  (`15 (11)`), annotations like `17 ‡ (see below)`.
- **Movement**: multiple modes with encounter movement in parens:
  `40' (10') / Fly 120' (40')`, `10' Swim 60'`, `30' Glide 90' Climb 20'`.
- **No. Appearing**: dice with contexts: `1d6, Wild 2d4, Lair 2d4` (comma
  and space variants both occur: `5d10,Wild 5d10`).
- **Save As**: `Fighter: 4`, `Normal Man`, `Magic-User: 8`,
  `Fighter: 7 (as Hit Dice)`.
- **XP**: plain numbers with thousands separators (`1,015`), annotated
  (`360*`).
- **Treasure Type**: `None`, letters (`H`), compound (`Q, R each; D in lair`).
- **Morale**: usually a number, sometimes conditional (`8 or 12`).

## The Monster Index (the oracle)

Structure: four `text:section`s — intro, **by Hit Dice** listing, **alphabetical**
listing, OGL text. Listings are paragraphs of named style `Page Listing`:
monster name, `text:tab`, then a page reference `[CFG]\d+` (C = core,
F = FG1, G = FG2). Names may end in literal dot-leader periods that must be
stripped (`Hawk, Normal.`). The alphabetical section has exactly **632**
entries: C=205, F=229, G=198.

Index names are mostly *variant-level* (`Dragon, Black`, `Wolf, Dire`,
`Elemental, Air (Device)`) while book headings are sometimes *entry-level*
(`Wolf` with Normal/Dire columns). Index↔record resolution has to handle:

- **Variant splits**: index `Wolf, Normal` + `Wolf, Dire` → one book table
  with two columns. (Index C=205 vs. 187 core headings.)
- **Combined entries**: index `Rat, Normal and Giant` is a *single* entry for
  a two-variant table.
- **Cross-listings**: `Alicorn (and Unicorn)` and `Unicorn (and Alicorn)`
  both → C123, the same book entry.
- **Split of "(and X)" headings**: book heading `Aboleth (and Skum)` but
  index lists `Aboleth` → F2 and `Skum` → F2 separately. Same for
  `Faun (and Ibix)`, `Zombraire (and Skeletaire)`, `Bat (and Bat, Giant)`,
  `Dragophant (and Alpha)`, `Mink (and Giant Mink)`.
- **Inverted names**: `Ape, Carnivorous` style is the norm in both index and
  books; sort order in the index follows the printed inverted form.
- **Annotation suffixes**: index names keep the special-weapon asterisk
  (`Advi, Avenger*`).

## Version skew (current, must be resolved before release)

The index r7 states its pages are correct for core r107 / FG1 r31 / FG2 r32.
Our FG1 is r42 and FG2 is r49, so some monsters in those books are absent
from the index (added after r31/r32), and some page numbers have drifted.
Expected consequences, to quantify in Milestone 2:

- FG headings with no index entry → coverage-gap report, not CI failure,
  until a matching index release is obtained.
- Page numbers for F/G entries are treated as "as of the index's stated
  releases" in provenance.

The internally consistent pairing is index r7 ↔ core r107, which is what the
first end-to-end build should treat as authoritative.

## Weird cases to carry into schema design

- Multi-variant entries: dragons (7 core types + age tables), elementals
  (type × summoning method matrix — index treats *each cell* as an entry),
  bears, whales, giants, "Rat, Normal and Giant".
- Family intro prose (Dragon, Elemental) that applies to all variants.
- Sub-tables inside entries (dragon age tables, vampire tables).
- Monsters duplicated across books: none found yet at identical names, but
  cross-listed names within a book exist (Alicorn/Unicorn).
- Stat values spanning columns (`-- special --` spans all three elemental
  columns).
- The core "Caveman"-style stacked table (two stat blocks in one table).
