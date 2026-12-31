#!/usr/bin/env python3
"""selftest: a claude launched straight (not through claude_bounded.sh) starts on the account the plan routes new
processes to, never silently on the machine login (page design/specs/2026-12-20-per-process-accounts/boundary.md,
a-direct-launch-gets-the-route-account).

Red on 2026-12-21's state: on Archmagi the route was lukas and the login system at 1% left, and 20 launchers ran
`shutil.which("claude") or ~/.local/bin/claude` from timers with no CLAUDE_CONFIG_DIR, so they spent system.
Scratch vaults, a scratch ~/.claude and a fake claude only: it never reads the live route, vaults or logins.

    python3 src/RimMandrake/Utils/selftest_claude_routed.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SHIM = HERE / "claude_routed.sh"
TMP = Path(tempfile.mkdtemp(prefix="selftest_claude_routed_"))
ACC, HOME = TMP / "accounts", TMP / "home" / ".claude"
EMAIL = {"lukas": "lukas@example.test", "system": "system@example.test"}
FAILS = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok or not detail else ": " + str(detail)[:600]))
    if not ok:
        FAILS.append(name)


def world(route):
    """The machine login is system; lukas has a good vault; the route names `route`."""
    ACC.mkdir(parents=True, exist_ok=True)
    HOME.mkdir(parents=True, exist_ok=True)
    (ACC / "accounts.tsv").write_text("".join("%s %s\n" % kv for kv in EMAIL.items()))
    (HOME.parent / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL["system"]}}))
    (HOME / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"refreshToken": "login"}}))
    v = ACC / "lukas"
    v.mkdir(exist_ok=True)
    (v / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
        "refreshToken": "x", "refreshTokenExpiresAt": (time.time() + 86400 * 30) * 1000}}))
    (v / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL["lukas"]}}))
    (TMP / "route.json").write_text(json.dumps({"account": route, "at": "2026-12-21T08:10:15-08:00", "by": "test"}))


FAKE = TMP / "fake_claude"
FAKE.write_text('#!/usr/bin/env bash\necho "dir=${CLAUDE_CONFIG_DIR:-} args=$*"\n')
FAKE.chmod(0o755)


def run_shim(*args, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k not in (
        "CLAUDE_CONFIG_DIR", "RM_CLAUDE_ACCOUNT", "RM_UNDER_SELFTEST", "RM_DOOR_NO_LIVE_READS", "RM_SWITCH_PLAN_DIR",
        "RM_ACCOUNT_ROUTE")}
    env.update(RM_ACCOUNT_ROUTE_FILE=str(TMP / "route.json"), RM_ACCOUNTS_DIR=str(ACC), RM_CLAUDE_HOME=str(HOME),
               RM_CLAUDE_JSON=str(HOME.parent / ".claude.json"), RM_REAL_CLAUDE=str(FAKE))
    env.update(env_extra or {})
    r = subprocess.run([str(SHIM), *args], capture_output=True, text=True, env=env, timeout=60)
    return r.stdout.strip(), r.returncode


def test_a_direct_launch_gets_the_route_account():
    world("lukas")
    worker = TMP / "record_claude_argv"
    worker.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$CLAUDE_CONFIG_DIR" "$@"\n')
    worker.chmod(0o755)
    out, rc = run_shim("-p", "hi there", env_extra={"RM_REAL_CLAUDE": str(worker)})
    check("a-direct-launch-gets-the-route-account",
          rc == 0 and out.splitlines() == [str(ACC / "lukas"), "-p", "hi there"], (rc, out))


def test_the_login_route_adds_no_config_dir():
    world("system")
    out, rc = run_shim("-p", "x")
    check("the-login-route-adds-no-config-dir", rc == 0 and out == "dir= args=-p x", (rc, out))


def test_a_caller_config_dir_is_kept():
    world("lukas")
    out, rc = run_shim("-p", "x", env_extra={"CLAUDE_CONFIG_DIR": "/caller/own"})
    check("a-caller-config-dir-is-kept", out == "dir=/caller/own args=-p x", out)


def test_a_bare_env_still_routes():
    """judge_beside passes PATH, HOME and a few more only; a caller may pass less. The route still holds."""
    world("lukas")
    env = dict(RM_ACCOUNT_ROUTE_FILE=str(TMP / "route.json"), RM_ACCOUNTS_DIR=str(ACC), RM_CLAUDE_HOME=str(HOME),
               RM_CLAUDE_JSON=str(HOME.parent / ".claude.json"), RM_REAL_CLAUDE=str(FAKE))
    r = subprocess.run([str(SHIM), "-p", "x"], capture_output=True, text=True, env=env, timeout=60)
    check("a-bare-env-still-routes", r.stdout.strip() == "dir=%s args=-p x" % (ACC / "lukas"), (r.stdout, r.stderr))


def test_auth_reads_the_login():
    world("lukas")
    out, rc = run_shim("auth", "status")
    check("auth-reads-the-login", out == "dir= args=auth status", out)
    out_v, rc_v = run_shim("--version")
    check("version-reads-the-login", rc_v == 0 and out_v == "dir= args=--version", (rc_v, out_v))


def test_fallback_finds_claude_without_rm_real_claude():
    """Without RM_REAL_CLAUDE and with PATH excluding ~/.local/bin, claude_routed.sh resolves $HOME/.local/bin/claude."""
    world("lukas")
    local_claude = HOME.parent / ".local" / "bin" / "claude"
    local_claude.parent.mkdir(parents=True, exist_ok=True)
    local_claude.write_text('#!/usr/bin/env bash\necho "dir=${CLAUDE_CONFIG_DIR:-} args=$*"\n')
    local_claude.chmod(0o755)
    env = dict(HOME=str(HOME.parent), PATH="/usr/bin:/bin",
               RM_ACCOUNT_ROUTE_FILE=str(TMP / "route.json"), RM_ACCOUNTS_DIR=str(ACC),
               RM_CLAUDE_HOME=str(HOME), RM_CLAUDE_JSON=str(HOME.parent / ".claude.json"))
    r = subprocess.run([str(SHIM), "-p", "hi"], capture_output=True, text=True, env=env, timeout=60)
    check("fallback-finds-local-bin-claude",
          r.returncode == 0 and r.stdout.strip() == "dir=%s args=-p hi" % (ACC / "lukas"),
          (r.returncode, r.stdout, r.stderr))


def test_claude_bounded_routes_by_the_same_glue():
    src = (HERE / "claude_bounded.sh").read_text()
    check("claude-bounded-sources-the-one-glue",
          'claude_routed.sh"' in src and 'account_route.py" dir' not in src,
          "claude_bounded.sh must source claude_routed.sh, not repeat its route block")


# Lines that name the claude program but launch no model: each names why it needs no route.
NOT_A_LAUNCH = {      # file -> (why, substrings of its lines that launch no model)
    "src/RimMandrake/rimflow/run_host.py": ("claude --version only (the host facts)", ("--version",)),
    "src/RimMandrake/rimflow/detached_helper.py": ("claude_bin() itself, the binary's place", ("RM_DISPATCHER_CLAUDE",)),
    "src/RimMandrake/rimflow/dispatcher.py": ("claude_exe(), the binary's place for its unit PATH and its probe",
                                              ("RM_DISPATCHER_CLAUDE",)),
    "src/RimMandrake/Utils/launch_permissions.py": ("the regex that finds launch sites", ("NAMES_PROGRAM",)),
    "src/RimMandrake/Utils/account_usage.py": ("the binary's place for account probes (auth status, /usage), each on "
                                               "the account being measured, never the route's", ("RM_CLAUDE_BIN",)),
}
NAMES_CLAUDE = re.compile(
    r"""which\(["']claude["']\)|\.local/bin/claude["')]|DH\.claude_bin\(\)"""
    r"""|["']\.local["']\s*[/,]\s*["']bin["']\s*[/,]\s*["']claude["']"""      # the path built from its parts
    r"""|(?<![\w\])])\[\s*["']claude["']\s*[,\]]""")                              # an argv list; not x["claude"]
# claude_bin() is the binary's place, not a launch, where a unit's PATH is built from its folder
PATH_ONLY = ("unit_path(",)


def unrouted_lines(p, lines):
    """-> ["p:line"] for each line of `lines` (the file p) that runs claude without the route."""
    bad, opens = [], ""
    for i, ln in enumerate(lines, 1):
        code = ln.split("#", 1)[0]
        seen = opens + code.lstrip() if opens else code     # an argv list whose "[" ends the line above
        if code.strip():
            opens = "[" if code.rstrip().endswith("([") or code.rstrip().endswith("= [") else ""
        if NAMES_CLAUDE.search(seen) and "claude_routed" not in code and not any(x in ln for x in PATH_ONLY):
            if p in NOT_A_LAUNCH and any(x in ln for x in NOT_A_LAUNCH[p][1]):
                continue
            bad.append("%s:%d" % (p, i))
    return bad


def test_the_launcher_scan_sees_each_form():
    planted = {
        "argv-list-bare-name": ['subprocess.run(["claude", "-p", prompt])'],
        "argv-list-on-the-next-line": ["subprocess.run([", '    "claude", "-p", prompt])'],
        "split-path-parts": ['exe = Path.home() / ".local" / "bin" / "claude"'],
        "joined-path-parts": ['exe = os.path.join(HOME, ".local", "bin", "claude")'],
        "routed-name-only-in-a-comment": ['exe = shutil.which("claude")  # TODO: claude_routed'],
    }
    for form, lines in planted.items():
        got = unrouted_lines("x.py", lines)
        check("the-scan-flags-" + form, got == ["x.py:%d" % len(lines)], got)
    clean = ['exe = DH.claude_routed()', 'subprocess.run([CLAUDE_ROUTED, "-p", prompt])', 'kind = plan["claude"]',
             'n = RUNGS[1]["claude"]', 'PROVIDERS = ("claude", "codex")', '# subprocess.run(["claude", "-p"])']
    got = unrouted_lines("x.py", clean)
    check("the-scan-passes-lines-that-launch-nothing", not got, got)


def test_every_direct_launcher_routes():
    r = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "src/RimMandrake"], capture_output=True,
                       timeout=120)
    if r.returncode != 0:
        check("every-direct-launcher-routes", False, "could not list files: %s" % r.stderr[:200])
        return
    bad = []
    for p in r.stdout.decode().split("\0"):
        name = os.path.basename(p)
        if not p.endswith(".py") or name.startswith("selftest") or "_accept" in name or "/tests/" in p:
            continue
        try:
            lines = (REPO / p).read_text(errors="replace").splitlines()
        except OSError:
            continue
        bad += unrouted_lines(p, lines)
    check("every-direct-launcher-routes", not bad,
          "%d launch line(s) run claude without the route (use claude_routed.sh): %s" % (len(bad), ", ".join(bad)))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("FAIL %d" % len(FAILS) if FAILS else "PASS")
    sys.exit(1 if FAILS else 0)
