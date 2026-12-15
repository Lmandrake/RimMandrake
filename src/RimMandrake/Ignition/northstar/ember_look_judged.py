"""Stage Ignition's ember look for the fresh judge from the look save (bar ember_look; line
RIMMANDRAKE_IGNITION_A_FRESH_JUDGE_DECIDES_THE_LOCKED_BAR): load IGNITION_EMBER_LOOK_20261215_C, play in short steps until
an ember lights a catch tuft not lit before (station 5 of ember_look.py), and stop there, paused, so the flare and the young
flame stand in the frame; with no new catch in CATCH_MAX ticks it stops after them, embers in flight. Not a test of any bar.

Why a load and not the staging run's own end: on Steve3 (2026-12-15) the map that ember_look.py left paused listed no thing
(jawa/list_things scanned 0, a bridge screen capture drew no campfire, wall, grass or muffalo) while its save held them all,
and a load of that save listed them again; the judge's room then read COULD NOT LOOK (LOOK-Ignition-live_game-1-d69cb4).

    python.exe src/RimMandrake/Utils/scene.py accept src/RimMandrake/Ignition/northstar/ember_look_judged.py --game <game>
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402
import ember_look as E  # noqa: E402


def wait_for_catch(s, rd):
    """Play E.CATCH_STEP ticks at a time until a catch tuft cell not ember-lit at the start is ember-lit; stop paused.
    -> {played, new: [[station x, z, emberLitTick]], before: [lit cells at the start]}."""
    cells = [c for t in E.TUFTS_CATCH for c in E._tuft(t)]

    def lit():
        got = rd.cells("catch.lit", "emberLitTick", cells)
        return {c: v for c, v in zip(cells, got.get("v") or []) if isinstance(v, (int, float)) and v >= 0}
    before = lit()
    played, new = 0, {}
    while played < E.CATCH_MAX:
        K.play(s, E.CATCH_STEP)
        played += E.CATCH_STEP
        new = {c: v for c, v in lit().items() if c not in before}
        if new:
            break
    out = {"played": played, "new": [[c[0], c[1], v] for c, v in new.items()], "before": [list(c) for c in before]}
    print("READING judged_catch %s" % json.dumps(out), flush=True)
    return out


def main():
    import scene
    game = scene.LAUNCH.get("game") or K.GAME
    from scene import cond as c
    arcs = c.state("map", E.SHOW + "Arcs") == "ok"     # the save's ember show is read: the look's map is loaded
    con = scene.contract(claim="Ignition ember look for the judge (a look save, no bar)", kind="A", exposure=[arcs],
                         success=[c.played(1), arcs], forbidden=[], end=1, limit=61)
    # no calm profile at open: the standard calm clears with clear=true, which puts out every fire of the save (the catch
    # field's included; a load under it listed no Fire, 2026-12-15). The same calm is held here without the clear, and it
    # stays for the judge's quiet reading after this session (its lease ends by itself; release: jawa/quiet_site release).
    with scene.open(game, contract=con, needs={"mods": [K.S.MOD], "map": E.SAVE}) as s:
        calm = s.raw("jawa/quiet_site", action="calm", clear=False, minutes=240, weather="Clear")
        print("CALM %s" % str((calm or {}).get("verdict") if isinstance(calm, dict) else calm)[:200], flush=True)
        rd = K.Reader(s)
        rd.origin = (1, 1)          # the station corner of the save (ember_look.py's ORIGIN on Steve1 and Steve3)
        wait_for_catch(s, rd)
        s.raw("rimworld/pause_game", pause=True)
        print("PAUSED for the judge", flush=True)


if __name__ == "__main__":
    main()
