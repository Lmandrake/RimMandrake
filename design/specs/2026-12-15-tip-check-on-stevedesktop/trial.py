#!/usr/bin/env python3
"""The side-by-side trial of the tip check on SteveDesktop (item RIMMANDRAKE_MOVE_THE_TIP_CHECK_TO_STEVEDESKTOP_AND_MAKE).

It runs, on this machine, the checks that Archmagi's tip check already ran on a commit of origin/main, in a full
checkout of that commit (publish.full_head_tree on the tip lane), through the tip check's own runner (tip_check._run),
and confirms each red alone, as the tip check does. It writes NO pointer, files no ticket, raises no alarm and offers
no revert: it never calls tip_check.check and passes no base, so publish never compares or alarms.

    trial.py PLAN.json OUT.jsonl [--sets F,R,U] [--workers 3]

PLAN.json: {"F": [{"tip": sha, "tests": [...]}, ...], "R": [...], "U": [...]}. OUT.jsonl: one line per (set, tip),
appended; a (set, tip) already in OUT is skipped, so a killed trial goes on where it stopped.
Run it inside rm-verifier.slice with the unit's environment, so the bound is the tip check's own:
    systemd-run --user --slice=rm-verifier.slice --wait --pipe -p Nice=10 -E RM_PUBLISH_CHECK_SLOT_HELD=rm-verifier.slice \
        -E RM_DOOR_CACHE_MODE=off ... python3 trial.py ...
"""
import argparse
import fcntl
import json
import os
import sys
import time

TOP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(TOP, "src", "RimMandrake", "Utils"))
import publish as P      # noqa: E402
import tip_check as T    # noqa: E402
import door_reads_refresh as DRR   # noqa: E402

for k in ("RM_PUBLISH_SKIP_TREE_CHECKS", "RM_PUBLISH_SKIP_PIPELINE_CHECKS"):
    os.environ.pop(k, None)


def rows_at(tree):
    cfg, pcfg = P._committed(tree, P.TREE_CHECKS), P.pipeline_cfg(tree)
    rows = {}
    for c in (cfg or {}).get("checks") or []:
        rows.setdefault(c["test"], ("tree check", c, (cfg or {}).get("timeout_s", P.CHECK_CAP_S)))
    for c in (pcfg or {}).get("tests") or []:
        rows.setdefault(c["test"], ("pipeline check", c, (pcfg or {}).get("timeout_s", P.CHECK_CAP_S)))
    return rows


def one_tip(top, tip, tests, workers):
    t0 = time.monotonic()
    out = {"tip": tip, "tests": {}, "absent": []}
    with P.full_head_tree(top, rev=tip, what="tip trial", lands=True, lane=T.TIP_LANE) as tree:
        out["tree_s"] = round(time.monotonic() - t0, 1)
        rows = rows_at(tree)
        out["absent"] = sorted(t for t in tests if t not in rows)
        for what in ("tree check", "pipeline check"):
            part = [rows[t] for t in tests if t in rows and rows[t][0] == what]
            if not part:
                continue
            reds, um, tm = T._run(tree, [r[1] for r in part], what, part[0][2], None, None, max_workers=workers)
            for m in tm:
                out["tests"][m["test"]] = {"rc": m["rc"], "s": round(m["s"] or 0, 1), "red": m["test"] in reds,
                                           "unmeasured": m["test"] in um}
            for t in sorted(reds):
                again, um2, tm2 = T._run(tree, [rows[t][1]], what, P.CHECK_CAP_S, None, None, max_workers=1)
                row = out["tests"].setdefault(t, {})
                row["confirmed_red"] = t in again
                row["alone_unmeasured"] = t in um2
                row["alone_s"] = round(sum(m["s"] or 0 for m in tm2), 1)
                if t in again:
                    row["why"] = T.red_text(again[t].replace(tree.rstrip("/") + "/", ""))[:600]
    out["wall_s"] = round(time.monotonic() - t0, 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("out")
    ap.add_argument("--sets", default="F,R,U")
    ap.add_argument("--workers", type=int, default=T.VERIFIER_MAX_WORKERS)
    a = ap.parse_args()
    plan = json.load(open(a.plan))
    done = set()
    if os.path.exists(a.out):
        for ln in open(a.out):
            if ln.strip():
                r = json.loads(ln)
                done.add((r["set"], r["tip"]))
    P.run(TOP, "fetch", "--quiet", P.REMOTE, check=False)
    for s in a.sets.split(","):
        for item in plan.get(s) or []:
            if (s, item["tip"]) in done:
                continue
            # the verifier lock, taken per tip as one tip check run takes it: the refresh gives way after its batch,
            # so the wall time is not shared with it (Archmagi's runs did not share it either)
            vlock = os.open(os.path.join(P.RM_ROOT, T.VERIFIER_LOCK), os.O_CREAT | os.O_RDWR, 0o644)
            try:
                try:
                    fcntl.flock(vlock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    took, waited = True, 0.0
                except BlockingIOError:
                    took, waited = DRR.wait_for_verifier(vlock, P.RM_ROOT)
                try:
                    r = one_tip(TOP, item["tip"], item["tests"], a.workers)
                except (P.Refuse, OSError) as e:
                    r = {"tip": item["tip"], "could_not_look": str(e)}
                r["lock_waited_s"], r["lock_taken"] = round(waited, 1), took
            finally:
                os.close(vlock)
            r["set"] = s
            r["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            with open(a.out, "a") as f:
                f.write(json.dumps(r, sort_keys=True) + "\n")
            done.add((s, item["tip"]))
            reds = sorted(t for t, v in (r.get("tests") or {}).items() if v.get("confirmed_red"))
            print("%s %s: %d checks, %d red %s, wall %.0f s" % (s, item["tip"][:12], len(r.get("tests") or {}),
                                                               len(reds), reds, r.get("wall_s") or -1), flush=True)


if __name__ == "__main__":
    main()
