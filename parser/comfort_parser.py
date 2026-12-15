#!/usr/bin/env python3
"""Comfort-phrase parser for Hyundai/Kia (Bluelink) preconditioning.

Turns free text into the values of the Home Assistant precondition helpers:

    "heat the front row and turn the wheel up"
      -> {"seats": {"front_left": "Medium Heat", "front_right": "Medium Heat"},
          "steering_wheel": "High", "defrost": None, "auto": False}

Design goals
  * pure Python - no Home Assistant imports, so it can run inside an HA
    custom component, an MCP skill, a CLI or a test suite;
  * capabilities are data, not code: cars differ (one may heat four seats,
    another only the front two), so every seat/wheel decision is filtered
    through a capabilities dict (see DEFAULT_CAPABILITIES);
  * outside temperature is optional input: when given, an unqualified
    "heat"/"cool" picks its intensity from the weather, and the word "auto"
    asks the caller to apply auto_profile().

CLI:  python3 comfort_parser.py "heat the driver seat and wheel high"
"""
from __future__ import annotations

import json
import re
import sys

SEAT_KEYS = ("front_left", "front_right", "rear_left", "rear_right")
SEAT_OPTIONS = ["Off", "Low Heat", "Medium Heat", "High Heat",
                "Low Cool", "Medium Cool", "High Cool"]
WHEEL_OPTIONS = ["Off", "Low", "High"]

# Shape: {"seats": {seat: [heat?, cool?]}, "steering_wheel": bool, "defrost": bool}
DEFAULT_CAPABILITIES = {
    "seats": {k: ("heat", "cool") for k in SEAT_KEYS},
    "steering_wheel": True,
    "defrost": True,
}

# ------------------------------------------------------------------ targets --
_TARGET_ALIASES = [
    (r"steering[\s-]*wheel|wheel", ("steering_wheel",)),
    (r"rear[\s-]*window|rear[\s-]*defrost\w*|back[\s-]*window", ("rear_window",)),
    (r"defrost\w*|defog\w*", ("defrost",)),
    (r"front[\s-]*left|left[\s-]*front|front[\s-]*driver|driver(?:'?s)?(?:\s+side)?|my[\s-]*seat|mine|fl",
     ("front_left",)),
    (r"front[\s-]*right|right[\s-]*front|front[\s-]*passenger|passenger(?:'?s)?(?:\s+side)?|shotgun|co[\s-]*pilot|fr",
     ("front_right",)),
    (r"rear[\s-]*left|left[\s-]*rear|back[\s-]*left|left[\s-]*back|rear[\s-]*driver|behind[\s-]*driver|rl",
     ("rear_left",)),
    (r"rear[\s-]*right|right[\s-]*rear|back[\s-]*right|right[\s-]*back|rear[\s-]*passenger|behind[\s-]*passenger|rr",
     ("rear_right",)),
    (r"front[\s-]*row|front[\s-]*seats?|front", ("front_left", "front_right")),
    (r"back[\s-]*row|rear[\s-]*row|back[\s-]*seats?|rear[\s-]*seats?|back|rear|kid(?:s)?|child(?:ren)?",
     ("rear_left", "rear_right")),
    (r"left[\s-]*side|both[\s-]*left", ("front_left", "rear_left")),
    (r"right[\s-]*side|both[\s-]*right", ("front_right", "rear_right")),
    (r"all|every\w*|entire\w*|whole|four|both[\s-]*rows?",
     ("front_left", "front_right", "rear_left", "rear_right")),
    (r"both[\s-]*front|both", ("front_left", "front_right")),
    (r"left[\s-]*seats?", ("front_left",)),
    (r"right[\s-]*seats?", ("front_right",)),
    (r"left", ("front_left",)),
    (r"right", ("front_right",)),
]
_TARGET_RE = re.compile(
    "|".join(f"(?P<t{i}>\\b(?:{pat})\\b)" for i, (pat, _) in enumerate(_TARGET_ALIASES)),
    re.IGNORECASE)

# ------------------------------------------------------------------- levels --
_LEVEL_PATTERNS = [
    ("off", r"off|none|stop|cancel|disable|no"),
    ("cool", r"cool\w*|cold|chill\w*|vent\w*|a/?c|air"),
    ("heat", r"heat\w*|warm\w*|hot|toast\w*"),
]
_INTENSITIES = [
    (r"low|lo|min(?:imum)?|mild|light|first|one|1", "low"),
    (r"med(?:ium)?|mid(?:dle)?|moderate|normal|second|two|2", "medium"),
    (r"high|hi|max(?:imum)?|full|blast|third|three|3", "high"),
]
# Relative commands move along one axis: most cooling .. off .. most heating.
_RELATIVES = [
    (r"warmer|hotter|heat[\s-]*up", "warmer"),
    (r"cooler|colder|cool[\s-]*down", "cooler"),
    (r"more[\s-]*heat|raise|increase|boost|up|higher|more", "up"),
    (r"less[\s-]*heat|lower|decrease|reduce|down|less", "down"),
]
_SEAT_AXIS = ["High Cool", "Medium Cool", "Low Cool", "Off",
              "Low Heat", "Medium Heat", "High Heat"]


