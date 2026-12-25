#!/usr/bin/env python3
"""selftest_fresh_reader.py: the promises of design/specs/2026-11-26-fresh-reader-ticket/boundary.md (each t_ function
is one promise, by name). Offline: a fixture fix, fake facts for the lane, a fake review record. No real fixing run.
Red on the base: fresh_reader.py absent, no reader rule in fixer_rule.py or the footer.

    python3 src/RimMandrake/rimflow/selftest_fresh_reader.py
    python3 src/RimMandrake/rimflow/selftest_fresh_reader.py --mutants
"""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
_TMP_DIRS = [tempfile.mkdtemp(prefix="fr_ld_"), tempfile.mkdtemp(prefix="fr_wb_")]
atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in _TMP_DIRS])
os.environ["RM_LIST_DISPATCH_DIR"], os.environ["RM_WORK_BUNDLE_DIR"] = _TMP_DIRS
SHA, PATH, MAKER = "44c696d883", "src/RimMandrake/rimflow/list_effect.py", "rm-detached-bench-a-fix-1795700000"


def FR():
    import fresh_reader
    return fresh_reader


def fixture_ticket():
    """An existing reader ticket as the lane reads it."""
    f = FR()
    return {"state": "proposed", "blocked": False, "effect": f.effect(SHA, [PATH]), "verdict": "fails", "depth": 0,
            "waits_on": [], "out": "DIRTY %s (never marked clean)" % PATH, "title": f.title(SHA, [PATH], MAKER)}


def t_existing_reader_checks_still_work():
    it = fixture_ticket()
    f = FR()
    assert f.parse_title(it["title"]) == ([PATH], SHA, MAKER)
    assert f.is_reader(it) and not f.is_reader({"title": "Fix the pump"})
    # tickets filed by hand wrote a comma where title() writes ";": they stand in the ledger, so they are historic too
    typed = {"title": it["title"].replace("; the reader", ", the reader")}
    assert f.parse_title(typed["title"]) == ([PATH], SHA, MAKER), f.parse_title(typed["title"])
    # the check is `fresh_reader.py holds <sha> <paths>`, and its words reach `holds` with that sha and those files (a
    # check that drops the files exits 2 at the parser, so the ticket could never close; no test read it before)
    import shlex
    import contextlib
    import io
    from unittest.mock import patch
    assert it["effect"].startswith("cmd:"), it["effect"]
    words = shlex.split(it["effect"][len("cmd:"):])
    assert words[:3] == ["python3", "src/RimMandrake/rimflow/fresh_reader.py", "holds"], words
    # Exercise both routes without consulting this checkout's live sealed-read store.
    for sealed in (False, True):
        seen = []
        with patch.object(f, "holds", lambda sha, paths: seen.append((sha, paths)) or 0), \
                patch.object(f, "current_completed", return_value=sealed) as completed, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                rc = f.main(words[2:])
            except SystemExit as e:
                rc = "the parser refused the check's words (exit %s)" % e.code
        completed.assert_called_once_with(f.REPO, PATH)
        expected = [] if sealed else [(SHA, [PATH])]
        assert rc == 0 and seen == expected, "wrong historic check route (sealed=%s): %s %s" % (sealed, rc, seen)

    second = "src/b.py"
    words = shlex.split(f.effect(SHA, [PATH, second])[len("cmd:"):])
    for sealed in (False, True):
        expected = [second] if sealed else [PATH, second]
        with patch.object(f, "current_completed", side_effect=lambda root, path: sealed and path == PATH), \
                patch.object(f, "holds", side_effect=lambda sha, paths: int(second in paths)) as holds, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = f.main(words[2:])
        holds.assert_called_once_with(SHA, expected)
        assert rc == 1, "a dirty second file must keep the historic ticket open"



