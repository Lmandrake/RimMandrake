"""scene_ladder_weight.py - FlowWorks: a wooden ladder breaks under a loaded colonist; it holds a colonist in battle armor, and a steel ladder holds the loaded one. Kind A.

RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH (owner, 2026-11-28: "Any creature attempting to use a ladder above
this weight destroys the ladder with a letter and a crunching noise."). The offline rule is LadderWeight_* (SelfTest/
LadderWeightChecks.cs); this scene shows it in the game, on the shipped default limit (95 kg).

Retuned by the owner the same day: "The Steel Ladder should NOT BREAK from weight. Period. The wooden ladder should break at the
limits I specified: a giant human. Armored normal men or a man carrying a stone should not break it." The test creature is a
colonist of normal size, not an elephant: "Just use an extremely heavy and strong colonist of normal size." and "Modify their
carrying capacity and give them heavy things to achieve this effect".

Contract, before the first run:
- claim: a colonist in plain clothes climbs out of a pit by its ladder and the ladder stays; a colonist in full flak armor
  climbs down another ladder into his pit and that ladder stays; a loaded colonist (armor, two granite chunks in his pack, an
  archotech arm for carrying capacity) who starts down a wooden wall ladder breaks it and stays on top, and the break sends
  a letter that names him; a second colonist loaded the same way climbs down a steel wall ladder and the steel ladder stays.
- entry point: the fixture save FLOWWORKS_LADDER_WEIGHT_FIXTURE that scene_ladder_weight_stage.py makes (four 3 x 3 pits in
  a row at x 100, 106, 112 and 118, z 100; A and C 2 m with a portable ladder, B 3 m with a wooden wall ladder, D 3 m with a
  steel wall ladder; a colonist climbs no 3 m wall by himself). A holds the plain colonist (69.35 kg) on its floor; the armored
  colonist (77.85 kg) stands north of C; the loaded colonists (124.25 kg each, carrying capacity 94) stand north of B and D.
  Each weight is read off the pawn's Mass stat when it is staged. Each ladder stands in its pit's north row, hung on the
  north wall; the lip row is z 103.
- valid opportunity: the armored colonist or a loaded colonist stands on the lip row above a ladder, ordered down into its pit.
- success (last sample): ladder A stands and the plain colonist is out on the ground; ladder C stands and the armored
  colonist is in his pit; ladder B is gone and the first loaded colonist is still at or above the lip row; ladder D stands and
  the second loaded colonist is in his pit.
- forbidden (any tick): ladder A, C or D is gone; the first loaded colonist enters his pit (z 102 or lower); the plain
  colonist is downed.
- end: ladder B gone, the plain colonist on the ground, and the armored and the second loaded colonist in their pits, or the
  limit.
The letters are read after the run (jawa/letter_list, a read-only tool), outside the judged conditions: one "Ladder broken"
letter, with the first loaded colonist as its look target, is printed as LETTERS ok.

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_ladder_weight.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_ladder_weight.py --plant limit_low
The planted fault sets the limit too low (RM_LadderParitySettings.ladderWeightLimitKg 60, shipped 95): a normal-sized colonist
in armor then breaks his ladder, and the scene must read MOD FAILURE.
"""
import scene
from scene import cond as c

GAME, SAVE = "ArchSmall", "FLOWWORKS_LADDER_WEIGHT_FIXTURE"
LIP = 103                                            # the pits' lip row (pits z 100..102)
PLAIN, HEAVY, LOADED, STEEL = "Human35338", "Human35346", "Human35354", "Human35365"   # in that save (the stage prints them)
LADDERS = ["RM_LadderPortable35334", "RM_LadderPortable35335", "RM_Ladder35336", "RM_LadderSteel35337"]   # A, C, B (wood), D (steel)
SETTINGS = "RimMandrake.FlowWorks.RM_LadderParitySettings"
TICKS = 3000                                         # hang guard: each walk is under 10 squares, a few hundred ticks; 10x and more


def z_of(who):
    return c.value(who, "positionInt.z")


def gone(alias):
    return c.state(alias, "positionInt") == "gone"


def stands(alias):
    return c.state(alias, "positionInt") == "ok"


weight = scene.contract(
    claim="a wooden ladder breaks under a loaded colonist and holds a normal-sized colonist in plain clothes or in battle armor; "
          "a steel ladder holds the loaded colonist",
    kind="A",
    exposure=c.any_(z_of("heavy") == LIP, z_of("loaded") == LIP, z_of("steel") == LIP),
    success=[stands("ladders[0]"), z_of("plain") > LIP, stands("ladders[1]"), z_of("heavy") < LIP, gone("ladders[2]"),
             z_of("loaded") >= LIP, stands("ladders[3]"), z_of("steel") < LIP],
    forbidden=[gone("ladders[0]"), gone("ladders[1]"), gone("ladders[3]"), z_of("loaded") < LIP,
               c.value("plain", "health.Downed") == True],   # noqa: E712
    end=c.all_(gone("ladders[2]"), z_of("plain") > LIP, z_of("heavy") < LIP, z_of("steel") < LIP), limit=TICKS)

planted = scene.plant() == "limit_low"
# the plant goes in as the session's settings overlay (a raw set of the field while a session is open is refused without its
# driver, and the run then played the shipped setting: live ArchSmall 2026-11-28, run_cd8c0ff782)
overlay = {"name": "limit_low", "entries": [{"typeName": SETTINGS, "field": "ladderWeightLimitKg", "value": "60"}]} if planted else "none"

with scene.open(GAME, contract=weight, needs={"mods": ["FlowWorks"], "map": SAVE, "calm": "standard", "overlay": overlay}) as s:
    s.stage(cast={"plain": dict(take=PLAIN), "heavy": dict(take=HEAVY), "loaded": dict(take=LOADED), "steel": dict(take=STEEL),
                  "ladders": dict(take=LADDERS)})
    # one act each (a batch stops at the first act that is not done): out of pit A to the ground, down into C, B and D
    for who, cell, what in (("plain", (100, LIP + 1), "climb out"), ("heavy", (106, 100), "climb down"),
                            ("loaded", (112, 100), "climb down"), ("steel", (118, 100), "climb down")):
        e = s.act.job(who, "Goto", cell=cell, name="%s %s" % (who, what))
        reply = (e.observed or {}).get("reply") or {}
        if not getattr(e, "accepted", False) and reply.get("accepted") is not True:
            raise scene.Fault("ACT_NOT_DONE", detail="the %s order was not taken: %r %s" % (who, e, str(e.observed)[:300]))
    run = s.run(until=weight.end, limit=weight.limit)
    print(run, run.receipt)
    letters = s.raw("jawa/letter_list") or {}
    folder = s.run_dir
broke = [lt for lt in (letters.get("letters") or []) if (lt.get("label") or {}).get("RawText") == "Ladder broken"]
named = sorted({i for lt in broke for i in (lt.get("lookTargetIds") or [])})
ok = len(broke) == 1 and named == [LOADED]
print("LETTERS %s: %d 'Ladder broken' letter(s), look targets %s (want 1, %s)" % ("ok" if ok else "NOT", len(broke), named, [LOADED]))
print(scene.judge(folder))
