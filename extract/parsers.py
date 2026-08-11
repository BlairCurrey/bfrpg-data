"""Stat-string parsers: printed value → structured value, never discarding raw.

Every function takes the exact printed string and returns a dict matching the
corresponding object in schemas/v1/monster.json, always including ``raw``.
When a value resists structuring the parsed fields are None and the
unconsumed text lands in ``note`` — parsing failures are data, not errors.
"""

from __future__ import annotations

import re

DICE_RE = re.compile(r"^(\d+)d(\d+)(?:\s*([+-])\s*(\d+))?$")


def parse_dice(s: str) -> dict | None:
    m = DICE_RE.match(s.strip())
    if not m:
        return None
    d = {"n": int(m.group(1)), "sides": int(m.group(2))}
    if m.group(3):
        d["mod"] = int(m.group(4)) * (-1 if m.group(3) == "-" else 1)
    return d


def parse_dice_or_number(s: str):
    s = s.strip()
    if re.fullmatch(r"\d+", s):
        return int(s)
    return parse_dice(s)


def _note(*parts: str | None) -> str | None:
    joined = "; ".join(p.strip() for p in parts if p and p.strip())
    return joined or None


def parse_armor_class(raw: str) -> dict:
    out: dict = {
        "raw": raw,
        "value": None,
        "range": None,
        "unarmored": None,
        "hit_only_by": None,
        "note": None,
    }
    s = raw.strip()
    # two printed notations across editions: 3rd Edition daggers († silver or
    # magic, ‡ magic only) and 4th Edition letters ('15 (s)', '20 (m)')
    dagger = None
    if "‡" in s:
        dagger = "magic"
    elif "†" in s:
        dagger = "silver_or_magic"
    s_clean = s.replace("‡", " ").replace("†", " ")
    m = re.search(r"\(\s*([sm])\s*\)", s_clean)
    if m:
        dagger = "magic" if m.group(1) == "m" else "silver_or_magic"
        s_clean = (s_clean[: m.start()] + s_clean[m.end() :]).strip()
    m = re.match(r"^\s*(\d+)\s*(?:to|-|–)\s*(\d+)\s*(.*)$", s_clean)
    if m:
        out["range"] = {"min": int(m.group(1)), "max": int(m.group(2))}
        out["note"] = _note(m.group(3))
    else:
        m = re.match(r"^\s*(\d+)\s*(?:\(\s*(\d+)\s*\))?\s*(.*)$", s_clean)
        if m:
            out["value"] = int(m.group(1))
            out["unarmored"] = int(m.group(2)) if m.group(2) else None
            out["note"] = _note(m.group(3))
        else:
            out["note"] = raw.strip()
    out["hit_only_by"] = dagger
    return out


def parse_hit_dice(raw: str) -> dict:
    out: dict = {
        "raw": raw,
        "value": None,
        "modifier": None,
        "hit_points": None,
        "hit_points_dice": None,
        "range": None,
        "special_ability_stars": raw.count("*"),
        "attack_bonus": None,
        "note": None,
    }
    s = raw.replace("*", " ").strip()
    m = re.search(r"\(\s*\+\s*(\d+)\s*\)", s)
    if m:
        out["attack_bonus"] = int(m.group(1))
        s = (s[: m.start()] + s[m.end() :]).strip()
    m = re.match(r"^(\d+)\s*(?:to|-|–)\s*(\d+)\s*(.*)$", s)
    # "1-1" is a modifier, not the range 1–1; ranges are like "7 to 9" / "18 to 20"
    if m and int(m.group(2)) > int(m.group(1)) + 1:
        out["range"] = {"min": int(m.group(1)), "max": int(m.group(2))}
        out["note"] = _note(m.group(3))
        return out
    m = re.match(r"^(\d+)\s*(?:Hit Point|hp)s?\s*(.*)$", s, re.IGNORECASE)
    if m:
        out["hit_points"] = int(m.group(1))
        out["note"] = _note(m.group(2))
        return out
    m = re.match(r"^(\d+d\d+)\s*(?:Hit Point|hp)s?\s*(.*)$", s, re.IGNORECASE)
    if m:
        out["hit_points_dice"] = parse_dice(m.group(1))
        out["note"] = _note(m.group(2))
        return out
    if s.startswith(("½", "1/2")):
        out["value"] = 0.5
        out["note"] = _note(s.removeprefix("1/2").removeprefix("½"))
        return out
    m = re.match(r"^(\d+)\s*([+-])\s*(\d+)\s*(.*)$", s)
    if m:
        out["value"] = int(m.group(1))
        out["modifier"] = int(m.group(3)) * (-1 if m.group(2) == "-" else 1)
        out["note"] = _note(m.group(4))
        return out
    m = re.match(r"^(\d+)\s*(.*)$", s)
    if m:
        out["value"] = int(m.group(1))
        out["note"] = _note(m.group(2))
        return out
    out["note"] = s or None
    return out


MOVE_SEG_RE = re.compile(
    r"(?:(?P<label>[A-Za-z][A-Za-z -]*?)\s+)?(?P<feet>\d+)'\s*(?:\(\s*(?P<enc>\d+)'?\s*\))?"
)