def t_the_lane_offers_the_reader_ticket():
    import list_dispatch as LD
    it = fixture_ticket()
    cfg = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
           "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
    rows, launches = LD.decide(cfg, {"items": {}}, {"items": {"R": it}, "runs": {}, "other_live": 0}, 1_800_000_000.0,
                               account=(True, ""))
    row = {r["item"]: r for r in rows}["R"]
    assert row["decision"] == "launch" and launches, row
    fake = lambda paths: [("CLEAN", p, "design/specs/2026-11-22-list-outcome-checks/boundary.md: promises covered 18 "
                                        "of 18, src/RimMandrake/rimflow/selftest_list_effect.py passes") for p in paths]
    # the lane's own brief reads the pages through the fake too: the real code_review_status.page_states ran
    # list_effect.py's tests, twice (6 child runs, 42 s of a 43 s run; item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
    real_pages = FR().pages
    from unittest.mock import patch
    with patch.object(FR(), "pages", lambda paths, runner=None: real_pages(paths, runner or fake)):
        lane = LD.brief_text("R", it, row)
    assert "FRESH READER" in lane, "the lane's brief has no reader part"
    assert "design/specs/2026-11-22-list-outcome-checks/boundary.md" in lane and "selftest_list_effect.py" in lane, lane
    assert "Do NOT read the diff" in lane and "You are not %s" % MAKER in lane, lane
    assert "do not read the findings" in " ".join(lane.lower().split()), \
        "the lane's reader brief lacks the prohibition on reading earlier findings"
    # a window has no unit: `file` then names the maker "a window" (its default), and the brief still names the files
    wt = {"title": FR().title(SHA, [PATH, "src/b.py"], "a window")}
    assert FR().parse_title(wt["title"]) == ([PATH, "src/b.py"], SHA, "a window"), FR().parse_title(wt["title"])
    references = {
        PATH: ("design/specs/2026-11-22-list-outcome-checks/boundary.md", "src/RimMandrake/rimflow/selftest_list_effect.py"),
        "src/b.py": ("design/specs/second/boundary.md", "src/selftest_b.py"),
    }

    def two_pages(paths):
        return [("CLEAN", path, "%s: %s passes" % references[path]) for path in paths]

    wb = FR().brief_block(wt, runner=two_pages)
    assert "You are not a window" in wb, wb
    for path, (page, tests) in references.items():
        assert any(path in line and page in line and tests in line for line in wb.splitlines()), (path, wb)


