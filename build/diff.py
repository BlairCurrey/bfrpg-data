"""Diff the freshly built dist/bestiary.json against the previous release.

Produces:
- dist/diff.json         machine-readable: added/removed ids, field-level
                         value changes per record, schema-version changes
- dist/RELEASE_NOTES.md  human-readable summary generated from the diff

Also enforces id permanence: any id present in the previous release and
missing from this build must have an alias in data/aliases.json, or the
release fails.

Usage: uv run python build/diff.py <previous-bestiary.json>
       uv run python build/diff.py --none   (first release: empty diff)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def flatten(obj, prefix="") -> dict[str, object]:
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(obj, list):
        out[prefix] = json.dumps(obj, ensure_ascii=False, sort_keys=True)
    else:
        out[prefix] = obj
    return out


def diff_records(old: dict, new: dict) -> dict:
    changes = {}
    fo, fn = flatten(old), flatten(new)
    for key in sorted(set(fo) | set(fn)):
        if fo.get(key) != fn.get(key):
            changes[key] = {"from": fo.get(key), "to": fn.get(key)}
    return changes


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2

    new = json.loads((DIST / "bestiary.json").read_text())
    new_by_id = {r["id"]: r for r in new["data"]}

    if sys.argv[1] == "--none":
        old_by_id: dict[str, dict] = {}
        old_meta = None
    else:
        old = json.loads(Path(sys.argv[1]).read_text())
        old_by_id = {r["id"]: r for r in old["data"]}
        old_meta = old["meta"]

    aliases = json.loads((ROOT / "data" / "aliases.json").read_text())["aliases"]

    added = sorted(set(new_by_id) - set(old_by_id))
    removed = sorted(set(old_by_id) - set(new_by_id))
    changed = {}
    for rid in sorted(set(old_by_id) & set(new_by_id)):
        c = diff_records(old_by_id[rid], new_by_id[rid])
        if c:
            changed[rid] = c

    unaliased = [rid for rid in removed if rid not in aliases]
    if unaliased:
        print("RELEASE BLOCKED: ids removed without an alias entry:", file=sys.stderr)
        for rid in unaliased:
            print(f"  {rid} (add to data/aliases.json)", file=sys.stderr)
        return 1

    diff = {
        "previous_version": old_meta["dataset_version"] if old_meta else None,
        "new_version": new["meta"]["dataset_version"],
        "previous_sources": old_meta["sources"] if old_meta else None,
        "new_sources": new["meta"]["sources"],
        "added": added,
        "removed": [{"id": rid, "alias": aliases[rid]} for rid in removed],
        "changed": changed,
    }
    (DIST / "diff.json").write_text(
        json.dumps(diff, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    lines = [f"# bfrpg-data {new['meta']['dataset_version']}", ""]
    src = ", ".join(f"{k} r{v['release']}" for k, v in new["meta"]["sources"].items())
    lines += [f"Built from: {src}", ""]
    lines += [
        f"**{len(new_by_id)} monsters** ({len(added)} added, {len(removed)} removed, "
        f"{len(changed)} changed)",
        "",
    ]
    if added:
        lines += ["## Added", ""]
        lines += [f"- `{rid}` — {new_by_id[rid]['name']}" for rid in added]
        lines += [""]
    if removed:
        lines += ["## Removed (aliased)", ""]
        lines += [
            f"- `{r['id']}` → `{r['alias']['new_id']}`: {r['alias']['reason']}"
            for r in diff["removed"]
        ]
        lines += [""]
    if changed:
        lines += ["## Changed", ""]
        for rid, c in changed.items():
            fields = ", ".join(sorted({k.split(".")[0] for k in c}))
            lines += [f"- `{rid}`: {fields}"]
        lines += [""]
    (DIST / "RELEASE_NOTES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"diff: +{len(added)} -{len(removed)} ~{len(changed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
