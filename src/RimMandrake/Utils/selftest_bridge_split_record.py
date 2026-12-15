#!/usr/bin/env python3
"""Selftest: the bridge split record (rimbridge_client.write_split_row), one test per promise of
design/specs/2026-12-14-bridge-split-record/boundary.md.

Offline: the client's call counters are filled by hand (_note_call); every row goes to a temp file that
RIMBRIDGE_SPLIT_LOG names, except in the test that checks the default path, which points rm_str and rm_win at a temp file.
SELFTEST_BRIDGE_SPLIT_UTILS points the import at another Utils copy (the fail-before run)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UT = os.environ.get("SELFTEST_BRIDGE_SPLIT_UTILS") or HERE
sys.path.insert(0, UT)
os.environ["RM_BRIDGE_SPLIT"] = "0"          # silence the printed report; the record must not depend on it
import rimbridge_client as RB  # noqa: E402

FAILS = []


def check(name, ok, why=""):
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, why))
    if not ok:
        FAILS.append(name)


class Env(object):
    """A temp folder, RIMBRIDGE_SPLIT_LOG set to a file in it, empty counters; all put back at the end."""

    def __init__(self, var="log"):
        self.var = var

    def __enter__(self):
        self.d = tempfile.mkdtemp(prefix="split_record_")
        self.log = os.path.join(self.d, "bridge_split.jsonl")
        self.old = os.environ.get("RIMBRIDGE_SPLIT_LOG")
        if self.var == "log":
            os.environ["RIMBRIDGE_SPLIT_LOG"] = self.log
        elif self.var == "":
            os.environ["RIMBRIDGE_SPLIT_LOG"] = ""
        else:
            os.environ.pop("RIMBRIDGE_SPLIT_LOG", None)
        RB._TOOL_STATS.clear()
        return self

    def rows(self):
        return [json.loads(x) for x in open(self.log, encoding="utf-8")] if os.path.exists(self.log) else []

    def __exit__(self, *a):
        RB._TOOL_STATS.clear()
        if self.old is None:
            os.environ.pop("RIMBRIDGE_SPLIT_LOG", None)
        else:
            os.environ["RIMBRIDGE_SPLIT_LOG"] = self.old
        shutil.rmtree(self.d, ignore_errors=True)


def calls():
    RB._note_call("jawa/safe_advance", {}, 4000, False)
    RB._note_call("jawa/map_info", {}, 500, True)
    RB._note_call("jawa/build_batch", {}, 1500, False)
    RB._note_call("rimworld/load_game_ready", {}, 2000, False)


def t_a_process_with_no_call_writes_no_row():
    with Env() as e:
        RB.write_split_row()
        check("a-process-with-no-call-writes-no-row", not os.path.exists(e.log), str(os.listdir(e.d)))


def t_each_process_that_called_writes_one_row_of_its_split():
    with Env() as e:
        # Exercise registration and the silenced exit handler through normal shutdown.
        child = subprocess.run([sys.executable, "-c", "from selftest_bridge_split_record import calls; calls()"],
                               cwd=HERE, check=True, stderr=subprocess.PIPE)
        rows = e.rows()
        r = rows[0] if rows else {}
        ok = (len(rows) == 1 and not child.stderr and r.get("load") == 2.0 and r.get("ticks") == 4.0 and r.get("reads") == 0.5
              and r.get("other") == 1.5 and r.get("calls") == 4
              and abs(r.get("outside", -1) - max(0.0, r.get("wall", 0) - 8.0)) < 0.01
              and r.get("script") and "argv" in r and "t" in r and r.get("top", [[None]])[0][0] == "jawa/safe_advance")
        check("each-process-that-called-writes-one-row-of-its-split", ok, str(child.stderr or rows)[:300])


def t_the_log_is_bounded_by_one_rotation():
    with Env() as e:
        calls()
        with open(e.log, "w", encoding="utf-8") as f:
            f.write("x" * 64 + "\n")
        old = RB.SPLIT_MAX_BYTES
        RB.SPLIT_MAX_BYTES = 10
        try:
            RB.write_split_row()
        finally:
            RB.SPLIT_MAX_BYTES = old
        ok = os.path.exists(e.log + ".1") and len(e.rows()) == 1
        check("the-log-is-bounded-by-one-rotation", ok, str(os.listdir(e.d)))


def t_a_row_that_cannot_be_written_never_raises():
    with Env() as e:
        calls()
        os.environ["RIMBRIDGE_SPLIT_LOG"] = os.path.join(e.d, "no_such_dir", "x.jsonl")
        try:
            RB.write_split_row()
            ok, why = True, ""
        except Exception as ex:  # noqa: BLE001
            ok, why = False, "%s: %s" % (type(ex).__name__, ex)
        check("a-row-that-cannot-be-written-never-raises", ok, why)


def _default_path_written(var):
    """Write one row with RIMBRIDGE_SPLIT_LOG in state `var` ("" or unset) and rm_str/rm_win aimed at a temp file.
    -> was that default file written?"""
    with Env(var) as e:
        calls()
        default = os.path.join(e.d, "default.jsonl")
        real = RB.rm_str, RB.rm_win
        RB.rm_str = RB.rm_win = lambda *a: default
        try:
            RB.write_split_row()
        finally:
            RB.rm_str, RB.rm_win = real
        return os.path.exists(default)


def t_an_empty_variable_turns_the_record_off():
    check("an-empty-variable-turns-the-record-off", not _default_path_written(""))


def t_a_selftest_writes_to_the_default_record_never():
    argv0 = sys.argv[0]
    try:
        sys.argv[0] = "selftest_x.py"
        kept_out = not _default_path_written(None)
        sys.argv[0] = "scene_world.py"      # stays green: a live script with no variable writes the default record
        written = _default_path_written(None)
    finally:
        sys.argv[0] = argv0
    check("a-selftest-writes-to-the-default-record-never", kept_out and written,
          "selftest kept out %s, live script written %s" % (kept_out, written))


def main():
    for t in (t_a_process_with_no_call_writes_no_row, t_each_process_that_called_writes_one_row_of_its_split,
              t_the_log_is_bounded_by_one_rotation, t_a_row_that_cannot_be_written_never_raises,
              t_an_empty_variable_turns_the_record_off, t_a_selftest_writes_to_the_default_record_never):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a test that cannot run is a FAIL
            check("%s could not run" % t.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("selftest_bridge_split_record: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
