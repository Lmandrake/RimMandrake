#!/usr/bin/env python3
"""selftest_flowworks_humanlike_lifestage_guard.py — RIMMANDRAKE_FIX_HUMANLIKE_LIFESTAGE_READ_RED_ERROR_EVERY_LOAD.

WHY: vanilla Pawn_AgeTracker.CurKindLifeStage logs the red error "Tried to get CurKindLifeStage from humanlike pawn"
(Log.ErrorOnce) and returns null for a humanlike. Two FlowWorks reads asked it of every pawn, humans included:
RM_Swim.ProfileOf (the swim class) and RM_PitFillEffects.IsSwimmer. mandrake.rm.biomes hard-requires FlowWorks, so every
load with Biomes showed one red error. The fix reads the life stage only when RaceProps.Humanlike is false. Behaviour is
unchanged: the read returned null for a humanlike, so `graphic` was already false.

THE RANGE THE FIX MUST HOLD OVER: every read of `CurKindLifeStage` in the FlowWorks C# sources (all files, counted).
Each one is either behind a `!<x>.Humanlike &&` guard on the same expression, or on the allow-list below with a reason.
Left out: other mods' callers (their own tickets: render workers act on creature defs only).

CAN IT FAIL: RED on the parent commit (both reads unguarded). --mutate plants each fault (guard removed, guard moved after
the read, guard negation dropped) and the pins must go red on every one.

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_humanlike_lifestage_guard.py [--mutate-only]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "Source"
SWIM = SRC / "Swimming" / "RM_Swim.cs"
PIT = SRC / "RM_PitFillEffects.cs"

READ = "CurKindLifeStage"
# a read that is not guarded in its own expression, with the reason (none today)
ALLOW: dict[str, str] = {
    # the read sits in the `else` of `if (p.RaceProps != null && p.RaceProps.Humanlike)` (RM_PitLipOcclusion.cs ~L248-254)
    "RM_PitLipOcclusion.cs::GraphicData g = p.ageTracker?.": "else branch of the Humanlike test",
}

SWIM_GUARDED = ("bool graphic = !rp.Humanlike && p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null;")
PIT_GUARDED = ("return p.RaceProps != null && !p.RaceProps.Humanlike && "
               "p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null;")


def _code(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    return re.sub(r"\s+", " ", text)


def read_sites(texts: dict[str, str]) -> list[tuple[str, str]]:
    """(file, statement) for every code read of CurKindLifeStage; the statement runs back to the previous ; { or }."""
    out = []
    for name, t in texts.items():
        c = _code(t)
        for m in re.finditer(READ, c):
            start = max(c.rfind(";", 0, m.start()), c.rfind("{", 0, m.start()), c.rfind("}", 0, m.start())) + 1
            out.append((name, c[start:m.start()].strip()))
    return out


def pins(texts: dict[str, str]) -> tuple[list[str], int]:
    """(failures, sites read). A site passes when a `!<x>.Humanlike &&` (or the Humanlike test of a mechanoid-only
    path) stands in its own statement before the read, or it is allow-listed."""
    fails: list[str] = []
    sites = read_sites(texts)
    for name, before in sites:
        key = name + "::" + before
        if key in ALLOW:
            continue
        if not re.search(r"!\s*[\w.]*Humanlike\s*&&", before):
            fails.append(f"{name}: unguarded CurKindLifeStage read after `{before[-80:]}`")
    sw, pit = _code(texts["RM_Swim.cs"]), _code(texts["RM_PitFillEffects.cs"])
    if SWIM_GUARDED not in sw:
        fails.append("RM_Swim.ProfileOf: the graphic line is not the guarded one")
    if PIT_GUARDED not in pit:
        fails.append("RM_PitFillEffects.IsSwimmer: the return line is not the guarded one")
    if "RaceProperties rp = p.RaceProps;" not in sw or sw.find("RaceProperties rp = p.RaceProps;") > sw.find(SWIM_GUARDED):
        fails.append("RM_Swim.ProfileOf: rp is not assigned before the guard reads it")
    return fails, len(sites)


def texts_now() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(SRC.rglob("*.cs"))}


def mutants(texts: dict[str, str]) -> list[str]:
    """Survivors: planted faults the pins fail to catch."""
    plants = {
        "swim guard removed": ("RM_Swim.cs", SWIM_GUARDED, "bool graphic = p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null;"),
        "swim guard after read": ("RM_Swim.cs", SWIM_GUARDED, "bool graphic = p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null && !rp.Humanlike;"),
        "swim negation dropped": ("RM_Swim.cs", SWIM_GUARDED, "bool graphic = rp.Humanlike && p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null;"),
        "pit guard removed": ("RM_PitFillEffects.cs", PIT_GUARDED, "return p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null;"),
        "pit negation dropped": ("RM_PitFillEffects.cs", PIT_GUARDED, "return p.RaceProps != null && p.RaceProps.Humanlike && p.ageTracker?.CurKindLifeStage?.swimmingGraphicData != null;"),
    }
    out = []
    for name, (f, a, b) in plants.items():
        t = dict(texts)
        # the pins see comment-stripped, whitespace-collapsed text; plant into the raw text by collapsed match
        raw = t[f]
        pat = r"\s+".join(re.escape(w) for w in a.split())
        new, n = re.subn(pat, lambda _m: b, raw, count=1)
        if n != 1:
            out.append(name + " (target text gone)")
            continue
        t[f] = new
        if not pins(t)[0]:
            out.append(name)
    # a new unguarded read anywhere is caught
    t = dict(texts)
    t["RM_Swim.cs"] += "\nclass X { bool f(Pawn p) { return p.ageTracker.CurKindLifeStage != null; } }\n"
    if len(pins(t)[0]) <= len(pins(texts)[0]):
        out.append("new unguarded read elsewhere")
    return out


def main() -> int:
    texts = texts_now()
    fails, n = pins(texts)
    for f in fails:
        print("FAIL pin: " + f)
    if "--mutate-only" not in sys.argv and not fails:
        pass
    ran = not fails or "--mutate-only" in sys.argv
    surv = mutants(texts) if ran else []
    for s in surv:
        print("FAIL mutant not caught: " + s)
    print(f"read {n} CurKindLifeStage site(s) in {len(texts)} FlowWorks .cs file(s); failures {len(fails)}; "
          f"limit 0 unguarded; mutants surviving {len(surv)} of 6"
          + ("" if ran else " (mutants not run: pins already red)"))
    return 1 if fails or surv else 0


if __name__ == "__main__":
    sys.exit(main())
