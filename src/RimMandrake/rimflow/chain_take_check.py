#!/usr/bin/env python3
"""chain_take_check.py: the outcome check of RIMMANDRAKE_TAKE_CHAIN_STOP_TICKETS_BY_RUN_FOUR_WAITED_DAYS.

    python3 src/RimMandrake/rimflow/chain_take_check.py

Two readings, both must hold:
  - the shipped lane: the real list_dispatch.tick, with the shipped list_dispatch.json, on a fake clock and a throwaway
    state folder, gives a ticket at the chain limit ONE chain take run, and none on the next tick;
  - the live lane: no row of the Workshop lane's reading.json reads chain_stop without naming a chain take run (its own,
    or the one on an ancestor that judged its chain).
0: both hold. 1: one fails, one line each. 2: could not look (the live reading could not be read).
Page design/specs/2026-11-23-list-dispatch/boundary.md, chain-take-check-reads-red-on-an-untaken-chain-stop.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

NOW = 1_800_000_000.0
TAKEN = ("chain take run",)     # the words of a chain_stop row that names its take run (list_dispatch._decide)


def shipped_lane(LD=None, cfg=None):
    """-> None when the shipped tick gives one chain take run and none on the next tick, else what it did instead."""
    if LD is None:
        import list_dispatch as LD
    cfg = dict(LD.load_cfg() if cfg is None else cfg, hosts={})
    item = {"state": "open", "blocked": False, "effect": "cmd:false", "verdict": "fails", "depth":
            int(cfg.get("max_chain_depth", 2)), "waits_on": [], "out": "it fails", "title": "a chained ticket"}
    seen, ended = [], []
    fx = {"facts": lambda s: {"items": {"CT_A": dict(item)}, "runs": {"CT_A": {"live": [], "ended": list(ended)}},
                              "other_live": 0, "load": 0.0, "cores": 14, "pool": None},
          "account": lambda: (True, ""),
          "launch": lambda *a, **k: seen.append(a) or ended.append("u%d" % len(seen)) or (0, "", "u%d" % len(seen)),
          "need": lambda *a: None, "close": lambda *a: (0, ""), "effect": lambda *a: (0, ""),
          "reap_chore": lambda *a: [], "bundle_waits": lambda *a: None}
    old = os.environ.get("RM_LIST_DISPATCH_DIR")
    d = os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="chain_take_check_")
    try:
        r1 = LD.tick(cfg, True, fx=fx, now=NOW)["items"]["CT_A"]
        r2 = LD.tick(cfg, True, fx=fx, now=NOW + 900)["items"]["CT_A"]
        with open(os.path.join(d, "state.json"), encoding="utf-8") as f:
            kinds = [a.get("kind") for a in ((json.load(f).get("items") or {}).get("CT_A") or {}).get("attempts") or []]
    finally:
        if old is None:
            os.environ.pop("RM_LIST_DISPATCH_DIR", None)
        else:
            os.environ["RM_LIST_DISPATCH_DIR"] = old
    if len(seen) == 1 and r1.get("decision") == "launched" and kinds == ["chain_take"] \
            and r2.get("decision") == "chain_stop":
        return None
    return "the shipped tick at the chain limit: %d launch(es) of kind %s; first tick %s, next tick %s" % (
        len(seen), ", ".join(str(k) for k in kinds) or "none", r1.get("decision"), r2.get("decision"))


def live_untaken(reading):
    """-> [(item, why)]: the reading's chain_stop rows that name no chain take run. Pure."""
    return [(i, r.get("why") or "") for i, r in sorted(((reading or {}).get("items") or {}).items())
            if isinstance(r, dict) and r.get("decision") == "chain_stop"
            and not any(t in (r.get("why") or "") for t in TAKEN)]


def main():
    import list_dispatch as LD
    bad = []
    why = shipped_lane(LD)
    if why:
        bad.append("SHIPPED: " + why)
    p = os.path.join(LD.sdir(create=False), "reading.json")
    try:
        with open(p, encoding="utf-8") as f:
            rd = json.load(f)
    except (OSError, ValueError) as e:
        for b in bad:
            print(b)
        print("COULD NOT LOOK: the live lane's reading %s could not be read (%s: %s)" % (p, type(e).__name__, e))
        return 2
    for i, w in live_untaken(rd):
        bad.append("LIVE: %s reads chain_stop and no chain take run judged it: %s" % (i, w[:200]))  # cut-ok: a check line; the whole why stays in reading.json
    for b in bad:
        print(b)
    if not bad:
        print("HOLDS: the shipped tick gives one chain take run; no live chain_stop row is untaken (reading of %s)"
              % rd.get("at_pac", rd.get("at")))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
