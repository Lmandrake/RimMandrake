#!/usr/bin/env python3
"""selftest_owner_row.py: the promises of design/specs/2026-12-14-owner-row/boundary.md (item
RIMMANDRAKE_RECORD_THE_USER_S_VERDICT_ON_A_CHECK_BY). The user's verdict on a check is recorded by `maturation.py
owner-row`; no live gate refuses it, the old row stays, and every reader that decides a check from rows takes the OWNER
row as the check's standing verdict until a change touches what the check reads. Each test builds a throwaway git
repository with one mod and READS what the real code answers or writes. Offline: no game, bridge, claude or landing."""
import io
import json
import os
import shutil
import sys
import traceback
from contextlib import redirect_stdout
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_live_checks_in_builder_run as T     # noqa: E402  its Tree and good_row, and its throwaway store
import maturation as M                              # noqa: E402
# site_watch (RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED): the recorder reads the game's quiet readings over a PASS
# or FAIL row's run; these rows record runs on a quiet site, so the fake journal holds one quiet reading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))
import site_watch  # noqa: E402
M.SITE_READER = lambda game, since, until: [site_watch.quiet_fixture(at=since)]

import build_match as BM                            # noqa: E402

MOD = T.MOD
SAID = "That is a PASS. I never specified the colour, so it cannot be a fail."


