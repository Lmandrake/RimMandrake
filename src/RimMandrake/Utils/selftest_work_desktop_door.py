#!/usr/bin/env python3
"""selftest_work_desktop_door.py - offline tests for src/RimMandrake/Utils/work_desktop_door.sh.

Exercises ping, say, hear, tell, snapshot, bad inputs, size bounds, lock failures (no silent unlocked
writes, no leaked temp files, exit 2), leading-zero filenames, and hear's LAST consistency under a
concurrent tell. Uses a portable Python fcntl.flock shim when the host lacks util-linux flock (macOS).
"""
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DOOR = HERE / "work_desktop_door.sh"
RIMFLOW = REPO / "src" / "RimMandrake" / "rimflow"
sys.path.insert(0, str(RIMFLOW))

FAILS = []


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def write_exec(path, body):
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def make_flock_shim(bin_dir):
    """Portable flock <fd> shim using Python fcntl.flock for hosts without util-linux flock."""
    py = sys.executable
    write_exec(
        bin_dir / "flock",
        f"""#!{py}
import fcntl, sys
args = [a for a in sys.argv[1:] if not a.startswith("-")]
if len(args) != 1 or not args[0].isdigit():
    sys.stderr.write("flock shim: expected numeric fd\\n")
    sys.exit(2)
fcntl.flock(int(args[0]), fcntl.LOCK_EX)
""",
    )


def run_door(args, env, stdin_data=None):
    return subprocess.run(
        ["bash", str(DOOR), *args],
        input=stdin_data,
        capture_output=True,
        env=env,
        timeout=30,
    )


def base_env(root, log, db, extra_bin=None):
    env = dict(os.environ)
    env["RM_WORK_DESKTOP_DOOR_DIR"] = str(root)
    env["RM_CONDUCTOR_LOG"] = str(log)
    env["RM_CONTROL_DB"] = str(db)
    env.pop("RM_UNDER_SELFTEST", None)
    if extra_bin is not None:
        env["PATH"] = str(extra_bin) + os.pathsep + env.get("PATH", "")
    return env


def t_verbs_and_bounds(tmp):
    import control as C
    import control_settings as CS

    root = tmp / "door_basic"
    log = tmp / "conductor_log.md"
    db = tmp / "control.db"
    C.init(str(db))
    CS.seed_fixture_store(str(db), seed_owner_holds=True)

    shim = tmp / "bin_ok"
    shim.mkdir()
    if shutil.which("flock") is None:
        make_flock_shim(shim)
    env = base_env(root, log, db, shim)

    r = run_door(["ping"], env)
    out = r.stdout.decode("utf-8", "replace").strip()
    check(r.returncode == 0 and out.startswith("DOOR OK ") and "to_conductor 0 from_conductor 0" in out,
          "ping reports DOOR OK and zero message counts", (r.returncode, out, r.stderr.decode()))

    r = run_door(["say"], env, b"Hello Conductor\nSecond line\n")
    out = r.stdout.decode("utf-8", "replace").strip()
    check(r.returncode == 0 and out == "RECEIVED 1", "say stores message 1", (r.returncode, out, r.stderr.decode()))
    check((root / "to_conductor" / "1.md").read_text(encoding="utf-8") == "Hello Conductor\nSecond line\n",
          "say writes exact message bytes")
    log_text = log.read_text(encoding="utf-8")
    check("NEEDS CONDUCTOR (work desktop door): message 1 from the Work Desktop: Hello Conductor" in log_text,
          "say appends NEEDS CONDUCTOR line with first non-blank line", log_text)

    r = run_door(["say"], env, b"")
    check(r.returncode == 64 and not list((root / "to_conductor").glob(".in.*")),
          "empty say exits 64 and leaks no temp file", (r.returncode, r.stderr.decode()))

    r = run_door(["say"], env, b"x" * 262145)
    check(r.returncode == 64 and not (root / "to_conductor" / "2.md").exists()
          and not list((root / "to_conductor").glob(".in.*")),
          "oversize say (>262144 bytes) exits 64, stores nothing, leaks no temp file", r.returncode)

    r = run_door(["say"], env, b"y" * 262144)
    check(r.returncode == 0 and r.stdout.decode().strip() == "RECEIVED 2",
          "exact 262144-byte say succeeds", (r.returncode, r.stdout.decode()))

    r = run_door(["tell"], env, b"Reply one\n")
    check(r.returncode == 0 and r.stdout.decode().strip() == "QUEUED 1 for the Work Desktop",
          "tell queues message 1", (r.returncode, r.stdout.decode()))

    r = run_door(["hear", "0"], env)
    out = r.stdout.decode("utf-8", "replace")
    check(r.returncode == 0 and "=== MESSAGE 1 FROM THE CONDUCTOR" in out and "Reply one" in out
          and out.strip().splitlines()[-1] == "LAST 1",
          "hear 0 prints message 1 and LAST 1", out)

    r = run_door(["hear", "1"], env)
    out = r.stdout.decode("utf-8", "replace").strip()
    check(r.returncode == 0 and out == "LAST 1", "hear 1 prints only LAST 1 when caught up", out)

    r = run_door(["hear", "notanumber"], env)
    check(r.returncode == 64, "invalid cursor exits 64", r.returncode)

    r = run_door(["bogus"], env)
    check(r.returncode == 64, "unknown verb exits 64", r.returncode)

    r = run_door(["snapshot"], env)
    snap = json.loads(r.stdout.decode("utf-8")) if r.returncode == 0 else None
    check(r.returncode == 0 and isinstance(snap, dict) and "rev" in snap and "settings" in snap,
          "snapshot outputs valid JSON with rev and settings", r.returncode)

    bad_db = tmp / "bad.db"
    bad_db.write_text("not sqlite", encoding="utf-8")
    r = run_door(["snapshot"], base_env(root, log, bad_db, shim))
    check(r.returncode == 2, "snapshot on corrupt control DB exits 2", r.returncode)


