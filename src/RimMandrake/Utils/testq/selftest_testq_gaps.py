#!/usr/bin/env python3
"""selftest_testq_gaps.py - the filler's evidence-gap order (gaps.py, TESTQ_FILL_RANK_BY_EVIDENCE_GAPS;
design/RimMandrake/work_allocation_framework_2026-10-26.md section 6.3).

Offline over hand-made done records; git, the modcheck probe and the ledger are fakes passed in, except one real
gapprobe.py call on FlowWorks (the instrument can see: a known chain, an offline chain, a backticked item link).
Proves: the rank order (fix landed > item owed > unmeasured > never run), that a chain which PASSED at the current
identity or FAILED there with no fix is never filler (nor one with a GAP there: testq/retest.py), the two halves of "fix landed" (a commit names it; files that
map to it changed), DRY and offline chains skipped, identity unknown once the source moved, a run without a deployed
block blocking nothing, flaky chains reported and never repeated, a blind probe reported, and fill_plan's
pick / exhausted / dry verdicts through a temp queue.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gaps as G      # noqa: E402
import schema as S    # noqa: E402

FAILS = []
NOW = S.parse_ts("2026-10-26T12:00:00Z")
MOD = "FlowWorks"


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def rec(i, day, rows, ident="A", sha="s0", item=None, by="someone", purpose="guard", outcome="DONE", mod=MOD):
    fin = "2026-10-%02dT10:00:00Z" % day
    res = {"outcome": outcome, "started": fin, "finished": fin, "runner_sha": sha,
           "rows": [dict(chain=c, row=r, verdict=v) for c, r, v in rows]}
    if ident:
        res["deployed"] = {"mods": {mod: {"dll_sha256": ident, "defs_sha256": "d"}}, "modsconfig_sha256_prerun": "m"}
    job = {"id": "J%02d" % i, "mod": mod, "submitted": fin, "requested_by": by, "purpose": purpose}
    if item:
        job["item"] = item
    return {"finished": fin, "job": job, "result": res}


def fake_git(moved=False, logs=None):
    def g(*args):
        if args[0] == "diff":
            return "src/x.cs\n" if moved else ""
        if args[0] == "log":
            sha = args[2].split("..")[0]
            return "".join("%s\x1f%s\x1e" % (h, m) for h, m in (logs or {}).get(sha, []))
        return None
    return g


def fake_probe(chains, offline=(), item_chains=None, changed=None, blind=None):
    def p(mod, items, since):
        if blind:
            return {"blind": blind}
        return {"chains": list(chains), "offline": list(offline), "item_chains": item_chains or {},
                "changed": changed or {}}
    return p


class Item:
    def __init__(self, state, owed, title="", history=()):
        self.state, self._owed, self.title, self.history = state, owed, title, list(history)

    def owed_levels(self):
        return list(self._owed)


class World:
    def __init__(self, items):
        self.items = items


class Model:
    ITEMS = "/nonexistent"


NO_ITEMS = (Model, [], World({}))


def rank(recs, chains, n=2, dry=(), world=NO_ITEMS, g=None, prober=None, **kw):
    return G.rank(MOD, n, NOW, recs, lambda c: c in dry, world=world, g=g or fake_git(),
                  prober=prober or fake_probe(chains), **kw)


def t_identity_and_verdicts():
    a, b = rec(1, 1, [], ident="A")["result"], rec(2, 1, [], ident="B")["result"]
    check(G.identity_of(a) == G.identity_of(rec(3, 2, [], ident="A")["result"]) and G.identity_of(a) != G.identity_of(b),
          "identity: the same deployed dll/defs/ModsConfig is one identity, a new dll another")
    check(G.identity_of(rec(4, 1, [], ident=None)["result"]) is None, "no deployed block: no identity")
    cv = G.chain_verdict
    check(cv([{"row": "a", "verdict": "PASS"}, {"row": "b", "verdict": "FAIL"}]) == ("FAIL", ["b"]), "a FAIL row: FAIL")
    check(cv([{"row": "a", "verdict": "PASS"}, {"row": "b", "verdict": "UNMEASURED"}])[0] == "GAP", "UNMEASURED: GAP")
    check(cv([{"row": "a", "verdict": "NOT_RUN"}])[0] == "GAP", "NOT_RUN only: GAP")
    check(cv([{"row": "a", "verdict": "PASS"}, {"row": "b", "verdict": "SKIP"}])[0] == "PASS", "PASS + SKIP: PASS")
    check(cv([{"row": "<site hold, before any component>", "verdict": "UNMEASURED"}])[0] is None,
          "only the site hold: no verdict on the chain")


def t_pass_and_unfixed_fail_never_filler():
    recs = [rec(1, 20, [("alpha", "a1", "PASS"), ("beta_b", "b1", "FAIL")])]
    r = rank(recs, ["alpha", "beta_b"])
    check(r["rank"] is None and r["pick"] == [] and r["text"].startswith("exhausted"),
          "PASS at the current identity and a FAIL with no fix since: nothing is filler: %s" % r["text"])
    check("2 chain(s) hold a verdict" in r["text"], "exhausted says why: %s" % r["text"])


def t_fix_landed():
    recs = [rec(1, 20, [("alpha", "a1", "PASS"), ("beta_b", "b1", "FAIL"), ("gamma", "g1", "FAIL")], sha="s1"),
            rec(2, 21, [("delta", "d1", "PASS")], ident="A")]
    g = fake_git(logs={"s1": [("c0ffee1", "FlowWorks: fix the beta_b pump\n\nbody")]})
    r = rank(recs + [], ["alpha", "beta_b", "gamma", "delta", "eps"], g=g)
    check(r["rank"] == "fix_landed" and r["pick"] == ["beta_b"] and r["purpose"] == "fix",
          "a commit naming the FAILED chain: fix_landed, purpose fix, ahead of a never-run chain: %s" % r["text"])
    check("c0ffee1" in r["text"], "the plan cites the commit: %s" % r["text"])
    g = fake_git(logs={"s1": [("c0ffee2", "repair `g1` row drain")]})
    r = rank(recs, ["alpha", "beta_b", "gamma", "delta"], g=g)
    check(r["pick"] == ["gamma"], "a commit naming a FAIL row (backticked one-word row): fix_landed: %s" % r["pick"])
    r = rank(recs, ["alpha", "beta_b", "gamma", "delta"], g=fake_git(logs={"s1": [("c0ffee3", "unrelated")]}),
             prober=fake_probe(["alpha", "beta_b", "gamma", "delta"], changed={"s1": ["gamma"]}))
    check(r["rank"] == "fix_landed" and r["pick"] == ["gamma"] and "modcheck --changed" in r["why"]["gamma"],
          "files changed since the FAIL that modcheck maps to the chain: fix_landed: %s" % r["text"])
    recs2 = [rec(1, 20, [("beta_b", "b1", "FAIL")], sha="s1", item="X_BETA_ITEM")]
    r = rank(recs2, ["beta_b"], g=fake_git(logs={"s1": [("c0ffee4", "close X_BETA_ITEM: pump fixed")]}))
    check(r["pick"] == ["beta_b"] and r["row_items"] == {"beta_b": "X_BETA_ITEM"},
          "a commit naming the run's item: fix_landed, recorded against that item: %s %s" % (r["pick"], r["row_items"]))


def fix_uses_passing_rows_item():
    run = rec(1, 20, [("thirst", "T12_no_routine_salt", "PASS"), ("thirst", "T15_slime_effects", "FAIL")],
              purpose="fix")
    run["job"]["row_items"] = {"T12_no_routine_salt": "FLOWWORKS_SALT_REGRESSION",
                               "T15_slime_effects": "FLOWWORKS_SLIME_REGRESSION"}
    g = fake_git(moved=True, logs={"s0": [("c0ffee7", "Fix T15_slime_effects")]})
    r = rank([run], ["thirst"], g=g)
    check(r["rank"] == "fix_landed" and r["pick"] == ["thirst"]
          and r["row_items"] == {"thirst": "FLOWWORKS_SLIME_REGRESSION"},
          "fix_uses_passing_rows_item: expected the failing row's owner, got %s" % r["row_items"])
    run["result"]["rows"][0]["verdict"] = "FAIL"
    r = rank([run], ["thirst"], g=g)
    check(r["counts"]["fix_landed"] == 0 and r["row_items"] == {},
          "fix_uses_passing_rows_item: two failing owners must block a fix pick, got %s %s" % (r["rank"], r["row_items"]))
    check(r["ambiguous"] and r["ambiguous"][0].startswith("thirst ") and "no fix retest for thirst" in r["text"],
          "fix_uses_passing_rows_item: the refused fix pick is named in the plan, got %s %s" % (r.get("ambiguous"), r["text"]))


def owed_rank_overwrites_fix_owner():
    run = rec(1, 20, [("thirst", "T15_slime_effects", "FAIL")], purpose="fix")
    run["job"]["row_items"] = {"thirst": "FLOWWORKS_SLIME_REGRESSION"}
    run["result"]["chain_versions"] = {"thirst": "v1"}
    salt = "FLOWWORKS_SALT_REGRESSION"
    world = (Model, [{"text": "FlowWorks needs live proof on `thirst`"}],
             World({salt: Item("built", ["L1"], history=[0])}))

    def prober(mod, items, since):
        return {"chains": ["thirst"], "item_chains": {salt: ["thirst"]} if salt in items else {},
                "versions": {"thirst": "v2"}}

    r = rank([run], None, world=world, prober=prober,
             g=fake_git(moved=True, logs={"s0": [("c0ffee8", "Fix T15_slime_effects")]}))
    check(r["counts"]["item_owed"] == 1 and r["rank"] == "fix_landed"
          and r["row_items"] == {"thirst": "FLOWWORKS_SLIME_REGRESSION"}
          and r["why"].get("thirst") == "commit c0ffee8 names T15_slime_effects" and "c0ffee8" in r["text"],
          "owed_rank_overwrites_fix_owner: expected the fix owner and commit, got %s %s" % (r["row_items"], r["text"]))


def t_item_owed():
    world = (Model, [{"text": "drive `alpha` live"}],
             World({"X_OWES_L1": Item("built", ["L1", "L3"], "pump", [0]),
                    "X_OPEN": Item("open", ["L1"]), "X_ONLY_L3": Item("built", ["L3"]),
                    "X_VALID_GREEN": Item("validated", ["GREEN-MIN"])}))
    owed = G.owed_items(world)
    check(set(owed) == {"X_OWES_L1", "X_VALID_GREEN"},
          "owed items: built/validated owing a live level only (not open, not L3-only): %s" % sorted(owed))
    check("`alpha`" in owed["X_OWES_L1"], "an item's ledger text includes its notes (history -> events)")
    recs = [rec(1, 20, [("alpha", "a1", "PASS"), ("beta_b", "b1", "UNMEASURED")])]
    pr = fake_probe(["alpha", "beta_b", "gamma", "delta"], item_chains={"X_OWES_L1": ["gamma", "alpha"]})
    r = rank(recs, None, world=world, prober=pr)
    check(r["rank"] == "item_owed" and r["pick"] == ["gamma"] and r["row_items"] == {"gamma": "X_OWES_L1"}
          and r["purpose"] == "guard",
          "an owed item's chain: item_owed, ahead of UNMEASURED and never-run, recorded against the item; the "
          "linked chain that already PASSED at this identity is not re-run: %s %s" % (r["text"], r["row_items"]))


def t_shared_chain_owner():
    """TESTQ_FIX_ROW_ITEMS_FIRST_ALPHABETICAL: a chain several items link goes to the strongest, most specific link,
    never the first item by name (CAUSEWAY_ took every shared FlowWorks verdict: 313 partials)."""
    pr = {"item_chains": {"A_CAUSEWAY": ["dig", "silt", "gear", "steam", "found"], "P_POND": ["silt"],
                          "W_WALL": ["dig", "silt", "gear", "steam"], "L_IND": ["dig", "gear", "found"],
                          "R_STEAM": ["dig", "gear", "steam"]},
          "link_kind": {"A_CAUSEWAY": dict.fromkeys(["dig", "silt", "gear", "steam", "found"], "chain"),
                        "P_POND": {"silt": "source"}, "W_WALL": {"dig": "chain", "silt": "chain", "gear": "source",
                                                                 "steam": "chain"},
                        "L_IND": dict.fromkeys(["dig", "gear", "found"], "chain"),
                        "R_STEAM": {"dig": "chain", "gear": "chain", "steam": "source"}}}
    o = G.owner_of(pr)
    check(o == {"dig": "L_IND", "found": "L_IND", "gear": "W_WALL", "silt": "P_POND", "steam": "R_STEAM"},
          "shared chains: source link beats a text mention, then fewest links; the first item by name gets none: %s" % o)
    o = G.owner_of({"item_chains": {"A_ROW": ["x"], "B_CHAIN": ["x", "y"]},
                    "link_kind": {"A_ROW": {"x": "row"}, "B_CHAIN": {"x": "chain", "y": "chain"}}})
    check(o == {"x": "B_CHAIN", "y": "B_CHAIN"},
          "text naming the chain beats text naming only a row, even from the broader item: %s" % o)
    o = G.owner_of({"item_chains": {"A_ROW": ["x"], "B_SRC": ["x", "y", "z"]},
                    "link_kind": {"A_ROW": {"x": "row"}, "B_SRC": {"x": "source", "y": "row", "z": "row"}}})
    check(o == {"x": "B_SRC", "y": "B_SRC", "z": "B_SRC"}, "a source link beats a row link: %s" % o)
    o = G.owner_of({"item_chains": {"A_BROAD": ["x", "y"], "B_NARROW": ["x"]}})
    check(o == {"x": "B_NARROW", "y": "A_BROAD"}, "no link_kind (older probe): the narrower item wins: %s" % o)
    o = G.owner_of({"item_chains": {"B_ONE": ["x"], "A_ONE": ["x"]}})
    check(o == {"x": "A_ONE"}, "a true tie falls to the id, deterministically: %s" % o)
    world = (Model, [], World({"A_CAUSEWAY": Item("built", ["L2"]), "P_POND": Item("built", ["L1"])}))
    r = rank([], None, n=5, world=world,
             prober=lambda m, i, s: dict(pr, chains=["silt", "other"], offline=[], changed={},
                                         item_chains={k: v for k, v in pr["item_chains"].items()
                                                      if k in ("A_CAUSEWAY", "P_POND")}))
    check(r["rank"] == "item_owed" and r["row_items"].get("silt") == "P_POND",
          "rank records a shared chain against its owner, not the first item by name: %s" % r["row_items"])
    # fix_landed: the FAILED chain's own item, not the run's first item by name
    bad = rec(1, 20, [("alpha", "a1", "PASS"), ("gamma", "g1", "FAIL")], sha="s1")
    bad["job"]["row_items"] = {"alpha": "A_FIRST_BY_NAME", "g1": "Z_GAMMA_OWNER"}
    r = rank([bad], ["alpha", "gamma"], g=fake_git(logs={"s1": [("c0ffee5", "fix the `gamma` drain")]}))
    check(r["pick"] == ["gamma"] and r["row_items"] == {"gamma": "Z_GAMMA_OWNER"},
          "fix_landed records against the item the failing row was mapped to, not the run's first item: %s"
          % r["row_items"])
    bad["job"]["row_items"] = {"alpha": "A_FIRST_BY_NAME"}
    r = rank([bad], ["alpha", "gamma"], g=fake_git(logs={"s1": [("c0ffee6", "fix the `gamma` drain")]}))
    check(r["pick"] == ["gamma"] and r["row_items"] == {},
          "a FAILED chain the run mapped to nobody is not handed to another chain's item: %s" % r["row_items"])


def t_unmeasured_and_dry():
    recs = [rec(1, 20, [("alpha", "a1", "PASS"), ("beta_b", "b1", "UNMEASURED"), ("gamma", "g1", "NOT_RUN")])]
    r = rank(recs, ["alpha", "beta_b", "gamma", "delta"])
    check(r["rank"] == "never_run" and r["pick"] == ["delta"],
          "UNMEASURED / NOT_RUN at the current identity is a verdict: only never-run delta: %s" % r["text"])
    r = rank(recs, ["alpha", "beta_b", "gamma", "delta"], dry={"beta_b", "gamma"})
    check(r["rank"] == "never_run" and r["pick"] == ["delta"] and r["dry"] == ["beta_b", "gamma"],
          "DRY chains are not re-queued for their gaps: %s" % r["text"])
    r = rank(recs, ["alpha", "beta_b", "gamma"], dry={"beta_b", "gamma"})
    check(r["rank"] is None and "2 DRY" in r["text"] and not r["all_dry"], "PASS + DRY: exhausted: %s" % r["text"])
    r = rank([rec(1, 20, [("beta_b", "b1", "UNMEASURED")])], ["beta_b"], dry={"beta_b"})
    check(r["rank"] is None and r["all_dry"], "every chain DRY: all_dry (the steward's fault, not exhaustion)")


def t_never_run_and_identity():
    recs = [rec(1, 10, [("old_c", "o", "PASS")], ident="OLD"), rec(2, 15, [("mid_c", "m", "PASS")], ident="OLD"),
            rec(3, 20, [("alpha", "a1", "PASS")], ident="A")]
    r = rank(recs, ["alpha", "old_c", "mid_c", "new_c"], n=2)
    check(r["rank"] == "never_run" and r["pick"] == ["new_c", "old_c"],
          "never run at the current identity, stalest first (never-ever first), n caps: %s" % r["pick"])
    check("alpha" not in r["pick"], "the chain that PASSED at the current identity is held")
    r = rank(recs, ["alpha"], n=5, g=fake_git(moved=True))
    check(r["moved"] is True and r["ident"] is None and "alpha" in r["pick"],
          "source moved since the run: identity unknown, a PASS no longer holds the chain: %s" % r["text"])
    r = rank([rec(1, 20, [("alpha", "a1", "PASS")], ident=None)], ["alpha"])
    check(r["rank"] == "never_run" and r["pick"] == ["alpha"], "a run with no deployed block blocks nothing")
    recs = [rec(1, 20, [("alpha", "a1", "PASS"), ("core_offline", "c", "PASS")], ident=None)]
    r = rank(recs, ["alpha", "core_offline"], prober=fake_probe(["alpha", "core_offline"], offline=["core_offline"]))
    check(r["pick"] == ["alpha"], "an offline chain is never filler: %s" % r["pick"])

    failed_offline = rec(1, 20, [("core_offline", "c", "FAIL")])
    r = rank([failed_offline], None, prober=fake_probe(["core_offline"], offline=["core_offline"]),
             g=fake_git(logs={"s0": [("c0ffee1", "Fix core_offline")]}))
    check(r["counts"]["fix_landed"] == 0 and r["pick"] == [],
          "an all-offline catalogue cannot restore a historical FAIL as filler: %s" % r["text"])
    r = rank(recs, ["alpha", "beta_b"], exclude={"beta_b"})
    check("beta_b" not in r["pick"], "an excluded chain (modcheck refused it) is never picked")
    failed = rec(1, 20, [("alpha", "a1", "PASS")], outcome="FAILED")
    control = rec(2, 21, [("beta_b", "b1", "PASS")])
    r = rank([failed, control], ["alpha", "beta_b"])
    check(r["pick"] == ["alpha"], "a partial PASS from a FAILED run at the current identity settles nothing")
    failed["result"]["outcome"] = "DONE"
    r = rank([failed, control], ["alpha", "beta_b"])
    check(r["pick"] == [], "the same PASS from a DONE run settles the chain")


def t_flaky_is_reported_never_repeated():
    recs = [rec(1, 1, [("beta_b", "b1", "PASS")]), rec(2, 2, [("beta_b", "b1", "FAIL")]),
            rec(3, 3, [("alpha", "a1", "PASS")])]
    r = rank(recs, ["alpha", "beta_b"])
    check(r["rank"] is None and r["pick"] == [] and "beta_b" in r["flaky"],
          "a flipped chain is reported and not run again at the same code (owner ruling 2026-10-31): %s" % r["text"])


def t_blind():
    recs = [rec(1, 20, [("alpha", "a1", "PASS"), ("beta_b", "b1", "UNMEASURED")])]
    r = rank(recs, None, prober=fake_probe([], blind="no modcheck in this checkout"))
    check(r["rank"] is None and r["blind"] == ["no modcheck in this checkout"],
          "a blind probe: chains from history, and the plan says it is blind: %s" % r["blind"])
    r = rank([rec(1, 20, [("alpha", "a1", "PASS")])], None, prober=fake_probe([], blind="no modcheck"))
    check(r["rank"] is None and "blind: no modcheck" in r["text"], "exhausted while blind says so: %s" % r["text"])


def blind_plan_reports_no_owed_work():
    import testq as T
    run = rec(1, 20, [("thirst", "T15_slime_effects", "FAIL")], item="FLOWWORKS_SLIME_REGRESSION", purpose="fix")
    world = (Model, [{"text": "FlowWorks needs live proof on `thirst`"}],
             World({"FLOWWORKS_SALT_REGRESSION": Item("built", ["L1"], history=[0])}))
    g = fake_git(moved=True, logs={"s0": [("c0ffee9", "Update FlowWorks source")]})
    reason = "no modcheck in this checkout"
    prober = fake_probe([], blind=reason)
    r = rank([run], None, world=world, g=g, prober=prober)
    check(r["rank"] == "never_run" and "blind: " + reason in r["text"],
          "blind_plan_reports_no_owed_work: gap rank text lost the blind reason: %s" % r["text"])
    with tempfile.TemporaryDirectory(prefix="rf_testq_blind_") as tmp, patch.object(T, "QHOME", tmp), \
            patch.object(G, "ledger", return_value=world), patch.object(G, "git", g), patch.object(G, "probe", prober):
        T.ensure_dirs()
        S.dump(run, T.q("done", run["job"]["id"] + ".json"))
        p = T.fill_plan(MOD, 2, T.fill_cap(), now=NOW)
    check(p["verdict"] == "exhausted" and p["pick"] == [] and "1 never_run" in p["text"]
          and "blind: " + reason in p["text"] and "could not determine owed work" in p["text"],
          "blind_plan_reports_no_owed_work: expected an uncertain fill plan, got %s" % p["text"])


def t_real_probe():
    """The instrument can see: one real gapprobe.py run against this checkout's FlowWorks validation."""
    out = G.probe(MOD, {"X_T_PROBE": "walk FlowWorks' `drawbridges` chain",
                        "X_T_STRANGER": "a Stillsand item that names `drawbridges` and defs_resolve",
                        "X_T_ROWONLY": "FlowWorks: the `Drawbridge_Cables_call_sites` row fails"}, [])
    if out.get("blind"):
        check(False, "gapprobe on FlowWorks is blind in a full checkout: %s" % out["blind"])
        return
    check(len(out["chains"]) > 10 and "drawbridges" in out["chains"] and "core_offline" in out["offline"],
          "gapprobe lists FlowWorks' chains (%d) and its offline ones" % len(out["chains"]))
    check("drawbridges" in out["item_chains"].get("X_T_PROBE", []), "an item text naming `drawbridges` links to it")
    check((out.get("link_kind") or {}).get("X_T_PROBE", {}).get("drawbridges") == "chain",
          "gapprobe says how the link was made (text names the chain): %s" % (out.get("link_kind") or {}).get("X_T_PROBE"))
    check((out.get("link_kind") or {}).get("X_T_ROWONLY") == {"drawbridges": "row"},
          "an item naming only one of a chain's rows links to it as a row: %s"
          % (out.get("link_kind") or {}).get("X_T_ROWONLY"))
    check("X_T_STRANGER" not in out["item_chains"],
          "an item whose text names a chain but not the mod does not link (TESTQ_ITEMOWED_FIX_DEFS_CHAIN_ADOPTS_ALL): %s"
          % out["item_chains"].get("X_T_STRANGER"))