def parse_movement(raw: str) -> dict:
    out: dict = {"raw": raw, "modes": None, "note": None}
    s = raw.strip()
    # bracketed alternates like "50' (10') [ 40' (10') ]" stay in the note
    bracket = None
    m = re.search(r"\[(.*?)\]", s)
    if m:
        bracket = m.group(0)
        s = (s[: m.start()] + s[m.end() :]).strip()
    modes = []
    consumed_spans = []
    for m in MOVE_SEG_RE.finditer(s):
        label = (m.group("label") or "").strip().strip("/").strip()
        modes.append(
            {
                "type": label.lower() if label else "walk",
                "feet": float(m.group("feet")),
                "encounter_feet": float(m.group("enc")) if m.group("enc") else None,
                "note": None,
            }
        )
        consumed_spans.append(m.span())
    if not modes:
        out["note"] = _note(s, bracket)
        return out
    leftover = s
    for a, b in reversed(consumed_spans):
        leftover = leftover[:a] + leftover[b:]
    leftover = leftover.replace("/", " ").strip()
    out["modes"] = modes
    out["note"] = _note(leftover, bracket)
    return out


NA_CONTEXTS = {"": "dungeon", "dungeon": "dungeon", "wild": "wild", "lair": "lair"}


def parse_no_appearing(raw: str) -> dict:
    out: dict = {"raw": raw, "dungeon": None, "wild": None, "lair": None, "note": None}
    notes = []
    for seg in re.split(r"[,;]", raw):
        seg = seg.strip()
        if not seg:
            continue
        m = re.match(r"^(?:(Dungeon|Wild|Lair)\s+)?(.+)$", seg, re.IGNORECASE)
        ctx = NA_CONTEXTS.get((m.group(1) or "").lower()) if m else None
        val = parse_dice_or_number(m.group(2)) if m else None
        if ctx and val is not None and out[ctx] is None:
            out[ctx] = val
        else:
            notes.append(seg)
    out["note"] = _note(*notes)
    return out


def parse_save_as(raw: str) -> dict:
    out: dict = {"raw": raw, "class_name": None, "level": None, "as_hit_dice": False, "note": None}
    s = raw.strip()
    if re.search(r"\(as Hit Dice\)", s, re.IGNORECASE):
        out["as_hit_dice"] = True
        s = re.sub(r"\(as Hit Dice\)", "", s, flags=re.IGNORECASE).strip()
    m = re.match(r"^([A-Za-z][A-Za-z -]*?)\s*:\s*(\d+)\s*(.*)$", s)
    if m:
        out["class_name"] = m.group(1).strip()
        out["level"] = int(m.group(2))
        out["note"] = _note(m.group(3))
        return out
    m = re.match(r"^([A-Za-z][A-Za-z ]*[A-Za-z])\s*(.*)$", s)
    if m:
        out["class_name"] = m.group(1).strip()
        out["note"] = _note(m.group(2))
        return out
    out["note"] = s or None
    return out


def parse_morale(raw: str) -> dict:
    s = raw.strip()
    if re.fullmatch(r"\d+", s):
        return {"raw": raw, "value": int(s), "note": None}
    m = re.match(r"^(\d+)\b(.*)$", s)
    if m and m.group(2).strip():
        return {"raw": raw, "value": int(m.group(1)), "note": s}
    return {"raw": raw, "value": None, "note": s or None}


def parse_treasure_type(raw: str) -> dict:
    s = raw.strip()
    if re.fullmatch(r"none", s, re.IGNORECASE):
        return {"raw": raw, "types": [], "note": None}
    if re.fullmatch(r"[A-Z](?:\s*,\s*[A-Z])*\.?", s):
        return {"raw": raw, "types": re.findall(r"[A-Z]", s), "note": None}
    return {"raw": raw, "types": None, "note": s or None}


def parse_xp(raw: str) -> dict:
    s = raw.strip()
    m = re.match(r"^([\d,]+)\s*(.*)$", s)
    if m:
        return {
            "raw": raw,
            "value": int(m.group(1).replace(",", "")),
            "note": _note(m.group(2)),
        }
    return {"raw": raw, "value": None, "note": s or None}


def parse_attacks(raw: str) -> dict:
    segments = re.split(r"/", raw)
    parsed = []
    for seg in segments:
        seg = seg.strip()
        m = re.match(r"^(\d+)\s+([A-Za-z][A-Za-z' -]*)$", seg)
        if m:
            parsed.append({"count": int(m.group(1)), "label": m.group(2).strip()})
        else:
            return {"raw": raw, "parsed": None, "note": None}
    return {"raw": raw, "parsed": parsed or None, "note": None}


def parse_damage(raw: str) -> dict:
    segments = re.split(r"/", raw)
    parsed = []
    any_dice = False
    for seg in segments:
        seg = seg.strip()
        m = re.match(r"^(\d+d\d+(?:\s*[+-]\s*\d+)?)\s*(.*)$", seg)
        if m:
            dice = parse_dice(m.group(1))
            label = m.group(2).strip() or None
            parsed.append({"dice": dice, "label": label})
            any_dice = True
        elif re.fullmatch(r"\d+", seg):
            parsed.append({"dice": {"n": 0, "sides": 1, "mod": int(seg)}, "label": None})
            any_dice = True
        else:
            parsed.append({"dice": None, "label": seg or None})
    if not any_dice:
        return {"raw": raw, "parsed": None, "note": None}
    return {"raw": raw, "parsed": parsed, "note": None}


STAT_PARSERS = {
    "Armor Class:": ("armor_class", parse_armor_class),
    "Hit Dice:": ("hit_dice", parse_hit_dice),
    "No. of Attacks:": ("attacks", parse_attacks),
    "No of Attacks:": ("attacks", parse_attacks),  # FG1 typo variant
    "Damage:": ("damage", parse_damage),
    "Movement:": ("movement", parse_movement),
    "No. Appearing:": ("no_appearing", parse_no_appearing),
    "Save As:": ("save_as", parse_save_as),
    "Morale:": ("morale", parse_morale),
    "Treasure Type:": ("treasure_type", parse_treasure_type),
    "XP:": ("xp", parse_xp),
}
