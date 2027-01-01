#!/usr/bin/env python3
"""Tests of seen_number.py, the program that says how large an item is drawn. The pictures are drawn here, so no art is needed.

    python3 src/RimMandrake/Utils/item_size/selftest_seen_number.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seen_number as N  # noqa: E402


def bar(rgb, thick, size=200):
    """A clear picture with one level bar of this colour, `thick` of its length high, and clear room round it."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    h = (size - 40) * thick / 2
    ImageDraw.Draw(im).rectangle((20, size / 2 - h, size - 20, size / 2 + h), fill=rgb + (255,))
    return im


KNIFE = bar((95, 92, 90), .08)          # thin and grey as the stone
PLATE = bar((240, 240, 235), .9)        # large and white
BOOK = bar((150, 60, 50), .5)
LAMP = bar((120, 255, 140), .5)


def t_a_dull_small_item_gets_the_floor():
    assert N.feet_to_draw(KNIFE, 1.0)[0] == N.FLOOR


def t_an_item_that_stands_out_keeps_its_true_size():
    assert N.feet_to_draw(PLATE, 1.0)[0] == 1.0


def t_an_item_between_them_grows_only_until_it_is_seen():
    for pic in (BOOK, bar((150, 60, 50), .3)):
        for true in (.2, .3, .4):
            feet, why = N.feet_to_draw(pic, true)
            assert true < feet < N.FLOOR, (feet, why)
            assert min(N.seen_numbers(pic, feet).values()) >= N.SEEN, "at the size that it gives, the item is not yet seen"
            assert min(N.seen_numbers(pic, feet - N.STEP).values()) < N.SEEN, "a smaller size was enough"


def t_nothing_at_or_over_the_floor_changes():
    for true in (N.FLOOR, 2.0, 9.0):
        assert N.feet_to_draw(KNIFE, true)[0] == true


def t_no_size_falls_under_the_true_one_or_is_raised_over_the_floor():
    for pic in (KNIFE, PLATE, BOOK, LAMP):
        for true in [N.FLOOR * part for part in (.1, .3, .5, .8, .99)]:
            assert true <= N.feet_to_draw(pic, true)[0] <= N.FLOOR, (true, N.feet_to_draw(pic, true))


def t_tiny_on_purpose_stays_tiny():
    assert N.feet_to_draw(KNIFE, .1, tiny_on_purpose=True)[0] == .1


def t_a_glow_counts_in_the_dark():
    plain, glow = (N.seen_numbers(LAMP, .5, glows=g)["dark soil", "dark"] for g in (False, True))
    assert glow > 1.3 * plain, (plain, glow)


def t_a_glowing_item_is_drawn_no_larger_than_its_glow_needs():
    red = bar((150, 60, 50), .3)
    # at .4 feet the glow stands out as it is: the reading at true size counts the glow
    assert N.feet_to_draw(red, .4, glows=True)[0] == .4 < N.feet_to_draw(red, .4)[0]
    # at .2 feet it grows until it is seen: the readings in steps count the glow too
    feet = N.feet_to_draw(red, .2, glows=True)[0]
    assert .2 < feet < N.feet_to_draw(red, .2)[0] and feet < N.FLOOR, feet
    assert min(N.seen_numbers(red, feet, glows=True).values()) >= N.SEEN, "at the size that it gives, the glow is not yet seen"
    assert min(N.seen_numbers(red, feet - N.STEP, glows=True).values()) < N.SEEN, "a smaller size was enough"


def t_the_number_grows_in_step_with_the_length():
    a, b = (min(N.seen_numbers(BOOK, f).values()) for f in (1.0, 2.0))
    assert abs(b / a - 2) < .1, (a, b)


def t_clear_room_round_the_picture_changes_nothing():
    wide = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    wide.paste(BOOK, (150, 30))
    assert N.seen_numbers(wide, 1.0) == N.seen_numbers(BOOK, 1.0)


def t_a_picture_with_nothing_in_it_is_said():
    try:
        N.feet_to_draw(Image.new("RGBA", (50, 50), (0, 0, 0, 0)), N.FLOOR / 2)
    except ValueError as e:
        assert "nothing visible" in str(e)
    else:
        raise AssertionError("an empty picture got a size")


if __name__ == "__main__":
    bad = 0
    for name, test in [(k, v) for k, v in globals().items() if k.startswith("t_")]:
        try:
            test()
            print("ok   " + name)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (name, type(e).__name__, e))
    print("%d check(s) failed" % bad if bad else "all green")
    sys.exit(bool(bad))
