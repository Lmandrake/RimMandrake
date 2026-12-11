#!/usr/bin/env python3
"""Regression test for T_SETTINGS_SCREEN on Explosive Knockback (bar settings_scale_and_switch: "every Mod Settings line
does what it says").

Danger: a setting's control (its checkbox or slider) is dropped from the Mod Settings page. The setting is still saved,
grouped and reset, so the player sees no line for it and can never change it. Evidence: blind look
LOOK-ExplosiveKnockback-blind_round-1-c52747 deleted `heavyGoodsMinMass = Mathf.Round(list.Slider(heavyGoodsMinMass, 1f, 75f));`
and selftest_settings_screens.py still printed "7/7 ok", because its check only flags a drawn control that no group lists.

This test runs the screen check (selftest_settings_screens.check) on the real RM_KnockbackMod.cs:
1. the real screen has no error;
2. for each setting that a group lists, the statements in that group's block that write it (`ref X`, `X = ...`) are
   removed one setting at a time, and the check must report an error that names that setting;
3. the judged case word for word: the heavy-threshold slider line is removed, and the check must name heavyGoodsMinMass.

    python3 src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_settings_controls.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path.insert(0, UTILS)
import selftest_settings_screens as screens  # noqa: E402

JUDGED_LINE = "                heavyGoodsMinMass = Mathf.Round(list.Slider(heavyGoodsMinMass, 1f, 75f));\n"


def writes(name):
    """Patterns of a statement that writes the setting: a ref/out argument, or an assignment (not `==`)."""
    return re.compile(r"\b(?:ref|out) %s\b|(?<![\w.])%s\s*(?:\[[^\]]*\]\s*)?(?:=(?!=)|\+=|-=)" % (name, name))


def drop_controls(cs, block, name):
    """cs with every statement of `block` that writes `name` removed (from its line start to the end of the line that
    holds its closing `;`). Returns (new cs, statements removed)."""
    a = cs.index(block)
    new_block, removed, pos = block, 0, 0
    while True:
        m = writes(name).search(new_block, pos)
        if not m:
            break
        start = new_block.rfind("\n", 0, m.start()) + 1
        semi = new_block.find(";", m.end())
        end = new_block.find("\n", semi) + 1 if semi >= 0 else len(new_block)
        new_block = new_block[:start] + new_block[end:]
        removed += 1
        pos = start
    return cs[:a] + new_block + cs[a + len(block):], removed


def main():
    cs_name, pj_name, expected, extra = screens.MODS["ExplosiveKnockback"]
    mod = os.path.join(os.path.dirname(HERE), "ExplosiveKnockback")
    cs = open(os.path.join(mod, "Source", cs_name), encoding="utf-8").read()
    pj = open(os.path.join(mod, "Source", pj_name), encoding="utf-8").read()
    keyed = screens.english_keyed(mod)
    bad, total = 0, 0

    errs, groups = screens.check(cs, pj, expected, extra, keyed)
    total += 1
    if errs:
        bad += 1
        print("FAIL the real screen has errors: %s" % "; ".join(errs[:4]))
    else:
        print("ok   the real screen: no error")

    for title, _, names, text, _ in groups:
        for n in names:
            c2, removed = drop_controls(cs, text, n)
            total += 1
            if not removed:
                bad += 1
                print("FAIL %s (%s): no statement in its group's block writes it, so its control cannot be dropped" % (n, title))
                continue
            e2, _ = screens.check(c2, pj, expected, extra, keyed)
            named = [x for x in e2 if re.search(r"\b%s\b" % n, x)]
            if named:
                print("ok   %s: control dropped -> %s" % (n, named[0]))
            else:
                bad += 1
                print("FAIL %s (%s): its control dropped (%d statement(s)) and the screen check names no fault (got %s)"
                      % (n, title, removed, e2[:2]))

    total += 1
    if JUDGED_LINE not in cs:
        bad += 1
        print("FAIL the judged heavy-threshold slider line is not in RM_KnockbackMod.cs")
    else:
        e3, _ = screens.check(cs.replace(JUDGED_LINE, "", 1), pj, expected, extra, keyed)
        if any("heavyGoodsMinMass" in x for x in e3):
            print("ok   judged case: the heavy-threshold slider dropped is caught")
        else:
            bad += 1
            print("FAIL judged case: the heavy-threshold slider dropped and the screen check stays green (%s)" % e3[:2])

    print("explosive knockback settings controls: %s (%d/%d ok)" % ("PASS" if not bad else "FAIL", total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
