"""Generate types from the JSON Schema — never hand-written, in both languages.

1. Dereference schemas/v1/*.json (tag: URIs) into one self-contained schema:
   dist/schema-bundled.json
2. TypeScript: npx json-schema-to-typescript → dist/types/index.d.ts
3. Python: datamodel-code-generator (pydantic v2) → dist/types/models.py

Usage: uv run python build/gen_types.py
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = ROOT / "schemas" / "v1"
DIST = ROOT / "dist"
MONSTER_ID = "tag:bfrpg-data,2026:schemas/v1/monster.json"

Schema = dict[str, Any]


def load_schemas() -> dict[str, Schema]:
    out: dict[str, Schema] = {}
    for p in SCHEMA_DIR.glob("*.json"):
        s = json.loads(p.read_text())
        out[s["$id"]] = s
    return out


def deref(node: Any, schemas: dict[str, Schema], base_id: str) -> Any:
    """Inline every cross-document $ref. Same-document refs (#/$defs/...) are
    rewritten against the bundled root, which keeps a copy of each source
    document's $defs under a namespaced key."""
    if isinstance(node, dict):
        if "$ref" in node and isinstance(node["$ref"], str):
            ref = node["$ref"]
            if ref.startswith("#"):
                doc_id, frag = base_id, ref[1:]
            else:
                doc_id, _, frag = ref.partition("#")
            target: Any = schemas[doc_id]
            for part in [p for p in frag.split("/") if p]:
                target = target[part]
            resolved = deref(copy.deepcopy(target), schemas, doc_id)
            extra = {k: v for k, v in node.items() if k != "$ref"}
            if isinstance(resolved, dict):
                return {**resolved, **extra}
            return resolved
        return {k: deref(v, schemas, base_id) for k, v in node.items()}
    if isinstance(node, list):
        return [deref(v, schemas, base_id) for v in node]
    return node


def main() -> int:
    schemas = load_schemas()
    bundled: Schema = deref(copy.deepcopy(schemas[MONSTER_ID]), schemas, MONSTER_ID)
    bundled.pop("$id", None)
    bundled["title"] = "Monster"
    DIST.mkdir(exist_ok=True)
    bundle_path = DIST / "schema-bundled.json"
    bundle_path.write_text(json.dumps(bundled, indent=2, ensure_ascii=False) + "\n")

    types_dir = DIST / "types"
    types_dir.mkdir(exist_ok=True)

    ts = subprocess.run(
        [
            "npx",
            "--yes",
            "json-schema-to-typescript",
            str(bundle_path),
            "--bannerComment",
            "/* Generated from schemas/v1/monster.json — do not edit. */",
        ],
        capture_output=True,
        text=True,
    )
    if ts.returncode != 0:
        print(ts.stderr, file=sys.stderr)
        return 1
    (types_dir / "index.d.ts").write_text(ts.stdout)

    py = subprocess.run(
        [
            "uv",
            "run",
            "datamodel-codegen",
            "--input",
            str(bundle_path),
            "--input-file-type",
            "jsonschema",
            "--output-model-type",
            "pydantic_v2.BaseModel",
            "--target-python-version",
            "3.11",
            "--disable-timestamp",
            "--output",
            str(types_dir / "models.py"),
        ],
        capture_output=True,
        text=True,
    )
    if py.returncode != 0:
        print(py.stderr, file=sys.stderr)
        return 1

    print(f"generated {types_dir / 'index.d.ts'} and {types_dir / 'models.py'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