def _caps(capabilities):
    caps = {"seats": {}, "steering_wheel": False, "defrost": False}
    src = capabilities or DEFAULT_CAPABILITIES
    for seat, kinds in (src.get("seats") or {}).items():
        caps["seats"][seat] = tuple(kinds or ())
    caps["steering_wheel"] = bool(src.get("steering_wheel"))
    caps["defrost"] = bool(src.get("defrost"))
    return caps


def _plain_targets(text):
    found = []
    for match in _TARGET_RE.finditer(text):
        for i, (_, keys) in enumerate(_TARGET_ALIASES):
            if match.group(f"t{i}"):
                found.extend(k for k in keys if k not in found)
                break
    # "rear defrost" names a window, not the rear seats: a non-seat target
    # wins the clause.
    if any(k not in SEAT_KEYS for k in found):
        return [k for k in found if k not in SEAT_KEYS]
    return found


def _targets(text):
    """Targets in one clause, honouring 'except'/'but'/'not'."""
    excl = re.search(r"\b(?:except|excluding|minus|other than|but|skip|not)\b",
                     text, re.IGNORECASE)
    if not excl:
        return _plain_targets(text)
    kept = _plain_targets(text[:excl.start()]) or list(SEAT_KEYS)
    drop = _plain_targets(text[excl.end():])
    return [k for k in kept if k not in drop]


def _level(text):
    """Return (base, intensity, relative) for one clause."""
    rel = None
    for pat, name in _RELATIVES:
        m = re.search(rf"\b(?:{pat})\b", text, re.IGNORECASE)
        if m:
            rel = name
            text = f"{text[:m.start()]} {text[m.end():]}"
            break
    base = None
    for name, pat in _LEVEL_PATTERNS:
        if re.search(rf"\b(?:{pat})\b", text, re.IGNORECASE):
            base = name
            break
    if base is None and re.search(r"\b(?:on|enable)\b", text, re.IGNORECASE):
        base = "heat"
    inten = None
    for pat, name in _INTENSITIES:
        if re.search(rf"\b(?:{pat})\b", text, re.IGNORECASE):
            inten = name
            break
    if inten and base is None:
        base = "heat"  # a bare level ("seat 2") means seat heat
    return base, inten, rel


def _segments(text):
    """Split on , ; then plus, and on 'and' only when a new level follows."""
    segments = []
    for part in re.split(r"[,;&]|\bthen\b|\bplus\b", text, flags=re.IGNORECASE):
        cur = ""
        for piece in re.split(r"\band\b", part, flags=re.IGNORECASE):
            base, inten, rel = _level(piece)
            if cur.strip() and (base or inten or rel):
                segments.append(cur)
                cur = piece
            else:
                cur = f"{cur} and {piece}" if cur.strip() else piece
        if cur.strip():
            segments.append(cur)
    return segments


def _default_intensity(outside_f, base):
    """Pick an intensity from the weather when the phrase gave none."""
    if outside_f is None:
        return "medium"
    if base == "heat":
        if outside_f <= 40:
            return "high"
        if outside_f <= 60:
            return "medium"
        return "low"
    if outside_f >= 90:
        return "high"
    if outside_f >= 78:
        return "medium"
    return "low"


def _seat_step(current, rel):
    cur = current if current in _SEAT_AXIS else "Off"
    if cur == "Off":
        return {"warmer": "Low Heat", "up": "Low Heat",
                "cooler": "Low Cool", "down": "Off"}[rel]
    i = _SEAT_AXIS.index(cur) + (1 if rel in ("warmer", "up") else -1)
    return _SEAT_AXIS[max(0, min(len(_SEAT_AXIS) - 1, i))]


def _wheel_step(current, rel):
    cur = current if current in WHEEL_OPTIONS else "Off"
    i = WHEEL_OPTIONS.index(cur) + (1 if rel in ("warmer", "up") else -1)
    return WHEEL_OPTIONS[max(0, min(len(WHEEL_OPTIONS) - 1, i))]


def _wheel_value(op, current):
    if op[0] == "rel":
        return _wheel_step(current, op[1])
    label = op[1]
    if label == "Off":
        return "Off"
    if label.endswith("Heat"):
        return "Low" if label.startswith("Low") else "High"
    return None  # the wheel cannot cool


def _defrost_value(op):
    if op[0] == "rel":
        return op[1] in ("warmer", "up")
    return op[1].endswith("Heat")


def _seat_supported(caps, seat, label):
    kinds = caps["seats"].get(seat) or ()
    if label == "Off":
        return bool(kinds)
    return ("heat" if label.endswith("Heat") else "cool") in kinds


