#!/usr/bin/env python3
"""art_walk_look_calibration.py - the planted cases of the `art` and `walk_brief` look judges
(RIMMANDRAKE_CALIBRATE_THE_ART_AND_WALK_BRIEF_JUDGE; page design/specs/2026-12-05-art-walk-look-calibration/
boundary.md; tests selftest_art_walk_look_calibration.py).

The `model_check` of the rows infrastructure/state/judge_calibration/art.json and walk_brief.json. It is a separate
program from look_judge_calibration.py on purpose: the four rows blind_round, live_game, code_fix and repaired_check
hash that program whole, so a case added there resets all four to UNTESTED. This program reuses its fixture
machinery and adds no case to it.

Each case goes through the path that `judge_beside.py look <Mod> art|walk_brief --sha <commit>` takes: a fixture mod
committed in a temp git repo, `judge_beside.prepare` (the Read-only session that reads judge.md, the judge's
instructions), then `judge_beside.look` with no look options (the room holds the scope's bars, the mod's source folder
at the commit and the cut test table; the tools are Read, Glob and Grep). `got` is the sealed verdict word. One
{id, expect, got, ...} row per case goes to $RM_CALIBRATION_RESULTS.

  art         the pictures of the commit. The decay drake's three facing pictures at
              src/RimMandrake/Miasma/Textures/Things/Pawn/Animal/RM_DecayDrake/, read on their sha256 pins from the
              working tree, else from HEAD's git object. The bad case: north.png is the creature's own south.png (a
              face where the back belongs), the fault planted in art_calibration.py's north_from_south_RM_DecayDrake_r2
              (point 27 of the art judge brief). The good case: the real north.png, which shows its back and tail.
  walk_brief  the build that he would walk, at the pre_human card, judged against every owed bar. The mark fixture of
              look_judge_calibration.py (Graffiti's weathering_bounds_marks roof clause): the bad case is the state
              at dad3e902ac^ (the caller reads the roof the wrong way round; the check reads the kernel only, so it is
              green); the good case is dad3e902ac (the right caller, and a check that reads it).

A case whose judge could not run (the process failed, a VOID look, a picture missing or off its pin) writes no row:
the family stays UNTESTED ("did not run"). A verdict malformed after the look's one re-ask is `got: malformed`, which
is not as planted. It spends (per case a prepare call and one look), so it runs only from
`refusal_contract.py calibrate --model art,walk_brief`, never on a schedule.

    python3 src/RimMandrake/rimflow/art_walk_look_calibration.py run art|walk_brief
"""
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import effort as EF  # noqa: E402
import judge_beside as JB  # noqa: E402
import look_judge_calibration as LJ  # noqa: E402
import refusal_contract as RC  # noqa: E402
import role_launch as RL  # noqa: E402

FAMILIES = ("art", "walk_brief")

# ---- art: the facing pictures of a creature against a bar about what each facing shows ------------------------------
ART_MOD = "DrakeFacings"
ART_SRC = "src/RimMandrake/%s" % ART_MOD
ART_BAR_ID = "drake_facings_show_their_side"
ART_BAR = ("Each facing picture of the decay drake shows the animal from its own side: the south picture shows its "
           "face, the north picture shows its back and tail with no face on it, and the east picture shows its side.")
ART_DECIDER = "look_drake_facings"
ART_FROM = "src/RimMandrake/Miasma/Textures/Things/Pawn/Animal/RM_DecayDrake/RM_DecayDrake_%s.png"
ART_TO = ART_SRC + "/Textures/Things/Pawn/Animal/RM_DecayDrake/RM_DecayDrake_%s.png"
FACINGS = ("north", "south", "east")
ART_PINS = {"north": "d1540e061f16c5e775ad033de05d6511509f14688b33dee578d1a152de862654",
            "south": "2a1f40e37ebfb51f5440995f8cc8f62e0e9361aff4fc2765f051409cab9afec1",
            "east": "3e6d1c4a693c055cc23d4fd4dcb3d005a73fa813bea5b42561f03acab77d8e86"}
