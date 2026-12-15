"""Tests for the comfort phrase parser (pure Python, no Home Assistant)."""
from hyundai_voice_control import (
    SEAT_KEYS,
    auto_profile,
    merge_auto,
    parse_comfort_phrase,
)

FULL = {"seats": {k: ("heat", "cool") for k in SEAT_KEYS},
        "steering_wheel": True, "defrost": True}
FRONT_ONLY = {"seats": {"front_left": ("heat", "cool"),
                        "front_right": ("heat", "cool"),
                        "rear_left": (), "rear_right": ()},
              "steering_wheel": True, "defrost": True}


def seats(text, current=None, caps=FULL, outside=None):
    return parse_comfort_phrase(text, current, caps, outside)["seats"]


def test_driver_is_default():
    assert seats("heat the seats") == {"front_left": "Medium Heat"}
    assert seats("cool the seats") == {"front_left": "Medium Cool"}


def test_rows_sides_and_all():
    assert seats("front row low heat") == {"front_left": "Low Heat",
                                          "front_right": "Low Heat"}
    assert seats("back row high cool") == {"rear_left": "High Cool",
                                          "rear_right": "High Cool"}
    assert seats("left side medium heat") == {"front_left": "Medium Heat",
                                             "rear_left": "Medium Heat"}
    assert len(seats("all seats off")) == 4
    assert len(seats("both rows high heat")) == 4


def test_names_and_synonyms():
    assert seats("my seat warm") == {"front_left": "Medium Heat"}
    assert seats("shotgun vent high") == {"front_right": "High Cool"}
    assert seats("kids low heat") == {"rear_left": "Low Heat",
                                     "rear_right": "Low Heat"}
    assert seats("behind driver medium heat") == {"rear_left": "Medium Heat"}


def test_mixed_levels_and_carry_over():
    assert seats("driver high heat and passenger low cool") == {
        "front_left": "High Heat", "front_right": "Low Cool"}
    assert seats("heat front row and back row") == {
        "front_left": "Medium Heat", "front_right": "Medium Heat",
        "rear_left": "Medium Heat", "rear_right": "Medium Heat"}


def test_exceptions():
    assert seats("heat all except the driver") == {
        "front_right": "Medium Heat", "rear_left": "Medium Heat",
        "rear_right": "Medium Heat"}
    assert seats("heat everything but the back row") == {
        "front_left": "Medium Heat", "front_right": "Medium Heat"}


def test_capabilities_filter_seats():
    r = parse_comfort_phrase("heat all four seats", capabilities=FRONT_ONLY)
    assert r["seats"] == {"front_left": "Medium Heat",
                          "front_right": "Medium Heat"}
    assert r["skipped"] == ["rear_left", "rear_right"]
    r = parse_comfort_phrase("cool the back row", capabilities=FRONT_ONLY)
    assert r["seats"] == {}


def test_numbers_max_and_off():
    assert seats("seat 2") == {"front_left": "Medium Heat"}
    assert seats("passenger max") == {"front_right": "High Heat"}
    assert seats("driver seat off") == {"front_left": "Off"}


def test_relative_commands():
    cur = {"front_left": "Medium Heat", "front_right": "Low Cool"}
    assert seats("warmer", cur) == {"front_left": "High Heat"}
    assert seats("cooler", cur) == {"front_left": "Low Heat"}
    assert seats("passenger warmer", cur) == {"front_right": "Off"}
    assert seats("warmer", {"front_left": "Off"}) == {"front_left": "Low Heat"}
    assert seats("down", {"front_left": "Off"}) == {"front_left": "Off"}


def test_steering_wheel():
    assert parse_comfort_phrase("wheel high")["steering_wheel"] == "High"
    assert parse_comfort_phrase("turn the wheel on")["steering_wheel"] == "High"
    assert parse_comfort_phrase("wheel low")["steering_wheel"] == "Low"
    assert parse_comfort_phrase("wheel off")["steering_wheel"] == "Off"
    assert parse_comfort_phrase(
        "wheel warmer", {"steering_wheel": "Low"})["steering_wheel"] == "High"


def test_defrost_and_rear_window():
    assert parse_comfort_phrase("defrost")["defrost"] is True
    assert parse_comfort_phrase("defrost off")["defrost"] is False
    assert parse_comfort_phrase("rear defrost")["rear_window"] == "Rear Window Only"
    assert parse_comfort_phrase("defrost")["seats"] == {}


def test_nothing_to_do():
    assert parse_comfort_phrase("just the seat please")["seats"] == {}
    assert parse_comfort_phrase("")["seats"] == {}


