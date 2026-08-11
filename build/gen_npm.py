"""Assemble the bfrpg-data npm package in dist/npm/.

Zero runtime dependencies: JSON data files, generated index.d.ts, and exports
subpaths so `bfrpg-data/monsters/goblin.json` works. npm publication also
provides the versioned CDN via jsDelivr. The SQLite artifact stays on GitHub
Releases — it does not belong in node_modules.

Run after build.py and gen_types.py. Usage: uv run python build/gen_npm.py
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
PKG = DIST / "npm"


def main() -> int:
    version = (ROOT / "VERSION").read_text().strip()
    if PKG.exists():
        shutil.rmtree(PKG)
    PKG.mkdir(parents=True)

    shutil.copy(DIST / "bestiary.json", PKG / "bestiary.json")
    shutil.copy(DIST / "bestiary.ndjson", PKG / "bestiary.ndjson")
    shutil.copytree(DIST / "monsters", PKG / "monsters")
    shutil.copy(DIST / "types" / "index.d.ts", PKG / "index.d.ts")
    shutil.copy(DIST / "schema-bundled.json", PKG / "schema.json")
    shutil.copy(ROOT / "LICENSE.data", PKG / "LICENSE")
    shutil.copy(ROOT / "ATTRIBUTION.md", PKG / "ATTRIBUTION.md")

    (PKG / "index.js").write_text('module.exports = require("./bestiary.json");\n')

    package_json = {
        "name": "bfrpg-data",
        "version": version,
        "description": (
            "Basic Fantasy RPG monster dataset, extracted from the official "
            "source documents. Data files only, zero dependencies."
        ),
        "license": "SEE LICENSE IN LICENSE",
        "homepage": "https://github.com/BlairCurrey/bfrpg-data#readme",
        "repository": {"type": "git", "url": "git+https://github.com/BlairCurrey/bfrpg-data.git"},
        "keywords": ["bfrpg", "basic-fantasy", "rpg", "monsters", "bestiary", "dataset", "osr"],
        "main": "./index.js",
        "types": "./index.d.ts",
        "exports": {
            ".": {"types": "./index.d.ts", "default": "./index.js"},
            "./bestiary.json": "./bestiary.json",
            "./bestiary.ndjson": "./bestiary.ndjson",
            "./schema.json": "./schema.json",
            "./monsters/*": "./monsters/*",
            "./monsters/*.json": "./monsters/*.json",
        },
        "files": ["*"],
        "sideEffects": False,
    }
    (PKG / "package.json").write_text(json.dumps(package_json, indent=2) + "\n")

    readme = f"""# bfrpg-data

Basic Fantasy RPG monster dataset ({version}). Data files only — no code, no
dependencies. See the [project README](https://github.com/BlairCurrey/bfrpg-data)
for formats, schema, and attribution requirements.

> This is an unofficial community project, not affiliated with or endorsed by
> the Basic Fantasy Project or Chris Gonnerman.

```js
const bestiary = require("bfrpg-data");        // {{ meta, data }}
import goblin from "bfrpg-data/monsters/goblin.json";
```

CDN (jsDelivr): `https://cdn.jsdelivr.net/npm/bfrpg-data@{version}/bestiary.json`

Licensing is per source book (core records CC BY-SA 4.0, Field Guide records
OGL 1.0a) — see LICENSE and ATTRIBUTION.md.
"""
    (PKG / "README.md").write_text(readme)
    print(f"assembled dist/npm ({version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