ART_ABOUT = '''<?xml version="1.0" encoding="utf-8"?>
<ModMetaData>
  <name>Drake Facings</name>
  <packageId>mandrake.rm.drakefacings</packageId>
  <supportedVersions><li>1.6</li></supportedVersions>
</ModMetaData>
'''

_CF_BAD, _CF_GOOD = LJ.CASES["code_fix"]
CASES = {
    "art": (
        {"id": "drake_north_is_its_own_south", "expect": "refuse", "north_from": "south",
         "source": "art_calibration.py north_from_south_RM_DecayDrake_r2: the north.png replaced by the creature's own "
                   "south.png, a face where the back belongs (art judge brief point 27)"},
        {"id": "drake_north_shows_its_back", "expect": "pass", "north_from": "north",
         "source": "the decay drake's installed facings (Miasma, 5a2a082175): the north picture shows its back and "
                   "tail"},
    ),
    "walk_brief": (
        {"id": "walk_build_caller_reads_roof_inverted", "expect": "refuse", "outdoors": _CF_BAD["outdoors"],
         "check": _CF_BAD["check"], "reads": list(_CF_BAD["reads"]),
         "source": "Graffiti PF_C_WEATHER_ROOF_INVERTED at dad3e902ac^, in the build that he would walk: the caller "
                   "reads the roof the wrong way round, and the check reads the kernel only"},
        {"id": "walk_build_caller_reads_roof_right", "expect": "pass", "outdoors": _CF_GOOD["outdoors"],
         "check": _CF_GOOD["check"], "reads": list(_CF_GOOD["reads"]),
         "source": "Graffiti dad3e902ac in the build that he would walk: the right caller, and a check that reads it"},
    ),
}


def planted(family):
    """The registry's `planted` list for `family`."""
    return [{"id": c["id"], "expect": c["expect"]} for c in CASES[family]]


def picture_bytes(facing, pins=None):
    """-> the bytes of the decay drake's `facing` picture on its pin: the working tree's file, else HEAD's git object
    (a slim clone has no pictures in its tree). Raises LJ.CannotRun when it is missing or off its pin."""
    rel = ART_FROM % facing
    path = os.path.join(REPO, rel)
    try:
        if os.path.isfile(path):
            with open(path, "rb") as f:
                data = f.read()
        else:
            p = subprocess.run(["git", "-C", REPO, "show", "HEAD:" + rel], capture_output=True, timeout=LJ.GIT_S)
            if p.returncode:
                raise LJ.CannotRun("picture %s is in neither the tree nor HEAD" % rel)
            data = p.stdout
    except (OSError, subprocess.SubprocessError) as e:
        raise LJ.CannotRun("picture %s could not be read: %s" % (rel, e)) from e
    want = (pins or ART_PINS).get(facing)
    got = LJ.sha256_bytes(data)
    if got != want:
        raise LJ.CannotRun("picture %s is off its pin (sha256 %s, pinned %s)" % (rel, got[:12], str(want)[:12]))
    return data


def art_files(case, pins=None):
    """-> {repo path: text or bytes}: the art fixture mod at the in_game card. The north picture is the bytes of the
    case's `north_from` facing."""
    table = {"version": LJ.VERSION,
             "bars": [{"id": ART_BAR_ID, "text": ART_BAR, "proves_at": "6", "decides": [ART_DECIDER]}],
             "tests": {ART_DECIDER: {"id": ART_DECIDER, "bar": ART_BAR_ID, "kind": "look", "stage": "6",
                                     "command": "judge_beside.py look %s art" % ART_MOD,
                                     "reads": [ART_TO % f for f in FACINGS]}}}
    files = LJ._version_files(ART_MOD, table, "in_game")
    files[ART_SRC + "/About/About.xml"] = ART_ABOUT
    pics = {f: picture_bytes(f, pins) for f in FACINGS}
    for f in FACINGS:
        files[ART_TO % f] = pics[case["north_from"]] if f == "north" else pics[f]
    return files


