#!/usr/bin/env python3
"""Tests of design/specs/2026-12-03-art-eval-kept-facings/boundary.md: a required departure that the owner-kept
facings of a view-only redraw also lack is polish, never a refusal of the new views.

Seen 2026-12-02, run fb2_20261202_a, RM_Murrin__front_back2: new south/north beside the kept east were refused for
the sole finding DEPARTURE_MISSING 'deep-keeled body', where='all facings (inherited from kept east)'. No front or
back can pass while the kept side stays (item RIMMANDRAKE_EXEMPT_INHERITED_DEPARTURE_KEPT_SIDE_BLOCKS_VIEWS).

    python3 src/RimMandrake/Utils/art_eval/selftest_kept_facing_departure.py
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import policy as P  # noqa: E402

FAILS = []

# the recorded Opus finding of fb2_20261202_a (infrastructure/state/art_eval/runs/fb2_20261202_a/decisions.jsonl)
MURRIN_FINDING = {
    "code": "DEPARTURE_MISSING",
    "where": "all facings (inherited from kept east)",
    "seen": "The body is fairly slender, about one-fifth as deep as it is long, rather than clearly deep-keeled. "
            "South and north faithfully copy the kept east's proportions.",
    "quote": "Required departures from the nearest Earth animal (each must be visible): 1. deep-keeled body",
    "confidence": 0.15,
    "model_severity": "polish",
}


def check(name, cond, detail=""):
    if not cond:
        FAILS.append(f"{name}: {detail}")
        print("FAIL", name, detail)


def card(kept=("east",), panels=("south", "east", "north")):
    c = {"invented": True, "module": "swimmer", "body_plan": "swimmer", "earth_body_named": True,
         "departures": ["deep-keeled body", "a single tall comb-like dorsal fin"],
         "panels": {p: f"{p}.png" for p in panels}}
    if kept is not None:
        c["kept_facings"] = list(kept)
    return c


def band_of(finding, c):
    reply = {"schema": "rm-art-eval/opus@v1", "checklist": {}, "findings": [finding], "overall": "good"}
    return P.opus_band(reply, [], P.card_facts(c), P.load_policy())


def t_inherited_departure_is_polish():
    band, detail = band_of(MURRIN_FINDING, card())
    check("the recorded Murrin finding beside a kept east is polish", not detail["blocking"] and band == "GOOD",
          (band, [f["code"] for f in detail["blocking"]]))
    check("the demotion is recorded on the finding",
          [f.get("inherited_from") for f in detail["polish"]] == [["east"]], detail["polish"])
    for where in ("east", "south, east and north", "every facing", "all three views", "the kept side view"):
        band, detail = band_of(dict(MURRIN_FINDING, where=where, confidence=0.9), card())
        check(f"where={where!r} names the kept east: polish", not detail["blocking"], band)


def t_new_view_departure_stays_blocking():
    for where in ("south and north", "north", "south (the new front)", "",
                  "south and north; east is fine", "all facings except east", "not on east, only the new views"):
        band, detail = band_of(dict(MURRIN_FINDING, where=where), card())
        check(f"where={where!r} does not say the kept east lacks it: blocking",
              [f["code"] for f in detail["blocking"]] == ["DEPARTURE_MISSING"], band)


def t_no_kept_facings_stays_blocking():
    for c in (card(kept=None), card(kept=())):
        band, detail = band_of(MURRIN_FINDING, c)
        check(f"a card with kept_facings={c.get('kept_facings')} keeps the departure blocking",
              [f["code"] for f in detail["blocking"]] == ["DEPARTURE_MISSING"], band)


def t_kept_facing_must_be_on_the_card():
    band, detail = band_of(MURRIN_FINDING, card(kept=("east",), panels=("south", "north")))
    check("a kept facing with no panel on the card demotes nothing", detail["blocking"], band)
    band, detail = band_of(dict(MURRIN_FINDING, where="all facings (head of the kept side)"),
                           card(kept=("side",)))
    check("a kept_facings entry that is no facing demotes nothing", detail["blocking"], band)


def t_only_the_departure_code_is_demoted():
    for code in ("DESC_MISS", "F_INCONSISTENT", "STYLE_CARTOON"):
        band, detail = band_of(dict(MURRIN_FINDING, code=code), card())
        check(f"{code} on all facings beside a kept east stays blocking",
              [f["code"] for f in detail["blocking"]] == [code], band)


def t_gpt_inherited_departure_is_not_own_blocking():
    pol = P.load_policy()
    reply = {"schema": "rm-art-eval/gpt@v1", "verdict": "strong_accept", "concerns": [], "findings": [MURRIN_FINDING]}
    outcome, detail = P.gpt_outcome(reply, [], P.card_facts(card()), pol)
    check("GPT's own finding that the kept east shares is not blocking", outcome == "ACCEPT" and not detail["blocking"],
          (outcome, detail["blocking"]))
    reply["findings"] = [dict(MURRIN_FINDING, where="south and north")]
    outcome, detail = P.gpt_outcome(reply, [], P.card_facts(card()), pol)
    check("GPT's own finding on the new views only blocks", outcome == "REGEN", outcome)


def t_card_names_the_kept_facings():
    import cards as C
    md = C.card_md(dict(card(), subject="RM_Test", template="creature", label="t", gates={}))
    check("card.md names the kept east",
          "Kept facings" in md and "east" in md.split("Kept facings", 1)[1], md[-600:])
    check("card.md asks for every affected facing in `where`",
          "`where` names every facing that shows the fault" in md, md[-600:])


def main():
    tests = [t_inherited_departure_is_polish, t_new_view_departure_stays_blocking, t_no_kept_facings_stays_blocking,
             t_kept_facing_must_be_on_the_card, t_only_the_departure_code_is_demoted,
             t_gpt_inherited_departure_is_not_own_blocking, t_card_names_the_kept_facings]
    for t in tests:
        try:
            t()
        except Exception as e:  # a crash is a fail of that test, never a silent pass
            check(t.__name__, False, f"raised {type(e).__name__}: {e}")
    print(("FAIL %d" % len(FAILS)) if FAILS else "PASS selftest_kept_facing_departure (%d tests)" % len(tests))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
