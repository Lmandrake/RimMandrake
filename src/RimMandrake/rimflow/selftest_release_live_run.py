#!/usr/bin/env python3
"""selftest_release_live_run.py -- the promises of design/specs/2026-11-29-release-live-run/boundary.md, by name.

Item RIMMANDRAKE_KEEP_CEILING_RELEASE_VALID_WHILE_LIVE_RUN_SPENDS. On 2026-11-29 release rel-953a3da217d0 read FlowWorks'
Stage 6 spend at 253.8M weighted tokens (11:59 PM PST 2026-11-28) so that a share could take checks on ArchSmall. The
visit's driver was live and kept spending; at 1:44 AM PST the spend was 261.3M, the gate read the release stale ("a
release read 253.8M weighted tokens, the spend is now 261.3M weighted tokens"), and no share ran while ArchSmall sat free.

The real decide_ingame share path (selftest_visit_share's measured visit 14 reading, driver live on ArchBig, ArchSmall
free) and the real `release` command run here, with a temp dispatcher folder and a fake clock. No real unit, game, lock,
state.json or releases.jsonl is touched.

    python3 src/RimMandrake/rimflow/selftest_release_live_run.py      exit 0: every check passes
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
ROOT = tempfile.mkdtemp(prefix="release_live_run_")
os.environ.update(RM_CONTROL_DB=os.path.join(ROOT, "control.db"), RM_RUN_VOIDS_FILE=os.path.join(ROOT, "voids.json"),
                  RM_MATURATION_DISPATCH_DIR=os.path.join(ROOT, "dispatch"))
import selftest_maturation as SM                # noqa: E402
import selftest_visit_share as VS               # noqa: E402
import control                                  # noqa: E402
import maturation as M                          # noqa: E402
import maturation_dispatch as MD                # noqa: E402

control.init(os.environ["RM_CONTROL_DB"])
SM.isolate(ROOT)
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(ROOT, "dispatch")
os.makedirs(os.environ["RM_MATURATION_DISPATCH_DIR"], exist_ok=True)
FAILS = []
COL = M.COL["in_game"]
S = 253_800_000              # the spend read at the release (rel-953a3da217d0)
CEILING, CAP = 250_000_000, 30_000_000
NEED = S + CAP - CEILING     # the release command's --tokens at that read
MORE = 1_000_000             # what the live driver spent after the release


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def cfg():
    return VS.cfg(stage_ceiling_tokens=CEILING, ingame_cap_tokens=CAP)


def share(box, releases):
    """The real share decision on visit 14 with the stage box `box` and `releases` (records)."""
    row, puts = {"mod": VS.F}, []

    def put(d, why, need=None):
        row["decision"], row["why"] = d, why
        puts.append(d)
    f = VS.facts(box_runs={COL: dict(box)})
    go = MD.decide_ingame(cfg(), {}, f, row, put, 1000.0, (True, "test account"), 1, [VS.DRIVER], VS.free,
                          (list(releases), 0), {VS.DRIVER: "a"})
    return go, row


def rec(rid, read, live=None, tokens=NEED):
    r = {"id": rid, "ts": "2026-11-29T07:59:00Z", "mod": VS.F, "stage": "in_game", "by": "BENCH", "why": "selftest",
         "read_tokens": read, "release_tokens": tokens}
    if live is not None:
        r["live"] = live
    return r


def release_cli(read, reading_row):
    """Run the real `release` command against a reading.json holding `reading_row` for the mod -> the new record."""
    d = os.environ["RM_MATURATION_DISPATCH_DIR"]
    for n in ("releases.jsonl", "reading.json"):
        if os.path.exists(os.path.join(d, n)):
            os.remove(os.path.join(d, n))
    with open(os.path.join(d, "reading.json"), "w") as fh:
        json.dump({"mods": {VS.F: reading_row}}, fh)
    keep = MD.load_cfg
    MD.load_cfg = lambda *a, **k: dict(keep(), advancing=[VS.F])
    try:
        rc = MD.main(["release", VS.F, "--stage", "in_game", "--read-tokens", str(read), "--tokens", str(read + CAP - CEILING),
                      "--why", "selftest", "--by", "BENCH"])
    finally:
        MD.load_cfg = keep
    recs, bad = MD.read_releases()
    return rc, (recs[-1] if recs else None), bad


def t_a_live_runs_spend_keeps_the_release():
    r = rec("rel-live", S, live={VS.DRIVER: S})
    go, row = share({VS.DRIVER: S + MORE}, [r])
    check(go is True and row.get("release") == "rel-live",
          "a-live-runs-spend-keeps-the-release: the driver, live at the release, spends 1M more -> the share's gate "
          "takes rel-live (go %s, release %s, why %s)" % (go, row.get("release"), row.get("share_why")))
    go2, row2 = share({VS.DRIVER: S + 40 * MORE}, [r])
    check(go2 is True and row2.get("release") == "rel-live",
          "a-live-runs-spend-keeps-the-release: 40M more by the same live run still keeps it, and its size is read at "
          "the read, not after the live run's spend (go %s, why %s)" % (go2, row2.get("share_why")))


def t_a_wrong_read_is_still_refused():
    r = rec("rel-wrong", S - 10 * MORE, live={VS.DRIVER: S})
    go, row = share({VS.DRIVER: S + MORE}, [r])
    check(go is False and row.get("release") is None and "a release read" in (row.get("share_why") or ""),
          "a-wrong-read-is-still-refused: a release that read 10M under the spend of its live runs -> refused stale "
          "(go %s, why %s)" % (go, row.get("share_why")))


def t_a_run_started_after_the_release_is_not_forgiven():
    r = rec("rel-new", S, live={VS.DRIVER: S})
    go, row = share({VS.DRIVER: S, "rm-a-run-that-started-later": MORE}, [r])
    check(go is False and row.get("release") is None and "a release read" in (row.get("share_why") or ""),
          "a-run-started-after-the-release-is-not-forgiven: 1M by a run not live at the release -> refused stale "
          "(go %s, why %s)" % (go, row.get("share_why")))


def t_a_release_with_no_live_record_keeps_the_slack():
    r = rec("rel-old", S, tokens=NEED + MD.READ_SLACK)
    go, row = share({VS.DRIVER: S + MORE}, [r])
    check(go is False and "a release read" in (row.get("share_why") or ""),
          "a-release-with-no-live-record-keeps-the-slack: a record with no live runs and 1M more -> stale, as before "
          "(go %s)" % go)
    go2, row2 = share({VS.DRIVER: S + MD.READ_SLACK // 2}, [r])
    check(go2 is True and row2.get("release") == "rel-old",
          "a-release-with-no-live-record-keeps-the-slack: within READ_SLACK it still releases (go %s, why %s)"
          % (go2, row2.get("share_why")))


def t_the_reading_names_the_live_runs():
    go, row = share({VS.DRIVER: S, "rm-an-ended-run": 5 * MORE}, [])
    want = {VS.DRIVER: S}
    rd = MD.reading(cfg(), [row], 1000.0)
    check(go is False and row.get("stage_live") == want and rd["mods"][VS.F].get("stage_live") == want,
          "the-reading-names-the-live-runs: the refused share's row and the reading carry the live runs' counted spend "
          "%s, not the ended run's (row %s, reading %s)" % (want, row.get("stage_live"),
                                                            rd["mods"][VS.F].get("stage_live")))


def t_the_release_records_the_live_runs_it_read():
    rc, r, bad = release_cli(S + S_TOKENS_OFF, {"stage": "in_game", "stage_tokens": S + S_TOKENS_OFF,
                                                "stage_live": {VS.DRIVER: S}})
    check(rc == 0 and r and r.get("live") == {VS.DRIVER: S} and r.get("seen_tokens") == S + S_TOKENS_OFF,
          "the-release-records-the-live-runs-it-read: a read equal to the reading -> the record holds the reading's "
          "live runs and the spend it saw (rc %s, record %s)" % (rc, r))
    go, row = share({VS.DRIVER: S + MORE, "rm-an-ended-run": S_TOKENS_OFF}, [r] if r else [])
    check(go is True and row.get("release") == (r or {}).get("id"),
          "the-release-records-the-live-runs-it-read: that record keeps the share's gate open after 1M more by the "
          "driver (go %s, why %s)" % (go, row.get("share_why")))
    rc2, r2, _ = release_cli(S - 10 * MORE, {"stage": "in_game", "stage_tokens": S, "stage_live": {VS.DRIVER: S}})
    check(rc2 == 0 and r2 and "live" not in r2,
          "the-release-records-the-live-runs-it-read: a read that does not match the reading records no live runs "
          "(record %s)" % r2)
    go2, row2 = share({VS.DRIVER: S + MORE}, [r2] if r2 else [])
    check(go2 is False and "a release read" in (row2.get("share_why") or ""),
          "the-release-records-the-live-runs-it-read: and the gate refuses it stale (go %s)" % go2)


S_TOKENS_OFF = 2_000_000     # an ended run's spend in the stage box, beside the driver's


def main():
    try:
        for t in (t_a_live_runs_spend_keeps_the_release, t_a_wrong_read_is_still_refused,
                  t_a_run_started_after_the_release_is_not_forgiven, t_a_release_with_no_live_record_keeps_the_slack,
                  t_the_reading_names_the_live_runs, t_the_release_records_the_live_runs_it_read):
            try:
                t()
            except Exception as e:      # noqa: BLE001  a raise is a FAIL by name, never a crash of the file
                check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
