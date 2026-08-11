"""Build dist/ from data/raw + data/patches, with all validation gates.

Pipeline: load raw records → overlay patches → validate (schema, index
oracle both directions, duplicate ids) → emit artifacts:

- dist/bestiary.json      everything, envelope-wrapped
- dist/bestiary.ndjson    one record per line
- dist/monsters/<id>.json per-record, envelope-wrapped
- dist/bfrpg.sqlite       normalized table + FTS5 over name/description
- dist/SHA256SUMS

Any gate failure exits non-zero with every violation listed.

Usage: uv run python build/build.py
"""

from __future__ import annotations

import datetime
import hashlib
import json
import sqlite3
import sys
import tomllib
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "monsters"
PATCH_DIR = ROOT / "data" / "patches" / "monsters"
DIST = ROOT / "dist"
SCHEMA_DIR = ROOT / "schemas" / "v1"
MONSTER_SCHEMA_ID = "tag:bfrpg-data,2026:schemas/v1/monster.json"


class GateFailure(Exception):
    pass


def load_raw() -> dict[str, dict]:
    records = {}
    for p in sorted(RAW_DIR.glob("*.json")):
        r = json.loads(p.read_text())
        if r["id"] != p.stem:
            raise GateFailure(f"{p.name}: filename does not match id {r['id']!r}")
        if r["id"] in records:
            raise GateFailure(f"duplicate id {r['id']!r}")
        records[r["id"]] = r
    if not records:
        raise GateFailure(f"no raw records in {RAW_DIR}")
    return records


def deep_merge(target: dict, patch: dict, path: str, errors: list[str], raw_path: str) -> None:
    """Merge patch into target in place. A patch path must exist in the raw
    record and must change the value — a patch that no longer applies is the
    signal an upstream release fixed the data."""
    for key, val in patch.items():
        here = f"{path}.{key}" if path else key
        if key not in target:
            errors.append(f"{raw_path}: patch path '{here}' does not exist in raw record")
            continue
        if isinstance(val, dict) and isinstance(target[key], dict):
            deep_merge(target[key], val, here, errors, raw_path)
        elif target[key] == val:
            errors.append(
                f"{raw_path}: patch value at '{here}' equals the raw value "
                "(upstream fixed it — retire this patch)"
            )
        else:
            target[key] = val


def apply_patches(records: dict[str, dict]) -> list[str]:
    errors: list[str] = []
    if not PATCH_DIR.exists():
        return errors
    for p in sorted(PATCH_DIR.glob("*.json")):
        spec = json.loads(p.read_text())
        rid = spec.get("id", p.stem)
        reason = spec.get("reason", "").strip()
        if not reason:
            errors.append(f"{p.name}: patch has no reason")
        if rid not in records:
            errors.append(f"{p.name}: no raw record with id {rid!r}")
            continue
        deep_merge(records[rid], spec.get("patch", {}), "", errors, p.name)
    return errors


def validate_schema(records: dict[str, dict]) -> list[str]:
    schemas = {}
    for p in SCHEMA_DIR.glob("*.json"):
        s = json.loads(p.read_text())
        schemas[s["$id"]] = s
    registry = Registry().with_resources((k, Resource.from_contents(v)) for k, v in schemas.items())
    validator = Draft202012Validator(schemas[MONSTER_SCHEMA_ID], registry=registry)
    errors = []
    for rid, r in records.items():
        for e in validator.iter_errors(r):
            errors.append(f"{rid}: {e.message} at {'/'.join(map(str, e.absolute_path))}")
    return errors


def validate_oracle(records: dict[str, dict]) -> list[str]:
    index = json.loads((ROOT / "data" / "index.json").read_text())
    aliases_path = ROOT / "data" / "index-aliases.toml"
    known_gaps, removed = {}, {}
    if aliases_path.exists():
        cfg = tomllib.loads(aliases_path.read_text())
        known_gaps = cfg.get("known_missing_from_index", {})
        removed = cfg.get("removed_from_sources", {})

    errors = []
    covered = {n for r in records.values() for n in r["provenance"]["index_names"]}
    for e in index["data"]:
        if e["name"] in covered:
            if e["name"] in removed:
                errors.append(
                    f"index entry {e['name']!r} is listed in [removed_from_sources] "
                    "but now has a record — retire the entry"
                )
        elif e["name"] not in removed:
            errors.append(f"index entry {e['name']!r} ({e['book']}) has no record")

    for rid, r in records.items():
        has_index = bool(r["provenance"]["index_names"])
        if not has_index and rid not in known_gaps:
            errors.append(
                f"record {rid!r} is not in the index and not in "
                "[known_missing_from_index] in data/index-aliases.toml"
            )
        if has_index and rid in known_gaps:
            errors.append(
                f"record {rid!r} is listed in [known_missing_from_index] but now "
                "matches the index — retire the entry"
            )
    return errors


def build_meta(count: int) -> dict:
    manifest = tomllib.loads((ROOT / "sources" / "manifest.toml").read_text())
    version = (ROOT / "VERSION").read_text().strip()
    sources = {
        key: {
            "title": b["title"],
            "release": b["release"],
            "sha256": b["sha256"],
            "license": b["license"],
        }
        for key, b in manifest["books"].items()
    }
    return {
        "dataset": "bfrpg-data",
        "dataset_version": version,
        "schema_version": "v1",
        "license": (
            "Mixed, by source book (see LICENSE.data): core records CC BY-SA 4.0; "
            "Field Guide records OGL 1.0a"
        ),
        "built_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "count": count,
        "sources": sources,
    }