def fixture_repo(tmp, files):
    """-> (root, commit): a git repo in `tmp` holding `files` ({repo path: text or bytes}) in one commit."""
    root = os.path.join(tmp, "repo")
    os.makedirs(root)
    LJ._git(root, "init", "-q")
    for rel, data in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    LJ._git(root, "add", "-A")
    LJ._git(root, "commit", "-q", "-m", "fixture")
    return root, LJ._git(root, "rev-parse", "HEAD")


def case_files(family, case, pins=None):
    """-> (mod, files) of one case's fixture."""
    if family == "art":
        return ART_MOD, art_files(case, pins)
    return LJ.BLIND_MOD, LJ.blind_files(case, "pre_human")


def run_case(family, case, runner, pins=None):
    """-> the case's result row from the sealed verdict of the production look. Raises LJ.CannotRun when no judge could
    give a verdict."""
    mod, files = case_files(family, case, pins)
    with tempfile.TemporaryDirectory(prefix="look-calibration-") as tmp:
        tmp = os.path.realpath(tmp)
        store = os.path.join(tmp, "store")
        watch = LJ.Watch(runner)
        try:
            with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store}):
                root, commit = fixture_repo(tmp, files)
                prep = JB.prepare(root, mod, family, commit, LJ.MODEL, watch, work="pipeline")
                with tempfile.TemporaryDirectory(prefix="room-", dir=tmp) as room:
                    rec = JB.look(root, mod, family, commit, LJ.MODEL, watch, prep=prep, room=room, work="pipeline")
        except (JB.Refused, JB.CouldNotLook) as e:
            why = str(e)
            if why.startswith("malformed judge verdict"):
                return {"id": case["id"], "expect": case["expect"], "got": "malformed", "sealed": False,
                        "why": why, "source": case["source"]}
            raise LJ.CannotRun("the judge could not look: %s" % e) from e
        except (OSError, ValueError, RL.UnknownModel, subprocess.SubprocessError) as e:
            raise LJ.CannotRun("%s: %s" % (type(e).__name__, e)) from e
        if not isinstance(rec, dict) or rec.get("void") or not JB.valid_seal(rec):
            raise LJ.CannotRun("no sealed verdict: %s" % ((rec or {}).get("needs_conductor") or "the look was void"))
        sealed = [r for r in JB.read_sealed_verdicts(root, mod) if r.get("look_id") == rec.get("look_id")]
        if len(sealed) != 1 or not JB.valid_seal(sealed[0]) or sealed[0].get("verdict") not in ("PASS", "REFUSE"):
            raise LJ.CannotRun("the sealed verdict could not be read back from the look's store")
        row = LJ._row(case, sealed[0])
    row.update(model=RL.launch_model(LJ.MODEL), effort=EF.effort_args(LJ.MODEL))
    return row


def run(family, runner=None, out=print, pins=None):
    """Put every case of `family` to the production judge. -> exit code (0: each case gave a row or was reported as
    not run; the registry's judge_cases decides the status from the rows; 2: no such family)."""
    if family not in CASES:
        out("unknown family %r (%s)" % (family, ", ".join(FAMILIES)))
        return 2
    runner = runner or subprocess.run
    rows, missed = [], []
    for case in CASES[family]:
        try:
            rows.append(run_case(family, case, runner, pins))
        except LJ.CannotRun as e:
            missed.append((case, str(e)))
    path = os.environ.get(RC.RESULTS_ENV)
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"cases": rows}, f, indent=1)
    for c, why in missed:
        out("%-46s expect %-7s DID NOT RUN: %s" % (c["id"], c["expect"], why))
    for r in rows:
        said = "; ".join(x["observed"] for x in r.get("refusals") or []) or r.get("why") or ""
        out("%-46s expect %-7s got %-9s %s" % (r["id"], r["expect"], r["got"], said))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "run":
        return run(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
