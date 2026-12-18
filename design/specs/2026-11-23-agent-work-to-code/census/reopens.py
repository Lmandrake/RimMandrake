#!/usr/bin/env python3
"""reopens.py: closes and reopens of the ledger per window, by kind of item. No model, no tokens.

Item RIMMANDRAKE_READ_LANDING_COMMAND_WEEK_THEN_PICK_OF_THREE (`../rank1_measured.md` §Must not get worse). The method is
rank 1's recorded baseline: `rimflow.model.replay(observe=...)` and the accepted transitions into `done` and from `done`
back to an open state. Over 2026-11-17T03:56Z..2026-11-24T03:56Z it gives that baseline: 1,383 closes, 18 reopens.

    python3 census/reopens.py <start ISO Z> <end ISO Z> [<start> <end> ...]

An alarm item is `kind alarm` or an `OPS_`/`LIVE_` id: it reopens at each new outage, so its reopens are alarm volume,
not wrong closes. A finish.py close is a close whose reason finish.result wrote ('<ID> closed at <sha> (outcome check
holds|no outcome check)').
"""
import collections
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
FIN = re.compile(r"closed at [0-9a-f]{7,40} \((outcome check holds|no outcome check)\)")


def count(wins):
    import model
    prev, last, R = {}, {}, {w: collections.Counter() for w in wins}

    def kind(world, iid):
        k = getattr(world.items.get(iid), "kind", None)
        return "alarm" if k == "alarm" or iid.startswith(("OPS_", "LIVE_")) else "other"

    def obs(ev, world, ok):
        iid = ev.get("id") or ev.get("item")
        if not iid or iid not in world.items:
            return
        st = getattr(world.items[iid], "state", None)
        p, prev[iid] = prev.get(iid), st
        if not ok:
            return
        if st == "done" and p != "done":
            last[iid] = bool(FIN.search(str(ev.get("reason") or "")))
        ts = ev.get("ts", "")
        for w in wins:
            if not w[0] <= ts < w[1]:
                continue
            k = kind(world, iid)
            if st == "done" and p != "done":
                R[w]["close_" + k] += 1
                R[w]["close_finish"] += last[iid]
            if p == "done" and st in model.OPEN_STATES:
                R[w]["reopen_%s_%s" % (k, ev.get("verb") or ev.get("event"))] += 1
                R[w]["reopen_after_finish_close"] += bool(last.get(iid))
    model.replay(observe=obs)
    return R


def main(argv):
    if len(argv) < 2 or len(argv) % 2:
        print(__doc__)
        return 2
    os.chdir(REPO)
    wins = [(argv[i], argv[i + 1]) for i in range(0, len(argv), 2)]
    for w, c in count(wins).items():
        closes = c["close_alarm"] + c["close_other"]
        reopens = sum(v for k, v in c.items() if k.startswith("reopen_") and k != "reopen_after_finish_close")
        other = sum(v for k, v in c.items() if k.startswith("reopen_other_"))
        print("== %s .. %s: %d closes, %d reopens (%s per 100); not alarm: %d of %d (%s per 100); finish.py closes %d, "
              "reopened after one %d" % (w[0], w[1], closes, reopens, "%.2f" % (100.0 * reopens / closes) if closes else
              "none", other, c["close_other"], "%.2f" % (100.0 * other / c["close_other"]) if c["close_other"] else
              "none", c["close_finish"], c["reopen_after_finish_close"]))
        for k in sorted(c):
            print("   %-36s %5d" % (k, c[k]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
