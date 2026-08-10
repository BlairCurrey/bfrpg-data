"""Tests for the index oracle extraction.

These run against the committed data/index.json (regenerate with
``uv run python extract/index.py``) so CI catches drift between the
committed oracle and the extractor.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def index():
    return json.loads((ROOT / "data" / "index.json").read_text())


def test_count_matches_data(index):
    assert index["meta"]["count"] == len(index["data"])
    assert sum(index["meta"]["count_by_book"].values()) == index["meta"]["count"]


def test_expected_totals_for_r7(index):
    # Monster Index r7: 632 alphabetical entries. If the index release
    # changes, these numbers change deliberately, with a manifest update.
    assert index["meta"]["source"]["release"] == 7
    assert index["meta"]["count"] == 632
    assert index["meta"]["count_by_book"] == {"core": 205, "fg1": 229, "fg2": 198}


def test_no_duplicate_names(index):
    names = [e["name"] for e in index["data"]]
    assert len(names) == len(set(names))


def test_entry_shape(index):
    for e in index["data"]:
        assert e["book"] in ("core", "fg1", "fg2")
        assert isinstance(e["page"], int) and e["page"] > 0
        assert e["name"] == " ".join(e["name"].split())
        assert not e["name"].endswith(".")
        assert "\t" in e["raw"]


def test_known_entries(index):
    by_name = {e["name"]: e for e in index["data"]}
    assert by_name["Ape, Carnivorous"] == {
        "name": "Ape, Carnivorous",
        "book": "core",
        "page": 56,
        "raw": by_name["Ape, Carnivorous"]["raw"],
    }
    # dot-leader periods stripped from name, preserved in raw
    assert by_name["Dog, Normal"]["raw"] == "Dog, Normal.\tC69"
    # special-weapon asterisk is part of the printed name and is kept
    assert "Advi, Avenger*" in by_name
    # cross-listed pair are two distinct index entries at the same page
    assert by_name["Alicorn (and Unicorn)"]["page"] == by_name["Unicorn (and Alicorn)"]["page"]


def test_sorted_alphabetically_by_section(index):
    # entries appear in printed order; the printed order is alphabetical
    # ignoring case and punctuation within each letter group
    def key(name):
        return re.sub(r"[^a-z0-9 ]", "", name.lower())

    names = [key(e["name"]) for e in index["data"]]
    # allow small deviations from strict lexicographic order (the printed
    # index has a handful, e.g. inverted-name sorting quirks) but the list
    # must be broadly ordered — catches section-detection regressions
    disorder = sum(1 for a, b in zip(names, names[1:], strict=False) if a > b)
    assert disorder < 15, f"too many out-of-order entries: {disorder}"
