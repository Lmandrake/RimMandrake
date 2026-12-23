#!/usr/bin/env python3
"""The harm: Linux refuses one argv string of 131072 bytes or more (MAX_ARG_STRLEN). agy takes its prompt only as one
argument (it reads none from stdin), so a brief over that size ended every start with `[Errno 7] Argument list too
long` and the job read void with no work done: FlowWorks's fix brief for 123 walk-look defects was 166,836 bytes
(2026-12-14) and its mod waited at his_walk with no fix run. The promise tested here: every agy caller hands over a
prompt of any size, and the model still gets every byte of it (in a file the argument names).
PASS reading: no argv string at or over agy_transport.ARG_PROMPT_MAX bytes, and the file that the short argument names
holds the brief byte for byte. FAIL reading: a 170 KB prompt reaches argv whole, or the file lacks part of it."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agy_transport as AT  # noqa: E402

BIG = ("FlowWorks defect line with a marker. " * 5000) + "END-OF-BRIEF-7f3a"    # about 185 KB
SMALL = "a short brief"
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail and not ok else ""))
    if not ok:
        fails.append(name)


def longest(argv):
    return max(len(str(a).encode("utf-8")) for a in argv)


def named_file(arg):
    return next((tok for tok in arg.replace("\n", " ").split(" ") if tok.startswith("/") and os.path.isfile(tok)), None)


with tempfile.TemporaryDirectory() as tmp:
    # the helper
    arg = AT.prompt_argument(BIG, tmp)
    check("helper: a 185 KB prompt becomes a short argument", len(arg.encode()) < AT.ARG_PROMPT_MAX, len(arg))
    path = named_file(arg)
    check("helper: the argument names a file that exists", bool(path), arg[:200])
    check("helper: the file holds the prompt byte for byte", bool(path) and open(path, encoding="utf-8").read() == BIG)
    check("helper: a short prompt rides the argument unchanged", AT.prompt_argument(SMALL, tmp) == SMALL)
    check("helper: the bound is under the kernel's 131072", AT.ARG_PROMPT_MAX < 131072)
    edge = "x" * (AT.ARG_PROMPT_MAX - 1)
    check("helper: one byte under the bound rides whole", AT.prompt_argument(edge, tmp) == edge)
    multi = "é" * (AT.ARG_PROMPT_MAX // 2 + 10)       # under the bound in characters, over it in bytes
    check("helper: the bound counts bytes, not characters", AT.prompt_argument(multi, tmp) != multi)
    titled = "Code check, repairs: a.py and 2 more\n" + BIG
    check("helper: a prompt that goes to a file keeps its title as the first line of the argument",
          AT.prompt_argument(titled, tmp).splitlines()[0] == "Code check, repairs: a.py and 2 more")
    check("helper: a first line too long for a title is not copied to the argument",
          AT.prompt_argument(BIG, tmp).startswith("Your whole brief is in one file"))
    args = AT.agy_args(BIG, "gemini-x", folder=tmp)
    check("agy_args: no argument at or over the bound", longest(args) < AT.ARG_PROMPT_MAX, longest(args))

    try:
        AT.agy_args(BIG, "gemini-x")
    except ValueError as exc:
        check("agy_args: oversized prompt requires a spill directory", "folder" in str(exc), exc)
    else:
        check("agy_args: oversized prompt requires a spill directory", False)

    # the whole-job runner (the caller that failed)
    import run_gemini_job as RJ
    job, clone = os.path.join(tmp, "job"), os.path.join(tmp, "clone")
    os.makedirs(job), os.makedirs(clone)
    open(os.path.join(job, "prompt.md"), "w", encoding="utf-8").write("job {job} clone {clone}\n" + BIG)
    seen = []

    def fake_run(argv, **kw):
        seen.append(list(argv))
        open(os.path.join(job, "DONE.md"), "w").write("done")
        return types.SimpleNamespace(returncode=0)

    real = subprocess.run
    RJ.subprocess.run = fake_run
    try:
        RJ.run_rounds(job, clone, "gemini-x")
    finally:
        RJ.subprocess.run = real
    check("run_gemini_job: agy was called once", len(seen) == 1, len(seen))
    if seen:
        check("run_gemini_job: no argument at or over the bound", longest(seen[0]) < AT.ARG_PROMPT_MAX, longest(seen[0]))
        p = named_file(seen[0][2])
        expected = ("job %s clone %s\n" % (job, clone) + BIG).encode("utf-8")
        check("run_gemini_job: the named file holds the whole brief with {job} and {clone} filled",
              bool(p) and Path(p).read_bytes() == expected)

    # the lane's single-call runner
    import gemini_lane as GL
    calls = []

    def lane_runner(argv, **kw):
        calls.append(list(argv))
        return types.SimpleNamespace(returncode=0, stdout="ok", stderr="")

    model = GL.DEFAULT_MODEL
    try:
        GL.run(clone, BIG, model, job, None, runner=lane_runner, check=lambda *a, **k: (True, "ok"))
    except Exception as exc:  # noqa: BLE001 - the argv is what this test reads; what follows the call is not its subject
        print("note: gemini_lane.run after the call: %s: %s" % (type(exc).__name__, str(exc)[:200]))
    agy_calls = [c for c in calls if "--print" in c]
    check("gemini_lane.run: agy was called", bool(agy_calls), calls[:1])
    if agy_calls:
        check("gemini_lane.run: no argument at or over the bound", longest(agy_calls[0]) < AT.ARG_PROMPT_MAX,
              longest(agy_calls[0]))
        p = named_file(agy_calls[0][agy_calls[0].index("--print") + 1])
        check("gemini_lane.run: the named file holds the whole brief", bool(p) and open(p, encoding="utf-8").read() == BIG)

print("selftest_agy_prompt_fits_argv: %s" % ("FAIL: " + ", ".join(fails) if fails else "all green"))
sys.exit(1 if fails else 0)
