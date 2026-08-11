# Source analysis

Findings from inspecting the ODT source documents, maintained as the sources
move to newer releases. See `sources/manifest.toml` for exact releases and
hashes. The source documents are provided manually: download them from the
official downloads page, https://www.basicfantasy.org/downloads.html, into
`sources/odt/` (`extract/verify.py` checks them against the manifest).

## Documents

| Document | Release | License (per front matter) | Notes |
|---|---|---|---|
| Core Rules, 4th Edition | r142 | CC BY-SA 4.0 (textual material) | Dedicated `MonsterHeading` style |
| Field Guide vol. 1, 2nd Edition | r45 | OGL 1.0a | |
| Field Guide vol. 2 | r49 | OGL 1.0a | |
| Monster Index | r7 | OGL 1.0a | Pages keyed to core r107 / FG1 r31 / FG2 r32 |

**Licensing is mixed and per-book.** The 4th Edition core distributes its
textual material under CC BY-SA 4.0 (artwork is separately owned and is not
extracted); the Field Guides and the index are Open Game Content under OGL
1.0a. `LICENSE.data` reflects both, and each record's `provenance.book`
determines which applies. License terms differ between editions of the same
book, so upgrading a source in the manifest requires re-verifying its front
matter.

## ODT mechanics

- An ODT is a zip; `content.xml` holds the document body, `styles.xml` the
  named styles, `meta.xml` title/dates. Only `content.xml` is needed for
  parsing.
- Paragraphs carry *automatic* style names (`P122`); each automatic style has
  a `style:parent-style-name` pointing at the named style (`MonsterHeading`).
  Parsers resolve automatic → named styles (with `_XX_` hex decoding) before
  filtering; matching on literal automatic names would be release-specific.
- Body content nests inside `text:section` elements (multi-column layout), so
  parsers walk sections recursively.
- Page numbers are a *layout* artifact and do not exist in `content.xml`.
  Page provenance therefore comes from the Monster Index, not from the books.

## Stat block format

A monster entry is:

1. **Heading paragraph** — named style `MonsterHeading` (core 4E) or
   `SubHeading - Field Guide Monster Name` (field guides; a few monsters use
   plain `SubHeading`, and one FG2 heading is a mis-styled body paragraph the
   parser recovers by splitting at a second stat table).
2. **Stat table** — a 10-row label/value table, one label column plus one
   value column *per variant*. Multi-variant tables have an extra first row:
   empty cell, then variant names (`Normal ┃ Giant`, `Staff ┃ Device ┃
   Spell`, `Giant ┃ Huge ┃ Large`).
3. **Prose paragraphs** until the next heading, possibly with sub-tables
   (dragon age tables) introduced by `TableTitle` paragraphs.

Row labels, in fixed order (one FG1 table has typo `No of Attacks:`):

    Armor Class: / Hit Dice: / No. of Attacks: / Damage: / Movement: /
    No. Appearing: / Save As: / Morale: / Treasure Type: / XP:

Census: core r142 has 221 `MonsterHeading` entries yielding 258 variant
records; FG1 r45 yields 204; FG2 r49 yields 192. After cross-book merging
(below): 638 records.

Known irregularities the parser handles:

- **Beasts of Burden** (core): one table with two vertically stacked variant
  blocks (7 variants), no Treasure Type row.
- The **Bison** column's No. Appearing cell is blank in print — the stat is
  omitted from that record rather than stored empty.
- Values spanning columns (`– 1 horn/head butt or 1 trample –`) reach every
  variant via table-span expansion.

### Family headings without tables

A heading with prose but no stat table introduces a family (`Dragon`,
`Elemental`, `Bear`); the per-variant entries follow, each with its own
table. The family's intro prose is prepended to each member's description,
and members get `family` grouping metadata. Multi-variant tables also form a
family from their own heading (`Wolf` → wolf-normal, wolf-dire).

### Cross-book duplicates

The 4th Edition core absorbed a number of Field Guide monsters (the
Cold/Lightning/Metal/Wood elementals, two salamanders, Zombraire/Skeletaire).
The same monster extracted from two books keeps **one record** — core wins —
with the other printings noted in `provenance.duplicated_in` and their index
entries carried along. Naming for such records consults the index across
books so both printings produce the same id.

## Notation inside values (all kept raw-alongside-parsed)

- **Special-weapon requirement**: the field guides mark it with an asterisk
  after the monster name (`Wight*`); the 4E core marks it on Armor Class as
  `(s)` (silver or magic) / `(m)` (magic only), and older printings used
  daggers (`†`/`‡`). All three notations parse to the same
  `flags.special_weapon_required` and `armor_class.hit_only_by`.
- **Hit dice**: `4`, `1+1`, `1-1`, `1 Hit Point`, `1d4 Hit Points`, `½`,
  ranges (`18 to 20`), XP-bonus asterisks (`7**`), attack-bonus overrides
  (`12* (+10)`).
- **Armor class**: parenthesized unarmored value (`15 (11)`), annotations
  (`17 ‡ (see below)`).
- **Movement**: multiple modes with encounter movement in parens:
  `40' (10') / Fly 120' (40')`, `30' Glide 90' Climb 20'`.
- **No. Appearing**: contexts: `1d6, Wild 2d4, Lair 2d4` (spacing varies).
- **Save As**: `Fighter: 4`, `Normal Man`, `Fighter: 7 (as Hit Dice)`.
- **XP**: thousands separators (`1,015`), annotations (`360*`).
- **Treasure Type**: `None`, letters, compound (`Q, R each; D in lair`).
- **Morale**: usually a number, sometimes conditional (`8 or 12`).

## The Monster Index (the oracle)

Four `text:section`s — intro, by-Hit-Dice listing, **alphabetical listing**
(the oracle), OGL text. Listings are `Page Listing` paragraphs: name, tab,
`[CFG]\d+` reference (C = core, F = FG1, G = FG2). The alphabetical section
has exactly **632** entries: C=205, F=229, G=198.

Index names are mostly variant-level while book headings are sometimes
entry-level; resolution handles variant splits, combined entries
(`Rat, Normal and Giant`), cross-listings (`Alicorn (and Unicorn)` /
`Unicorn (and Alicorn)`; `Skeletaire (Zombraire)`), inverted names, and
`(and X)` heading splits. See `extract/monsters.py` for the tiered matching.

## Index ↔ book drift

The index r7 states its pages are correct for core r107 / FG1 r31 / FG2 r32,
all earlier than the current sources. Consequences, all explicit in the data:

- Page numbers are "as of" the index's stated releases; each record carries
  `page_valid_for_release` alongside `book_release` so the gap is visible.
- Monsters added after the index (most of the 4E core additions) are listed
  with reasons in `[known_missing_from_index]` in `data/index-aliases.toml`.
- Renames between index and current books are resolved in `[aliases]`
  (e.g. Assassin Vine → Strangle Vine, Displacer → Deceiver, the
  Nazgorean respelling, the 4E terrain-named dragons).
- Monsters no longer present in any source (Caveman, Gold Dragon) are
  documented in `[removed_from_sources]`.

The build fails if any entry in those tables stops being true — that is the
signal an upstream release or a newer index resolved the drift.