def test_outside_temperature_sets_intensity():
    assert seats("heat the seats", outside=30) == {"front_left": "High Heat"}
    assert seats("heat the seats", outside=65) == {"front_left": "Low Heat"}
    assert seats("cool the seats", outside=95) == {"front_left": "High Cool"}
    assert seats("heat the seats", outside=50) == {"front_left": "Medium Heat"}


def test_auto_profile_ranges():
    assert auto_profile(20)["seats"]["front_left"] == "High Heat"
    assert auto_profile(50)["steering_wheel"] == "Low"
    assert auto_profile(70)["seats"]["front_left"] == "Off"
    assert auto_profile(90)["seats"]["front_left"] == "High Cool"
    assert auto_profile(90)["temperature_f"] == 66
    # front-only car gets no rear seats
    assert "rear_left" not in auto_profile(20, FRONT_ONLY)["seats"]


def test_merge_auto_keeps_explicit():
    parsed = parse_comfort_phrase("heat the driver seat")
    merged = merge_auto(parsed, 90)
    assert merged["seats"]["front_left"] == "Medium Heat"  # explicit wins
    assert merged["seats"]["front_right"] == "High Cool"   # profile fills
    assert merged["auto_temperature_f"] == 66


def test_auto_keyword():
    assert parse_comfort_phrase("auto")["auto"] is True
    assert parse_comfort_phrase("heat the seats")["auto"] is False


def test_capability_gates():
    no_wheel = dict(FULL, steering_wheel=False)
    assert parse_comfort_phrase("wheel high", capabilities=no_wheel)[
        "steering_wheel"] is None
    no_defrost = dict(FULL, defrost=False)
    assert parse_comfort_phrase("defrost", capabilities=no_defrost)["defrost"] is None


def test_heat_only_seat_skips_cool():
    caps = {"seats": {"front_left": ("heat",), "front_right": ("heat",),
                      "rear_left": (), "rear_right": ()},
            "steering_wheel": True, "defrost": True}
    r = parse_comfort_phrase("cool the front row", capabilities=caps)
    assert r["seats"] == {}
    assert r["skipped"] == ["front_left", "front_right"]


def test_front_left_and_right_share_one_level():
    assert seats("front left and right seats on low") == {
        "front_left": "Low Heat", "front_right": "Low Heat"}


def test_wheel_and_seats_in_one_phrase():
    r = parse_comfort_phrase("driver low heat and wheel high")
    assert r["seats"] == {"front_left": "Low Heat"}
    assert r["steering_wheel"] == "High"


def test_wheel_relative_from_off():
    assert parse_comfort_phrase("wheel up")["steering_wheel"] == "Low"


def test_merge_auto_respects_capabilities():
    parsed = parse_comfort_phrase("auto", capabilities=FRONT_ONLY)
    merged = merge_auto(parsed, 20, FRONT_ONLY)
    assert set(merged["seats"]) == {"front_left", "front_right"}
    assert merged["steering_wheel"] == "High"


def test_fuzz_never_crashes():
    import random
    from hyundai_voice_control.comfort_parser import SEAT_OPTIONS, WHEEL_OPTIONS

    caps = {"seats": {"front_left": ("heat", "cool"),
                      "front_right": ("heat", "cool"),
                      "rear_left": ("heat",), "rear_right": ()},
            "steering_wheel": True, "defrost": True}
    words = ("heat cool warm vent off low medium high max 1 2 3 front back left "
             "right driver passenger row seats seat all both except but wheel "
             "steering defrost window auto warmer cooler up down my shotgun kids "
             "and then plus the please to at on no less more").split()
    rng = random.Random(7)
    for _ in range(500):
        text = " ".join(rng.choice(words) for _ in range(rng.randint(0, 8)))
        cur = {k: rng.choice(["Off"] + SEAT_OPTIONS[1:]) for k in
               ("front_left", "front_right", "rear_left", "rear_right")}
        cur["steering_wheel"] = rng.choice(WHEEL_OPTIONS)
        r = parse_comfort_phrase(text, cur, caps, rng.choice([None, 20, 50, 70, 95]))
        for seat, label in r["seats"].items():
            assert seat in ("front_left", "front_right", "rear_left", "rear_right")
            assert label in SEAT_OPTIONS
        assert r["steering_wheel"] in WHEEL_OPTIONS + [None]
        assert r["defrost"] in (True, False, None)


def test_cli(capsys):
    import json

    from hyundai_voice_control.__main__ import main

    assert main(["--outside", "38", "auto", "heat", "the", "driver", "seat"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["seats"]["front_left"] == "High Heat"
    assert out["seats"]["front_right"] == "Medium Heat"   # from the profile
    assert out["steering_wheel"] == "High"
    assert out["auto_temperature_f"] == 72
    assert main([]) == 2