def t_the_check_holds_on_a_review_record():
    f = FR()
    ok = lambda argv: types.SimpleNamespace(returncode=0, stdout="READ-CLEAN %s" % argv[-1])
    dirty = lambda argv: types.SimpleNamespace(returncode=1, stdout="DIRTY %s (never marked clean)" % argv[-1])
    none = lambda rel: False

    def boom(argv):
        raise subprocess.TimeoutExpired(argv, 1)

    def unreadable(rel):
        raise OSError("flags shard unreadable")
    assert f.holds(SHA, [PATH], ok, none) == 0
    assert f.holds(SHA, [PATH], dirty, none) == 1
    assert f.holds(SHA, [PATH], boom, none) == 2, "a record that cannot be read is could not look, never holds"
    # `check --record` reads DIRTY on a FLAGGED file (selftest_code_review_page_state.py pins it): the flag is read apart
    # (seen 2026-11-27: the reader of c7021894fe flagged RM_SuspensionProofs.cs and the check stayed red)
    assert f.holds(SHA, [PATH], dirty, lambda rel: rel == PATH) == 0, "a FLAGGED file holds though check --record reads DIRTY"
    assert f.holds(SHA, [PATH], dirty, unreadable) == 2, "flags that cannot be read on a DIRTY file: could not look"
    assert f.holds(SHA, [PATH], ok, unreadable) == 0, "a READ-CLEAN record holds without the flags"
    crash = lambda argv: types.SimpleNamespace(returncode=1, stdout="")
    assert f.holds(SHA, [PATH], crash, none) == 2, "a check that printed nothing (rc 1, a crash) is could not look"
    # Each file must contribute to the aggregate result, regardless of order.
    records = {"clean": (ok, none), "dirty": (dirty, none), "unreadable": (boom, none),
               "flags-unreadable": (dirty, unreadable), "flagged": (dirty, lambda rel: "present")}
    cases = [("clean", "dirty", 1), ("clean", "clean", 0), ("clean", "unreadable", 2),
             ("clean", "flags-unreadable", 2), ("clean", "flagged", 0), ("dirty", "unreadable", 2)]
    for first, second, expected in cases:
        for kinds in ((first, second), (second, first)):
            paths = ["src/first.py", "src/second.py"]
            by_path = dict(zip(paths, kinds))
            seen = []

            def mixed(argv):
                seen.append(argv[-1])
                return records[by_path[argv[-1]]][0](argv)

            def mixed_flags(rel):
                return records[by_path[rel]][1](rel)

            actual = f.holds(SHA, paths, mixed, mixed_flags)
            assert actual == expected, "mixed records %s: expected %s, got %s" % (kinds, expected, actual)
            assert seen == paths, "holds skipped a review record: %s" % seen

    # the real flag reader, on a moved root: a flag counts only on the bytes it was made on
    import code_review_status as CRS
    old_root = CRS.ROOT
    with tempfile.TemporaryDirectory() as tmp:
        try:
            CRS.ROOT = tmp
            os.makedirs(os.path.join(tmp, "src"))
            fp = os.path.join(tmp, "src", "a.cs")
            with open(fp, "w") as fh:
                fh.write("one")
            assert f.flagged_on_bytes(fp) is False, "no flag shard: not flagged"
            os.makedirs(CRS.flag_dir())
            with open(os.path.join(CRS.flag_dir(), "BENCH.jsonl"), "w") as fh:
                fh.write(json.dumps({"event": "flag", "path": "src/a.cs", "why": "w", "ts": "t", "seat": "BENCH",
                                     "sha256": CRS.file_hash("src/a.cs")}) + "\n")
            assert f.flagged_on_bytes(fp) is True, "a flag on the present bytes"
            with open(fp, "w") as fh:
                fh.write("two")
            assert f.flagged_on_bytes(fp) is False, "a flag on older bytes is no record of the present bytes"
            # a file FLAGGED before a later fix changed it: nobody reviews it again (code_review.md: "If you are the
            # reader of a FLAGGED file, stop"), so its reader ticket holds; the weekly examination reads it (seen
            # 2026-11-27: list_dispatch.py, flagged 2026-11-25, changed by 3318e30be0, kept its reader ticket red)
            assert f.flag_kind(fp) == "older", "a flag on older bytes is still a flag (%s)" % f.flag_kind(fp)
            assert f.holds(SHA, [fp], dirty) == 0, "a file flagged before the fix holds: nobody reviews it again"
            os.remove(os.path.join(CRS.flag_dir(), "BENCH.jsonl"))
            assert f.flag_kind(fp) is None and f.holds(SHA, [fp], dirty) == 1, "no flag and DIRTY: does not hold"
        finally:
            CRS.ROOT = old_root


def t_the_rule_is_in_every_brief():
    import fixer_rule
    import detached_helper as DH
    assert "python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>..." in DH.FOOTER, (
        "the detached footer lacks the fresh reader command")
    assert fixer_rule.READER_RULE in DH.FOOTER, "the footer every brief gets lacks the reader rule"


def mutation_checks():
    """Retain the scan's plausible faults; each must fail its promise assertion, never crash."""
    import contextlib
    import inspect
    import io
    from unittest.mock import patch

    plants = [
        ("holds", "for p in paths:", "for p in paths[:1]:", t_the_check_holds_on_a_review_record),
        ("brief_block", "and do NOT read the findings, notes\nor tickets that led to it: ", ": ",
         t_the_lane_offers_the_reader_ticket),
    ]
    failed = 0
    for name, before, after, check in plants:
        original = getattr(FR(), name)
        source = inspect.getsource(original)
        assert source.count(before) == 1, "mutation anchor changed: " + name
        namespace = dict(vars(FR()))
        exec(compile(source.replace(before, after), "<fresh-reader mutant: " + name + ">", "exec"), namespace)
        with contextlib.redirect_stdout(io.StringIO()):
            check()  # A broken control is an instrument failure, not a caught mutant.
        mutant = types.FunctionType(namespace[name].__code__, vars(FR()), name, original.__defaults__)
        with patch.object(FR(), name, mutant):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    check()
            except AssertionError as error:
                print("CAUGHT", name, str(error))
            else:
                print("SURVIVED", name)
                failed += 1
    return 1 if failed else 0