def t_fill_plan():
    import testq as T
    tmp = tempfile.mkdtemp(prefix="rf_testq_gaps_")
    saved = (T.QHOME, G.probe, G.owed_items, G.git, T.bad_selection)
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        # the fixture's chains are made up for the real mod FlowWorks: they model chains modcheck declares (fill_plan now
        # drops one it does not, as the filler does; that drop has its own test in selftest_testq.py)
        T.bad_selection = lambda mod, sel: None
        fin = "2026-10-25T10:00:00Z"

        def put(r):
            with open(os.path.join(tmp, "done", r["job"]["id"] + ".json"), "w") as fh:
                json.dump(r, fh)
        put(rec(1, 25, [("alpha", "a1", "PASS")]))
        G.probe = fake_probe(["alpha", "beta_b"], item_chains={"X_BETA_OWES_L1": ["beta_b"]})
        G.owed_items = lambda world=None: {}
        G.git = fake_git()
        now = S.parse_ts(fin) + 3600
        p = T.fill_plan(MOD, 2, T.fill_cap(), now=now)
        check(p["verdict"] == "pick" and p["pick"] == ["beta_b"] and p["rank"] == "item_owed"
              and p["purpose"] == "guard", "fill_plan: the gap order, not the stalest chain: %s" % p["text"])
        put(rec(2, 25, [("beta_b", "b1", "PASS")]))
        p = T.fill_plan(MOD, 2, T.fill_cap(), now=now)
        check(p["verdict"] == "exhausted" and p["pick"] == [], "fill_plan: all PASSED at the identity: exhausted: %s"
              % p["text"])
        put(rec(3, 25, [("beta_b", "b1", "FAIL")]))
        put(rec(4, 25, [("beta_b", "b1", "PASS")], by=T.FILLER, purpose="flake"))
        p = T.fill_plan(MOD, 2, T.fill_cap(), now=now)
        check(p["verdict"] == "exhausted" and p["flaky"] == ["beta_b"], "fill_plan: a flipped chain is only reported: %s"
              % p["text"])
    finally:
        T.QHOME, G.probe, G.owed_items, G.git, T.bad_selection = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_filler_queues_only_owed_work():
    """RIMMANDRAKE_MEASURE_LANE_FILLER_FAULTS_FOUND_THEN_REPLACE_WITH_OWED_LIVE_WORK: the idle lane queues only work a mod
    owes (a FAIL whose fix landed: its retest; an item owing a live level: its UNRUN proof). Measured 2026-11-10..24:
    577 "guard" filler jobs (unmeasured / never-run ranks) found no mod fault; every item their FAILs closed was a
    check, harness or mod-list fault. rank() still counts the two gap ranks; fill_plan never picks them."""
    import testq as T
    tmp = tempfile.mkdtemp(prefix="rf_testq_owed_")
    saved = (T.QHOME, G.probe, G.owed_items, G.git, T.bad_selection)
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        # the fixture's chains are made up for the real mod FlowWorks: they model chains modcheck declares (fill_plan now
        # drops one it does not, as the filler does; that drop has its own test in selftest_testq.py)
        T.bad_selection = lambda mod, sel: None

        def put(r):
            with open(os.path.join(tmp, "done", r["job"]["id"] + ".json"), "w") as fh:
                json.dump(r, fh)
        put(rec(1, 25, [("alpha", "a1", "PASS")], sha="s1"))
        G.probe = fake_probe(["alpha", "beta_b", "gamma_c"])
        G.owed_items = lambda world=None: {}
        G.git = fake_git()
        now = S.parse_ts("2026-10-25T10:00:00Z") + 3600
        p = T.fill_plan(MOD, 2, T.fill_cap(), now=now)
        check(p["verdict"] == "exhausted" and p["pick"] == [] and "no owed work" in p["text"],
              "fill_plan: never-run chains are owed by no mod: no fill: %s" % p["text"])
        check(p["counts"]["never_run"] == 2 and "never_run" in p["text"],
              "fill_plan: the gap ranks are still counted and named: %s %s" % (p["counts"], p["text"]))
        put(rec(2, 25, [("gamma_c", "g1", "FAIL")], sha="s2"))
        G.git = fake_git(logs={"s2": [("c0ffee9", "FlowWorks: fix the gamma_c drain")]})
        p = T.fill_plan(MOD, 2, T.fill_cap(), now=now)
        check(p["verdict"] == "pick" and p["pick"] == ["gamma_c"] and p["rank"] == "fix_landed",
              "fill_plan: a FAIL whose fix landed is owed: its retest is queued: %s" % p["text"])
    finally:
        T.QHOME, G.probe, G.owed_items, G.git, T.bad_selection = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_pilot_routed_skipped():
    """The Test Pilot rule (owner 2026-10-31): no filler, sweep or submit for a chain tied to a routed item."""
    rf = os.path.abspath(os.path.join(HERE, "..", "..", "rimflow"))
    sys.path.insert(0, os.path.dirname(rf))
    from rimflow import testpilot_route as TP
    import testq as T
    world = (Model, [], World({"X_OWES_L1": Item("built", ["L1"], "pump", [0])}))
    pr = fake_probe(["alpha", "gamma"], item_chains={"X_OWES_L1": ["gamma"]})
    recs = [rec(1, 20, [("alpha", "a1", "PASS")])]
    real = TP.routed
    try:
        TP.routed = lambda w, evs: []
        r = rank(recs, None, world=world, prober=pr)
        check(r["pick"] == ["gamma"], "unrouted item: its chain is picked: %s" % r["pick"])
        TP.routed = lambda w, evs: [{"id": "X_OWES_L1", "kind": "streak", "why": "3 non-pass runs in a row"}]
        r = rank(recs, None, world=world, prober=pr)
        check("gamma" not in r["pick"] and "gamma" in r["held"], "routed item: filler skips its chain: %s %s"
              % (r["pick"], r["held"]))
        s0 = G.settled(MOD, recs, world, fake_git(), pr)
        check(s0["pilot"] == {"gamma": "X_OWES_L1"}, "settled names the pilot chain: %s" % s0["pilot"])
        recs2 = [rec(2, 21, [("gamma", "g1", "FAIL")], item="X_OWES_L1")]
        pr2 = fake_probe(["gamma"])
        check(G.settled(MOD, recs2, world, fake_git(), pr2)["pilot"] == {"gamma": "X_OWES_L1"},
              "a chain whose latest run was for the routed item is taken too")
        check(G.routed_ids(world) == {"X_OWES_L1"}, "routed_ids reads the rule")
        T.pilot_stop = lambda mod: {"gamma": "X_OWES_L1"}
        pv = {"chains": ["gamma"]}
        a = argparse.Namespace(mod=MOD, by="someone", sha=None, retest_why=None)
        why = T.already_tested(a, {"chains": ["gamma"]}, pv)
        check(why and "Test Pilot" in why, "submit refuses a routed chain: %s" % why)
        check(T.already_tested(a, {"rows": ["g1"]}, pv), "a --rows job on a routed chain is refused too")
        a.by = T.FILLER
        check(T.already_tested(a, {"chains": ["gamma"]}, pv), "even the filler is refused a routed chain")
        a.retest_why = "owner asked"
        check(T.already_tested(a, {"chains": ["gamma"]}, pv) is None, "--retest-why overrides")
    finally:
        TP.routed = real


