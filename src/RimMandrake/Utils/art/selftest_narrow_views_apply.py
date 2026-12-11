#!/usr/bin/env python3
"""Selftest of narrow_views_apply.py: his answers on the narrow-view pick images become art.py install calls and
a redraw list, and nothing replaces art that changed after the look.

Green when: an unmentioned row takes its group's default; W installs every candidate file of the row once; B-group
"widen where shown, redraw the rest" installs the widened file and lists the redraw texture; R and K install nothing;
W on a row with no widened view is refused; an unknown number is refused; a target whose bytes are no longer the ones
the candidate was made from is skipped and named (never overwritten).
Run: python3 src/RimMandrake/Utils/art/selftest_narrow_views_apply.py
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import narrow_views_apply as NV  # noqa: E402

FAILS = []


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def row(n, group, cands, tex):
    return {"n": n, "row": f"RM_T{n}", "label": f"T{n}", "group": group,
            "default": {1: "widen", 2: "widen_redraw", 3: "redraw"}[group], "textures": tex, "candidates": cands}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        tgt = {}
        for name in ("a", "b", "c"):
            p = root / "src/RimMandrake/M/Textures" / f"{name}.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(name.encode())
            tgt[name] = p

        def cand(name, base=None):
            return {"mod": "RimMandrake/M", "rel": f"Textures/{name}.png", "sha": hashlib.sha256(b"new" + name.encode()).hexdigest(),
                    "base": hashlib.sha256(base if base is not None else name.encode()).hexdigest()}
        rows = [row(1, 1, [cand("a")], [{"name": "A", "kind": "widen", "facing": "north"}]),
                row(2, 2, [cand("b")], [{"name": "B", "kind": "widen", "facing": "north"}, {"name": "B2", "kind": "redraw", "facing": "north"}]),
                row(3, 3, [], [{"name": "C", "kind": "redraw", "facing": "north"}]),
                row(4, 1, [cand("c", base=b"older")], [{"name": "D", "kind": "widen", "facing": "south"}])]
        plan = NV.plan(rows, {}, root)
        check([a["row"] for a in plan["install"]] == ["RM_T1", "RM_T2"], f"defaults: group A and B rows install their widened file ({[a['row'] for a in plan['install']]})")
        check([r["row"] for r in plan["redraw"]] == ["RM_T2", "RM_T3"] and plan["redraw"][0]["textures"] == ["B2"],
              f"defaults: the B-group redraw texture and the C-group row are listed ({plan['redraw']})")
        check([s["row"] for s in plan["skipped"]] == ["RM_T4"], f"a target that changed since the look is skipped and named ({plan['skipped']})")
        p2 = NV.plan(rows, {1: "K", 2: "R", 3: "K"}, root)
        check(p2["install"] == [] and [r["row"] for r in p2["redraw"]] == ["RM_T2"] and p2["keep"] == ["RM_T1", "RM_T3"],
              f"K installs nothing and is kept; R lists the whole row ({p2})")
        check([r["textures"] for r in p2["redraw"]] == [["B", "B2"]],
              f"explicit R redraws both textures in the mixed row ({p2['redraw']})")
        for bad, why in (({3: "W"}, "W with no widened view"), ({9: "K"}, "an unknown number")):
            try:
                NV.plan(rows, bad, root)
                check(False, f"{why} is refused")
            except NV.AnswerError:
                check(True, f"{why} is refused")
        ran = []
        NV.apply_plan(plan, "his words", lambda argv: ran.append(argv) or 0, dry_run=True, root=root)
        check(len(ran) == 2 and all("--dry-run" in a for a in ran) and all("--owner-said" in a for a in ran),
              f"a dry run passes --dry-run and his words to art.py install ({ran})")
        ran = []
        NV.apply_plan(plan, "", lambda argv: ran.append(argv) or 0, dry_run=True, root=root,
                      per_ruling="R", why="w")
        check(len(ran) == 2 and all("--per-ruling" in a and "--owner-said" not in a for a in ran),
              f"the Conductor route passes --per-ruling and no words of his ({ran})")
        pick_map = root / "pick_map.json"
        pick_map.write_text(json.dumps(rows))
        installed = []

        def install(argv):
            rel = argv[4]
            installed.append(rel)
            (tgt["a"].parent.parent / rel).write_bytes(b"widened")
            if rel == "Textures/a.png":
                tgt["b"].write_bytes(b"newer art")
            return 0

        with patch.object(NV, "REPO", root), patch.object(NV, "_run", install):
            rc = NV.main(["--map", str(pick_map), "--owner-said", "his words", "--apply"])
        check(NV.main(["--map", str(pick_map)]) == 2 and NV.main(["--map", str(pick_map), "--per-ruling", "R"]) == 2,
              "no authority, or a ruling with no --why, is refused")
        result = json.loads(pick_map.with_name("redraw_list.json").read_text())
        check(rc == 0 and installed == ["Textures/a.png"] and tgt["b"].read_bytes() == b"newer art",
              f"an edit during an earlier install survives ({installed})")
        check({"row": "RM_T2", "why": "changed after the look: Textures/b.png"} in result["skipped"]
              and [r["row"] for r in result["redraw"]] == ["RM_T3"],
              f"the newly stale row is named and its redraw omitted ({result})")
    print("PASS" if not FAILS else f"FAIL: {len(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