def t_hear_compares_large_cursor_without_wrapping(tmp):
    root = tmp / "door_large_cursor"
    out = root / "from_conductor"
    out.mkdir(parents=True)
    (out / "1.md").write_text("old message\n", encoding="utf-8")
    env = base_env(root, tmp / "large_cursor.log", tmp / "missing.db")

    r = run_door(["hear", "18446744073709551616"], env)
    check(r.returncode == 0 and r.stdout == b"LAST 1\n",
          "hear leaves old messages below a large decimal cursor", (r.returncode, r.stdout, r.stderr))


def t_unreadable_message_does_not_advance_cursor(tmp):
    root = tmp / "door_unreadable_message"
    # A directory at the message path makes cat fail even when the test runs as root.
    (root / "from_conductor" / "1.md").mkdir(parents=True)
    env = base_env(root, tmp / "unreadable_message.log", tmp / "missing.db")

    r = run_door(["hear", "0"], env)
    check(r.returncode == 2 and b"LAST " not in r.stdout and b"COULD NOT LOOK" in r.stderr,
          "hear exits 2 without LAST when a message cannot be read", (r.returncode, r.stdout, r.stderr))
    # End a regressed follow promptly if it continues into its polling sleep.
    r = subprocess.Popen(["bash", str(DOOR), "follow", "0"], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, env=env, start_new_session=True)
    try:
        stdout, stderr = r.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        os.killpg(r.pid, signal.SIGKILL)
        stdout, stderr = r.communicate()
    check(r.returncode == 2 and b"=== END 1 ===" not in stdout and b"COULD NOT LOOK" in stderr,
          "follow exits 2 when a message cannot be read", (r.returncode, stdout, stderr))


