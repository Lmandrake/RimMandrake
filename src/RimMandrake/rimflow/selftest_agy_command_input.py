#!/usr/bin/env python3
"""selftest: a shell command of a Gemini run that reads its input ends at once.

The danger: agy gives each command a terminal as its input, so `cat $(find ... | head -n 1)` with an empty search waits
for good (run rm-gemini-job-bbb9e24812c24a7cbec2ff3a3c0adc1b on Guardian, 2026-12-25, three such commands, 3 h 31 min).

The stand-in below starts a command as agy 1.6.4 did when measured on 2026-12-25: `<shell> -c <command>` with a
pseudo-terminal as input; `bash` on Archmagi and Guardian, `zsh` on the Work Desktop (macOS). Each door that
starts agy is driven, and the environment that it hands to agy is given to the stand-in."""
import json
import os
from pathlib import Path
import pty
import shlex
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "Utils"))

BACK_S = 5
HANGS = "cat $(true)"
SHELLS = [s for s in ("bash", "zsh") if shutil.which(s)]
FAILED = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else " -- %s" % detail))
    if not ok:
        FAILED.append(name)


def bare_env(**more):
    """The test's own environment without the repair, so that the test sees the fault when it runs inside a Gemini run."""
    env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ZDOTDIR", "RM_ZDOTDIR_BEFORE")}
    env.update(more)
    return env


def as_agy(env, command, shell, **kw):
    """-> (returned within BACK_S, exit status, stdout) of `command` started as agy starts it."""
    master, slave = pty.openpty()
    try:
        r = subprocess.run([shutil.which(shell), "-c", command], stdin=kw.get("stdin", slave), env=env,
                           capture_output=True, text=True, timeout=BACK_S, start_new_session=True)
        return True, r.returncode, r.stdout
    except subprocess.TimeoutExpired:
        return False, None, ""
    finally:
        os.close(master)
        os.close(slave)


def ends(name, env):
    """Every shell that agy uses comes back from the command that stood still."""
    for shell in SHELLS:
        back, rc, _ = as_agy(env, HANGS, shell)
        check("%s: `%s` under %s comes back in %d s" % (name, HANGS, shell, BACK_S), back and rc == 0,
              "it waited for input" if not back else "exit %s" % rc)


# --- the doors --------------------------------------------------------------------------------------------------------

def ok_reply(argv, **kw):
    out = json.dumps({"status": "SUCCESS", "conversation_id": "00000000-0000-0000-0000-000000000000", "response": "x"})
    return subprocess.CompletedProcess(argv, 0, stdout=out, stderr="")


def door_gemini_lane(tmp):
    import gemini_lane as GL
    seen = {}

    def runner(argv, **kw):
        seen.update(kw)
        return subprocess.CompletedProcess(argv, 0, stdout="answer", stderr="")

    GL.run(str(tmp), "say x", "gemini-4-neon-high", str(tmp), None, runner=runner)
    return seen.get("env")


# A fake agy for the doors that start a process of their own: it records the environment that the door gave it.
FAKE = """#!%s
import json, os
json.dump(dict(os.environ), open(os.environ["FAKE_ENV_OUT"], "w"))
done = os.environ.get("FAKE_DONE")
if done:
    open(done, "w").write("done")
""" % sys.executable


def fake_agy(tmp):
    exe = tmp / "agy"
    exe.write_text(FAKE, encoding="utf-8")
    exe.chmod(0o755)
    return str(exe)


def door_run_gemini_job(tmp):
    import run_gemini_job as RG
    out = tmp / "env.json"
    (tmp / "prompt.md").write_text("say x", encoding="utf-8")
    with patch.object(RG, "AGY", fake_agy(tmp)), \
            patch.dict(os.environ, bare_env(FAKE_ENV_OUT=str(out), FAKE_DONE=str(tmp / "DONE.md")), clear=True):
        RG.run_rounds(str(tmp), str(tmp), "gemini-4-neon-high")
    return json.loads(out.read_text(encoding="utf-8"))


def door_gemini_worker(tmp):
    import gemini_worker as GW
    out = tmp / "env.json"
    with patch.dict(os.environ, bare_env(FAKE_ENV_OUT=str(out)), clear=True):
        GW.invoke_agy_session("say x", "gemini-4-neon-high", str(tmp), str(tmp / "s"), agy_bin=fake_agy(tmp))
    return json.loads(out.read_text(encoding="utf-8"))