def parse_comfort_phrase(text, current=None, capabilities=None, outside_f=None):
    """Parse free text into helper values for one car.

    current:     {seat_key or 'steering_wheel': current HA option label}
    capabilities: see DEFAULT_CAPABILITIES
    outside_f:   outside temperature in Fahrenheit (optional); used for the
                 intensity of an unqualified heat/cool and reported back

    Returns {"seats": {seat: label}, "steering_wheel": Off/Low/High|None,
             "defrost": bool|None, "auto": bool, "skipped": [seat, ...]}.
    """
    caps = _caps(capabilities)
    current = current or {}
    seats = {}
    wheel = None
    defrost = None
    rear_window = None
    skipped = set()
    targets = ["front_left"]  # driver by default
    pending = []
    op = None
    auto = bool(re.search(r"\bauto\w*\b", text, re.IGNORECASE))

    for segment in _segments(text):
        seg_targets = _targets(segment)
        base, inten, rel = _level(segment)
        new_op = None
        if rel and not inten:
            new_op = ("rel", rel)
        elif base == "off":
            new_op = ("abs", "Off")
        elif base:
            inten = inten or _default_intensity(outside_f, base)
            new_op = ("abs", f"{inten.capitalize()} "
                             f"{'Heat' if base == 'heat' else 'Cool'}")
        elif inten and op and op[0] == "abs" and op[1] != "Off":
            kind = "Heat" if op[1].endswith("Heat") else "Cool"
            new_op = ("abs", f"{inten.capitalize()} {kind}")
        if new_op:
            op = new_op
        if seg_targets:
            targets = pending + [t for t in seg_targets if t not in pending]
            pending = []
        elif not targets:
            targets = ["front_left"]
        if op is None:
            if any(t == "defrost" for t in targets) and caps["defrost"]:
                defrost = True
            if any(t == "rear_window" for t in targets) and caps["defrost"]:
                rear_window = "Rear Window Only"
            if seg_targets:
                pending = list(targets)
            continue
        for target in targets:
            if target in SEAT_KEYS:
                label = (op[1] if op[0] == "abs"
                         else _seat_step(current.get(target, "Off"), op[1]))
                if _seat_supported(caps, target, label):
                    seats[target] = label
                else:
                    skipped.add(target)
            elif target == "steering_wheel" and caps["steering_wheel"]:
                value = _wheel_value(op, current.get("steering_wheel"))
                if value:
                    wheel = value
            elif target == "defrost" and caps["defrost"]:
                defrost = _defrost_value(op)
            elif target == "rear_window" and caps["defrost"]:
                rear_window = "Off" if op[1] == "Off" else "Rear Window Only"
    result = {"seats": seats, "steering_wheel": wheel, "defrost": defrost,
              "rear_window": rear_window, "auto": auto, "outside_f": outside_f}
    if skipped:
        result["skipped"] = sorted(skipped)
    return result


def merge_auto(parsed, outside_f, capabilities=None):
    """Fill a parse result from auto_profile() wherever it left things unset."""
    profile = auto_profile(outside_f, capabilities)
    parsed.setdefault("seats", {})
    for seat, label in profile["seats"].items():
        parsed["seats"].setdefault(seat, label)
    if parsed.get("steering_wheel") is None:
        parsed["steering_wheel"] = profile["steering_wheel"]
    if parsed.get("defrost") is None:
        parsed["defrost"] = profile["defrost"]
    parsed["auto_temperature_f"] = profile["temperature_f"]
    return parsed


def auto_profile(outside_f, capabilities=None):
    """Comfort profile for an outside temperature (Fahrenheit)."""
    caps = _caps(capabilities)
    if outside_f <= 32:
        level, wheel, defrost, temp = "High Heat", "High", True, 74
    elif outside_f <= 45:
        level, wheel, defrost, temp = "Medium Heat", "High", True, 72
    elif outside_f <= 55:
        level, wheel, defrost, temp = "Medium Heat", "Low", False, 72
    elif outside_f <= 64:
        level, wheel, defrost, temp = "Low Heat", "Off", False, 70
    elif outside_f <= 74:
        level, wheel, defrost, temp = "Off", "Off", False, 70
    elif outside_f <= 85:
        level, wheel, defrost, temp = "Low Cool", "Off", False, 68
    else:
        level, wheel, defrost, temp = "High Cool", "Off", False, 66
    seats = {}
    for seat, kinds in caps["seats"].items():
        if level == "Off" and kinds:
            seats[seat] = "Off"
        elif level.endswith("Heat") and "heat" in kinds:
            seats[seat] = level
        elif level.endswith("Cool") and "cool" in kinds:
            seats[seat] = level
    return {"seats": seats,
            "steering_wheel": wheel if caps["steering_wheel"] else None,
            "defrost": defrost if caps["defrost"] else None,
            "temperature_f": temp}


if __name__ == "__main__":
    print(json.dumps(parse_comfort_phrase(" ".join(sys.argv[1:])), indent=2))
