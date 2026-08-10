# Schema changelog

Semver applies to the data contract: **major** = field removed or renamed,
**minor** = anything added, **patch** = value corrections only.

## v1 (unreleased)

Initial schema: `monster.json`, `provenance.json`, `dice.json`.

- Flat variant-level records with `family` grouping metadata.
- `name` / `sort_name` / `id` naming triple; ids permanent once published.
- Raw-alongside-parsed for all ten stat fields; `raw` required everywhere,
  parsed fields nullable.
- Provenance per record with index-based page numbers and `index_names`.
- `{"meta": ..., "data": ...}` envelope on all published files.
