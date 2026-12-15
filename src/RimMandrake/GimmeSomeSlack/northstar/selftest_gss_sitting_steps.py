#!/usr/bin/env python3
"""The sitting stepper's commands for the proof_all_<block> keeper saves (northstar/sitting_steps.py, proof_all.py --rows-of).

Promises:
  test_block_verdict_reads_only_that_blocks_rows: a scene's verdict over ONE block reads the scene's entries that the block
      makes and no others: all PASS -> PASS; one FAIL -> FAIL; an entry the block makes that the run did not write ->
      UNMEASURED (never PASS); a scene with no entry in the block -> UNMEASURED; a row of another block never counts.
  test_every_command_names_one_block_and_one_scene_it_reads: each command of version/sitting_steps.json is the proof_all
      command with --only <the block of its save> and --rows-of <its scene>, and the scene has an entry in that block.
  test_the_file_is_what_the_code_makes: version/sitting_steps.json equals sitting_steps.build().
  test_proof_all_takes_rows_of: proof_all.py has the --rows-of flag that the commands pass.
Planted: a FAIL in another block must not turn the scene red; a missing row must not read PASS.
Exit 0 green, 1 red.
"""
import json
import os
import sys
import traceback
from unittest.mock import patch, Mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils"))
import sitting_steps as SS  # noqa: E402
import validation as V  # noqa: E402


def check(cond, what):
    if not cond:
        raise AssertionError(what)


DECL = {"core": ["A1", "A2", "P*"], "aerial": ["B1"]}
WANT = ["A1", "A2", "B1", "P*", "O1_offline"]


def verdict(rows, block="core", sid="sc_planted"):
    return SS.block_verdict(sid, block, rows, DECL, WANT, V.scene_verdict)


def r(i, st, b="core"):
    return {"id": i, "status": st, "block": b}


def t_test_block_verdict_reads_only_that_blocks_rows():
    check(verdict([r("A1", "PASS"), r("A2", "PASS"), r("P7", "PASS")])[0] == "PASS", "all of the block's rows PASS reads PASS")
    check(verdict([r("A1", "PASS"), r("A2", "FAIL"), r("P7", "PASS")])[0] == "FAIL", "one FAIL reads FAIL")
    st, d = verdict([r("A1", "PASS"), r("P7", "PASS")])
    check(st == "UNMEASURED" and d["rows"]["A2"] == ["MISSING"], "a declared row the run did not write reads UNMEASURED: %s %s" % (st, d))
    # planted: a FAIL of another block's row, and the offline row, never count against this block
    st, _d = verdict([r("A1", "PASS"), r("A2", "PASS"), r("P7", "PASS"), r("B1", "FAIL", "aerial"), r("O1_offline", "FAIL", None)])
    check(st == "PASS", "a FAIL in another block (or an offline row) must not change this block's reading: %s" % st)
    st, _d = verdict([r("A1", "PASS"), r("A1", "FAIL", "aerial"), r("A2", "PASS"), r("P7", "PASS")])
    check(st == "PASS", "the same row id written by another block must not be read here: %s" % st)
    st, d = verdict([r("B1", "PASS", "aerial")], block="style")
    check(st == "UNMEASURED" and "comes from block style" in d["why"], "a scene with no entry in the block is UNMEASURED: %s" % d)
    # the observed rows of a full run name a row the declared list lacks (DECLARED_ROWS drifts): it counts for its block
    seen = [{"id": "X9", "block": "core"}]
    check(SS.wanted_in_block(["X9", "B1"], "core", DECL, seen) == ["X9"], "an observed row with the block tag is the block's")


def commands():
    path = SS.OUT
    check(os.path.exists(path), "version/sitting_steps.json exists: REPAIR: python3 %s write" % os.path.join("src/RimMandrake/GimmeSomeSlack/northstar", "sitting_steps.py"))
    return json.load(open(path, encoding="utf-8"))["parts"]


def t_test_every_command_names_one_block_and_one_scene_it_reads():
    import proof_all
    parts = commands()
    check(parts, "the file holds parts")
    for part, by in parts.items():
        if part in SS.GRAVSHIP_PARTS:
            mode = SS.GRAVSHIP_PARTS[part][0]
            check(set(by.values()) == {SS.GRAVSHIP_DRIVER % mode}, "%s: its checks run gravship_scene.py %s: %s" % (part, mode, by))
            continue
        block = part[len("proof_all_"):]
        check(block in SS.KEEPER_BLOCKS and block in proof_all.BLOCKS, "%s names a block with a keeper save" % part)
        for sid, cmd in by.items():
            check(cmd == SS.COMMAND % (block, sid), "%s %s: the command is the one command: %s" % (part, sid, cmd))
            check(SS.wanted_in_block(V.scene_rows_for(sid), block, proof_all.DECLARED_ROWS, SS.observed_rows()),
                  "%s: scene %s has no row in block %s" % (part, sid, block))


def t_test_the_file_is_what_the_code_makes():
    want = json.dumps(SS.build(), indent=1) + "\n"
    check(open(SS.OUT, encoding="utf-8").read() == want, "sitting_steps.json is stale: REPAIR: python3 src/RimMandrake/GimmeSomeSlack/northstar/sitting_steps.py write")