def door_judge_provider(tmp):
    import agy_transport as AT
    import judge_provider as JP
    with patch.object(AT, "local_agy", return_value="/x/agy"):
        _argv, env = JP.native_command("gemini", "gemini-4-neon-high", "high", tmp / "brief.md",
                                       env={"PATH": os.environ["PATH"]})
    return env


def door_picture_judge(tmp):
    import agy_transport as AT
    import picture_judge as PJ
    seen = {}

    def runner(argv, **kw):
        seen.update(kw)
        return ok_reply(argv)

    with patch.object(AT, "local_agy", return_value="/x/agy"):
        PJ.ask_gemini("say x", [], name="selftest", model="gemini-4-neon-high", runner=runner)
    return seen.get("env")


def door_fresh_read(tmp):
    import fresh_read_gemini as FG
    seen = {}

    def runner(argv, **kw):
        seen.update(kw)
        return ok_reply(argv)

    with patch.object(FG, "local_agy", return_value="/x/agy"), patch.object(FG, "carried_host", return_value=None), \
            patch.object(FG, "verdict_of", return_value="x"):
        FG.read_with_gemini(tmp / "store", {"requested": []}, model="gemini-4-neon-high", runner=runner)
    return seen.get("env")


def remote_scripts(tmp):
    """The doors that start agy on the agy host over ssh: the script carries the two variables."""
    import agy_transport as AT
    import fresh_read_gemini as FG
    import picture_judge as PJ
    seen = []

    def runner(argv, **kw):
        seen.append(argv[-1])
        r = ok_reply(argv)
        return subprocess.CompletedProcess(argv, 0, stdout=r.stdout.encode(), stderr=b"") if "tar xf" in argv[-1] else r

    clone = str(HERE.parents[2])
    want = AT.remote_command_env(clone)
    with patch.object(FG, "agy_clone", return_value=clone), patch.object(FG, "agy_host", return_value="u@h"):
        with patch.object(AT, "local_agy", return_value=None):
            PJ.ask_gemini("say x", [], name="selftest", model="gemini-4-neon-high", runner=runner)
        with patch.object(FG, "local_agy", return_value=None), patch.object(FG, "carried_host", return_value=None), \
                patch.object(FG, "verdict_of", return_value="x"):
            FG.read_with_gemini(tmp / "store", {"requested": []}, model="gemini-4-neon-high", runner=runner)
    for name, script in zip(("picture_judge over ssh", "fresh_read_gemini over ssh"), seen):
        check("%s: the script sets the variables on the agy call" % name, want + " agy " in script, script)
    check("remote doors: two scripts were read", len(seen) == 2, seen)
    check("fresh_read_gemini repair over ssh: the script sets the variables on the agy call",
          "%(env)s agy " in FG.REMOTE_REPAIR)
    # the assignment that the remote shell runs, run by a real shell in front of a program that starts a command
    for shell in SHELLS:
        probe = "%s %s -c %s" % (want, shlex.quote(sys.executable), shlex.quote(
            "import os,pty,subprocess,sys; m,s=pty.openpty(); "
            "sys.exit(subprocess.run([%r,'-c',%r],stdin=s,timeout=%d).returncode)" % (shell, HANGS, BACK_S)))
        r = subprocess.run(["bash", "-c", probe], env=bare_env(), capture_output=True, text=True)
        check("remote assignment: the command comes back under %s" % shell, r.returncode == 0, r.stderr[-300:])


# A file that starts agy names one of these: the argv of an agy call, or the word agy in a remote script.
STARTS_AGY = r"""\[\s*(exe|AGY|agy_exe\(\)|"agy")\s*,\s*("--print|\*agy_args)|\bagy %(\(args\))?s\b"""


def census():
    """A new door that starts agy without the repair turns this red."""
    import re
    for path in sorted(list(HERE.glob("*.py")) + list((HERE.parent / "Utils").glob("*.py"))):
        if path.name.startswith(("selftest_", "agy_transport")):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if re.search(STARTS_AGY, text):
            check("census: %s gives agy the empty input for its commands" % path.name,
                  "command_env(" in text)


# --- what must keep working -------------------------------------------------------------------------------------------

