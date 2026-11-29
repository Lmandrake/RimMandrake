#!/usr/bin/env python3
"""selftest_his_word_build_match.py -- the promises of design/specs/2026-11-29-his-word-passes-build-match/boundary.md,
by name, offline, in a temp tree (selftest_maturation.py's in-game fixture: Pyrelands at in_game, visit 1).

Item RIMMANDRAKE_LET_HIS_WORD_PASS_BUILD_MATCH_HE_WALKS_ON_HIS_OK. On 2026-11-29 his card "My ok: walk the current build"
could not move FlowWorks to the walk brief: `maturation.py advance` refused on build_match ("visit 15 has no Exit block
to read"), a clause with no owner override. Watched red on the base c898247f2a (14 FAIL), then green.

    python3 src/RimMandrake/rimflow/selftest_his_word_build_match.py      exit 0: every check passes
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import selftest_maturation as S     # noqa: E402  pops RM_ROLE_UNIT: a move made here is a hand move
import maturation as M              # noqa: E402
import build_match as BM            # noqa: E402
import refusal_contract as RC       # noqa: E402

P, STEWARD = "Pyrelands", "read the visit: met"
NEWER, OLDER, LAUNCHED = "OWNER:4242000000000000003", "OWNER:1000000000000000000", "OWNER:4242000000000000007"
CASES = ((True, "rows on another build"), (False, "a visit with no Exit block"))
RESULTS = {}        # promise -> [(cond, what)], filled once by scenario()


def clauses(res):
    return [r["clause"] for r in res["verdict"]["refusals"]]


def refused_on(res, clause):
    """The move is refused on `clause`, as a well-formed refusal that carries its path to pass."""
    rs = [r for r in res["verdict"]["refusals"] if r["clause"] == clause]
    return (not res["ok"] and bool(rs) and RC.check(res["verdict"]) == []
            and all(r["would_pass"] and r["smallest_fix"]["what"] for r in rs))


def his_line(rec):
    return getattr(M, "his_word_line", lambda r: None)(rec)


def scenario():
    if RESULTS:
        return
    for k in ("his-newer-word-passes-build-match", "older-or-launched-word-leaves-build-match-refused",
              "move-records-checks-standing-on-his-word"):
        RESULTS[k] = []
    root = tempfile.mkdtemp(prefix="his_word_build_match_")
    keys = (BM.STANDIN_ENV, "MATURATION_CLOCK")
    was = {k: os.environ.get(k) for k in keys}
    was.update(S.isolate(root))
    try:
        S.copy_ingame(root)
        oshard = os.path.join(root, "infrastructure", "state", "ledger", "events", "OWNER.jsonl")
        os.makedirs(os.path.dirname(oshard), exist_ok=True)
        with open(oshard, "a") as f:
            for tsn, more in ((OLDER, {}), (NEWER, {}), (LAUNCHED, {"role_unit": "rm-detached-selftest"})):
                f.write(json.dumps(dict({"seat": "OWNER", "event": "note", "id": "SELFTEST", "tsn": int(tsn[6:]),
                                         "byCard": "Pyrelands → My ok: walk the current build"}, **more)) + "\n")
        saved = {p: S.read(root, P, p) for p in (M.RECORD, "journal.md")}
        for block, what in CASES:
            run_case(root, block, what)
            for p, text in saved.items():       # each case starts from the record at in_game
                with open(os.path.join(root, "design", "concepts", P, p), "w", encoding="utf-8") as f:
                    f.write(text)
        RESULTS["move-records-checks-standing-on-his-word"].append(
            (his_line(M.load(root, P)) is None, "a record with no move on his word prints no such line"))
    finally:
        S.restore(was)
        shutil.rmtree(root, ignore_errors=True)


def run_case(root, block, what):
    new, old, rec_ = (RESULTS[k] for k in ("his-newer-word-passes-build-match",
                                           "older-or-launched-word-leaves-build-match-refused",
                                           "move-records-checks-standing-on-his-word"))
    S.write_visit(root, P, 1, off_build="hash", off_build_all=True, block=block)
    bm = M.read_ingame_exit(root, P, 1).get("build_match")
    owed = list(bm["rerun"]) if bm else []
    new.append((not block or bool(owed), "the fixture of %s owes checks to run (%d)" % (what, len(owed))))
    old.append((refused_on(M.evaluate(root, P, "pre_human", steward=STEWARD), "build_match"),
                "no OWNER event, %s: build_match refuses" % what))
    old.append((refused_on(M.evaluate(root, P, "pre_human", steward=STEWARD, owner=OLDER), "build_match"),
                "his event older than the visit, %s: build_match refuses" % what))
    r = M.evaluate(root, P, "pre_human", steward=STEWARD, owner=LAUNCHED)
    old.append((refused_on(r, "build_match") and refused_on(r, "exit_met"),
                "a launched run's OWNER event, %s: build_match and exit_met refuse (%s)" % (what, clauses(r))))
    r = M.evaluate(root, P, "pre_human", owner=NEWER)
    new.append((clauses(r) == ["steward_confirms"],
                "his newer event, %s: build_match and exit_met pass, steward_confirms still refuses (%s)"
                % (what, clauses(r))))
    res = M.advance(root, P, "pre_human", by="CONDUCTOR", why="his ok", steward=STEWARD, owner=NEWER)
    new.append((res["ok"], "his newer event, %s: the mod moves to pre_human (%s)" % (what, clauses(res))))
    rec = M.load(root, P)
    hw = (rec.get("moves") or [{}])[-1].get("build_match_on_his_word") or {}
    rec_.append((res["ok"] and hw.get("owner_event") == NEWER and hw.get("to_run") == owed
                 and (block or "no Exit block" in str(hw.get("reading"))),
                 "%s: the move names his event and the %d check(s) nobody ran (%s)" % (what, len(owed), hw)))
    line = his_line(rec) or ""
    rec_.append((NEWER in line and all(t in line for t in owed) and "\n" not in line,
                 "%s: one line names his event and the checks (%s)" % (what, line[:120])))
    out = {}
    for cmd in ("show", "next"):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            M.main(["--root", root, cmd, P])
        out[cmd] = buf.getvalue()
    rec_.append((bool(line) and all(line in o for o in out.values()),
                 "%s: maturation.py show and next print that line" % what))
    rec_.append((bool(line) and line in S.read(root, P, "journal.md"), "%s: the move's journal entry carries it" % what))


def report(promise):
    scenario()
    for cond, what in RESULTS[promise]:
        S.ok(cond, "%s: %s" % (promise, what))


def t_his_newer_word_passes_build_match():
    report("his-newer-word-passes-build-match")


def t_older_or_launched_word_leaves_build_match_refused():
    report("older-or-launched-word-leaves-build-match-refused")


def t_move_records_checks_standing_on_his_word():
    report("move-records-checks-standing-on-his-word")


def main():
    t_his_newer_word_passes_build_match()
    t_older_or_launched_word_leaves_build_match_refused()
    t_move_records_checks_standing_on_his_word()
    print("%s: %d failed" % ("FAIL" if S.FAILS else "PASS", len(S.FAILS)))
    return 1 if S.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
