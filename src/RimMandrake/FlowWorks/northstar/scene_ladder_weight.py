"""scene_ladder_weight.py - FlowWorks: a ladder breaks under a creature too heavy for it; a colonist in plain clothes climbs. Kind A.

RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH (owner, 2026-11-28: "Any creature attempting to use a ladder above
this weight destroys the ladder with a letter and a crunching noise. This should include gaunt humanoids in heavy armor and gear
as well as your elephant example."). The offline rule is LadderWeight_* (SelfTest/LadderWeightChecks.cs); this scene shows it in
the game, on the shipped default limit (75 kg).

Contract, before the first run:
- claim: a colonist in plain clothes climbs out of a pit by its ladder and the ladder stays; a colonist in full flak armor who
  starts down another ladder breaks it and stays on top; a colony elephant that starts down a third ladder breaks it and stays
  on top; each break sends a letter that names the creature.
- entry point: the fixture save FLOWWORKS_LADDER_WEIGHT_FIXTURE that scene_ladder_weight_stage.py makes (three 3 x 3 pits in
  a row at x 100, 106 and 112, z 100; A and C 2 m with a portable ladder, B 3 m with a wooden wall ladder: an elephant climbs
  2 m of wall by itself). A holds the plain colonist (69.35 kg) on its floor; the armored colonist (77.85 kg) stands north of
  C, the elephant (240 kg) north of B; each weight is read off the pawn's Mass stat when it is staged. Each ladder stands in its pit's north row, hung on the north wall; the lip row is z 103.
- valid opportunity: the armored colonist or the elephant stands on the lip row above a ladder, ordered down into its pit.
- success (last sample): ladder A stands and the plain colonist is out on the ground; ladders C and B are gone; the armored
  colonist and the elephant are still at or above the lip row.
- forbidden (any tick): the armored colonist or the elephant enters its pit (z 102 or lower); the plain colonist is downed.
- end: ladders C and B both gone and the plain colonist on the ground, or the limit.
The letters are read after the run (jawa/letter_list, a read-only tool), outside the judged conditions: two "Ladder broken"
letters, one with each creature as its look target, are printed as LETTERS ok.

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_ladder_weight.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_ladder_weight.py --plant weight_off
The planted fault switches the mechanic off (RM_LadderParitySettings.ladderWeightLimitOn, shipped on): the armored colonist then
climbs down into his pit and the scene must read MOD FAILURE.
"""
import scene
from scene import cond as c

GAME, SAVE = "ArchSmall", "FLOWWORKS_LADDER_WEIGHT_FIXTURE"
LIP = 103                                            # the pits' lip row (pits z 100..102)
PLAIN, HEAVY, ELEPH = "Human39469", "Human39476", "Elephant39484"     # in that save (scene_ladder_weight_stage.py prints them)
LADDERS = ["RM_LadderPortable39466", "RM_LadderPortable39467", "RM_Ladder39468"]   # A (plain), C (armored), B (elephant)
SETTINGS = "RimMandrake.FlowWorks.RM_LadderParitySettings"
TICKS = 3000                                         # hang guard: each walk is under 10 squares, a few hundred ticks; 10x and more


def z_of(who):
    return c.value(who, "positionInt.z")


def gone(alias):
    return c.state(alias, "positionInt") == "gone"


weight = scene.contract(
    claim="a ladder breaks under a creature too heavy for it and holds a colonist in plain clothes", kind="A",
    exposure=c.any_(z_of("heavy") == LIP, z_of("eleph") == LIP),
    success=[c.state("ladders[0]", "positionInt") == "ok", z_of("plain") > LIP, gone("ladders[1]"), gone("ladders[2]"),
             z_of("heavy") >= LIP, z_of("eleph") >= LIP],
    forbidden=[z_of("heavy") < LIP, z_of("eleph") < LIP, c.value("plain", "health.Downed") == True],   # noqa: E712
    end=c.all_(gone("ladders[1]"), gone("ladders[2]"), z_of("plain") > LIP), limit=TICKS)

planted = scene.plant() == "weight_off"

with scene.open(GAME, contract=weight, needs={"mods": ["FlowWorks"], "map": SAVE, "calm": "standard"}) as s:
    s.stage(cast={"plain": dict(take=PLAIN), "heavy": dict(take=HEAVY), "eleph": dict(take=ELEPH), "ladders": dict(take=LADDERS)})
    prior = (s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="get", field="ladderWeightLimitOn") or {}).get("value") if planted else None
    try:
        if planted:
            s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="ladderWeightLimitOn", value="False")
        # one act each (a batch stops at the first act that is not done): out of pit A to the ground, down into C, down into B
        for who, cell, what in (("plain", (100, LIP + 1), "climb out"), ("heavy", (106, 100), "climb down"), ("eleph", (112, 100), "climb down")):
            e = s.act.job(who, "Goto", cell=cell, name="%s %s" % (who, what))
            reply = (e.observed or {}).get("reply") or {}
            if not getattr(e, "accepted", False) and reply.get("accepted") is not True:
                raise scene.Fault("ACT_NOT_DONE", detail="the %s order was not taken: %r %s" % (who, e, str(e.observed)[:300]))
        run = s.run(until=weight.end, limit=weight.limit)
        print(run, run.receipt)
        letters = s.raw("jawa/letter_list") or {}
    finally:
        if planted:   # the setting back to what it read before the plant, on every exit path
            s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="ladderWeightLimitOn", value=str(prior) if prior is not None else "True")
    folder = s.run_dir
broke = [lt for lt in (letters.get("letters") or []) if (lt.get("label") or {}).get("RawText") == "Ladder broken"]
named = sorted({i for lt in broke for i in (lt.get("lookTargetIds") or [])})
ok = len(broke) == 2 and named == sorted([HEAVY, ELEPH])
print("LETTERS %s: %d 'Ladder broken' letter(s), look targets %s (want 2, %s)" % ("ok" if ok else "NOT", len(broke), named, sorted([HEAVY, ELEPH])))
print(scene.judge(folder))