def stays_green(env):
    """A command that is given input through a pipe, a here-document or a file still gets it."""
    for shell in SHELLS:
        for label, command, want in (
                ("a pipe", "echo through-a-pipe | cat", "through-a-pipe\n"),
                ("a pipe into a nested shell", "echo nested | %s -c cat" % shell, "nested\n"),
                ("a here-document", "cat <<'EOF'\nfrom-the-document\nEOF", "from-the-document\n"),
                ("a here-document into a nested shell", "%s -c cat <<'EOF'\ndeep\nEOF" % shell, "deep\n"),
                ("a file", "printf 'in-a-file\\n' > f && cat < f; rm f", "in-a-file\n"),
                ("the exit status before the first command", "echo $?", "0\n")):
            with tempfile.TemporaryDirectory() as room:
                back, _rc, out = as_agy(env, "cd %s && { %s\n}" % (shlex.quote(room), command) if label == "a file"
                                        else command, shell)
                check("stays green under %s: %s" % (shell, label), back and out == want, (back, out))
        # input handed to the shell itself (a Stop hook reads its JSON so)
        r = subprocess.run([shell, "-c", "cat"], input='{"hook": 1}', env=env, capture_output=True, text=True,
                           timeout=BACK_S)
        check("stays green under %s: input handed to the shell itself" % shell, r.stdout == '{"hook": 1}', r.stdout)
        r = subprocess.run([shell, "-c", "echo $?"], input="", env=env, capture_output=True, text=True,
                           timeout=BACK_S)
        check("stays green under %s: the exit status before the first command with non-terminal input" % shell,
              r.returncode == 0 and r.stdout == "0\n", "exit %s out %r" % (r.returncode, r.stdout))


def zsh_keeps_the_callers_files(tmp):
    """Taking ZDOTDIR over must not drop the caller's own .zshenv, in HOME or in the caller's ZDOTDIR."""
    import agy_transport as AT
    if "zsh" not in SHELLS:
        print("COULD NOT LOOK zsh is not on this machine")
        return
    for label, folder, extra in (("HOME", tmp / "home", {}), ("ZDOTDIR", tmp / "zd", {"ZDOTDIR": str(tmp / "zd")})):
        folder.mkdir()
        (folder / ".zshenv").write_text("export FROM_CALLER=%s\n" % label, encoding="utf-8")
        base = bare_env(HOME=str(tmp / "home"), **extra)
        env = AT.command_env(base)
        _b, _rc, out = as_agy(env, "echo $FROM_CALLER ${ZDOTDIR-unset}", "zsh")
        check("zsh still reads the caller's .zshenv in %s, and ZDOTDIR is the caller's again" % label,
              out == "%s %s\n" % (label, extra.get("ZDOTDIR", "unset")), out)
        # a launcher that runs inside a Gemini command wraps an environment that already carries the repair
        _b, _rc, out = as_agy(AT.command_env(env), "echo $FROM_CALLER ${ZDOTDIR-unset}", "zsh")
        check("a second wrap keeps the caller's %s" % label, out == "%s %s\n" % (label, extra.get("ZDOTDIR", "unset")),
              out)


def main():
    if "bash" not in SHELLS:
        print("COULD NOT LOOK no bash on this machine")
        return 1
    # the stand-in itself sees the fault without the repair; else every green below would mean nothing
    back, _rc, _out = as_agy(bare_env(), HANGS, "bash")
    check("the stand-in: without the repair the command stands still", not back)
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, bare_env(), clear=True):
        for door in (door_gemini_lane, door_run_gemini_job, door_gemini_worker, door_judge_provider,
                     door_picture_judge, door_fresh_read):
            tmp = Path(folder, door.__name__)
            tmp.mkdir()
            name = door.__name__[len("door_"):]
            try:
                env = door(tmp)
                if env is None:
                    check("%s: the door names the environment of agy" % name, False, "it passed none")
                    env = bare_env()
                ends(name, env)
            except Exception as exc:    # noqa: BLE001  one broken door does not hide the others
                check("%s: the door ran" % name, False, "%s: %s" % (type(exc).__name__, exc))
        try:
            import agy_transport as AT
            tmp = Path(folder, "remote")
            tmp.mkdir()
            remote_scripts(tmp)
            stays_green(AT.command_env(bare_env()))
            zsh_keeps_the_callers_files(tmp)
        except AttributeError as exc:
            check("agy_transport names the environment of agy's commands", False, exc)
        census()
    print("FAILED %d" % len(FAILED) if FAILED else "all passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