def t_gemini_holds_lists_the_lanes_archmagi_jobs(tmp):
    root = tmp / "door_holds"
    env = base_env(root, tmp / "conductor_log_holds.md", tmp / "unused.db")
    # gemini-holds: the tickets of the Archmagi lane's Gemini jobs now, never a Work Desktop job's (2026-12-07: one
    # ticket ran on both machines); a lane state that cannot be read says COULD NOT LOOK with exit 2
    lane_dir = tmp / "list_dispatch"
    lane_dir.mkdir()
    (lane_dir / "state.json").write_text(json.dumps({"codex_lane": {"items": {
        "A": {"state": "sent", "kind": "gemini"}, "B": {"state": "sent", "kind": "gemini", "host": "Work Desktop"},
        "C": {"state": "whole_returned", "kind": "gemini"}}}}), encoding="utf-8")
    env_h = dict(env, RM_LIST_DISPATCH_DIR=str(lane_dir))
    r = run_door(["gemini-holds"], env_h)
    doc = json.loads(r.stdout.decode("utf-8")) if r.returncode == 0 else None
    check(r.returncode == 0 and isinstance(doc, dict) and doc.get("holds") == ["A"] and doc.get("schema") == 1,
          "gemini-holds lists the lane's Gemini jobs on Archmagi only", (r.returncode, r.stdout, r.stderr))
    (lane_dir / "state.json").write_text("{not json", encoding="utf-8")
    r = run_door(["gemini-holds"], env_h)
    check(r.returncode == 2 and b"COULD NOT LOOK" in r.stderr, "gemini-holds on unreadable lane state exits 2",
          (r.returncode, r.stderr))


def t_lock_failures_refuse_and_clean_up(tmp):
    root = tmp / "door_lockfail"
    log = tmp / "conductor_lockfail.md"
    db = tmp / "missing.db"

    bad_bin = tmp / "bin_fail_flock"
    bad_bin.mkdir()
    write_exec(bad_bin / "flock", "#!/bin/sh\necho 'simulated flock failure' >&2\nexit 1\n")
    env = base_env(root, log, db, bad_bin)

    r = run_door(["say"], env, b"should not land unlocked\n")
    leftovers = list((root / "to_conductor").glob(".in.*"))
    check(r.returncode == 2 and not (root / "to_conductor" / "1.md").exists() and not leftovers
          and "COULD NOT LOOK" in r.stderr.decode("utf-8", "replace"),
          "flock failure exits 2, refuses unlocked write, and removes temp file",
          (r.returncode, leftovers, r.stderr.decode("utf-8", "replace")))

    r = run_door(["tell"], env, b"should not land unlocked either\n")
    leftovers = list((root / "from_conductor").glob(".in.*"))
    check(r.returncode == 2 and not (root / "from_conductor" / "1.md").exists() and not leftovers,
          "tell flock failure exits 2 and removes temp file", (r.returncode, leftovers))

    # Lock file open failure (e.g. .lock is a directory): must exit 2 and clean up temp file
    root2 = tmp / "door_lockdir"
    (root2 / "to_conductor" / ".lock").mkdir(parents=True)
    ok_bin = tmp / "bin_ok2"
    ok_bin.mkdir()
    if shutil.which("flock") is None:
        make_flock_shim(ok_bin)
    env2 = base_env(root2, log, db, ok_bin)
    r = run_door(["say"], env2, b"lock open fails\n")
    leftovers2 = list((root2 / "to_conductor").glob(".in.*"))
    check(r.returncode == 2 and not (root2 / "to_conductor" / "1.md").exists() and not leftovers2,
          "lock file open failure exits 2 and removes temp file",
          (r.returncode, leftovers2, r.stderr.decode("utf-8", "replace")))


def t_hear_last_never_skips_concurrent_message(tmp):
    """If a Conductor tell lands while hear is streaming message 1, LAST must stay 1 (not 2) so
    the Work Desktop does not advance its cursor past message 2 without reading it."""
    root = tmp / "door_race"
    (root / "from_conductor").mkdir(parents=True)
    (root / "from_conductor" / "1.md").write_text("first message\n", encoding="utf-8")
    log = tmp / "conductor_race.md"
    db = tmp / "missing.db"

    race_bin = tmp / "bin_race"
    race_bin.mkdir()
    real_cat = shutil.which("cat")
    write_exec(
        race_bin / "cat",
        f"""#!/bin/sh
if [ ! -f "{root}/from_conductor/2.md" ]; then
  printf 'second message arrived mid-hear\\n' > "{root}/from_conductor/2.md"
fi
exec "{real_cat}" "$@"
""",
    )
    env = base_env(root, log, db, race_bin)
    r = run_door(["hear", "0"], env)
    out = r.stdout.decode("utf-8", "replace")
    last_line = out.strip().splitlines()[-1] if out.strip() else ""
    saw_2 = "=== MESSAGE 2 FROM THE CONDUCTOR" in out
    expected_last = "LAST 2" if saw_2 else "LAST 1"
    check(r.returncode == 0 and last_line == expected_last,
          "hear reports the last message it printed during concurrent arrival", (last_line, saw_2, out))