def t_a_read_with_wait_waits_for_a_reader_and_then_reads():
    """The danger: a fix lands with no fresh read. On 2026-12-11 10:40 PM and 2026-12-12 8:19, 11:24 and 11:46 PM PST
    the read ended COULD NOT LOOK because Archmagi's load stood over its launch line for those seconds; each time a
    window had to remember to run it again."""
    f = FR()
    calls, naps = [], []

    def fake(root, sha, paths, hand=None):
        calls.append(sha)
        if len(calls) < 3:
            raise f.beside.CouldNotLook("Archmagi: 1.51 per CPU is at or over the machine's line")
        return 0

    real = f.read_published, f.time.sleep
    f.read_published, f.time.sleep = fake, naps.append
    try:
        rc = f.main(["read", "--fix", SHA, "--wait", PATH])
        assert rc == 0 and len(calls) == 3 and naps == [f.WAIT_S, f.WAIT_S], (rc, calls, naps)
        del calls[:], naps[:]
        rc = f.main(["read", "--fix", SHA, PATH])
        assert rc == 2 and len(calls) == 1 and not naps, "without --wait one try, exit 2: %s" % ((rc, calls, naps),)
    finally:
        f.read_published, f.time.sleep = real


def t_a_read_with_wait_never_retries_a_packet_over_the_cap():
    """The danger: a --wait read whose packet is over the reader's input cap retries every WAIT_S for ever, because
    waiting never shrinks a packet. On 2026-12-13 the read of 297f228386 (34 files, 1031321 characters) looped 55
    minutes beside a live visit and read nothing. The refusal ends the read at once (exit 2) and says to split it."""
    import contextlib
    import io
    from unittest.mock import patch

    f = FR()
    calls, naps = [], []

    def fake(root, sha, paths, hand=None):
        calls.append(sha)
        if len(calls) > 1:
            raise AssertionError("retried an over-cap packet")
        with patch.object(f.beside, "PACKET_MAX_CHARS", 50):
            return f.beside.fit_packet({"requested": list(paths), "inputs": {paths[0]: []},
                                        "files": {paths[0]: "x" * 200}})

    real = f.read_published, f.time.sleep
    f.read_published, f.time.sleep = fake, naps.append
    buf = io.StringIO()
    try:
        with contextlib.redirect_stderr(buf):
            rc = f.main(["read", "--fix", SHA, "--wait", PATH])
        err = buf.getvalue()
        assert rc == 2 and len(calls) == 1 and not naps, "an over-cap packet is one try, exit 2: %s" % ((rc, calls, naps),)
        assert "read the files in smaller sets" in err, "missing split guidance on stderr: %r" % err
        assert issubclass(f.beside.PacketTooLarge, f.beside.CouldNotLook), "callers that catch CouldNotLook still catch it"
    finally:
        f.read_published, f.time.sleep = real


def t_a_read_with_wait_never_retries_an_unstamped_repair():
    """The danger: a reader that commits its repair by hand (git commit, then ./publish of that commit) lands it with no
    Made-in-session trailer, the read can never prove the repair is the reader's, and a --wait read retried that
    refusal every WAIT_S for ever: the read of ba83940a60 looped 55 minutes on 2026-12-13 (reader repair 4494a1cfe9).
    The refusal ends the read at once (exit 2) and names the unstamped repair."""
    import contextlib
    import io

    f = FR()
    calls, naps = [], []

    def fake(root, sha, paths, hand=None):
        calls.append(sha)
        if len(calls) > 1:
            raise AssertionError("retried an unstamped repair")
        raise f.beside.UnstampedRepair("the published repair 4494a1cfe9 carries no Made-in-session trailer")

    real = f.read_published, f.time.sleep
    f.read_published, f.time.sleep = fake, naps.append
    buf = io.StringIO()
    try:
        with contextlib.redirect_stderr(buf):
            rc = f.main(["read", "--fix", SHA, "--wait", PATH])
        err = buf.getvalue()
        assert rc == 2 and len(calls) == 1 and not naps, "an unstamped repair is one try, exit 2: %s" % ((rc, calls, naps),)
        assert "4494a1cfe9" in err, "the refusal names the unstamped repair: %r" % err
        assert issubclass(f.beside.UnstampedRepair, f.beside.CouldNotLook), "callers that catch CouldNotLook still catch it"
    finally:
        f.read_published, f.time.sleep = real


