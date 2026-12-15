"""The sitting stepper's commands for the proof_all_<block> keeper saves of Gimme Some Slack.

A keeper save `proof_all_<block>` is the map at the end of one block of the dense proof (northstar/proof_all.py). Its
scenes have no run of their own: the rows that decide a scene come from the blocks of the dense proof
(validation.scene_rows_for). The test table names `validation.py` for these checks, which is no command that runs one
scene. This module gives each (block, scene) one command that runs ONLY that block and reads ONLY that scene's rows of it:

    python.exe -u src/RimMandrake/GimmeSomeSlack/northstar/proof_all.py --live --no-shots --only <block> --rows-of <scene>

`--rows-of` implies --skip-offline: the offline rows (O1..O8) belong to no block, so the reading is "the rows this block
makes for the scene", never the scene's whole verdict (the whole verdict stays the pipeline's: validation.py --scenes-from).

    python3 src/RimMandrake/GimmeSomeSlack/northstar/sitting_steps.py write   # writes version/sitting_steps.json
    python3 src/RimMandrake/GimmeSomeSlack/northstar/sitting_steps.py check   # exit 1 when the file differs from what the code makes

The file is read by Utils/sitting_step.py (design/specs/2026-12-14-sitting-stepper/boundary.md). It is a separate file so
that a rerun of the test table (make_test_table.py) cannot overwrite it.
Which blocks make which rows: DECLARED_ROWS of proof_all.py, plus the rows that a full run was seen to emit with a block tag
(DECLARED_ROWS drifts: a row the run emits and the list lacks is real; the list's own comment says so).
"""
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(GSS, "..", "..", ".."))
OUT = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "sitting_steps.json")
# the blocks that have a keeper save (the matrix boards have none: stage_keeper.py page, "Not kept")
KEEPER_BLOCKS = ("core", "aerial", "style", "scenes")
# full proof results whose rows carry their block tag (the staging page's evidence)
OBSERVED = ("design/RimMandrake/gss_scene_sitting_2026-12-14/evidence/out/proof_all_gss.json.gz",
            "design/RimMandrake/gss_scene_sitting_2026-12-14/evidence/out/proof_all_flowworks.json.gz")
COMMAND = ("python.exe -u src/RimMandrake/GimmeSomeSlack/northstar/proof_all.py --live --no-shots "
           "--only %s --rows-of %s")


# the gravship keeper saves (scenario 4): one own driver, gravship_scene.py <mode>, one mode per save (scene part -> mode). The three
# flight modes also read GS4 (sc_ship_ground_wire_snaps) inside the same run; launch_warning is GS5 alone (its docstring).
GRAVSHIP_DRIVER = "python.exe -u src/RimMandrake/GimmeSomeSlack/northstar/gravship_scene.py %s"
GRAVSHIP_PARTS = {"gravship_keep_on": ("on", ("sc_gravship", "sc_ship_ground_wire_snaps")),
                  "gravship_keep_off": ("off", ("sc_gravship", "sc_ship_ground_wire_snaps")),
                  "gravship_off_autolink": ("off_autolink", ("sc_gravship", "sc_ship_ground_wire_snaps")),
                  "launch_warning": ("launch_warning", ("sc_launch_warns_snapping_wires",))}


def match(want, rid):
    """A scene's row id `want` (a trailing * is a prefix) names the row `rid`."""
    return rid.startswith(want[:-1]) if want.endswith("*") else rid == want


def wanted_in_block(want, block, declared, observed_rows):
    """-> the entries of `want` that block `block` makes: declared for it, or seen in a run with that block tag."""
    mine = []
    for w in want:
        if any(match(w, i) for i in declared.get(block, ())) or any(
                r.get("block") == block and match(w, r["id"]) for r in observed_rows):
            mine.append(w)
    return mine


def block_verdict(sid, block, rows, declared, want, scene_verdict):
    """-> (status, detail) of scene `sid` over the rows of ONE block of a run: the scene's entries that the block makes,
    each read from the run's rows tagged with that block. An entry the block makes and the run did not write is MISSING
    (so UNMEASURED), as in validation.scene_verdict; a scene with no entry in the block is UNMEASURED, never PASS."""
    brows = [r for r in rows if r.get("block") == block]
    # Receipts establish membership even when this run omitted a row. Only brows supplies verdicts.
    mine = wanted_in_block(want, block, declared, observed_rows() + brows)
    if not mine:
        return "UNMEASURED", {"rows": {}, "why": "no row of scene %s comes from block %s" % (sid, block)}
    return scene_verdict(sid, brows, want=mine)


def observed_rows(repo=REPO):
    out = []
    for p in OBSERVED:
        path = os.path.join(repo, p)
        if os.path.exists(path):
            with gzip.open(path, "rt", encoding="utf-8") as f:
                out += [r for r in (json.load(f).get("rows") or []) if isinstance(r, dict) and r.get("id")]
    return out


def build(repo=REPO):
    """-> the file's content, from the code: the scenes of scenes.json that validation.py decides by rows, per block."""
    for p in (GSS, HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
        if p not in sys.path:
            sys.path.insert(0, p)
    import proof_all
    import validation as V
    declared = proof_all.DECLARED_ROWS
    seen = observed_rows(repo)
    with open(os.path.join(repo, "design", "concepts", "GimmeSomeSlack", "scenes.json"), encoding="utf-8") as f:
        scenes = json.load(f)["scenes"]
    parts = {}
    for sc in scenes:
        sid = sc["id"]
        if not (sc.get("entry_point") or "").startswith("src/RimMandrake/GimmeSomeSlack/validation.py::"):
            continue
        want = V.scene_rows_for(sid)
        for b in KEEPER_BLOCKS:
            if wanted_in_block(want, b, declared, seen):
                parts.setdefault("proof_all_" + b, {})[sid] = COMMAND % (b, sid)
    for part, (mode, checks) in GRAVSHIP_PARTS.items():
        parts[part] = {c: GRAVSHIP_DRIVER % mode for c in checks}
    return {"doc": "sitting_steps.py write: the commands that run ONE block of the dense proof and read ONE scene's rows "
                   "of it (northstar/sitting_steps.py; read by Utils/sitting_step.py). Do not edit by hand.",
            "from": list(OBSERVED), "parts": {k: dict(sorted(v.items())) for k, v in sorted(parts.items())}}


def main(argv=None):
    verb = (argv or sys.argv[1:] or [""])[0]
    if verb not in ("write", "check"):
        print(__doc__)
        return 2
    want = build()
    text = json.dumps(want, indent=1, sort_keys=False) + "\n"
    if verb == "write":
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("wrote %s: %s" % (OUT, {k: len(v) for k, v in want["parts"].items()}))
        return 0
    have = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    if have != text:
        print("FAIL %s differs from what the code makes: REPAIR: python3 %s write" % (OUT, os.path.relpath(__file__, REPO)))
        return 1
    print("PASS %s is what the code makes" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
