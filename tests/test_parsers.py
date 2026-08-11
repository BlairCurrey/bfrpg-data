"""Unit tests for stat-string parsers, using printed values from the books."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extract"))

from parsers import (
    parse_armor_class,
    parse_attacks,
    parse_damage,
    parse_hit_dice,
    parse_morale,
    parse_movement,
    parse_no_appearing,
    parse_save_as,
    parse_treasure_type,
    parse_xp,
)


class TestArmorClass:
    def test_plain(self):
        assert parse_armor_class("14")["value"] == 14

    def test_unarmored(self):
        r = parse_armor_class("15 (11)")
        assert r["value"] == 15 and r["unarmored"] == 11

    def test_daggers(self):
        assert parse_armor_class("20 ‡")["hit_only_by"] == "magic"
        assert parse_armor_class("17 †")["hit_only_by"] == "silver_or_magic"

    def test_range_with_dagger(self):
        r = parse_armor_class("18 to 20 ‡")
        assert r["range"] == {"min": 18, "max": 20}
        assert r["value"] is None and r["hit_only_by"] == "magic"

    def test_annotation(self):
        r = parse_armor_class("17 ‡ (see below)")
        assert r["value"] == 17 and r["note"] == "(see below)"


class TestHitDice:
    def test_plain(self):
        r = parse_hit_dice("4")
        assert r["value"] == 4 and r["special_ability_stars"] == 0

    def test_stars(self):
        r = parse_hit_dice("7**")
        assert r["value"] == 7 and r["special_ability_stars"] == 2

    def test_modifier(self):
        assert parse_hit_dice("1+1")["modifier"] == 1
        assert parse_hit_dice("1-1")["modifier"] == -1

    def test_fixed_hp(self):
        r = parse_hit_dice("1 Hit Point")
        assert r["hit_points"] == 1 and r["value"] is None

    def test_rolled_hp(self):
        r = parse_hit_dice("1d4 Hit Points")
        assert r["hit_points_dice"] == {"n": 1, "sides": 4}

    def test_half(self):
        assert parse_hit_dice("½")["value"] == 0.5
        assert parse_hit_dice("1/2")["value"] == 0.5

    def test_range(self):
        assert parse_hit_dice("7 to 9")["range"] == {"min": 7, "max": 9}

    def test_attack_bonus_override(self):
        r = parse_hit_dice("12* (+10)")
        assert r["value"] == 12
        assert r["special_ability_stars"] == 1
        assert r["attack_bonus"] == 10


class TestMovement:
    def test_walk_with_encounter(self):
        r = parse_movement("40' (10')")
        assert r["modes"] == [{"type": "walk", "feet": 40.0, "encounter_feet": 10.0, "note": None}]

    def test_multi_mode(self):
        r = parse_movement("30' Fly 80' (15')")
        assert [m["type"] for m in r["modes"]] == ["walk", "fly"]
        assert r["modes"][1]["encounter_feet"] == 15.0

    def test_three_modes(self):
        r = parse_movement("30' Glide 90' Climb 20'")
        assert [m["type"] for m in r["modes"]] == ["walk", "glide", "climb"]

    def test_slash_separated(self):
        r = parse_movement("40' (10') / Fly 120' (40')")
        assert [m["type"] for m in r["modes"]] == ["walk", "fly"]

    def test_bracket_alternate_stays_in_note(self):
        r = parse_movement("50' (10') [ 40' (10') ]")
        assert len(r["modes"]) == 1
        assert "[" in r["note"]


class TestNoAppearing:
    def test_three_contexts(self):
        r = parse_no_appearing("1d6, Wild 2d4, Lair 2d4")
        assert r["dungeon"] == {"n": 1, "sides": 6}
        assert r["wild"] == {"n": 2, "sides": 4}
        assert r["lair"] == {"n": 2, "sides": 4}

    def test_no_spaces(self):
        r = parse_no_appearing("5d10,Wild 5d10,Lair 5d10")
        assert r["dungeon"] == {"n": 5, "sides": 10}

    def test_wild_only(self):
        r = parse_no_appearing("Wild 1d6")
        assert r["dungeon"] is None and r["wild"] == {"n": 1, "sides": 6}

    def test_fixed_number(self):
        assert parse_no_appearing("1")["dungeon"] == 1

    def test_unstructured(self):
        r = parse_no_appearing("domestic only")
        assert r["dungeon"] is None and r["note"] == "domestic only"


class TestSaveAs:
    def test_class_level(self):
        r = parse_save_as("Fighter: 4")
        assert r["class_name"] == "Fighter" and r["level"] == 4

    def test_normal_man(self):
        r = parse_save_as("Normal Man")
        assert r["class_name"] == "Normal Man" and r["level"] is None

    def test_as_hit_dice(self):
        r = parse_save_as("Fighter: 7 (as Hit Dice)")
        assert r["as_hit_dice"] is True and r["level"] == 7


class TestOthers:
    def test_morale_conditional(self):
        r = parse_morale("8 or 12")
        assert r["value"] == 8 and r["note"] == "8 or 12"

    def test_treasure_none(self):
        assert parse_treasure_type("None")["types"] == []

    def test_treasure_letters(self):
        assert parse_treasure_type("Q, R")["types"] == ["Q", "R"]

    def test_treasure_qualified_keeps_raw_only(self):
        r = parse_treasure_type("Q, R each; D in lair")
        assert r["types"] is None and r["note"]

    def test_xp_thousands(self):
        assert parse_xp("1,015")["value"] == 1015

    def test_attacks(self):
        r = parse_attacks("2 claws/1 bite or breath/1 tail")
        assert r["parsed"][0] == {"count": 2, "label": "claws"}

    def test_attacks_special(self):
        assert parse_attacks("-- special --")["parsed"] is None

    def test_damage(self):
        r = parse_damage("1d4/1d4")
        assert [d["dice"] for d in r["parsed"]] == [{"n": 1, "sides": 4}] * 2

    def test_damage_by_weapon(self):
        assert parse_damage("by weapon")["parsed"] is None