def t_a_read_with_wait_never_retries_a_stopped_mod():
    """The danger: a --wait read of a mod that his hold or a `pipe off` stops retries every WAIT_S until the stop is
    lifted, which can be days; the wait is for a reader with no room, and no wait lifts a stop. On 2026-12-15 the read
    of bf5460f8f6 (LeaningScrub OFF by pipe) looped 55 minutes and read nothing. check_stops refuses with Stopped, and
    the refusal ends the read at once (exit 2) and names the stop."""
    import contextlib
    import io
    from unittest.mock import patch

    f = FR()
    import control
    import mod_owner_hold

    class Conn:
        def close(self):
            pass

    hold = {"control": True}
    with patch.object(control, "read", lambda: Conn()), patch.object(control, "gate_order", lambda *a, **k: None), \
            patch.object(control, "order_gap", lambda *a, **k: ""), \
            patch.object(mod_owner_hold, "held", lambda mod: hold), \
            patch.object(mod_owner_hold, "status", lambda h: "LeaningScrub: OFF by pipe (act ct_001027)"):
        try:
            f.beside.check_stops(["src/RimMandrake/LeaningScrub/saved_family_look.py"])
            raise AssertionError("a stopped mod was not refused")
        except f.beside.CouldNotLook as error:
            stop = error
    assert isinstance(stop, f.beside.Stopped), "the stop refuses as Stopped, not a bare CouldNotLook: %r" % stop
    calls, naps = [], []

    def fake(root, sha, paths, hand=None):
        calls.append(sha)
        if len(calls) > 1:
            raise AssertionError("retried a stopped mod")
        raise stop

    real = f.read_published, f.time.sleep
    f.read_published, f.time.sleep = fake, naps.append
    buf = io.StringIO()
    try:
        with contextlib.redirect_stderr(buf):
            rc = f.main(["read", "--fix", SHA, "--wait", PATH])
        err = buf.getvalue()
        assert rc == 2 and len(calls) == 1 and not naps, "a stopped mod is one try, exit 2: %s" % ((rc, calls, naps),)
        assert "OFF by pipe" in err, "the refusal names the stop: %r" % err
    finally:
        f.read_published, f.time.sleep = real


def t_a_read_with_wait_never_retries_a_mod_off_the_advancing_list():
    """The danger: the same endless wait on the one-mod rule. On 2026-12-25 the read of f04cc095085a (Stillsand, not on the
    advancing list) looped 55 minutes, every try refused by the same rule. A reader with no room beside it is still waited for."""
    f = FR()
    rule = "NOT ADVANCING: Stillsand is not on the advancing list"
    non_retried = (f.beside.Stopped, f.beside.PacketTooLarge, f.beside.UnstampedRepair)
    every = f.no_reader(["Codex: " + rule, "Gemini: " + rule, "Claude: " + rule])
    assert isinstance(every, f.beside.Stopped) and rule in str(every), "all three refused by the rule is a stop: %r" % every
    for causes in (
        ["Codex: no room above its line", "Gemini: " + rule, "Claude: " + rule],
        ["Codex: " + rule, "Gemini: no room above its line", "Claude: " + rule],
        [],
    ):
        err = f.no_reader(causes)
        assert isinstance(err, f.beside.CouldNotLook) and not isinstance(err, non_retried), (
            "must remain a retriable CouldNotLook for %r: %r" % (causes, err)
        )


def main():
    failed = 0
    tests = [t_existing_reader_checks_still_work, t_the_lane_offers_the_reader_ticket,
             t_the_check_holds_on_a_review_record, t_the_rule_is_in_every_brief,
             t_a_read_with_wait_waits_for_a_reader_and_then_reads,
             t_a_read_with_wait_never_retries_a_packet_over_the_cap,
             t_a_read_with_wait_never_retries_an_unstamped_repair, t_a_read_with_wait_never_retries_a_stopped_mod,
             t_a_read_with_wait_never_retries_a_mod_off_the_advancing_list]
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:400]))
    print("FAILED %d of %d" % (failed, len(tests)) if failed else "ALL PASS (%d)" % len(tests))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(mutation_checks() if "--mutants" in sys.argv else main())
