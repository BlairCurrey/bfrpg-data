# Schema notes (v1)

Design decisions behind `schemas/v1/`, in the order they were made.

## Record granularity: one record per stat column

A **record** is one statistically distinct monster — one value column of one
stat table. The printed sources have three levels:

1. *Family*: a heading with prose and no stat table (`Dragon`, `Elemental*`,
   `Bear`), followed by per-variant entries.
2. *Entry*: a heading with a stat table (`Wolf`, `Dragon, Black`,
   `Aboleth (and Skum)`).
3. *Variant*: a value column in a multi-variant table (`Normal`/`Dire`).

Downstream apps overwhelmingly want a flat list they can filter ("all 4 HD
monsters", "everything in core"), so variants are **separate top-level
records**, not nested. Grouping survives as `family: {id, name}`:

- Variants of a multi-variant table get the entry heading as family
  (`wolf-normal`, `wolf-dire` → family `wolf`).
- Entries under a family heading get that heading as family
  (`dragon-black` → family `dragon`; the family's intro prose is prepended
  to each member's `description`).
- Standalone monsters have `family: null`.

The alternative — one record per printed entry with nested variants — was
rejected because every consumer poll of similar datasets (MTGJSON,
5e SRD JSON) shows filtering flat lists is the dominant access pattern, and
nesting forces every consumer to write the flattening code we could have
written once. The Monster Index agrees: it lists variants as first-class
entries (`Elemental, Air (Device)` is its own line).

## Naming: three fields

- `name` — display name as printed, inverted form and all
  (`Ape, Carnivorous`). For variant records the name is composed from the
  printed heading and column label following the index's own conventions
  (`Wolf` + `Dire` → `Wolf, Dire`), and validated against the index, so
  composition is parser logic, not hand-written data.
- `sort_name` — lowercased, punctuation-stripped ordering key matching the
  printed index order.
- `id` — permanent slug: lowercase `name`, special-weapon asterisk dropped,
  non-alphanumerics collapsed to single hyphens (`Elemental, Air (Staff)` →
  `elemental-air-staff`). Published ids are never renamed or reissued; a
  wrong id gets an entry in `data/aliases.json` mapping old → new.

The special-weapon marker is *not* part of `name`; it is parsed to
`flags.special_weapon_required`. It is notation, not a name — the field
guides print it as a name asterisk (`Wight*`), the 4E core as `(s)`/`(m)` on
Armor Class — and two spellings of the same monster would otherwise produce
two ids.

## Raw-alongside-parsed

Every interpreted stat is an object with a required `raw` — the exact
printed string — plus nullable parsed fields. Parsing is lossy and the
sources are inconsistent (`5d10,Wild 5d10` vs `1d6, Wild 2d4`); when a value
resists structuring the parsed fields are null and `raw` remains
authoritative. **The build never fails because a value is weird; it fails
only when a value is missing.** Audits diff `raw` against re-rendered parsed
values to find parser bugs.

Field-specific notes:

- `hit_dice`: handles `4`, `1+1` (`value` + `modifier`), `1 Hit Point`
  (`hit_points`), `1d4 Hit Points` (`hit_points_dice`), `½` (`value: 0.5`),
  `7 to 9` (`range`), XP asterisks (`special_ability_stars`), and attack-
  bonus overrides `12* (+10)` (`attack_bonus`).
- `armor_class`: parenthesized unarmored AC, ranges (`18 to 20`), and the
  special-weapon notations of both editions: `†`/`(s)` → `hit_only_by:
  "silver_or_magic"`, `‡`/`(m)` → `"magic"`.
- `movement`: ordered `modes`; the unlabeled first mode is `walk`;
  parenthesized values are `encounter_feet`.
- `no_appearing`: `dungeon` (unlabeled first value) / `wild` / `lair`.
- `treasure_type`: `types` is the list of letters, `[]` for `None`, null
  when qualifiers make letter extraction misleading.
- `attacks`/`damage`: best-effort `parsed` arrays, null for `-- special --`
  and friends.

`stats.treasure_type` and `stats.no_appearing` are optional (not in
`required`): at least one printed stat block omits the Treasure Type row
entirely (Beasts of Burden), and one prints a blank No. Appearing cell (the
Bison column). A blank cell is an absent stat, not an empty value.

## Cross-book duplicates

When the same monster is printed in two books (the 4E core absorbed several
Field Guide monsters), the dataset keeps **one record** — the core printing —
with the other books listed in `provenance.duplicated_in` and their index
entries merged into `index_names`. Record naming consults the index across
books so both printings compose the same id and can be recognized as one
monster.

## Provenance

Each record carries `provenance`: source `book` + `book_release` it was
parsed from, the printed `heading` and `variant_label` it came from (which
makes every record auditable back to its table cell), the page number *per
the Monster Index* with `page_valid_for_release`, and the `index_names` that
resolve to it. Page numbers are layout artifacts that don't exist in
`content.xml`, so the index is the only page source; when the index lags the
book release the mismatch is visible as `page_valid_for_release !=
book_release`, and records missing from the index have `page: null` and
`index_names: []`. Consumers filter core-only with
`provenance.book == "core"`.

## Envelope

Every published file is `{"meta": {...}, "data": ...}` (the MTGJSON
convention). `meta` carries `dataset_version` (semver of the data contract),
`schema_version` (`v1`), `built_at` (ISO timestamp, injected at build time —
committed files under `data/` have no timestamp so regeneration is
diff-stable), and `sources` (the exact book releases + sha256 from the
manifest). Records inside `data` never repeat this information except
`provenance.book_release`, which is per-record because books can be updated
independently.

## Schema `$id`s

Schemas use `tag:` URIs (`tag:bfrpg-data,2026:schemas/v1/monster.json`) —
stable, resolvable-nowhere-by-design identifiers, loaded into a local
registry at validation time. An `https://` `$id` would imply a hosting
commitment the project hasn't made; if one is made later, adding `$id`
aliases is a minor version bump.

## Extension to items (v2)

Nothing monster-specific leaks into `dice.json` or `provenance.json`;
`schemas/v1/item.json` + `extract/items.py` + `data/raw/items/` slot in
without restructuring.
