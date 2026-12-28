#!/usr/bin/env python3
"""The harm: Linux refuses one argv string of 131072 bytes or more (MAX_ARG_STRLEN). agy takes its prompt only as one
argument (it reads none from stdin), so a brief over that size ended every start with `[Errno 7] Argument list too
long` and the job read void with no work done: FlowWorks's fix brief for 123 walk-look defects was 166,836 bytes
(2026-12-14) and its mod waited at his_walk with no fix run. The promise tested here: every agy caller hands over a
prompt of any size, and the model still gets every byte of it (in a file the argument names).
PASS reading: no argv string at or over agy_transport.ARG_PROMPT_MAX bytes, and the file that the short argument names
holds the brief byte for byte. FAIL reading: a 170 KB prompt reaches argv whole, or the file lacks part of it."""
import io
import json
import os
import shlex
import tarfile
from pathlib import Path
import subprocess
import sys
import tempfile
import types
from unittest.mock import patch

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

    import fresh_read_gemini as FG
    import code_review_calibration as CAL
    import job_title as JT
    import picture_judge as PJ

    packet = {"requested": ["code.py"], "files": {"code.py": "pass"}}
    store = Path(tmp, "rooms")
    verdict = json.dumps({"code.py": {"decision": "PASS"}})
    reply = json.dumps({"conversation_id": "fixture", "status": "SUCCESS", "response": verdict})

    def check_transport(label, argv, payload, expected):
        # On SSH the whole command is itself an argv string on the local machine.
        args = shlex.split(argv[-1]) if argv[0] == "ssh" else argv
        check(label + ": argv fits", max(longest(argv), longest(args)) < AT.ARG_PROMPT_MAX, longest(argv))
        check(label + ": whole brief delivered", payload == expected)

    def local_payload(argv):
        if "--print" in argv:
            prompt = argv[argv.index("--print") + 1]
        else:
            prompt = next((arg.removeprefix("--print=") for arg in argv if arg.startswith("--print=")), "")
        path = named_file(prompt)
        return Path(path).read_bytes() if path else None

    def read_runner(argv, **kw):
        local = argv[0] != "ssh"
        raw = Path(kw["cwd"], FG.PACKET_FILE).read_text() if local else kw.get("input", "{}")
        body = json.loads(raw)
        expected = JT.titled(BIG + "\n" + FG.READ_RULE, FG.beside.READ_TITLE, JT.files_detail(packet["requested"]))
        check_transport("local reader" if local else "SSH reader", argv, body.get("brief"), expected)
        check("reader spill keeps the blind packet", body.get("packet") == packet)
        return subprocess.CompletedProcess(argv, 0, reply, "")

    def repair_runner(argv, **kw):
        local = argv[0] != "ssh"
        payload = local_payload(argv) if local else (kw.get("input") or "").encode()
        check_transport("local repair" if local else "SSH repair", argv, payload, BIG.encode())
        return subprocess.CompletedProcess(argv, 0, reply, "")

    picture = Path(tmp, "fixture.png")
    picture.write_bytes(b"fixture picture")
    expected_picture = JT.titled(PJ.whole_prompt(BIG, PJ.room_names([picture])), "Picture check, judging",
                                JT.files_detail(PJ.room_names([picture]))).encode()

    def picture_runner(argv, **kw):
        local = argv[0] != "ssh"
        if local:
            payload = local_payload(argv)
        else:
            with tarfile.open(fileobj=io.BytesIO(kw["input"])) as archive:
                payload = archive.extractfile(PJ.PROMPT_FILE).read()
        check_transport("local picture judge" if local else "SSH picture judge", argv, payload, expected_picture)
        return subprocess.CompletedProcess(argv, 0, reply, "")

    record = {"commit": "a" * 40, "session": "fixture"}
    with patch.object(FG, "agy_host", return_value="fixture"), \
            patch.object(FG.beside, "repair_prompt", return_value=BIG), \
            patch.object(FG.beside, "repair_findings", return_value={}), \
            patch.object(FG.beside, "check_stops", return_value=None), \
            patch.object(FG.beside, "git", return_value="fixture"), \
            patch.object(FG.beside, "finish_repair"), \
            patch.object(FG, "split_remote", return_value=(reply, "", "0", "")):
        for exe in ("/fixture/agy", None):
            with patch.object(FG, "local_agy", return_value=exe), patch.object(AT, "local_agy", return_value=exe):
                FG.read_with_gemini(store, packet, brief=BIG, model="gemini-x", runner=read_runner)
                FG.repair_with_gemini(Path(clone), store, [record], runner=repair_runner)
                PJ.ask_gemini(BIG, [picture], name="fixture", model="gemini-x", runner=picture_runner)

    def calibration_runner(argv, **kw):
        expected = JT.titled(BIG, "Code review calibration", "sort code review claims against boundary page")
        check_transport("calibration", argv, local_payload(argv), expected.encode())
        return subprocess.CompletedProcess(argv, 0, "answer", "")

    with patch.object(CAL, "inlined_prompt", return_value=BIG):
        CAL._call_provider("gemini", {}, None, model="gemini-x", runner=calibration_runner,
                           can_use=lambda provider: (0, "fixture"))

print("selftest_agy_prompt_fits_argv: %s" % ("FAIL: " + ", ".join(fails) if fails else "all green"))
sys.exit(1 if fails else 0)
