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
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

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


# ---- a recolour of the kept adult (page section "A recolour of the kept adult")
# Seen 2026-12-05, runs xart_20261205_rc0..rc3 (item EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN): 22 of 56 program recolours were
# refused for faults the reviewers themselves called inherited from the owner-kept adult. The Conductor's decision of
# 2026-12-05: such a fault is polish on a recolour.

# the recorded Opus finding of xart_20261205_rc*, RM_Sootgrazer__variant
SOOT = {"code": "F_SIZE_JUMP", "where": "facings.png south vs north",
        "seen": "At one shared scale, south is about 19% taller than north. The owner-kept adult has the same gap.",
        "confidence": 0.85}
# a fault of the colouring itself: the recolour's own (RM_Shoal__variant)
SHOAL = {"code": "DESC_MISS", "where": "east.png / thread",
         "seen": "The thread is a dull ochre, not the luminous glowing yellow the description names.", "confidence": 0.85}


def recolour_card(recolour=True, same=True):
    c = {"invented": True, "module": "walker", "panels": {p: f"{p}.png" for p in ("south", "east", "north")},
         "gates": {}}
    if recolour:
        c["recolour_of"] = {f: f"adult_{f}.png" for f in ("south", "east", "north")}
        c["gates"]["recolour_alpha_same"] = same
    return c


def recolour_band(findings, c):
    reply = {"schema": "rm-art-eval/opus@v1", "checklist": {}, "findings": findings, "overall": "good"}
    return P.opus_band(reply, [], P.card_facts(c, P.load_policy()), P.load_policy())


def t_recolour_inherited_finding_is_polish():
    band, d = recolour_band([dict(SOOT, inherited=True)], recolour_card())
    check("an inherited F_SIZE_JUMP on a measured recolour is polish", band == "GOOD" and not d["blocking"],
          (band, d["blocking"]))
    check("the demotion is recorded", [f.get("inherited_from") for f in d["polish"]] == [["kept adult"]], d["polish"])
    for v in ("true", "yes", "True"):
        band, d = recolour_band([dict(SOOT, inherited=v)], recolour_card())
        check(f"inherited={v!r} counts", not d["blocking"], band)


def t_recolour_gross_inherited_is_polish():
    band, d = recolour_band([dict(SOOT, code="X_CROP", inherited=True, confidence=0.95)], recolour_card())
    check("an inherited X_CROP is not REALLY_BAD", band == "GOOD" and not d["gross"] and not d["blocking"], (band, d))


def t_recolour_unmarked_or_own_fault_stays_blocking():
    for f in (SOOT, dict(SOOT, inherited=False), dict(SOOT, inherited="no"), dict(SOOT, inherited=""), SHOAL):
        band, d = recolour_band([f], recolour_card())
        check(f"{f['code']} inherited={f.get('inherited')!r} stays blocking", d["blocking"] or d["gross"], band)


def t_recolour_needs_measured_alpha():
    for c, why in ((recolour_card(recolour=False), "no recolour_of"), (recolour_card(same=False), "alpha not equal"),
                   (dict(recolour_card(), gates={}), "alpha unmeasured")):
        band, d = recolour_band([dict(SOOT, inherited=True)], c)
        check(f"{why}: an inherited mark demotes nothing", d["blocking"] or d["gross"], band)


def t_recolour_gpt_inherited_is_not_own_blocking():
    pol = P.load_policy()
    reply = {"schema": "rm-art-eval/gpt@v1", "verdict": "strong_accept", "concerns": [],
             "findings": [dict(SOOT, inherited=True)]}
    outcome, d = P.gpt_outcome(reply, [], P.card_facts(recolour_card(), pol), pol)
    check("GPT's inherited finding does not block", outcome == "ACCEPT", (outcome, d["blocking"]))
    reply["findings"] = [SHOAL]
    outcome, d = P.gpt_outcome(reply, [], P.card_facts(recolour_card(), pol), pol)
    check("GPT's own colour fault blocks", outcome == "REGEN", outcome)


def t_recolour_card_measures_alpha_and_asks():
    import cards as C
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        rng = np.random.default_rng(1)
        a = np.zeros((64, 64, 4), np.uint8)
        a[10:50, 12:52, :3] = rng.integers(0, 255, (40, 40, 3))
        a[10:50, 12:52, 3] = 255
        b = a.copy()
        b[..., :3] = 255 - b[..., :3]                    # recoloured: same alpha
        c = a.copy()
        c[10:14, 12:52, 3] = 0                           # another silhouette
        imgs, adult = {}, {}
        for f in ("south", "east", "north"):
            Image.fromarray(a).save(td / f"adult_{f}.png")
            Image.fromarray(b).save(td / f"cand_{f}.png")
            imgs[f], adult[f] = str(td / f"cand_{f}.png"), str(td / f"adult_{f}.png")
        spec = {"subject": "RM_Test__variant", "template": "creature", "label": "t", "module": "walker",
                "images": imgs, "recolour_of": adult}
        card_ = C.build_card(spec, td / "card")
        check("same alpha measures recolour_alpha_same", card_["gates"].get("recolour_alpha_same") is True,
              card_["gates"])
        md = (td / "card" / "card.md").read_text()
        check("card.md names the recolour and asks for `inherited`",
              "recolour of the kept adult" in md.lower() and '"inherited": true' in md, md[-900:])
        Image.fromarray(c).save(td / "cand_north.png")
        card_ = C.build_card(spec, td / "card")
        check("a changed silhouette measures recolour_alpha_same False",
              card_["gates"].get("recolour_alpha_same") is False, card_["gates"])
        md = (td / "card" / "card.md").read_text()
        check("card.md without a measured recolour does not ask for `inherited`", '"inherited": true' not in md, md[-600:])


def main():
    tests = [t_inherited_departure_is_polish, t_new_view_departure_stays_blocking, t_no_kept_facings_stays_blocking,
             t_kept_facing_must_be_on_the_card, t_only_the_departure_code_is_demoted,
             t_gpt_inherited_departure_is_not_own_blocking, t_card_names_the_kept_facings,
             t_recolour_inherited_finding_is_polish, t_recolour_gross_inherited_is_polish, t_recolour_unmarked_or_own_fault_stays_blocking,
             t_recolour_needs_measured_alpha, t_recolour_gpt_inherited_is_not_own_blocking, t_recolour_card_measures_alpha_and_asks]
    for t in tests:
        try:
            t()
        except Exception as e:  # a crash is a fail of that test, never a silent pass
            check(t.__name__, False, f"raised {type(e).__name__}: {e}")
    print(("FAIL %d" % len(FAILS)) if FAILS else "PASS selftest_kept_facing_departure (%d tests)" % len(tests))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