def emit_json(records: list[dict], meta: dict) -> None:
    (DIST / "bestiary.json").write_text(
        json.dumps({"meta": meta, "data": records}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    with (DIST / "bestiary.ndjson").open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    per = DIST / "monsters"
    per.mkdir(parents=True, exist_ok=True)
    for r in records:
        (per / f"{r['id']}.json").write_text(
            json.dumps({"meta": meta, "data": r}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def emit_sqlite(records: list[dict], meta: dict) -> None:
    path = DIST / "bfrpg.sqlite"
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE monsters (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            sort_name TEXT NOT NULL,
            book TEXT NOT NULL,
            page INTEGER,
            family_id TEXT,
            family_name TEXT,
            special_weapon_required INTEGER NOT NULL,
            armor_class INTEGER,
            hit_dice REAL,
            hit_dice_raw TEXT,
            special_ability_stars INTEGER,
            movement_raw TEXT,
            no_appearing_raw TEXT,
            save_as_raw TEXT,
            morale INTEGER,
            treasure_type_raw TEXT,
            xp INTEGER,
            record JSON NOT NULL
        );
        CREATE INDEX idx_monsters_book ON monsters(book);
        CREATE INDEX idx_monsters_family ON monsters(family_id);
        CREATE INDEX idx_monsters_xp ON monsters(xp);
        CREATE VIRTUAL TABLE monsters_fts USING fts5(
            id UNINDEXED, name, description
        );
        """
    )
    for k, v in meta.items():
        con.execute(
            "INSERT INTO meta VALUES (?, ?)",
            (k, v if isinstance(v, str) else json.dumps(v)),
        )
    for r in records:
        s, prov, fam = r["stats"], r["provenance"], r["family"]
        con.execute(
            "INSERT INTO monsters VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                r["id"],
                r["name"],
                r["sort_name"],
                prov["book"],
                prov["page"],
                fam["id"] if fam else None,
                fam["name"] if fam else None,
                int(r["flags"]["special_weapon_required"]),
                s["armor_class"]["value"],
                s["hit_dice"]["value"],
                s["hit_dice"]["raw"],
                s["hit_dice"]["special_ability_stars"],
                s["movement"]["raw"],
                s.get("no_appearing", {}).get("raw"),
                s["save_as"]["raw"],
                s["morale"]["value"],
                s.get("treasure_type", {}).get("raw"),
                s["xp"]["value"],
                json.dumps(r, ensure_ascii=False),
            ),
        )
        con.execute(
            "INSERT INTO monsters_fts VALUES (?,?,?)",
            (r["id"], r["name"], "\n".join(r["description"])),
        )
    con.commit()
    con.close()


def emit_datapackage(meta: dict) -> None:
    """Frictionless Data descriptor, so generic data tooling can read dist/."""
    dp = {
        "name": "bfrpg-data",
        "title": "Basic Fantasy RPG Monster Dataset",
        "version": meta["dataset_version"],
        "description": (
            "Monster records extracted from the Basic Fantasy RPG Core Rules, "
            "Field Guide volumes 1-2, and the BFRPG Monster Index."
        ),
        "homepage": "https://github.com/BlairCurrey/bfrpg-data",
        "licenses": [
            {
                "name": "CC-BY-SA-4.0",
                "title": "Creative Commons Attribution-ShareAlike 4.0 (core records)",
                "path": "https://creativecommons.org/licenses/by-sa/4.0/",
            },
            {
                "name": "OGL-1.0a",
                "title": "Open Game License v1.0a (Field Guide records)",
                "path": "https://github.com/BlairCurrey/bfrpg-data/blob/main/LICENSE.data",
            },
        ],
        "sources": [
            {"title": s["title"], "version": f"r{s['release']}"} for s in meta["sources"].values()
        ],
        "resources": [
            {
                "name": "bestiary",
                "path": "bestiary.json",
                "format": "json",
                "mediatype": "application/json",
                "description": "All monster records, envelope-wrapped ({meta, data}).",
            },
            {
                "name": "bestiary-ndjson",
                "path": "bestiary.ndjson",
                "format": "ndjson",
                "mediatype": "application/x-ndjson",
                "description": "One monster record per line.",
            },
            {
                "name": "bfrpg-sqlite",
                "path": "bfrpg.sqlite",
                "format": "sqlite",
                "mediatype": "application/vnd.sqlite3",
                "description": "Normalized monsters table plus FTS5 full-text index.",
            },
        ],
    }
    (DIST / "datapackage.json").write_text(
        json.dumps(dp, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def emit_checksums() -> None:
    lines = []
    for p in sorted(DIST.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS":
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            lines.append(f"{digest}  {p.relative_to(DIST)}")
    (DIST / "SHA256SUMS").write_text("\n".join(lines) + "\n")


def main() -> int:
    try:
        records = load_raw()
    except GateFailure as e:
        print(f"BUILD FAILED: {e}", file=sys.stderr)
        return 1

    failures = apply_patches(records)
    failures += validate_schema(records)
    failures += validate_oracle(records)
    if failures:
        print(f"BUILD FAILED ({len(failures)} violations):", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        return 1

    ordered = sorted(records.values(), key=lambda r: (r["sort_name"], r["id"]))
    meta = build_meta(len(ordered))
    DIST.mkdir(exist_ok=True)
    emit_json(ordered, meta)
    emit_sqlite(ordered, meta)
    emit_datapackage(meta)
    emit_checksums()
    print(f"built dist/: {len(ordered)} records, dataset {meta['dataset_version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