def cli(tr, *args):
    """Runs the real command line on the tree -> (exit code, its printed text)."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = M.main(["--root", tr.root] + list(args))
    return rc, buf.getvalue()


def rows_of(tr, visit=1):
    return M._jsonl(os.path.join(tr.root, tr.c("version/in_game/visit_%d/rows.jsonl" % visit))) or []


def summary(tr):
    """The exit block a visit's driver writes, so that read_ingame_exit reads the visit's lines."""
    tr.put(tr.c("version/in_game/visit_1/SUMMARY.md"), "# s\n\n## Exit\n\ningame_rows: {sc_a: pass, sc_b: pass, sc_c: pass}\n"
           "strange_open: 0\nsavegame: none.rws\nexit_met: true\n")


def failed_tree():
    """A mod under development, no standing save, whose visit 1 ran sc_a and the blind judge said FAIL."""
    tr = T.Tree(stage="in_game", moves=[T.IN_GAME_MOVE])
    tr.visit_rows({"sc_b": tr.c0, "sc_c": tr.c0})
    p = os.path.join(tr.root, tr.c("version/in_game/visit_1/rows.jsonl"))
    old = T.good_row("sc_a", tr.c0, verdict="FAIL", outcome="MOD FAILURE", detail="judge FAIL", at="2026-12-14T11:07:31-08:00",
                     **{"class": "MOD", "by": "visit_1/scripts/rows.py", "note": "the run's own note"})
    with open(p, "a") as f:
        f.write(json.dumps(old) + "\n")
    return tr, old


def t_an_owner_pass_for_a_mod_with_no_standing_save_is_recorded():
    tr, old = failed_tree()
    rc, out = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS", "--owner-said", SAID, "--visit", "1")
    rows = [r for r in rows_of(tr) if r.get("test") == "sc_a"]
    new = rows[-1] if rows else {}
    keep = all(new.get(k) == old[k] for k in ("mod_sha", "game", "evidence", "command", "game_build", "mod_hash", "site_checked"))
    ok = rc == 0 and len(rows) == 2 and keep and new.get("verdict") == "PASS" and new.get("by") == "OWNER" \
        and new.get("owner_said") == SAID and new.get("outcome") == "SUCCESS" and not new.get("class") \
        and new.get("overrules") == "2026-12-14T11:07:31-08:00 FAIL" and "the run's own note" in str(new.get("note"))
    tt = {"tests": tr.tests}
    summary(tr)
    ex = M.read_ingame_exit(tr.root, MOD, 1, tt)
    count = ((ex.get("lines") or {}).get("sc_a") or {}).get("count")
    run, counted = M.ingame_to_run(tr.root, MOD, 2, tt)
    return ok and count == "pass" and "sc_a" in counted and "sc_a" not in run, (rc, out, new, count, run, counted)


def t_the_old_row_stays_in_the_file():
    tr, old = failed_tree()
    p = os.path.join(tr.root, tr.c("version/in_game/visit_1/rows.jsonl"))
    before = open(p).read()
    rc, out = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS", "--owner-said", SAID)
    after = open(p).read()
    return rc == 0 and after.startswith(before) and len(after) > len(before), (rc, out)


def t_an_owner_row_without_his_words_is_refused():
    tr, _ = failed_tree()
    p = Path(tr.root, tr.c("version/in_game/visit_1/rows.jsonl"))
    before = p.read_bytes()
    rc, out = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS")
    if p.read_bytes() != before:
        return False, ("missing words changed rows.jsonl", rc, out)
    rc2, out2 = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS", "--owner-said", "   ")
    if p.read_bytes() != before:
        return False, ("blank words changed rows.jsonl", rc2, out2)
    rc3, out3 = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS", "--by-card", "CARD_A")
    ok = rc == 2 and "REPAIR:" in out and "--owner-said" in out and rc2 == 2 and rc3 == 0
    return ok and p.read_bytes() != before, (rc, out, rc2, out2, rc3, out3)


def t_a_builders_pass_row_for_that_mod_is_still_refused():
    tr, _ = failed_tree()
    row = T.good_row("sc_a", tr.c0)
    rc, out = cli(tr, "live-row", MOD, "--item", T.ITEM, "--row", json.dumps(row))
    wrote = os.path.exists(os.path.join(tr.root, tr.c(T.EARLY)))
    return rc == 2 and "REFUSED" in out and not wrote, (rc, out, wrote)


def t_a_live_row_of_a_run_that_happened_is_not_refused_for_the_standing_save():
    """The standing-save reason guards a live scene read (range_live.py); a row records a run already made."""
    import report_cards as RC
    seen = []
    real = RC.live_gate

    def spy(root, mod, **kw):
        seen.append(kw)
        return {"state": RC.GATE_OPEN, "why": [], "path": ""}
    tr, _ = failed_tree()
    tr.put(tr.c("version/live_plan.md"), "# live plan\n")
    fx = dict(fx_states=lambda _m: {"offline_build": (RC.COMPLETE, ""), "blind_challenge": (RC.COMPLETE, "")},
              fx_plan=lambda _m: {"state": "OK", "why": [], "runs": {"sc_a": "s1"}},
              fx_built=lambda _m: {"state": "BUILT", "why": []})
    no_rec = RC.live_gate(tr.root, MOD, check="sc_a", records_run=False, **fx)
    with_rec = RC.live_gate(tr.root, MOD, check="sc_a", records_run=True, **fx)
    RC.live_gate = spy
    try:
        row = T.good_row("sc_a", tr.c0, verdict="FAIL", outcome="MOD FAILURE", **{"class": "MOD"})
        rc, out = cli(tr, "live-row", MOD, "--item", T.ITEM, "--row", json.dumps(row))
    finally:
        RC.live_gate = real
    real_ok = (no_rec["state"] == RC.GATE_REFUSED and "no standing save" in " ".join(no_rec["why"])
               and with_rec["state"] == RC.GATE_OPEN)
    return rc == 0 and seen and all(k.get("records_run") is True for k in seen) and real_ok, (
        rc, out, seen, no_rec, with_rec)


def t_a_change_the_check_reads_owes_it_again():
    import overmeasure as OM
    import scene_verdicts as SV
    tr, _ = failed_tree()
    cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS", "--owner-said", SAID)
    owner_row = [r for r in rows_of(tr) if r.get("test") == "sc_a"][-1]
    tr.put(tr.c(SV.FILE), "{not json\n")
    _, owed = OM.readers(tr.root, MOD, {"tests": tr.tests}, tr.tests, tr.c0)
    plain = T.good_row("sc_a", tr.c0)
    om_ok = owed({"sc_a": owner_row}) == {} and "sc_a" in owed({"sc_a": plain})
    tr.put("src/RimMandrake/%s/Source/A.cs" % MOD, "class A { int v = 7; }\n")
    tr.commit("touch what the check reads")
    run, counted = M.ingame_to_run(tr.root, MOD, 2, {"tests": tr.tests})
    return om_ok and "sc_a" in run and "sc_a" not in counted, (om_ok, run, counted)


def t_an_owner_fail_holds_the_check():
    tr = T.Tree(stage="in_game", moves=[T.IN_GAME_MOVE])
    tr.visit_rows({t: tr.c0 for t in T.CHECKS})
    rc, out = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "FAIL", "--owner-said", "no, it is not right")
    summary(tr)
    ex = M.read_ingame_exit(tr.root, MOD, 1, {"tests": tr.tests})
    count = ((ex.get("lines") or {}).get("sc_a") or {}).get("count")
    return rc == 0 and count == "mod", (rc, out, count)


def t_dry_run_writes_nothing_and_prints_the_row():
    tr, _ = failed_tree()
    p = os.path.join(tr.root, tr.c("version/in_game/visit_1/rows.jsonl"))
    before = open(p).read()
    rc, out = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS", "--owner-said", SAID, "--dry-run")
    return rc == 0 and open(p).read() == before and '"by": "OWNER"' in out and "DRY RUN" in out, (rc, out)


def t_a_check_with_no_row_is_refused_with_a_repair_line():
    tr = T.Tree(stage="in_game", moves=[T.IN_GAME_MOVE])
    rc, out = cli(tr, "owner-row", MOD, "--test", "sc_a", "--verdict", "PASS", "--owner-said", SAID)
    return rc == 2 and "REPAIR:" in out, (rc, out)


def main():
    tests = (t_an_owner_pass_for_a_mod_with_no_standing_save_is_recorded, t_the_old_row_stays_in_the_file,
             t_an_owner_row_without_his_words_is_refused, t_a_builders_pass_row_for_that_mod_is_still_refused,
             t_a_live_row_of_a_run_that_happened_is_not_refused_for_the_standing_save,
             t_a_change_the_check_reads_owes_it_again, t_an_owner_fail_holds_the_check,
             t_dry_run_writes_nothing_and_prints_the_row, t_a_check_with_no_row_is_refused_with_a_repair_line)
    bad = 0
    for t in tests:
        try:
            good, got = t()
        except SystemExit as e:     # argparse refusing an unknown verb
            good, got = False, "SystemExit %s" % e
        except Exception:           # noqa: BLE001
            good, got = False, traceback.format_exc()[-900:]
        print("%s  %s%s" % ("ok   " if good else "FAIL ", t.__name__, "" if good else ": %s" % (got,)))
        bad += not good
    shutil.rmtree(T.TMP, ignore_errors=True)
    print("%d of %d tests failed" % (bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
