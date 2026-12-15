#!/usr/bin/env python3
"""selftest_check_rows_carry_time.py: the promises of design/specs/2026-11-29-check-rows-carry-time/boundary.md, one test
of each name (item RIMMANDRAKE_STAMP_CHECK_ROWS_WITH_TIME_STALL_READ_LIVE). Each test writes one in-game check row through
a real row writer (maturation.py visit-row and live-row, testq/visit_rows.py write) in a throwaway tree and reads a time on
it. FlowWorks visit 14 sat 25 h with no driver, and its untimed rows could not show the stall after the fact. Offline."""
import datetime as dt
import io
import json
import os
import sys
import traceback
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "Utils", "testq"))
import selftest_wrong_check_fixed_in_sitting as S  # noqa: E402  its temp roots (owned, removed at exit) and rows
# site_watch: the recorder reads the game's quiet readings over a PASS or FAIL row's run (a quiet fake journal here)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))
import site_watch  # noqa: E402
import visit_rows as VR  # noqa: E402

M, MOD = S.M, S.MOD
M.SITE_READER = lambda game, since, until: [site_watch.quiet_fixture(at=since)]
IDENT = {"mod_hash": "h1", "game_build": "1.6.4871 rev590", "active_mods": ["ludeon.rimworld"], "tier": "wmod"}
N = [0]


def root_at_visit_1():
    N[0] += 1
    return S.visit("t%d" % N[0], [])


def timed(r):
    """-> the row's `at` as epoch seconds, or None when it holds none that reads."""
    try:
        return dt.datetime.fromisoformat(str(r.get("at"))).timestamp() if r.get("at") else None
    except ValueError:
        return None


def rows_of(root, n=1):
    return M._jsonl(os.path.join(M.mod_dir(root, MOD), M.INGAME_DIR, "visit_%d" % n, "rows.jsonl")) or []