def t_test_proof_all_takes_rows_of():
    import proof_all
    import contextlib
    import io
    sid = "sc_conduit_invisible"
    argv = commands()["proof_all_core"][sid].split()[3:]
    for status, expected in (("PASS", 0), ("FAIL", 1), ("UNMEASURED", 2)):
        fake = Mock()
        fake.res = {"rows": [r("A1", status)], "blocks": {}}
        buf = io.StringIO()
        with patch.object(proof_all, "Proof", return_value=fake), patch.object(proof_all, "summary"), \
                patch.object(proof_all, "install_no_shots"), patch.object(V, "SHARED", False), \
                patch.object(V, "scene_rows_for", return_value=["A1"]), contextlib.redirect_stdout(buf):
            rc = proof_all.main(argv)
        lines = [line.split()[:3] for line in buf.getvalue().splitlines() if line.startswith("ROWS_OF ")]
        check(rc == expected and lines == [["ROWS_OF", sid, status]], "CLI verdict: %s %s" % (rc, lines))
    res = {"rows": [r("M1_conduit_transparent", "PASS")], "aborted": "planted"}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = proof_all.rows_of_report("sc_conduit_invisible", "core", res)
    check(rc == 2 and "ROWS_OF sc_conduit_invisible UNMEASURED" in buf.getvalue(),
          "an aborted run reads UNMEASURED, never PASS: %s %s" % (rc, buf.getvalue()))


def t_test_missing_receipt_row():
    with patch.object(SS, "observed_rows", return_value=[r("X9", "PASS")]):
        status, detail = SS.block_verdict("sc_planted", "core", [r("A1", "PASS")], DECL, ["A1", "X9"], V.scene_verdict)
        check(status == "UNMEASURED" and detail["rows"]["X9"] == ["MISSING"], "receipt row omitted: %s" % detail)


def t_test_interrupted_block():
    import contextlib
    import io
    import proof_all
    for status, expected in (("PASS", 2), ("FAIL", 1)):
        res = {"rows": [r("A1", status)], "blocks": {"core": {"raised": "late exception"}}}
        buf = io.StringIO()
        with patch.object(V, "scene_rows_for", return_value=["A1"]), contextlib.redirect_stdout(buf):
            rc = proof_all.rows_of_report("sc_planted", "core", res)
        check(rc == expected and "late exception" in buf.getvalue(), "interrupted block: %s" % buf.getvalue())


def t_test_rows_of_goes_on_past_a_log_error_that_is_not_startup():
    """P2_tier_running_startup_log_clean reads the whole Player.log of the session, so one mod error logged once while a keeper save
    loaded (found 2026-12-14: an NRE in PublishSwitchMasks during Map.FinalizeInit) aborted every later block run: all rows MISSING.
    With --rows-of the run goes on past that row, and the ROWS_OF line carries it; every other red preflight row still aborts."""
    import proof_all
    pre = [{"id": "P1_fresh_map", "status": "PASS", "block": "preflight"},
           {"id": "P2_tier_running_startup_log_clean", "status": "FAIL", "block": "preflight"}]
    check(proof_all.preflight_aborts(pre, rows_of=None), "a full run still stops on a red P2")
    check(not proof_all.preflight_aborts(pre, rows_of="sc_walls"), "--rows-of goes on past a red P2 alone")
    pre[0]["status"] = "FAIL"
    check(proof_all.preflight_aborts(pre, rows_of="sc_walls"), "--rows-of still stops on any other red preflight row")
    check(proof_all.preflight_aborts([{"id": "P3_x", "status": "UNMEASURED", "block": "preflight"}], rows_of="sc_walls"),
          "an UNMEASURED preflight row still stops it")


def t_test_the_rows_of_line_never_carries_a_status_word_of_another_row():
    """The stepper reads the ROWS_OF line by its status words: a note about the red preflight row must not hold one."""
    import io
    import contextlib
    import proof_all
    rows = [{"id": "SC_cord_end_one_kind", "status": "PASS", "block": "scenes"},
            {"id": "P2_tier_running_startup_log_clean", "status": "FAIL", "block": "preflight",
             "detail": {"startupErrorsNamingMod": ["ERROR [GimmeSomeSlack] switch stubs: NRE"]}}]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = proof_all.rows_of_report("sc_walls", "scenes", {"rows": rows})
    line = [x for x in buf.getvalue().splitlines() if x.startswith("ROWS_OF")][0]
    check("FAIL" not in line and "switch stubs" in line, "the line names the red log row without a status word: %s" % line)
    check(rc == 0 or "UNMEASURED" in line, "the scene reads from its own rows: %s %s" % (rc, line))


def main():
    tests = [t_test_missing_receipt_row, t_test_interrupted_block, t_test_block_verdict_reads_only_that_blocks_rows, t_test_every_command_names_one_block_and_one_scene_it_reads,
             t_test_the_file_is_what_the_code_makes, t_test_proof_all_takes_rows_of,
             t_test_rows_of_goes_on_past_a_log_error_that_is_not_startup,
             t_test_the_rows_of_line_never_carries_a_status_word_of_another_row]
    bad = 0
    for t in tests:
        try:
            t()
            print("PASS %s" % t.__name__)
        except Exception:  # noqa: BLE001
            bad += 1
            print("FAIL %s\n%s" % (t.__name__, traceback.format_exc()))
    print("%s: %d/%d" % ("GREEN" if not bad else "RED", len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
