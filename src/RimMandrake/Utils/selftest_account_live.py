#!/usr/bin/env python3
"""selftest_account_live.py - the promises of design/specs/2026-11-22-live-account/boundary.md, one t_ per promise.

Hermetic: every case feeds a recorded or fixture (rc, stdout) through account_live.read(run=...); no case runs the
real switcher or ssh. Cases: fixtures/account_live_cases.json (built by the page folder's build_fixtures.py).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import account_live as AL  # noqa: E402

TOP = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CASES = {c["name"]: c for c in json.load(open(os.path.join(HERE, "fixtures", "account_live_cases.json")))["cases"]}
FAILS = []


def check(ok, what, got=None):
    print("%s  %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  got %r" % (got,)))
    if not ok:
        FAILS.append(what)


def world(c):
    def run(argv, timeout):
        if c["raises"] == "timeout":
            raise subprocess.TimeoutExpired(argv[0], timeout)
        if c["raises"] == "notfound":
            raise FileNotFoundError(argv[0])
        if c["raises"] == "oserror":
            raise PermissionError(argv[0])
        return c["rc"], c["out"]
    return run


def ans(name):
    return AL.read(run=world(CASES[name]))


def t_a_clean_status_names_its_account():
    rec = [c for c in CASES.values() if c["source"].startswith("recorded")]
    check(len(rec) >= 3, "the fixture holds recorded status outputs (%d)" % len(rec), len(rec))
    for c in rec:
        a = AL.read(run=world(c))
        check(a.kind == "value" and AL.name_of(a) == c["want"]["live"], "recorded %s names %s" % (c["name"],
              c["want"]["live"]), (a.kind, AL.name_of(a)))
    a = ans("no-ok-key")
    check(AL.name_of(a) == "system" and AL.status_of(a).get("machine") == "testbox",
          "a status with no ok key names its account and keeps its whole object", a)


def t_text_around_the_json_is_tolerated():
    for n in ("warning-line-before", "login-banner-before-and-note-after", "acceptance-fake", "long-padding-before"):
        c = CASES[n]
        check(AL.name_of(ans(n)) == c["want"]["live"], "%s reads %s" % (n, c["want"]["live"]), ans(n))


def t_a_cut_status_is_failed_not_a_name():
    for n in ("cut-at-1000-chars", "cut-at-2000-chars-of-a-long-status", "garbage", "json-list", "empty-stdout"):
        a = ans(n)
        check(a.kind == "failed" and AL.name_of(a) is None, "%s reads failed" % n, a)


def t_a_non_zero_exit_is_failed():
    for n in ("rc3-with-a-live-name", "refused-rc1"):
        a = ans(n)
        check(a.kind == "failed" and "exited" in a.cause, "%s reads failed, naming the exit code" % n, a)


def t_not_ok_is_failed():
    a = ans("not-ok-rc0")
    check(a.kind == "failed" and "not ok" in a.cause and AL.name_of(a) is None, "ok=false reads failed", a)


def t_no_live_account_is_empty():
    for n in ("live-empty-string", "live-null", "live-not-a-string"):
        a = ans(n)
        check(a.kind == "empty" and AL.name_of(a) is None and AL.status_of(a) == {}, "%s reads empty" % n, a)


def t_a_missing_or_hung_switcher_could_not_look():
    for n, word in (("timeout", "timed out after"), ("not-found", "not found"), ("permission-denied", "could not run")):
        a = ans(n)
        check(a.kind == "could_not_look" and word in a.cause, "%s reads could_not_look (%s)" % (n, word), a)
    os.environ["RM_CLAUDE_ACCOUNT"] = os.path.join(TOP, "no-such-claude-account")
    try:
        a = AL.read()
    finally:
        os.environ.pop("RM_CLAUDE_ACCOUNT")
    check(a.kind == "could_not_look" and "not found" in a.cause, "a real missing switcher (the seam) reads not found", a)


def t_every_blind_answer_names_its_cause():
    for n, c in CASES.items():
        a = AL.read(run=world(c))
        w = AL.why_of(a)
        check(a.kind == c["want"]["kind"], "%s reads %s" % (n, c["want"]["kind"]), a.kind)
        check((w is None) == (a.kind == "value") and (w is None or w.strip()), "%s: why is None only on a name" % n, w)


def t_a_remote_machine_is_read_over_ssh():
    seen = []

    def run(argv, timeout):
        seen.append(argv)
        return 0, CASES["stevedesktop-real-over-ssh"]["out"]
    a = AL.read(target="stevedesktop", run=run)
    argv = seen[0]
    check(argv[0] == "ssh" and "BatchMode=yes" in argv and argv[-2] == "stevedesktop"
          and argv[-1].startswith("bash -lc ") and "claude-account --json status" in argv[-1],
          "the remote read is ssh BatchMode through a login shell", argv)
    check(AL.name_of(a) == "system" and AL.status_of(a).get("machine") == "stevedesktop",
          "the remote answer goes through the same parse", a)
    a = AL.read(target="stevedesktop", run=lambda argv, t: (0, "Last login: today {x}\n" + CASES["acceptance-fake"]["out"]))
    check(AL.name_of(a) == "lukas", "a login banner on the remote does not hide the account", a)


# the argv form, or the command as a quoted string (ssh, os.system); docstrings in backticks do not match
PY_RUN = re.compile(r"""["']--json["'], *["']status["']|["']claude-account["'], *["']status["']|"""
                    r"""["']claude-account (--json )?status""")
