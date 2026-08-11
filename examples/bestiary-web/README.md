# bestiary-web

A single-file, zero-dependency web viewer for the bestiary: sortable/filterable
list view (search, book, HD, special-weapon flag) and a detail view with the
full stat block, description, sub-tables, and provenance. Deep-linkable:
`#/m/goblin` opens a monster directly.

Like `bestiary-cli`, it consumes the **published** artifact from the jsDelivr
CDN by default, so it exercises the real publish path. Override the source
with `?src=`.

## Run against a local build

Serve the repo root (one server covers both the page and the data):

```sh
cd ~/code/bfrpg-data
uv run python build/build.py        # if dist/ is missing
python3 -m http.server 8000
```

Then open:

    http://localhost:8000/examples/bestiary-web/?src=/dist/bestiary.json

## Run against the published dataset

Once `@bfrpg/data` is on npm, just serve or host the file with no query
string — it reads `https://cdn.jsdelivr.net/npm/@bfrpg/data@latest/bestiary.json`.
