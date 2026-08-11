# bestiary-web

A single-file, zero-dependency web viewer for the bestiary: sortable/filterable
list view (search, book, HD, special-weapon flag) and a detail view with the
full stat block, description, sub-tables, and provenance. Deep-linkable:
`#/m/goblin` opens a monster directly.

Like `bestiary-cli`, it consumes the **published** artifact from the jsDelivr
CDN by default (`https://cdn.jsdelivr.net/npm/bfrpg-data@latest/bestiary.json`),
so it exercises the real publish path. Override the source with `?src=`.

## Run against the published dataset (CDN)

The page just needs to be served over HTTP; the data comes from the CDN:

```sh
cd ~/code/bfrpg-data
python3 -m http.server 8000
```

Then open:

    http://localhost:8000/examples/bestiary-web/

Being a single static file, it can be hosted anywhere with no changes. It is
deployed to GitHub Pages by `.github/workflows/pages.yml`:

    https://blaircurrey.github.io/bfrpg-data/

## Run against a local build

Serve the repo root as above (one server covers both the page and the data),
build if `dist/` is missing (`uv run python build/build.py`), and open:

    http://localhost:8000/examples/bestiary-web/?src=/dist/bestiary.json