def t_pilot_owner_only():
    """STEVE_FILLER_DIAGNOSE_NINETY_CHAINS_HELD: a chain is held for a pilot only when the routed item OWNS it. A
    chain the routed item merely names (another item owns it) and a chain whose multi-item run listed the routed item
    beside the item its rows were for stay fillable; 13 of 19 FlowWorks pilot holds were of these two kinds."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(os.path.join(HERE, "..", "..", "rimflow"))))
    from rimflow import testpilot_route as TP
    world = (Model, [], World({"X": Item("built", ["L1"], "pump", [0]), "Y": Item("built", ["L1"], "pipe", [0]),
                               "Z": Item("built", ["L1"], "tank", [0])}))
    pr = fake_probe(["alpha", "gamma", "delta", "eps"], item_chains={"X": ["gamma", "delta"], "Y": ["delta"]})
    r2 = rec(2, 21, [("eps", "e1", "FAIL")], item="Z")
    r2["job"]["row_items"] = {"x9": "X"}            # the run was for Z and X; eps's rows were recorded against Z
    recs = [rec(1, 20, [("alpha", "a1", "PASS")]), r2]
    real = TP.routed
    try:
        TP.routed = lambda w, evs: [{"id": "X", "kind": "streak", "why": "3 non-pass runs in a row"}]
        pil = G.settled(MOD, recs, world, fake_git(), pr)["pilot"]
        check(pil == {"gamma": "X"}, "only the chain X owns is held for its pilot: %s" % pil)
        TP.routed = lambda w, evs: [{"id": "Z", "kind": "streak", "why": "3 non-pass runs in a row"}]
        pil = G.settled(MOD, recs, world, fake_git(), pr)["pilot"]
        check(pil == {"eps": "Z"}, "an unowned chain goes with the item its last rows were for: %s" % pil)
    finally:
        TP.routed = real


def t_probe_once_per_process():
    """OPS_STEVE_FEED_IDLE_LANE_HURP: a fill whose pick names a chain modcheck no longer declares ranks twice, and each
    ranking ran gapprobe.py again on the same inputs (FlowWorks: 2 probes of 78 s in one 224 s fill_plan, 2026-12-10).
    probe answers once per process for one (src tree at origin/main, mod, items, since); a new tree, other inputs or a
    blind answer run it again."""
    import subprocess
    calls, head = [], ["h1"]

    def run(cmd, input=None, **kw):
        calls.append(input)
        request = json.loads(input)
        items = request["items"]
        chains = ["sandswim"] if request["mod"] == "Stillsand" else ["alpha"]
        links = {"X": [items["X"]]} if "X" in items else {}
        out = "not json" if "BLIND" in items else json.dumps(
            {"chains": chains, "offline": [], "n": len(calls), "item_chains": links})
        return subprocess.CompletedProcess(cmd, 0, out, "")

    def g(*args):
        return head[0] and head[0] + "\n" if args[:2] == ("rev-parse", "origin/main:src") else None

    G._PROBE_MEMO.clear()
    try:
        with patch.object(G.subprocess, "run", run), patch.object(G, "git", g):
            a = G.probe(MOD, {"X": "t"}, ["s1"])
            b = G.probe(MOD, {"X": "t"}, ["s1"])
            check(len(calls) == 1 and a == b, "the same inputs at one src tree run gapprobe once: %d runs" % len(calls))
            b["chains"].append("mutated")
            check(G.probe(MOD, {"X": "t"}, ["s1"])["chains"] == ["alpha"], "a caller's edit never reaches the memo")
            G.probe(MOD, {"X": "t"}, ["s2"])
            check(len(calls) == 2, "another since runs it again: %d runs" % len(calls))
            head[0] = "h2"
            G.probe(MOD, {"X": "t"}, ["s1"])
            check(len(calls) == 3, "a new src tree at origin/main (a code commit) runs it again: %d runs" % len(calls))
            G.probe(MOD, {"BLIND": "t"}, [])
            out = G.probe(MOD, {"BLIND": "t"}, [])
            check(len(calls) == 5 and out.get("blind"), "a blind answer is never kept: %d runs" % len(calls))
            head[0] = None
            G.probe(MOD, {"X": "t"}, ["s1"])
            G.probe(MOD, {"X": "t"}, ["s1"])
            check(len(calls) == 7, "no src tree to key on: no memo, every call runs: %d runs" % len(calls))

            head[0] = "h3"
            a = G.probe(MOD, {"X": "alpha"}, ["s1"])
            b = G.probe(MOD, {"X": "beta"}, ["s1"])
            check(len(calls) == 9 and a["item_chains"] == {"X": ["alpha"]}
                  and b["item_chains"] == {"X": ["beta"]},
                  "changed text for the same item probes again and returns new links: %s" % b["item_chains"])

            other = G.probe("Stillsand", {"X": "beta"}, ["s1"])
            check(len(calls) == 10 and other["chains"] == ["sandswim"],
                  "another mod with the same items and since gets its own catalogue: %s" % other["chains"])
    finally:
        G._PROBE_MEMO.clear()


def main():
    for t in (t_pilot_routed_skipped, t_pilot_owner_only, t_identity_and_verdicts, t_pass_and_unfixed_fail_never_filler, t_fix_landed, t_item_owed, t_shared_chain_owner,
              t_unmeasured_and_dry, t_never_run_and_identity, t_flaky_is_reported_never_repeated, t_blind, t_probe_once_per_process, t_real_probe, t_fill_plan, t_filler_queues_only_owed_work,
              fix_uses_passing_rows_item, owed_rank_overwrites_fix_owner, blind_plan_reports_no_owed_work):
        try:
            t()
        except Exception as e:      # noqa: BLE001 - one broken case must not hide the rest
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d FAIL" % len(FAILS) if FAILS else "ALL OK")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
