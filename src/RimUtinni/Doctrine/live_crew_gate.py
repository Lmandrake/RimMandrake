#!/usr/bin/env python3
"""live_crew_gate.py -- live proof of the crew gate: only Jawas are crew, any other person aboard is a slave.

    python3 src/RimUtinni/Doctrine/live_crew_gate.py [GameName]      exit 0 PASS, 1 FAIL, 2 COULD NOT LOOK

Entry: a running game (a headless one will do) whose list holds mandrake.rsw.starwarsraces, mandrake.rut.patches,
mandrake.rut.beskararmorer, mandrake.rsw.droidworks and mandrake.rut.doctrine, Doctrine at default settings.
The scenes are CrewGateProof.cs, one for each way of joining; each uses the base game's own road (its recruiting, its
quest, its trade). The game is a debug quick start that is given the campaign's scenario: the start of the campaign
itself is not played here. One scene saves the game, and the last one reads the loaded save.
"""
import os
import sys
from uuid import uuid4

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "RimMandrake", "Utils"))
import scene  # noqa: E402

PROOF = "RimMandrake.Utinni.Doctrine.CrewGateProof"
NO_STOCK = "off: nobody of this proof lives long enough to eat, and stocking the map took four minutes"
SCENES = ["Setup", "Prisoner", "FreedSlave", "WandererAccepted", "FallenStranger", "WildMan", "QuestPeople", "QuestVisitor",
          "Droid", "Trade", "MadeIntoTheClan", "BabyGrows", "BackDoor", "SwitchOff"]


def call(session, method, args=""):
    """-> the scene's own line, or None when the game gave no answer."""
    r = session.raw("jawa/static_call", type=PROOF, method=method, args=args)
    reply = next((x for x in (r, getattr(r, "v", None), getattr(r, "reply", None)) if isinstance(x, dict)), {})
    line = reply.get("result")
    print(line if line else "COULD NOT LOOK %s: %s" % (method, reply.get("message") or reply), flush=True)
    return line


def main(game):
    lines = []
    save_name = "RUT_CrewGateProof_" + uuid4().hex
    with scene.open(game, needs={"map": "fresh:quicktest", "provision": NO_STOCK}) as s:
        lines += [call(s, m) for m in SCENES]
        for _ in range(8):  # the freed slave walks to the edge of the map, and may stop to eat or sleep on the way
            s.run(4000, limit=4000, speed="Superfast")
            left = call(s, "FreedSlaveLeft")
            if left and left.startswith("PASS "):
                break
        lines.append(left)
        lines.append(call(s, "BeforeSave"))
        saved = s.raw("rimworld/save_game", saveName=save_name)
    if saved.get("success") is True:
        with scene.open(game, needs={"map": save_name, "provision": NO_STOCK}) as s:
            lines.append(call(s, "ReadSaved"))
    else:
        print("COULD NOT LOOK ReadSaved: %s" % (saved.get("message") or saved), flush=True)
        lines.append(None)
    blind = [x for x in lines if not x]
    fails = [x for x in lines if x and not x.startswith("PASS ")]
    print("%d scenes: %d passed, %d failed, %d could not look" % (len(lines), len(lines) - len(blind) - len(fails), len(fails), len(blind)))
    return 1 if fails else 2 if blind else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "SteveH1"))
