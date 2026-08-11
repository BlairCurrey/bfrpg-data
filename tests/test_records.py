"""Invariant tests over the committed raw records (data/raw/monsters/).

These are the extraction acceptance tests: schema validity, oracle coverage
in both directions, id/name discipline, and spot checks of known monsters.
"""

import json
import tomllib
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def records():
    return {
        p.stem: json.loads(p.read_text())
        for p in (ROOT / "data" / "raw" / "monsters").glob("*.json")
    }


@pytest.fixture(scope="module")
def index():
    return json.loads((ROOT / "data" / "index.json").read_text())


@pytest.fixture(scope="module")
def aliases():
    return tomllib.loads((ROOT / "data" / "index-aliases.toml").read_text())


def test_expected_count(records):
    # 605 records from core r107 + FG1 r42 + FG2 r49; changes deliberately
    assert len(records) == 605


def test_all_schema_valid(records):
    schemas = {}
    for p in (ROOT / "schemas" / "v1").glob("*.json"):
        s = json.loads(p.read_text())
        schemas[s["$id"]] = s
    registry = Registry().with_resources((k, Resource.from_contents(v)) for k, v in schemas.items())
    v = Draft202012Validator(
        schemas["tag:bfrpg-data,2026:schemas/v1/monster.json"], registry=registry
    )
    errors = [f"{rid}: {e.message}" for rid, r in records.items() for e in v.iter_errors(r)]
    assert not errors, errors[:10]


def test_every_index_entry_has_a_record(records, index):
    covered = {n for r in records.values() for n in r["provenance"]["index_names"]}
    missing = [e["name"] for e in index["data"] if e["name"] not in covered]
    assert not missing, missing


def test_every_record_in_index_or_documented(records, aliases):
    gaps = aliases.get("known_missing_from_index", {})
    problems = []
    for rid, r in records.items():
        if not r["provenance"]["index_names"] and rid not in gaps:
            problems.append(rid)
    assert not problems, problems


def test_ids_match_filenames_and_pattern(records):
    import re

    for rid, r in records.items():
        assert r["id"] == rid
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", rid), rid


def test_raw_never_empty(records):
    for rid, r in records.items():
        for key, stat in r["stats"].items():
            assert stat["raw"].strip(), f"{rid}: empty raw in {key}"


def test_known_monsters(records):
    ape = records["ape-carnivorous"]
    assert ape["name"] == "Ape, Carnivorous"
    assert ape["stats"]["armor_class"]["value"] == 14
    assert ape["stats"]["hit_dice"]["value"] == 4
    assert ape["provenance"]["book"] == "core"
    assert ape["family"] is None

    dire = records["wolf-dire"]
    assert dire["family"] == {"id": "wolf", "name": "Wolf"}
    assert dire["provenance"]["variant_label"] == "Dire"
    assert dire["stats"]["damage"]["raw"] == "2d4"

    black = records["dragon-black"]
    assert black["family"]["id"] == "dragon"
    assert black["stats"]["hit_dice"]["special_ability_stars"] == 2
    # family intro prose is prepended to member descriptions
    assert any("age categories" in p for p in black["description"][:2])

    wight = records["wight"]
    assert wight["flags"]["special_weapon_required"] is True

    elem = records["elemental-air-staff"]
    assert elem["provenance"]["variant_label"] == "Staff"
    assert elem["family"]["id"] == "elemental"
    assert elem["stats"]["armor_class"]["hit_only_by"] == "magic"

    # '(and X)' heading split into standalone records
    assert records["aboleth"]["provenance"]["heading"] == "Aboleth (and Skum)"
    assert records["skum"]["provenance"]["heading"] == "Aboleth (and Skum)"

    # combined index entry resolves to both variants
    for rid in ("rat-normal", "rat-giant"):
        assert "Rat, Normal and Giant" in records[rid]["provenance"]["index_names"]

    # mis-styled heading recovered
    assert "wolpertinger" in records

    # cross-listed twins carry the index page
    assert records["unicorn"]["provenance"]["page"] == 123
    assert records["alicorn"]["provenance"]["page"] == 123


def test_family_grouping(records):
    dragons = [r for r in records.values() if r["family"] and r["family"]["id"] == "dragon"]
    # 7 core types (black, blue, gold, green, red, sea, white) + FG additions
    assert len(dragons) >= 7
    core_dragons = [r for r in dragons if r["provenance"]["book"] == "core"]
    assert len(core_dragons) == 7


def test_no_stats_lost(records):
    # every record parsed all ten stats except the documented exceptions
    # (Beasts of Burden has no Treasure Type row)
    for rid, r in records.items():
        expected = 10
        if rid in ("camel", "donkey", "horse-draft", "horse-riding", "horse-war", "mule", "pony"):
            expected = 9
        assert len(r["stats"]) == expected, f"{rid}: {sorted(r['stats'])}"
