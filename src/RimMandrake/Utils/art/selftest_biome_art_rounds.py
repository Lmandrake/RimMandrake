#!/usr/bin/env python3
"""selftest_biome_art_rounds.py -- a judge's broken answer is never a KEEP, and a redraw follows the judge's latest look.

    python3 src/RimMandrake/Utils/art/selftest_biome_art_rounds.py      exit 0 PASS, 1 FAIL
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="selftest_bar_"))      # hermetic: no real queue, store or ledger is touched
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DATA_ROOT"], os.environ["ARTPIPE_STATE"] = str(TMP / "data"), str(TMP / "artpipe")
sys.path.insert(0, str(HERE))
import biome_art_rounds as R  # noqa: E402

FAILS = []


def check(cond, what, detail=""):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(what)


def main() -> int:
    k = [TMP / "k1.json", TMP / "k2.json"]
    k[0].write_text(json.dumps({"verdicts": [dict(row="A", job="A_south", verdict="REDO"), dict(row="A", job="A_east", verdict="KEEP"),
                                             dict(row="B", job="B", verdict="REDO"), dict(row="C", job="C", verdict="KEEP"),
                                             dict(row="D", job="D", verdict="REDO"), dict(row="D", job="D", verdict="KEEP"),
                                             dict(row="E", job="E", verdict="KEEP")]}))
    k[1].write_text(json.dumps({"verdicts": [dict(row="B", job="B", verdict="KEEP"), dict(row="E", job="E", verdict="REDO")]}))
    with contextlib.redirect_stdout(io.StringIO()):
        R.main(["kept", "--verdict", str(k[0]), str(k[1]), "--out", str(TMP / "kept.json")])
    got = json.loads((TMP / "kept.json").read_text())
    check(got == ["B", "C", "D"], "a row is kept whole or not at all, by the last look", got)
    got = R.answers('[{"n":1,"verdict":"KEEP"},{"n":2,"verdict":"REDO"},{"n":3,"verdict":"fine"},'
                    '{"n":4,"verdict":"REDO","violated":"B2","fix":"Brighten it."},{"n":9,"verdict":"KEEP"}]', 4)
    check(sorted(got) == [1, 4] and got[1]["verdict"] == "KEEP" and got[4]["verdict"] == "REDO"
          and R.answers("no array", 2) == {}, "an incomplete answer leaves its row unjudged, a complete REDO is kept", got)
    pic = {}
    for n in ("fresh", "stored", "both"):
        pic[n] = TMP / f"{n}_store.png"
        pic[n].write_bytes(b"s")
        if n != "stored":
            (TMP / "artpipe/_artsrc" / n).mkdir(parents=True)
            (TMP / "artpipe/_artsrc" / n / f"{n}.png").write_bytes(b"a")
    keep, R.BA.stored_renders = R.BA.stored_renders, lambda idx: {n: pic[n] for n in ("stored", "both")}
    got = {n: p.read_bytes() for n, p in R.pictures(None).items()}
    R.BA.stored_renders = keep
    check(got == {"fresh": b"a", "stored": b"s", "both": b"a"}, "a drawing in the queue's own folder wins over its stored copy", got)
    for st in ("pending", "active", "done", "failed", "_artsrc"):
        (TMP / "artpipe" / st).mkdir(parents=True, exist_ok=True)
    rows = [{"id": f"dregen_RM_{n}_v1", "kind": "item", "prompt": n} for n in ("Seam", "Wrong", "Fine", "Revoked")]
    rows.append({"id": "dregen_RM_Late_v2", "kind": "item", "prompt": "Late"})       # a list that starts at the second round
    for r in rows:
        (TMP / "artpipe/done" / f"{r['id']}.json").write_text("{}")
        (TMP / "artpipe/_artsrc" / r["id"]).mkdir()
        (TMP / "artpipe/_artsrc" / r["id"] / f"{r['id']}.png").write_bytes(b"x")
    say = lambda brief, **kw: json.dumps({"verdicts": [dict(row=f"dregen_RM_{n}_v{1 + (n == 'Late')}", job=f"dregen_RM_{n}_v{1 + (n == 'Late')}", verdict=v,
                                                            redo_brief=(brief if v == "REDO" else None))
                                                       for n, v in kw.items()]})
    a, b, jobs, out = (TMP / n for n in ("a.json", "b.json", "jobs.json", "out.json"))
    a.write_text(say("Draw it wet.", Seam="REDO", Wrong="REDO", Fine="KEEP", Revoked="KEEP", Late="REDO"))
    b.write_text(say("Draw it dark.", Seam="KEEP", Wrong="REDO", Revoked="REDO"))  # judged again: Seam healed, Wrong re-briefed, Revoked sent back
    jobs.write_text(json.dumps({"rows": rows}))
    real, R.BA.A.Index = R.BA.A.Index, lambda: type("Idx", (), {"variants": {}})()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            R.cmd_redraw(argparse.Namespace(jobs=jobs, verdict=[a, b], out=out))
    finally:
        R.BA.A.Index = real
    new = json.loads(out.read_text())
    check([(r["id"], r["prompt"]) for r in new] == [("dregen_RM_Wrong_v2", "Wrong Draw it dark."),
                                                      ("dregen_RM_Revoked_v2", "Revoked Draw it dark."),
                                                      ("dregen_RM_Late_v3", "Late Draw it wet.")],
          "only a row whose latest verdict is REDO is drawn again, with the judge's latest fix", new)
    (TMP / "artpipe/failed").mkdir(exist_ok=True)
    (TMP / "artpipe/failed/dregen_RM_Half_v1_south.json").write_text("{}")
    jobs.write_text(json.dumps({"rows": [{"id": "dregen_RM_Half_v1", "kind": "building", "prompt": "Half", "target_def": "RM_Half",
                                          "facings": ["south"]}]}))
    repo, R.REPO, said = R.REPO, TMP, io.StringIO()
    R.BA.A.Index = lambda: type("Idx", (), {"variants": {}})()
    try:
        with contextlib.redirect_stdout(said):
            rc = R.main(["judge", "--jobs", str(jobs), "--name", "half"])
    finally:
        R.REPO, R.BA.A.Index = repo, real
    check(rc == 1 and "FAILED: dregen_RM_Half_v1" in said.getvalue(),
          "a row whose drawing failed is named and is not counted as judged", (rc, said.getvalue()))
    print("selftest_biome_art_rounds: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