def t_follow_never_repeats_a_concurrent_message(tmp):
    """follow: a tell that lands between follow's read of the newest number and its listing is printed once, never
    twice (the upper bound of show_from). The sleep shim makes the 5 s poll fast; the run stops after a few polls."""
    import time
    root = tmp / "door_follow"
    (root / "from_conductor").mkdir(parents=True)
    (root / "from_conductor" / "1.md").write_text("first message\n", encoding="utf-8")
    log = tmp / "conductor_follow.md"
    db = tmp / "missing.db"
    fbin = tmp / "bin_follow"
    fbin.mkdir()
    real_ls, real_sleep = shutil.which("ls"), shutil.which("sleep")
    count = tmp / "follow_ls_calls"
    # The second ls is show_from's listing, after follow read `now` with the first: message 2 lands between them.
    write_exec(fbin / "ls", f"""#!/bin/sh
echo x >> "{count}"
if [ "$(wc -l < "{count}")" -eq 2 ]; then
  printf 'second message arrived mid-follow\\n' > "{root}/from_conductor/2.md"
fi
exec "{real_ls}" "$@"
""")
    write_exec(fbin / "sleep", f"#!/bin/sh\nexec \"{real_sleep}\" 0.2\n")
    env = base_env(root, log, db, fbin)
    p = subprocess.Popen(["bash", str(DOOR), "follow", "0"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    time.sleep(3)
    p.kill()
    out = p.communicate(timeout=30)[0].decode("utf-8", "replace")
    n1, n2 = out.count("=== MESSAGE 1 FROM"), out.count("=== MESSAGE 2 FROM")
    check(n1 == 1 and n2 == 1, "follow prints a message that lands mid-print exactly once", (n1, n2, out))


def t_hear_reads_a_leading_zero_name(tmp):
    """hear above N compares names as base-10 numbers: 08.md is message 8, not a bash octal error."""
    root = tmp / "door_octal_hear"
    (root / "from_conductor").mkdir(parents=True)
    (root / "from_conductor" / "08.md").write_text("legacy padded\n", encoding="utf-8")
    env = base_env(root, tmp / "conductor_octal_hear.md", tmp / "missing.db")
    r = run_door(["hear", "7"], env)
    out = r.stdout.decode("utf-8", "replace")
    check(r.returncode == 0 and "legacy padded" in out and out.strip().endswith("LAST 08"),
          "hear 7 prints message 08 and its LAST", (r.returncode, out, r.stderr.decode("utf-8", "replace")))


def t_leading_zero_message_number_no_octal_crash(tmp):
    root = tmp / "door_octal"
    (root / "from_conductor").mkdir(parents=True)
    (root / "from_conductor" / "08.md").write_text("legacy padded\n", encoding="utf-8")
    log = tmp / "conductor_octal.md"
    db = tmp / "missing.db"

    ok_bin = tmp / "bin_octal"
    ok_bin.mkdir()
    if shutil.which("flock") is None:
        make_flock_shim(ok_bin)
    env = base_env(root, log, db, ok_bin)

    r = run_door(["tell"], env, b"after 08\n")
    check(r.returncode == 0 and r.stdout.decode().strip() == "QUEUED 9 for the Work Desktop"
          and (root / "from_conductor" / "9.md").is_file(),
          "tell after 08.md writes 9.md without bash octal error",
          (r.returncode, r.stdout.decode(), r.stderr.decode()))


def main():
    tmp = Path(tempfile.mkdtemp(prefix="selftest_work_desktop_door_"))
    try:
        t_verbs_and_bounds(tmp)
        t_hear_compares_large_cursor_without_wrapping(tmp)
        t_unreadable_message_does_not_advance_cursor(tmp)
        t_lock_failures_refuse_and_clean_up(tmp)
        t_hear_last_never_skips_concurrent_message(tmp)
        t_leading_zero_message_number_no_octal_crash(tmp)
        t_follow_never_repeats_a_concurrent_message(tmp)
        t_hear_reads_a_leading_zero_name(tmp)
        t_gemini_holds_lists_the_lanes_archmagi_jobs(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
