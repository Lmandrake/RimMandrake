#!/usr/bin/env python3
"""selftest_status_mirror.py: offline selftest of status_mirror.py (RIMMANDRAKE_MIRROR_STATUS_PAGES_TO_DRIVE_FOR_HIS_LAPTOP).

    python3 src/RimMandrake/Utils/selftest_status_mirror.py

Promises, on a temporary source folder and a temporary target folder (no Drive, no PowerShell):
1 a page absent from the target is copied, and the target holds the source's bytes
2 a second run with unchanged sources writes nothing and says unchanged
3 a changed source is copied again; an unchanged neighbour stays unchanged
4 a source that is missing says "source missing" with its name, exits 1, and does not stop the other pages
5 a target whose parent folder is absent (the Drive is not mounted) says "drive not reachable" and exits 3
6 an unset config variable fails by its name (exit 2), never a fallback path
7 the PowerShell route: Windows-path dispatch, target reading with names, unreachable handling, and copy success/failure (fake powershell + wslpath)
8 one failed PowerShell call (a WSL interop fault) is run again in the same run; a second failure fails the run and says why
"""
import contextlib
import io
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def run(env_extra, unset=(), cwd=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("RM_STATUS_MIRROR") and k not in unset}
    env.update(env_extra)
    r = subprocess.run([sys.executable, str(HERE / "status_mirror.py")], env=env, cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    (td / "src").mkdir()
    (td / "drive").mkdir()
    a, b = td / "src" / "A.md", td / "src" / "B.html"
    a.write_text("alpha 1\n")
    b.write_text("<p>beta</p>\n")
    target = td / "drive" / "status"
    env = {"RM_STATUS_MIRROR_SOURCES": f"{a}:{b}", "RM_STATUS_MIRROR_TARGET": str(target)}

    rc, out = run(env)
    check(rc == 0 and out.count("copied") >= 2 and (target / "A.md").read_bytes() == a.read_bytes()
          and (target / "B.html").read_bytes() == b.read_bytes(), "1 absent pages are copied, bytes equal")
    old_mtime = 1_600_000_000
    os.utime(target / "A.md", (old_mtime, old_mtime))
    os.utime(target / "B.html", (old_mtime, old_mtime))
    rc, out = run(env)
    check(rc == 0 and "copied" not in out.replace("unchanged", "") and out.count("unchanged") == 2
          and int((target / "A.md").stat().st_mtime) == old_mtime
          and int((target / "B.html").stat().st_mtime) == old_mtime,
          "2 second run: both unchanged, nothing rewritten")
    a.write_text("alpha 2\n")
    rc, out = run(env)
    lines = {ln.split()[1]: ln.split()[0] for ln in out.splitlines() if ln.split()[:1] in (["copied"], ["unchanged"])}
    check(rc == 0 and lines.get("A.md") == "copied" and lines.get("B.html") == "unchanged"
          and (target / "A.md").read_text() == "alpha 2\n", "3 changed source copied, neighbour unchanged")
    missing = td / "src" / "GONE.md"
    a.write_text("alpha 3\n")
    rc, out = run({**env, "RM_STATUS_MIRROR_SOURCES": f"{missing}:{a}"})
    check(rc == 1 and "source missing" in out and "GONE.md" in out and (target / "A.md").read_text() == "alpha 3\n",
          "4 missing source: exit 1, named, the other page still copied")
    rc, out = run({**env, "RM_STATUS_MIRROR_TARGET": str(td / "nodrive" / "status")})
    check(rc == 3 and "drive not reachable" in out and not (td / "nodrive").exists(),
          "5 target parent absent: exit 3, drive not reachable")
    rc, out = run({}, unset=())
    rc_src, out_src = run({"RM_STATUS_MIRROR_TARGET": str(target)})
    rc_tgt, out_tgt = run({"RM_STATUS_MIRROR_SOURCES": str(a)})
    check(rc == 2 and "RM_STATUS_MIRROR_TARGET" in out
          and rc_src == 2 and "RM_STATUS_MIRROR_SOURCES" in out_src
          and rc_tgt == 2 and "RM_STATUS_MIRROR_TARGET" in out_tgt,
          "6 unset config fails by name, exit 2 (both, sources-only, target-only)")

    import status_mirror as SM  # noqa: E402
    check(isinstance(SM.make_target(r"G:\My Drive\Sync\x"), SM.PowershellTarget)
          and isinstance(SM.make_target(str(target)), SM.LocalTarget),
          "7a make_target dispatches Windows path to PowershellTarget and POSIX path to LocalTarget")

    cmd_log = td / "ps_read_cmd.txt"
    fake = td / "fakeps_read.sh"
    fake.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$4\" > {shlex.quote(str(cmd_log))}\n"
                    "printf 'REACHABLE\\nHASH A.md ABCDEF\\nABSENT B.html\\n'\n")
    fake.chmod(0o755)
    t = SM.PowershellTarget(r"G:\My Drive\Sync\x", str(fake))
    got = t.read(["A.md", "B.html"])
    read_cmd = cmd_log.read_text()
    check(got == {"A.md": "abcdef", "B.html": None} and "A.md" in read_cmd and "B.html" in read_cmd,
          "7b powershell reading passes names in command and parses output (hash lowercased, absent = None)")

    fake_unreach = td / "fakeps_unreach.sh"
    fake_unreach.write_text("#!/bin/sh\nprintf 'UNREACHABLE\\n'\n")
    fake_unreach.chmod(0o755)
    try:
        SM.PowershellTarget(r"G:\My Drive\Sync\x", str(fake_unreach)).read(["A.md"])
        check(False, "7c unreachable raises DriveNotReachable")
    except SM.DriveNotReachable:
        check(True, "7c unreachable raises DriveNotReachable")

    fakebin = td / "bin"
    fakebin.mkdir()
    fake_wslpath = fakebin / "wslpath"
    fake_wslpath.write_text("#!/bin/sh\nprintf 'D:\\\\fake\\\\%s\\n' \"$(basename \"$2\")\"\n")
    fake_wslpath.chmod(0o755)
    ps_env = {
        "RM_STATUS_MIRROR_SOURCES": str(a),
        "RM_STATUS_MIRROR_TARGET": r"G:\My Drive\Sync\x",
        "PATH": f"{fakebin}:{os.environ.get('PATH', '')}",
    }

    put_log = td / "ps_put_cmd.txt"
    fake_ok = td / "fakeps_copy_ok.sh"
    fake_ok.write_text(
        "#!/bin/sh\n"
        "case \"$4\" in\n"
        f"  *Copy-Item*) printf '%s\\n' \"$4\" > {shlex.quote(str(put_log))}; exit 0 ;;\n"
        "  *) printf 'REACHABLE\\nABSENT A.md\\n' ;;\n"
        "esac\n"
    )
    fake_ok.chmod(0o755)
    rc, out = run({**ps_env, "RM_STATUS_MIRROR_POWERSHELL": str(fake_ok)}, cwd=str(td))
    put_cmd = put_log.read_text() if put_log.exists() else ""
    check(rc == 0 and "copied A.md" in out and "Copy-Item" in put_cmd and r"D:\fake\A.md" in put_cmd,
          "7d powershell copy path runs Copy-Item via wslpath and reports copied")

    fake_fail = td / "fakeps_copy_fail.sh"
    fake_fail.write_text(
        "#!/bin/sh\n"
        "case \"$4\" in\n"
        "  *Copy-Item*) echo 'disk full' >&2; exit 1 ;;\n"
        "  *) printf 'REACHABLE\\nABSENT A.md\\n' ;;\n"
        "esac\n"
    )
    fake_fail.chmod(0o755)
    rc, out = run({**ps_env, "RM_STATUS_MIRROR_POWERSHELL": str(fake_fail)}, cwd=str(td))
    check(rc == 1 and "copy failed" in out and "disk full" in out,
          "7e powershell copy failure exits 1 and reports error")

    real_run = subprocess.run
    def wslpath_timeout(argv, **kw):
        if argv and argv[0] == "wslpath":
            raise subprocess.TimeoutExpired(argv, kw.get("timeout", 30))
        return real_run(argv, **kw)
    buf = io.StringIO()
    with patch.dict(os.environ, {**ps_env, "RM_STATUS_MIRROR_POWERSHELL": str(fake_ok)}, clear=False), \
            patch.object(SM.subprocess, "run", side_effect=wslpath_timeout), \
            contextlib.redirect_stdout(buf):
        try:
            rc = SM.main()
            threw = None
        except Exception as e:
            rc, threw = None, e
    out = buf.getvalue()
    check(threw is None and rc == 1 and "copy failed" in out and "wslpath" in out,
          "7f wslpath timeout exits 1 with copy failed instead of unhandled TimeoutExpired")

    badbin = td / "badbin"
    badbin.mkdir()
    bad_wslpath = badbin / "wslpath"
    bad_wslpath.write_text("#!/bin/sh\necho 'wslpath: bad path' >&2; exit 1\n")
    bad_wslpath.chmod(0o755)
    put_log.unlink(missing_ok=True)
    rc, out = run({**ps_env, "PATH": f"{badbin}:{os.environ.get('PATH', '')}",
                   "RM_STATUS_MIRROR_POWERSHELL": str(fake_ok)}, cwd=str(td))
    check(rc == 1 and "copy failed" in out and "wslpath" in out and "bad path" in out and not put_log.exists(),
          "7g wslpath non-zero exit fails cleanly with exit 1 without invoking Copy-Item")

    # 8: a PowerShell that fails its first call of a kind, then answers
    def flaky(name, fail_on, fails):
        count = td / (name + ".count")
        script = td / (name + ".sh")
        script.write_text(
            "#!/bin/sh\n"
            "case \"$4\" in *Copy-Item*) kind=put ;; *) kind=read ;; esac\n"
            f"if [ $kind = {fail_on} ]; then echo x >> {shlex.quote(str(count))}; "
            f"if [ $(wc -l < {shlex.quote(str(count))}) -le {fails} ]; then echo 'UtilAcceptVsock: accept4 failed 110' >&2; exit 1; fi; fi\n"
            "[ $kind = read ] && printf 'REACHABLE\\nABSENT A.md\\n'\n"
            "exit 0\n"
        )
        script.chmod(0o755)
        got = run({**ps_env, "RM_STATUS_MIRROR_POWERSHELL": str(script)}, cwd=str(td))
        return got + (len(count.read_text().splitlines()),)

    rc, out, n = flaky("flaky_put", "put", 1)
    check(rc == 0 and "copied A.md" in out and n == 2, "8a a copy that fails once is run again and the run succeeds")
    rc, out, n = flaky("flaky_read", "read", 1)
    check(rc == 0 and "copied A.md" in out and n == 2, "8b a read that fails once is run again and the run succeeds")
    rc, out, n = flaky("dead_put", "put", 9)
    check(rc == 1 and "copy failed" in out and "accept4 failed 110" in out and n == 2,
          "8c a copy that fails twice exits 1 after two calls")
    rc, out, n = flaky("dead_read", "read", 9)
    check(rc == 3 and "drive not reachable" in out and "accept4 failed 110" in out.split("drive not reachable")[1] and n == 2,
          "8d a read that fails twice exits 3 and names PowerShell's error")

print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
sys.exit(1 if FAILS else 0)