def cli(*argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            rc = M.main(list(argv))
        except SystemExit as e:      # argparse: an unknown command exits 2
            rc = e.code
    return rc, buf.getvalue()


def t_a_driver_row_carries_its_time():
    root = root_at_visit_1()
    t0 = M.now_ts()
    rc, out = cli("--root", root, "visit-row", MOD, "--visit", "1", "--row", json.dumps(S.row("c1")),
                  "--identity", json.dumps(IDENT), "--by", "BENCH")
    rows = rows_of(root)
    t = timed(rows[-1]) if rows else None
    kept = None
    if rc == 0:
        cli("--root", root, "visit-row", MOD, "--visit", "1", "--row",
            json.dumps(S.row("c2", at="2026-11-20T11:00:00-08:00")))
        kept = rows_of(root)[-1].get("at")
    ok = (rc == 0 and len(rows) == 1 and t is not None and abs(t - t0) < 600 and rows[-1].get("by") == "BENCH"
          and rows[-1].get("mod_hash") == "h1" and kept == "2026-11-20T11:00:00-08:00")
    return ok, (rc, out.strip()[-300:], rows, kept)


def t_a_driver_row_names_an_open_visit():
    root = root_at_visit_1()
    got = {}
    for name, argv in (("visit 2 not opened", ["--visit", "2", "--row", json.dumps(S.row("c1"))]),
                       ("no test", ["--visit", "1", "--row", json.dumps({"verdict": "PASS"})]),
                       ("no verdict", ["--visit", "1", "--row", json.dumps({"test": "c1"})]),
                       ("not an object", ["--visit", "1", "--row", "[1]"])):
        rc, out = cli("--root", root, "visit-row", MOD, *argv)
        got[name] = (rc, out.strip()[-200:])
    nothing = not rows_of(root) and not rows_of(root, 2)
    names = ("2" in got["visit 2 not opened"][1] and "test" in got["no test"][1]
             and "verdict" in got["no verdict"][1])
    return all(rc == 2 and out.startswith("REFUSED") for rc, out in got.values()) and nothing and names, got


def t_a_lane_row_carries_its_time():
    root = root_at_visit_1()
    d = os.path.join(M.mod_dir(root, MOD), M.INGAME_DIR, "visit_1")
    t0 = M.now_ts()
    rows = [dict(S.row("c1"), job="j1", attempt=1, by="testq/visit_rows.py")]
    n = VR.write(d, rows)
    again = VR.write(d, [dict(S.row("c1"), job="j1", attempt=1, by="testq/visit_rows.py")])
    got = rows_of(root)
    t = timed(got[-1]) if got else None
    return n == 1 and again == 0 and len(got) == 1 and t is not None and abs(t - t0) < 600, (n, again, got)


def t_an_early_row_carries_its_time():
    root = root_at_visit_1()
    r = dict(S.row("c1"), outcome="SUCCESS", evidence="Transient/x.log", held=[], **IDENT)
    M.record_early_row(root, MOD, "RIMMANDRAKE_FIX_SELFTEST_LINE_ONE_OF_ONE", r)
    rows = M._jsonl(os.path.join(M.mod_dir(root, MOD), M.EARLY_FILE)) or []
    return len(rows) == 1 and rows[0].get("test") == "c1" and timed(rows[0]) is not None, rows


def t_a_could_not_look_row_names_its_cause():
    """Census 2026-12-13: 67 of 496 COULD NOT LOOK rows had an empty `detail`; 58 kept a cause in another field (reading,
    error, observed, why, note, spoiled_by) and 9 named none. `detail` is the one field a reader reads."""
    root = root_at_visit_1()
    no = dict(S.row("c1"), verdict="COULD NOT LOOK", outcome="COULD NOT LOOK", detail="", **IDENT)
    bad = []
    try:
        M.record_visit_row(root, MOD, 1, dict(no))
        bad.append("visit-row wrote a COULD NOT LOOK row with no cause")
    except ValueError as e:
        if "cause" not in str(e):
            bad.append("visit-row refused for another reason: %s" % e)
    w = M.record_visit_row(root, MOD, 1, dict(no, reading="mid: camera state unreadable"))
    if w.get("detail") != "reading: mid: camera state unreadable":
        bad.append("visit-row did not carry the cause into detail: %r" % w.get("detail"))
    w = M.record_visit_row(root, MOD, 1, dict(no, verdict="UNMEASURED", spoiled_by="None", error="AssertionError('x')"))
    if w.get("detail") != "error: AssertionError('x')":
        bad.append("a spoiled_by of None is no cause, and error is: %r" % w.get("detail"))
    early = dict(no, verdict="UNMEASURED", evidence="Transient/x.log", held=[], command="c", game="ArchBig", mod_sha="abc",
                 site_checked=False)
    try:
        M.record_early_row(root, MOD, "RIMMANDRAKE_FIX_SELFTEST_LINE_ONE_OF_ONE", dict(early))
        bad.append("live-row wrote a COULD NOT LOOK row with no cause")
    except ValueError as e:
        if "cause" not in str(e):
            bad.append("live-row refused for another reason: %s" % e)
    ok = M.record_visit_row(root, MOD, 1, dict(S.row("c1"), **IDENT))
    if ok.get("verdict") != "PASS":
        bad.append("a PASS row with no detail is still written")
    return not bad, bad


def t_the_briefs_name_the_writer_that_stamps():
    root = root_at_visit_1()
    drv = " ".join(M.ingame_brief_text(root, MOD)[0].split())
    share = " ".join(" ".join(M.share_lines(MOD, 1, ["c1"], "b", ["rm-driver"])).split())
    lacks = [(n, w) for n, txt in (("driver", drv), ("share", share))
             for w in ("maturation.py visit-row", "stamps") if w not in txt]
    return not lacks, lacks


def main():
    tests = (t_a_driver_row_carries_its_time, t_a_driver_row_names_an_open_visit, t_a_lane_row_carries_its_time,
             t_an_early_row_carries_its_time, t_a_could_not_look_row_names_its_cause, t_the_briefs_name_the_writer_that_stamps)
    bad = 0
    for t in tests:
        try:
            ok, why = t()
        except Exception:
            ok, why = False, traceback.format_exc()[-800:]
        print("%s %s%s" % ("PASS" if ok else "FAIL", t.__name__[2:], "" if ok else ": %s" % (why,)))
        bad += not ok
    print("%d of %d passed" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