SHELL_RUN = re.compile(r"""\bclaude-account(-switch)?["']?\s+(--json\s+)?status\b""")
HOOK_CONFIGS = (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json")
SHELL_SUFFIXES = (".sh", ".bash", ".service", ".timer", ".ps1", ".bat", ".cmd")
# account_live itself, and its page's folder (the equivalence proof and the mutation run are its tests)
ONE_HOME = ("src/RimMandrake/Utils/account_live.py", "design/specs/2026-11-22-live-account/")


def status_runners(top):
    """-> "path:line:text" of each line of a tracked file that can run `claude-account status` outside the one home and
    the tests: a Python file, a shell or unit file, a hook config, or any file that starts with #!."""
    r = subprocess.run(["git", "-C", top, "grep", "-n", "-I", "-z", "-E", r"""claude-account|["']--json["'], *["']status"""],
                       capture_output=True, text=True, errors="replace")
    if r.returncode not in (0, 1):
        raise RuntimeError("git grep could not look: %s" % r.stderr.strip())
    rows, bang = [], {}
    for hit in r.stdout.split("\n"):
        if not hit:
            continue
        path, n, line = hit.split("\0", 2)
        if path.startswith(ONE_HOME) or os.path.basename(path).startswith("selftest_") or line.lstrip().startswith("#"):
            continue
        if path not in bang:
            with open(os.path.join(top, path), "rb") as fh:
                bang[path] = fh.read(2) == b"#!"
        python = path.endswith(".py")
        shell = not python and (bang[path] or path in HOOK_CONFIGS or path.startswith(".claude/hooks/")
                                or path.endswith(SHELL_SUFFIXES))
        if (python or shell) and PY_RUN.search(line) or shell and SHELL_RUN.search(line.split(" #")[0]):
            rows.append("%s:%s:%s" % (path, n, line))
    return rows


def planted_runners():
    """-> (the paths status_runners names, the paths it must name) on a scratch repository."""
    runs = {"tools/who.sh": "#!/bin/sh\nclaude-account status\n",
            "who": "#!/bin/bash\nL=$(~/.local/bin/claude-account --json status)\n",
            ".claude/settings.json": '{"command": "claude-account --json status"}\n',
            "elsewhere/who.py": 'ARGV = ["claude-account", "--json", "status"]\n'}
    quiet = {"NOTES.md": "Run `claude-account status`.\n", "tools/quiet.sh": "#!/bin/sh\n# claude-account status\n",
             "elsewhere/doc.py": '"""Reads `claude-account --json status`."""\n',
             "record.json": '{"said": "claude-account status"}\n'}
    with tempfile.TemporaryDirectory() as top:
        for path, text in list(runs.items()) + list(quiet.items()):
            os.makedirs(os.path.dirname(os.path.join(top, path)), exist_ok=True)
            with open(os.path.join(top, path), "w") as fh:
                fh.write(text)
        subprocess.run(["git", "init", "-q", top], check=True, capture_output=True)
        subprocess.run(["git", "-C", top, "add", "-A", "-f"], check=True, capture_output=True)
        return sorted({row.split(":", 1)[0] for row in status_runners(top)}), sorted(runs)


def t_every_reader_uses_the_one_home():
    got, want = planted_runners()
    check(got == want, "a planted shell, hook or Python runner is found, and prose is not", got)
    rows = status_runners(TOP)
    check(not rows, "no tracked file outside account_live.py runs claude-account status", rows)
    for f in ("slot_allocator.py", "account_actuator.py", "account_plan.py", "account_plan_machines.py", "account_usage.py",
              "../rimflow/run_host.py"):
        src = open(os.path.join(HERE, f)).read()
        check("account_live" in src and "AL.read(" in src, "%s reads the live account through account_live" % f)


def t_remote_list_preflight_reads_the_live_field():
    import run_host
    status = CASES["stevedesktop-real-over-ssh"]["out"]

    def run(argv, **kwargs):
        cmd = argv[-1][len(run_host.LOGIN):] if argv[-1].startswith(run_host.LOGIN) else argv[-1]
        out = {"echo up": "up", "claude --version": "2.1.331"}.get(cmd, "")
        if "claude-account --json status" in cmd and argv[-2] == run_host.HOSTS["stevedesktop"]:
            out = "Last login for lukas\n" + status
        elif cmd.startswith("claude-account status"):
            out = "lukas"
        return subprocess.CompletedProcess(argv, 0, out, "")

    facts = run_host.read_facts("stevedesktop", "~/rm/list/test", runner=run)
    check(facts["account"] == "system", "remote list preflight reads the live field despite a banner", facts["account"])


def main():
    for t in (t_a_clean_status_names_its_account, t_text_around_the_json_is_tolerated,
              t_a_cut_status_is_failed_not_a_name, t_a_non_zero_exit_is_failed, t_not_ok_is_failed,
              t_no_live_account_is_empty, t_a_missing_or_hung_switcher_could_not_look,
              t_every_blind_answer_names_its_cause, t_a_remote_machine_is_read_over_ssh,
              t_every_reader_uses_the_one_home, t_remote_list_preflight_reads_the_live_field):
        t()
    print("selftest_account_live: %s" % ("FAILED %d" % len(FAILS) if FAILS else "OK"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
