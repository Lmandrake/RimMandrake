#!/usr/bin/env python3
"""selftest: the Claude account is chosen per process, not per machine (page
design/specs/2026-12-20-per-process-accounts/boundary.md). One check per promise, by its name. Scratch vaults, a scratch
~/.claude, a fake claude-account and a fake claude only: it never reads or writes the live route, vaults or logins.

    python3 src/RimMandrake/Utils/selftest_account_route.py
"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="selftest_account_route_"))
for k in ("RM_CLAUDE_ACCOUNT", "CLAUDE_CONFIG_DIR", "RM_ACCOUNT_ROUTE", "RM_ACCOUNT_ROUTE_FILE", "RM_RUN_ACCOUNT"):
    os.environ.pop(k, None)
os.environ.update(RM_SWITCH_PLAN_DIR=str(TMP / "out"), RM_ACCOUNTS_DIR=str(TMP / "accounts"),
                  RM_CLAUDE_HOME=str(TMP / "home" / ".claude"), RM_CLAUDE_JSON=str(TMP / "home" / ".claude.json"),
                  RM_ACCOUNT_PLAN_DIR=str(TMP / "plan"), RM_ACCOUNT_PLAN_SERIES=str(TMP / "no-series.jsonl"),
                  RM_ACCOUNT_USAGE_DIR=str(TMP / "usage"))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import account_route as AR  # noqa: E402
import account_live as AL  # noqa: E402
import account_actuator as ACT  # noqa: E402

FAILS = []
ACC = TMP / "accounts"
HOME = TMP / "home" / ".claude"
EMAIL = {"lukas": "lukas@example.test", "steven": "steven@example.test", "system": "system@example.test"}


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok or not detail else ": " + str(detail)[:400]))
    if not ok:
        FAILS.append(name)


def world():
    """Three accounts; the machine login is system; lukas has a good vault with its own state; steven has none."""
    import shutil
    shutil.rmtree(TMP / "accounts", ignore_errors=True)
    shutil.rmtree(TMP / "home", ignore_errors=True)
    shutil.rmtree(TMP / "out", ignore_errors=True)
    ACC.mkdir(parents=True)
    (ACC / "accounts.tsv").write_text("# test\n" + "".join("%s %s\n" % kv for kv in EMAIL.items()))
    HOME.mkdir(parents=True)
    (HOME.parent / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL["system"]}}))
    (HOME / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"refreshToken": "login"}}))
    (HOME / "settings.json").write_text('{"hooks": {}}')
    (HOME / "CLAUDE.md").write_text("global rules")
    (HOME / "projects" / "slugA").mkdir(parents=True)
    (HOME / "projects" / "slugA" / "home-session.jsonl").write_text("home\n")
    (HOME / "sessions").mkdir()
    v = ACC / "lukas"
    (v / "projects" / "slugA").mkdir(parents=True)
    (v / "projects" / "slugB").mkdir(parents=True)
    (v / "projects" / "slugA" / "lukas-session.jsonl").write_text("lukas a\n")
    (v / "projects" / "slugB" / "other.jsonl").write_text("lukas b\n")
    (v / "sessions").mkdir()
    (v / "sessions" / "4242.json").write_text('{"pid": 4242}')
    (v / "rm-guard").mkdir()
    (v / "rm-guard" / "state").write_text("vault guard")
    (v / "backups").mkdir()
    (v / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
        "refreshToken": "x", "refreshTokenExpiresAt": (time.time() + 86400 * 30) * 1000}}))
    (v / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL["lukas"]}}))
    (ACC / "steven").mkdir()


def dir_cli():
    r = subprocess.run([sys.executable, str(HERE / "account_route.py"), "dir"], capture_output=True, text=True,
                       timeout=60)
    return r.stdout.strip("\n").split("\t")[0], r.stderr, r.returncode


def t_a_new_process_gets_the_route_account():
    n = "a-new-process-gets-the-route-account"
    world()
    AR.write_route("lukas", "test")
    d, why, rc = dir_cli()
    check(n + ": `dir` prints lukas's vault", rc == 0 and d == str(ACC / "lukas"), (rc, d, why))
    rc, got = bounded({})
    check(n + ": claude_bounded.sh exports it as CLAUDE_CONFIG_DIR", rc == 0
          and got.get("CLAUDE_CONFIG_DIR") == str(ACC / "lukas")
          and got.get("RM_CLAUDE_ACCOUNT_ROUTED") == "lukas", (rc, got))


def t_a_direct_launch_gets_the_route_account():
    """claude_routed.sh, run by every launcher that does not go through claude_bounded.sh, from a bare env too."""
    n = "a-direct-launch-gets-the-route-account"
    world()
    AR.write_route("lukas", "test")
    fake = TMP / "fake_claude_direct"
    fake.write_text('#!/bin/bash\necho "${CLAUDE_CONFIG_DIR:-}|$*"\n')
    fake.chmod(0o755)
    bare = {k: os.environ[k] for k in ("RM_SWITCH_PLAN_DIR", "RM_ACCOUNTS_DIR", "RM_CLAUDE_HOME", "RM_CLAUDE_JSON")}
    for label, extra, args, want in (
            ("a bare env runs on lukas's vault", {}, ["-p", "x"], "%s|-p x" % (ACC / "lukas")),
            ("auth reads the login", {}, ["auth", "status"], "|auth status"),
            ("--version reads the login", {}, ["--version"], "|--version"),
            ("a caller's CLAUDE_CONFIG_DIR is kept", {"CLAUDE_CONFIG_DIR": "/own"}, ["-p", "x"], "/own|-p x")):
        r = subprocess.run([str(HERE / "claude_routed.sh"), *args], capture_output=True, text=True, timeout=60,
                           env=dict(bare, RM_REAL_CLAUDE=str(fake), **extra))
        check(n + ": " + label, r.returncode == 0 and r.stdout.strip() == want, (r.returncode, r.stdout, r.stderr))


def t_a_run_named_for_an_account_starts_there():
    """A run whose launch chose another account (a Fable run, by the Fable meters) carries RM_RUN_ACCOUNT: that process
    alone starts there; the route stays where the plan put it."""
    n = "a-run-named-for-an-account-starts-there"
    world()
    fake = TMP / "claude-run"
    fake.write_text('#!/bin/bash\necho "${CLAUDE_CONFIG_DIR:-login}"\n')
    fake.chmod(0o755)

    def run(account):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        return subprocess.run(["bash", str(HERE / "claude_routed.sh"), "-p", "x"], capture_output=True, text=True,
                              timeout=60, env=dict(env, RM_REAL_CLAUDE=str(fake), RM_RUN_ACCOUNT=account)).stdout.strip()
    check(n + ": no route, the run is named for lukas: lukas's vault", run("lukas") == str(ACC / "lukas"), run("lukas"))
    AR.write_route("lukas", "test")
    check(n + ": the route is lukas, the run is named for the login: the login", run("system") == "login", run("system"))
    check(n + ": a run named for an account that cannot carry a process: the route", run("steven") == str(ACC / "lukas"),
          run("steven"))
    check(n + ": the route is not moved", (AR.read_route() or {}).get("account") == "lukas", AR.read_route())


def t_an_inherited_route_off_is_dropped():
    """A selftest started from a login-account resume inherits RM_ACCOUNT_ROUTE=off; its launches must still route."""
    n = "a-new-process-gets-the-route-account"
    r = subprocess.run([sys.executable, "-c", "import os, selftest_account_route; print(os.environ.get('RM_ACCOUNT_ROUTE'))"],
                       cwd=str(HERE), capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, RM_ACCOUNT_ROUTE="off", TMPDIR=str(TMP)))
    check(n + ": the selftest drops an inherited RM_ACCOUNT_ROUTE=off", r.returncode == 0 and r.stdout.strip() == "None",
          (r.returncode, r.stdout, r.stderr))


def t_the_login_account_gets_no_config_dir():
    n = "the-login-account-gets-no-config-dir"
    world()
    d, why, rc = dir_cli()
    check(n + ": no route: `dir` prints nothing", rc == 0 and d == "" and "no route" in why, (rc, d, why))
    AR.write_route("system", "test")
    d, why, rc = dir_cli()
    check(n + ": a route to the login: `dir` prints nothing", rc == 0 and d == "" and "machine login" in why,
          (rc, d, why))
    rc, got = bounded({})
    check(n + ": claude_bounded.sh sets no CLAUDE_CONFIG_DIR", rc == 0 and got.get("AGENT_SEAT") == "selftest"
          and "CLAUDE_CONFIG_DIR" not in got, (rc, got))


def t_a_caller_config_dir_is_kept():
    n = "a-caller-config-dir-is-kept"
    world()
    AR.write_route("lukas", "test")
    rc, got = bounded({"CLAUDE_CONFIG_DIR": str(TMP / "hansolo")})
    check(n + ": a launch with its own CLAUDE_CONFIG_DIR keeps it", rc == 0
          and got.get("CLAUDE_CONFIG_DIR") == str(TMP / "hansolo")
          and "RM_CLAUDE_ACCOUNT_ROUTED" not in got, (rc, got))


def t_an_unusable_vault_falls_back_to_the_login():
    n = "an-unusable-vault-falls-back-to-the-login"
    world()
    AR.write_route("steven", "test")
    d, why, rc = dir_cli()
    check(n + ": a vault with no login: the machine login, with the cause", rc == 0 and d == "" and "no login" in why,
          (rc, d, why))
    rc, got = bounded({})
    check(n + ": a launch on an unusable vault falls back to the login", rc == 0
          and got.get("AGENT_SEAT") == "selftest" and "CLAUDE_CONFIG_DIR" not in got, (rc, got))
    world()
    cred = ACC / "lukas" / ".credentials.json"
    cred.write_text(json.dumps({"claudeAiOauth": {"refreshToken": "x", "refreshTokenExpiresAt": 1000}}))
    AR.write_route("lukas", "test")
    d, why, rc = dir_cli()
    check(n + ": an expired vault login: the machine login", rc == 0 and d == "" and "expired" in why, (rc, d, why))
    world()
    (ACC / "lukas" / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": "else@example.test"}}))
    AR.write_route("lukas", "test")
    d, why, rc = dir_cli()
    check(n + ": a vault holding another email: the machine login", rc == 0 and d == "" and "registry says" in why,
          (rc, d, why))
    (TMP / "out" / "route.json").write_text("{not json")
    d, why, rc = dir_cli()
    check(n + ": an unreadable route file: the machine login", rc == 0 and d == "" and "no route" in why, (rc, d, why))
    rc, got = bounded({})
    check(n + ": a launch on an unreadable route file falls back to the login", rc == 0
          and got.get("AGENT_SEAT") == "selftest" and "CLAUDE_CONFIG_DIR" not in got, (rc, got))


def t_a_vault_shares_the_state():
    n = "a-vault-shares-the-state"
    world()
    res = AR.share("lukas", users_fn=lambda a: [])
    v = ACC / "lukas"
    check(n + ": share reports ok", res["ok"], res)
    for name in ("projects", "sessions", "rm-guard", "settings.json", "CLAUDE.md"):
        p = v / name
        check(n + ": %s is a link to ~/.claude's" % name, p.is_symlink() and os.path.realpath(p) ==
              os.path.realpath(HOME / name), (p, os.path.realpath(p) if p.exists() else None))
    for name in (".credentials.json", ".claude.json", "backups"):
        p = v / name
        check(n + ": %s stays the vault's own" % name, p.exists() and not p.is_symlink(), p)
    check(n + ": the vault's transcripts are merged into ~/.claude with nothing lost",
          (HOME / "projects" / "slugA" / "lukas-session.jsonl").read_text() == "lukas a\n"
          and (HOME / "projects" / "slugA" / "home-session.jsonl").read_text() == "home\n"
          and (HOME / "projects" / "slugB" / "other.jsonl").read_text() == "lukas b\n"
          and (HOME / "sessions" / "4242.json").exists())
    check(n + ": an entry only the vault had is moved to ~/.claude", (HOME / "rm-guard" / "state").read_text()
          == "vault guard")
    world()
    (HOME / "rm-guard").mkdir()
    (HOME / "rm-guard" / "state").write_text("home guard")
    AR.share("lukas", users_fn=lambda a: [])
    check(n + ": a clash keeps both", (HOME / "rm-guard" / "state").read_text() == "home guard"
          and (HOME / "rm-guard" / "state.from-lukas").read_text() == "vault guard")
    res = AR.share("lukas", users_fn=lambda a: [1 / 0])
    check(n + ": a second share has nothing to merge and asks no census", res["ok"] and not res["merged"], res)
    link = ACC / "lukas" / "settings.json"     # Claude Code rewrites a file by rename: the link becomes a real file
    link.unlink()
    link.write_text('{"newer": true}')
    os.utime(link, (time.time() + 60, time.time() + 60))
    AR.share("lukas", users_fn=lambda a: [])
    check(n + ": a top-level file rewritten through the link: the newer wins, no copy is added",
          (HOME / "settings.json").read_text() == '{"newer": true}' and link.is_symlink()
          and not list(HOME.glob("settings.json.from-*")), sorted(p.name for p in HOME.iterdir()))
    link.unlink()
    link.write_text('{"older": true}')
    os.utime(link, (time.time() - 3600, time.time() - 3600))
    AR.share("lukas", users_fn=lambda a: [])
    check(n + ": an older rewrite is dropped", (HOME / "settings.json").read_text() == '{"newer": true}'
          and link.is_symlink() and not list(HOME.glob("settings.json.from-*")))


def t_a_lock_or_a_half_written_file_is_never_shared():
    """2026-12-31 on Guardian: share() ran while a refresh of ~/.claude's login held .oauth_refresh.lock, and linked it.
    The lock went, the link stayed and led nowhere, and no process on that vault could take its own refresh lock."""
    n = "a-lock-or-a-half-written-file-is-never-shared"
    names = (".oauth_refresh.lock", ".oauth_refresh.lock.owner", "history.jsonl.lock", ".claude.json.tmp.48342.c744909cf291")
    world()
    v = ACC / "lukas"
    for x in names:
        (HOME / x).write_text("held by ~/.claude")
    AR.share("lukas", users_fn=lambda a: [])
    check(n + ": one that stands in ~/.claude gets no link in the vault",
          not [x for x in names if os.path.lexists(v / x)], [x for x in names if os.path.lexists(v / x)])
    check(n + ": the lasting entries are still linked", (v / "settings.json").is_symlink())
    for x in names:
        (HOME / x).unlink()
        if not os.path.lexists(v / x):
            os.symlink(HOME / x, v / x)
    AR.share("lukas", users_fn=lambda a: [4242])
    check(n + ": a link that an earlier share left is taken away, also while a process uses the vault",
          not [x for x in names if os.path.lexists(v / x)], [x for x in names if os.path.lexists(v / x)])
    os.mkdir(v / ".oauth_refresh.lock")                     # what Claude Code does: EEXIST on a link that leads nowhere
    AR.share("lukas", users_fn=lambda a: [])
    check(n + ": the vault's own lock stays its own and never lands in ~/.claude",
          (v / ".oauth_refresh.lock").is_dir() and not (v / ".oauth_refresh.lock").is_symlink()
          and not os.path.lexists(HOME / ".oauth_refresh.lock"))


def t_the_user_mcp_servers_follow():
    n = "the-user-mcp-servers-follow"
    world()
    (HOME.parent / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL["system"]},
                                                          "mcpServers": {"chrome-mine": {"command": "x"}}}))
    AR.share("lukas", users_fn=lambda a: [4242])
    vj = json.loads((ACC / "lukas" / ".claude.json").read_text())
    check(n + ": the user MCP servers are not written into a vault in use", not vj.get("mcpServers"), vj)
    AR.share("lukas", users_fn=lambda a: [])
    vj = json.loads((ACC / "lukas" / ".claude.json").read_text())
    check(n + ": the user MCP servers are copied into the idle vault's own .claude.json, its login kept",
          vj.get("mcpServers") == {"chrome-mine": {"command": "x"}}
          and vj["oauthAccount"]["emailAddress"] == EMAIL["lukas"], vj)


def t_a_vault_keeps_the_onboarding_state():
    # 2026-12-21 Archmagi [measured]: the 09:13 PST Fleet launch ran on the route's vault (CLAUDE_CONFIG_DIR
    # ~/.claude-accounts/lukas), whose .claude.json had no hasCompletedOnboarding: every window opened on Claude Code's
    # "Welcome" screen. Danger guarded: an unattended window waits on a first-run screen nobody answers.
    n = "a-vault-keeps-the-onboarding-state"
    world()
    (HOME.parent / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL["system"]},
                                                          "hasCompletedOnboarding": True, "lastOnboardingVersion": "2.1.9",
                                                          "theme": "dark", "bypassPermissionsModeAccepted": True}))
    check(n + ": a vault with no onboarding state is named by check", "lukas" in AR.lacking(), AR.lacking())
    rc_before = subprocess.run([sys.executable, str(HERE / "account_route.py"), "check"],
                               capture_output=True, text=True, timeout=60)
    check(n + ": `account_route.py check` exits 1 naming the lacking vault",
          rc_before.returncode == 1 and "lukas" in rc_before.stdout, (rc_before.returncode, rc_before.stdout, rc_before.stderr))
    AR.share("lukas", users_fn=lambda a: [4242])
    vj = json.loads((ACC / "lukas" / ".claude.json").read_text())
    check(n + ": nothing is written into a vault in use", "hasCompletedOnboarding" not in vj, vj)
    AR.share("lukas", users_fn=lambda a: [])
    vj = json.loads((ACC / "lukas" / ".claude.json").read_text())
    check(n + ": the idle vault gets the login's onboarding state, its own login kept",
          vj.get("hasCompletedOnboarding") is True and vj.get("lastOnboardingVersion") == "2.1.9"
          and vj.get("theme") == "dark" and vj.get("bypassPermissionsModeAccepted") is True
          and vj["oauthAccount"]["emailAddress"] == EMAIL["lukas"], vj)
    check(n + ": check no longer names it", "lukas" not in AR.lacking(), AR.lacking())
    rc_after = subprocess.run([sys.executable, str(HERE / "account_route.py"), "check"],
                              capture_output=True, text=True, timeout=60)
    check(n + ": `account_route.py check` exits 0 once vaults hold the state",
          rc_after.returncode == 0, (rc_after.returncode, rc_after.stdout, rc_after.stderr))
    (ACC / "lukas" / ".claude.json").write_text(json.dumps({**vj, "theme": "light", "lastOnboardingVersion": "2.9.0",
                                                            "bypassPermissionsModeAccepted": False}))
    AR.share("lukas", users_fn=lambda a: [])
    vj = json.loads((ACC / "lukas" / ".claude.json").read_text())
    check(n + ": a value the vault already holds is kept",
          vj["theme"] == "light" and vj["lastOnboardingVersion"] == "2.9.0"
          and vj["bypassPermissionsModeAccepted"] is False, vj)


def t_no_merge_under_a_live_process():
    n = "no-merge-under-a-live-process"
    world()
    res = AR.share("lukas", users_fn=lambda a: [4242])
    v = ACC / "lukas"
    check(n + ": share says not ok, and why", not res["ok"] and "4242" in res["why"], res)
    check(n + ": the vault's other own folders stay real", (v / "rm-guard").is_dir()
          and not (v / "rm-guard").is_symlink() and (v / "rm-guard" / "state").read_text() == "vault guard")
    check(n + ": the missing user files are still linked", (v / "settings.json").is_symlink() and
          (v / "CLAUDE.md").is_symlink())


def t_a_vault_in_use_shares_sessions_and_transcripts():
    # 2026-12-23 Archmagi [measured]: the plan routed to steven while HanSolo runs used that vault, so its sessions/ and
    # projects/ stayed its own. The restarted Conductor window started there, the Dispatcher (which reads ~/.claude)
    # never saw it and failed the restart (incident seats-20261223143654).
    n = "a-vault-in-use-shares-sessions-and-transcripts"
    world()
    v = ACC / "lukas"
    mine = v / "projects" / "slugA" / "lukas-session.jsonl"
    held = open(mine, "a")                                   # a live process holds its transcript open
    (HOME / "projects" / "slugA" / "both.jsonl").write_text("home copy\n")
    (v / "projects" / "slugA" / "both.jsonl").write_text("vault copy, newer\n")
    os.utime(HOME / "projects" / "slugA" / "both.jsonl", (time.time() - 3600, time.time() - 3600))
    real_rename = os.rename

    def late_writer(src, dst, *a, **k):                      # writes that land between the first pass and the swap
        if Path(src) == v / "sessions":
            (v / "sessions" / "9999.json").write_text('{"pid": 9999}')
            (v / "sessions" / "tmp").write_text('{"pid": 4242, "status": "idle"}')
            os.replace(v / "sessions" / "tmp", v / "sessions" / "4242.json")
            os.utime(v / "sessions" / "4242.json", (time.time() + 60, time.time() + 60))
        return real_rename(src, dst, *a, **k)

    os.rename = late_writer
    try:
        res = AR.share("lukas", users_fn=lambda a: [4242])
    finally:
        os.rename = real_rename
    for name in ("sessions", "projects"):
        p = v / name
        check(n + ": %s is a link to ~/.claude's while the vault is in use" % name,
              p.is_symlink() and os.path.realpath(p) == os.path.realpath(HOME / name), res)
    held.write("after\n")
    held.close()
    with open(mine, "a") as f:                                # and one that appends by the old path
        f.write("by path\n")
    check(n + ": the transcript a process holds stays one file",
          (HOME / "projects" / "slugA" / "lukas-session.jsonl").read_text() == "lukas a\nafter\nby path\n",
          (HOME / "projects" / "slugA" / "lukas-session.jsonl").read_text())
    check(n + ": every transcript and session is in ~/.claude",
          (HOME / "projects" / "slugB" / "other.jsonl").read_text() == "lukas b\n"
          and (HOME / "projects" / "slugA" / "home-session.jsonl").read_text() == "home\n")
    check(n + ": a session written between the pass and the swap is not lost",
          (HOME / "sessions" / "9999.json").exists()
          and "idle" in (HOME / "sessions" / "4242.json").read_text()
          and not list((HOME / "sessions").glob("4242.json.from-*")), sorted(os.listdir(HOME / "sessions")))
    asides = sorted((HOME / "projects" / "slugA").glob("both.jsonl.from-lukas*"))
    check(n + ": a clash keeps both, the newer under the name, once",
          (HOME / "projects" / "slugA" / "both.jsonl").read_text() == "vault copy, newer\n"
          and [a.read_text() for a in asides] == ["home copy\n"], asides)
    check(n + ": no working folder is left", not list(ACC.glob(".shared-*")), list(ACC.glob(".shared-*")))
    res = AR.share("lukas", users_fn=lambda a: [])
    check(n + ": the idle share then merges the rest", res["ok"] and (v / "rm-guard").is_symlink(), res)


def t_a_real_skills_folder_in_a_vault_becomes_the_link():
    # 2026-12-23 Archmagi [measured]: Claude Code had made ~/.claude-accounts/steven/skills by itself (synced/ and
    # .trash/ only) before the vault was shared. share() left it real while the vault was in use, so every window routed
    # there had no personal skill: the Conductor's question-card answered "Unknown skill".
    n = "a-real-skills-folder-in-a-vault-becomes-the-link"
    v = ACC / "lukas"

    def skill(folder, text):
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(text)

    for label, users in (("in use", [4242]), ("idle", [])):
        world()
        repo = TMP / "home" / "owning_repo"
        skill(repo / "question-card", "the repo's")
        skill(repo / "handoff", "the repo's")
        (HOME / "skills").mkdir()
        for s in ("question-card", "handoff"):
            (HOME / "skills" / s).symlink_to(repo / s)
        skill(HOME / "skills" / "synced" / "acc-system" / "pdf", "system's")
        skill(v / "skills" / "synced" / "acc-lukas" / "pdf", "lukas's")
        skill(v / "skills" / ".trash" / "1-x" / "old", "trash")
        skill(v / "skills" / "only-here", "only the vault")
        skill(v / "skills" / "handoff", "the vault's own copy")
        (v / "skills" / "question-card").symlink_to(repo / "question-card")
        res = AR.share("lukas", users_fn=lambda a: users)
        p = v / "skills"
        check(n + ": %s: the folder is a link to ~/.claude's" % label,
              p.is_symlink() and os.path.realpath(p) == os.path.realpath(HOME / "skills"), res)
        check(n + ": %s: a personal skill is seen through the vault" % label,
              (p / "question-card" / "SKILL.md").is_file() and (p / "handoff" / "SKILL.md").read_text() == "the repo's",
              sorted(os.listdir(p)))
        kept = {q: (HOME / "skills" / q).read_text() for q in (
            "synced/acc-system/pdf/SKILL.md", "synced/acc-lukas/pdf/SKILL.md", ".trash/1-x/old/SKILL.md",
            "only-here/SKILL.md") if (HOME / "skills" / q).is_file()}
        check(n + ": %s: what only the vault held is kept" % label,
              list(kept.values()) == ["system's", "lukas's", "trash", "only the vault"], kept)
        own = HOME / "skills.from-lukas" / "handoff" / "SKILL.md"
        check(n + ": %s: a skill both hold stays ~/.claude's; the vault's copy is kept beside the skills folder" % label,
              own.is_file() and own.read_text() == "the vault's own copy"
              and not list((HOME / "skills").glob("*.from-*")), sorted(os.listdir(HOME)))
        check(n + ": %s: nothing is written into the repo a skill links to" % label,
              sorted(str(q.relative_to(repo)) for q in repo.rglob("*") if q.is_file())
              == ["handoff/SKILL.md", "question-card/SKILL.md"]
              and (repo / "handoff" / "SKILL.md").read_text() == "the repo's", sorted(repo.rglob("*")))
        check(n + ": %s: no working folder is left" % label, not list(ACC.glob(".shared-*")), list(ACC.glob(".shared-*")))


def t_a_resume_starts_on_its_sessions_account():
    # 2026-12-23 [measured]: Claude Code 2.1.352 refuses `-p --resume` on another account than the session's own
    # ("This session was started with another account"): the fresh reader's repair, read on lukas, failed on the route.
    n = "a-resume-starts-on-its-sessions-account"
    world()
    uid = {"lukas": "11111111-1111-1111-1111-111111111111", "system": "22222222-2222-2222-2222-222222222222"}
    (ACC / "lukas" / ".claude.json").write_text(json.dumps(
        {"oauthAccount": {"emailAddress": EMAIL["lukas"], "accountUuid": uid["lukas"]}}))
    (HOME.parent / ".claude.json").write_text(json.dumps(
        {"oauthAccount": {"emailAddress": EMAIL["system"], "accountUuid": uid["system"]}}))
    t = TMP / "session.jsonl"

    def said(*uuids, extra=""):
        t.write_text("".join(json.dumps({"attachment": {"accountUuid": u}}, separators=(",", ":")) + "\n"
                             for u in uuids) + extra)
        return AR.resume_env({"CLAUDE_CONFIG_DIR": "/elsewhere", "KEEP": "1"}, t)

    env = said(uid["lukas"])
    check(n + ": a session of a vault account starts on that vault",
          env.get("CLAUDE_CONFIG_DIR") == str(ACC / "lukas") and env.get("KEEP") == "1", env)
    env = said(uid["lukas"], uid["system"])
    check(n + ": a session of the login account starts on the login, never rerouted",
          "CLAUDE_CONFIG_DIR" not in env and env.get("RM_ACCOUNT_ROUTE") == "off", env)
    AR.write_route("lukas", "test")
    fake = TMP / "fake_claude_resume"
    fake.write_text('#!/bin/bash\necho "${CLAUDE_CONFIG_DIR:-}|$*"\n')
    fake.chmod(0o755)
    bare = {k: os.environ[k] for k in ("RM_SWITCH_PLAN_DIR", "RM_ACCOUNTS_DIR", "RM_CLAUDE_HOME", "RM_CLAUDE_JSON")}
    r = subprocess.run([str(HERE / "claude_routed.sh"), "-p", "--resume", "sid"], capture_output=True, text=True,
                       timeout=60, env=dict(bare, RM_REAL_CLAUDE=str(fake), **env))
    check(n + ": claude_routed.sh honours RM_ACCOUNT_ROUTE=off and stays on the login despite the route",
          r.returncode == 0 and r.stdout.strip() == "|-p --resume sid", (r.returncode, r.stdout, r.stderr))
    quoted = json.dumps({"message": {"content": '"accountUuid":"%s"' % uid["lukas"]}}) + "\n"
    for label, got in (("an unknown account", said("33333333-3333-3333-3333-333333333333")),
                       ("a transcript that names no account", said(extra=quoted)),
                       ("no transcript", AR.resume_env({"CLAUDE_CONFIG_DIR": "/elsewhere", "KEEP": "1"},
                                                       TMP / "none.jsonl"))):
        check(n + ": %s gives no environment: the caller starts fresh" % label, got is None, got)
    (ACC / "lukas" / ".credentials.json").write_text("{}")
    env = said(uid["lukas"])
    check(n + ": a session account whose vault cannot carry a process gives none too", env is None, env)


def t_a_resume_on_another_account_starts_fresh():
    """The one reading; each caller's own command line is run in rimflow/selftest_resume_other_account.py."""
    world()
    n = "a-resume-on-another-account-starts-fresh"
    uid = {"lukas": "11111111-1111-1111-1111-111111111111", "system": "22222222-2222-2222-2222-222222222222"}
    for path, a in ((ACC / "lukas" / ".claude.json", "lukas"), (HOME.parent / ".claude.json", "system")):
        path.write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL[a], "accountUuid": uid[a]}}))
    t = TMP / "owned.jsonl"

    def owned(account):
        t.write_text('{"type":"session-owner","accountUuid":"%s"}\n' % uid.get(account, account))
        return t

    check(n + ": a test world with no route is not asked", AR.resume_elsewhere(owned("lukas")) == (None, None))
    AR.write_route("lukas", "test")
    check(n + ": the session's own account resumes, and is named", AR.resume_elsewhere(owned("lukas")) == (None, "lukas"))
    why, here = AR.resume_elsewhere(owned("system"))
    check(n + ": another account is said with both names", here == "lukas"
          and why == "the session began on account system, this run is on lukas", why)
    check(n + ": the account of this run alone is the one compared", AR.resume_elsewhere(owned("system"), "system")
          == (None, "system"))
    for label, path in (("a session that names no known account", owned("33333333-3333-3333-3333-333333333333")),
                        ("no transcript", None), ("a transcript that is gone", TMP / "gone.jsonl")):
        why, _ = AR.resume_elsewhere(path)
        check(n + ": %s counts as another account" % label, "began on account UNMEASURED" in str(why), why)


def fake_switcher(live):
    calls = TMP / "calls.txt"
    calls.write_text("")
    route_snap = TMP / "route_at_start.json"
    route_snap.unlink(missing_ok=True)
    (TMP / "live.txt").write_text(live)
    sw = TMP / "claude-account"
    sw.write_text("#!/bin/sh\necho \"$@\" >> %s\n[ \"$1\" = use ] && echo \"$2\" > %s\n"
                  "[ \"$1\" = fleet-start ] && [ -f %s ] && cp %s %s\n"
                  "if [ \"$1\" = \"--json\" ]; then "
                  "echo '{\"live\": \"'$(cat %s)'\", \"machine\": \"testbox\", \"armed\": true}'; fi\nexit 0\n"
                  % (calls, TMP / "live.txt", TMP / "out" / "route.json", TMP / "out" / "route.json", route_snap, TMP / "live.txt"))
    sw.chmod(sw.stat().st_mode | stat.S_IEXEC)
    ACT.CA = str(sw)
    return calls


def switch_pass(to):
    """One actuator pass whose decision is a switch from system to `to` at system's line, no run live."""
    calls = fake_switcher("system")
    meter = {"system": {"source": "MEASURED", "week_pct_left": 1, "age_min": 1, "stale": False},
             to: {"source": "MEASURED", "week_pct_left": 53, "age_min": 1, "stale": False}}

    def decide(_m, live, _now, _p, _s, _mk, **_kw):
        return {"do": "switch", "to": to, "under": True, "account": live, "pct_left": 1, "line": 1,
                "key": ACT.switch_key(live, to, meter[to]), "why": "system at its line"}
    import account_plan as AP
    numbers = AP.legacy_view(AP.first_plan(), {"now": time.time(), "rows": meter})
    ACT.check(decide, lambda: numbers, meter_fn=lambda: meter, poll_fn=lambda: None, runs_fn=lambda: [])
    return [ln.split()[0] for ln in calls.read_text().splitlines() if ln.split() and ln.split()[0] != "--json"]


def t_the_plan_switch_writes_the_route_not_use():
    n = "the-plan-switch-writes-the-route-not-use"
    world()
    acts = switch_pass("lukas")
    check(n + ": no `claude-account use` and no fleet-stop: the machine-wide kill is gone",
          "use" not in acts and "fleet-stop" not in acts, acts)
    r = AR.read_route()
    check(n + ": the route names lukas", (r or {}).get("account") == "lukas" and (r or {}).get("by") == "plan", r)
    last = json.loads((TMP / "out" / "log.jsonl").read_text().splitlines()[-1])
    check(n + ": the pass logs a route act, which stop_resume never reads as a kill", "route" in (last.get("result") or {})
          and "use" not in (last.get("result") or {}), last)
    sys.path.insert(0, str(HERE.parent / "rimflow"))
    import stop_resume as SR
    check(n + ": stop_resume finds no stop event in it", SR.stop_events(plan_dir=str(TMP / "out"),
                                                                       acct_log=str(TMP / "none.jsonl")) == [])
    # 2026-12-23: the plan switched while HanSolo runs used the target vault. A usable vault in use takes the route
    # too, although `share` there answers not ok (its own state waits).
    world()
    real_share = AR.share
    AR.share = lambda a, users_fn=None: real_share(a, users_fn=lambda _a: [4242])
    try:
        res = AR.share("lukas")
        acts = switch_pass("lukas")
    finally:
        AR.share = real_share
    r = AR.read_route()
    check(n + ": a target vault in use still gets the route, never `use` or fleet-stop",
          not res["ok"] and "use" not in acts and "fleet-stop" not in acts and (r or {}).get("account") == "lukas",
          (res, acts, r))


def t_a_route_switch_from_a_stopped_fleet_starts_it():
    # 2026-12-21 Archmagi [measured]: the plan fleet-stopped every window at 08:00:48 PST; at 08:10:15 it switched to
    # lukas by the route ("no process stopped"), dropped its stop record, and nothing started the Fleet again: the owner
    # found no windows. Danger guarded: a fleet stopped by the plan stays down after an account takes over.
    n = "a-route-switch-from-a-stopped-fleet-starts-it"
    world()
    ACT.save_state({"stopped": {"account": "system", "at": "2026-12-21T08:00:48-08:00"}})
    acts = switch_pass("lukas")
    r = AR.read_route()
    at_start = json.loads((TMP / "route_at_start.json").read_text()) if (TMP / "route_at_start.json").exists() else None
    check(n + ": the switch writes the route before starting the fleet",
          "fleet-start" in acts and "use" not in acts and (r or {}).get("account") == "lukas"
          and (at_start or {}).get("account") == "lukas", (acts, r, at_start))
    check(n + ": and the stop record is gone", "stopped" not in ACT.load_state(), ACT.load_state())
    world()
    acts = switch_pass("lukas")
    check(n + ": a switch under a running fleet starts nothing", "fleet-start" not in acts, acts)


def t_the_old_switch_stays_the_fallback():
    n = "the-old-switch-stays-the-fallback"
    world()
    acts = switch_pass("steven")
    check(n + ": a target with no vault login gets `claude-account use`", "use" in acts, acts)
    check(n + ": and no route is written", AR.read_route() is None, AR.read_route())


def t_local_readers_see_the_route():
    n = "local-readers-see-the-route"
    world()
    fake_switcher("system")
    AR.write_route("lukas", "test")
    st = AL.status_of(AL.read(exe_path=ACT.CA))
    check(n + ": live reads lukas, login keeps system", st.get("live") == "lukas" and st.get("login") == "system", st)
    check(n + ": a remote or seamed read is not overlaid", AL.name_of(AL.read(exe_path=ACT.CA, run=lambda a, t: (
        0, json.dumps({"live": "system"})))) == "system")
    saved = {k: os.environ.pop(k, None) for k in ("RM_SWITCH_PLAN_DIR", "RM_UNDER_SELFTEST", "RM_DOOR_NO_LIVE_READS")}
    orig_live = AR.LIVE_PLAN_DIR
    AR.LIVE_PLAN_DIR = str(TMP / "out")
    try:
        check(n + ": without test-world vars, route_file reads the live route",
              AR.route_file() == TMP / "out" / "route.json", AR.route_file())
        os.environ["RM_CLAUDE_ACCOUNT"] = ACT.CA
        check(n + ": a test world with its own switcher and no plan dir reads no live route", AR.route_file() is None)
        os.environ.pop("RM_CLAUDE_ACCOUNT")
        os.environ["RM_DOOR_NO_LIVE_READS"] = "1"
        check(n + ": under the door guard with no plan dir, route_file reads no live route", AR.route_file() is None,
              AR.route_file())
        check(n + ": under the door guard, account_live.read(exe_path=...) is not overlaid by a live route",
              AL.name_of(AL.read(exe_path=ACT.CA)) == "system", AL.status_of(AL.read(exe_path=ACT.CA)))
    finally:
        AR.LIVE_PLAN_DIR = orig_live
        os.environ.pop("RM_CLAUDE_ACCOUNT", None)
        os.environ.pop("RM_DOOR_NO_LIVE_READS", None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


BLANK = {"claudeAiOauth": {"accessToken": "", "refreshToken": "", "expiresAt": 0}, "mcpOAuth": {}}


def t_a_blank_login_is_no_login():
    """2026-12-22 on Archmagi: ~/.claude's login was blank and ~/.claude.json still named system, whose good login was
    in its vault: a route to system would have started every process on the blank login."""
    n = "a-blank-login-is-no-login"
    world()
    v = ACC / "system"
    v.mkdir(exist_ok=True)
    (v / ".credentials.json").write_text((ACC / "lukas" / ".credentials.json").read_text())
    (v / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL["system"]}}))
    for label, body in (("blanked", BLANK), ("logged out (no claudeAiOauth)", {"mcpOAuth": {}}), ("no file", None)):
        cred = HOME / ".credentials.json"
        cred.unlink(missing_ok=True)
        if body is not None:
            cred.write_text(json.dumps(body))
        check(n + ": %s: login() names nobody" % label, AR.login() is None and AR.login_blank(), AR.login())
    AR.write_route("system", "test")
    d, why, _rc = dir_cli()
    check(n + ": a route to that account goes to its vault", d == str(v), (d, why))
    check(n + ": an old process on ~/.claude is still counted by the name there",
          AR.census(pids_fn=lambda: [1], env_fn=lambda p: (None, True)) == {"system": [1]})
    (HOME / ".credentials.json").write_text("not json")
    check(n + ": a file that cannot be read is not called blank", not AR.login_blank() and AR.login() == "system")
    (HOME / ".credentials.json").write_text(json.dumps(BLANK))
    fake_switcher("")
    AR.write_route("lukas", "test")
    ans = AL.read(exe_path=ACT.CA)
    check(n + ": the switcher names no live account, the route does: live is the route's account",
          AL.name_of(ans) == "lukas" and AL.status_of(ans).get("login") is None, ans)
    AR.route_file().unlink()
    check(n + ": no route either: empty, never a name", AL.read(exe_path=ACT.CA).kind == "empty")


def t_the_stores_in_use_are_named():
    n = "the-stores-in-use-are-named"
    world()
    AR.write_route("lukas", "test")
    procs = lambda: [(1, None), (2, str(ACC / "lukas")), (3, "/elsewhere"), (4, str(ACC / "steven"))]
    got = [(s["account"], s["dir"], s["route"], s["pids"]) for s in AR.stores(procs)]
    check(n + ": the route's store first, then each that a process runs on", got == [
        ("lukas", str(ACC / "lukas"), True, [2]), ("system", "", False, [1]),
        ("steven", str(ACC / "steven"), False, [4])], got)
    got = [(s["account"], s["dir"]) for s in AR.stores(lambda: [])]
    check(n + ": a ~/.claude that nothing uses is not one of them", got == [("lukas", str(ACC / "lukas"))], got)


def t_a_process_is_counted_by_its_account():
    n = "a-process-is-counted-by-its-account"
    world()
    envs = {1: (None, True), 2: (str(ACC / "lukas"), True), 3: (str(ACC / "lukas") + "/", True), 4: (None, False),
            5: ("/elsewhere", True), 6: (str(HOME), True)}
    c = AR.census(pids_fn=lambda: sorted(envs), env_fn=lambda p: envs[p])
    check(n + ": by vault, login, unreadable and other", c == {"system": [1, 6], "lukas": [2, 3], "unreadable": [4],
                                                                "other:/elsewhere": [5]}, c)


def t_an_ending_account_stops_only_its_own():
    n = "an-ending-account-stops-only-its-own"
    world()
    AR.write_route("lukas", "test")
    procs = [{"pid": 1, "account": "system", "seat": "BENCH", "unit": "rm-detached-a"},
             {"pid": 2, "account": "lukas", "seat": "BENCH", "unit": "rm-detached-b"},
             {"pid": 3, "account": "system", "seat": "SERVER", "unit": None},
             {"pid": 4, "account": "system", "seat": None, "unit": None},
             {"pid": 5, "account": "steven", "seat": None, "unit": "rm-detached-c"},
             {"pid": 6, "account": "unreadable", "seat": None, "unit": "rm-detached-d"}]
    meter = {"system": {"source": "MEASURED", "week_pct_left": 1, "age_min": 1, "stale": False},
             "lukas": {"source": "MEASURED", "week_pct_left": 0.5, "age_min": 1, "stale": False},
             "steven": {"source": "MEASURED", "week_pct_left": 40, "age_min": 1, "stale": False}}
    killed, moved = [], []
    plan = {"account_end": {"emergency_pct": 1}}
    out = ACT.route_guard(meter, plan, procs_fn=lambda: procs, kill=lambda pid, sig: killed.append(pid),
                          move_seat=lambda seats, to: moved.append((seats, to)) or "SERVER ready")
    check(n + ": only the detached run of the account at its emergency line is stopped", killed == [1], killed)
    check(n + ": the route account's run, HanSolo or a hand session, a seat window, an account with room and an "
          "unreadable process are never stopped", 2 not in killed and 3 not in killed and 4 not in killed
          and 5 not in killed and 6 not in killed, killed)
    check(n + ": the seat window on the other account is handed to the seat move", moved == [([("SERVER", 3, "system")],
                                                                                              "lukas")], moved)
    sys.path.insert(0, str(HERE.parent / "rimflow"))
    import stop_resume as SR
    ev = SR.stop_events(plan_dir=str(TMP / "out"), acct_log=str(TMP / "none.jsonl"))
    check(n + ": the stop is a stop event stop_resume carries on", [e["kind"] for e in ev] == ["stop"], ev)
    killed.clear()
    meter["system"]["week_pct_left"] = 2
    ACT.route_guard(meter, plan, procs_fn=lambda: procs, kill=lambda pid, sig: killed.append(pid),
                    move_seat=lambda seats, to: None)
    check(n + ": above the emergency line a run keeps its account", killed == [], killed)
    (TMP / "out" / "route.json").unlink()
    check(n + ": with no route in force the guard does nothing", ACT.route_guard(
        meter, plan, procs_fn=lambda: 1 / 0) is None)


def t_one_seat_moves_at_a_time():
    n = "one-seat-moves-at-a-time"
    world()
    sys.path.insert(0, str(HERE.parent / "rimflow"))
    os.environ["RM_DISPATCHER_STATE"] = str(TMP / "dispatcher")
    import seat_restart as SRT
    import reset_mode as RMODE
    saved = (SRT._read_schedule, SRT.config, SRT.session_file, SRT._tick_soon)
    sids = {3: "sid-server", 7: "sid-hestia"}
    SRT._read_schedule = lambda: ({}, None)
    SRT.config = lambda sch: {"SERVER": {"kind": "seat"}, "HESTIA": {"kind": "seat"}}
    SRT.session_file = lambda pid: {"sessionId": sids.get(pid)}
    SRT._tick_soon = lambda *a: None
    try:
        seats = [("HESTIA", 7, "system"), ("SERVER", 3, "system")]
        first = ACT.move_one_seat(seats, "lukas")
        root = str(TMP / "dispatcher")
        check(n + ": the first seat is set ready", first.startswith("HESTIA ready")
              and RMODE.read("HESTIA", "sid-hestia", root)["mode"] == RMODE.READY, first)
        again = ACT.move_one_seat(seats, "lukas")
        check(n + ": the next waits while the first is still on its old window", "waits" in again
              and RMODE.read("SERVER", "sid-server", root)["mode"] == RMODE.AUTO, again)
        nxt = ACT.move_one_seat([("SERVER", 3, "system")], "lukas")
        check(n + ": once the first has moved the next is set ready", nxt.startswith("SERVER ready"), nxt)
    finally:
        SRT._read_schedule, SRT.config, SRT.session_file, SRT._tick_soon = saved
    m = lambda mode: {"mode": lambda s, c: {"mode": mode, "at": 1.0}}  # noqa: E731
    check(n + ": a non-Conductor seat reads ready", SRT._mode("SERVER", {"kind": "seat"}, m("ready"),
                                                              {"sessionId": "x"})["mode"] == RMODE.READY)
    check(n + ": a non-Conductor seat never reads hold", SRT._mode("SERVER", {"kind": "seat"}, m("hold"),
                                                                    {"sessionId": "x"})["mode"] == RMODE.AUTO)
    check(n + ": the Conductor still reads hold", SRT._mode("BENCH", {"kind": "conductor"}, m("hold"),
                                                             {"sessionId": "x"})["mode"] == RMODE.HOLD)


def t_another_machine_switches_per_process():
    n = "another-machine-switches-per-process"
    import account_plan_machines as MS
    import probe_result as PR
    calls = []
    real_run = MS.subprocess.run
    MS.subprocess.run = lambda argv, **k: calls.append(argv) or subprocess.CompletedProcess(argv, 0, "switched", "")
    try:
        sw_seen = []
        ok, said = MS.switch_machine("box-wsl", "box", "lukas",
                                     step=lambda a, args, t: (sw_seen.append((a, args)) or (True, {"ok": True})))
        check(n + ": the plan's switch of another machine writes its route and runs no `claude-account use`",
              ok and "route" in said and not calls and len(sw_seen) == 1 and sw_seen[0][0] == "box-wsl"
              and sw_seen[0][1].get("do") == "route" and sw_seen[0][1].get("set") == "lukas",
              (ok, said, calls, sw_seen))
        ok, said = MS.switch_machine("box-wsl", "box", "steven", step=lambda a, args, t: (False, {"why": "no login"}))
        check(n + ": a machine that refuses the route gets the old `claude-account use`", ok and calls
              and "claude-account use steven --confirm box" in calls[-1][-1], calls)
    finally:
        MS.subprocess.run = real_run
    real_read = AL.read
    AL.read = lambda target=None, timeout=None, **k: PR.value({"live": "system"})
    try:
        got = MS.machine_account("box-wsl", step=lambda a, args, t: (True, {"route": {"account": "lukas"},
                                                                            "usable": True}))
        check(n + ": the plan reads the route account of that machine", got == ("lukas", None), got)
        got = MS.machine_account("box-wsl", step=lambda a, args, t: (True, {"route": {"account": "lukas"},
                                                                            "usable": False}))
        check(n + ": a route there that cannot carry a process reads as its login", got == ("system", None), got)
        got = MS.machine_account("box-wsl", step=lambda a, args, t: (False, "no route step there"))
        check(n + ": a machine whose code has no route step reads as its login", got == ("system", None), got)
    finally:
        AL.read = real_read
    import account_plan as AP
    seen = []
    real_step = MS.remote_step
    MS.remote_step = lambda a, args, t: (seen.append((a, args)) or (True, {"ok": True, "guard": {"stopped": ["u1"]}}))
    try:
        ok, said = MS.guard_machine("box-wsl", 2)
        check(n + ": guard_machine sends the remote guard step with emergency_pct",
              ok and seen == [("box-wsl", {"do": "guard", "emergency_pct": 2})]
              and json.loads(said) == {"stopped": ["u1"]}, (ok, said, seen))
        MS.remote_step = lambda a, args, t: (False, "no guard step there")
        ok, said = MS.guard_machine("box-wsl", 2)
        check(n + ": guard_machine returns refusal without failing when a machine has no guard step",
              not ok and "no guard step" in str(said), (ok, said))
    finally:
        MS.remote_step = real_step
    pm = AP.first_plan()
    pm["machines"] = {"box": {"ssh": "box-wsl"}}
    pm["numbers"]["account_end"]["emergency_pct"] = 2
    now = time.time()
    frame = {"now": now, "live": "system", "runs": 0, "switches": [],
             "rows": {a: {"source": "MEASURED", "week_pct_left": 60, "week_pct_used": 40,
                          "week_resets_at": AP.iso(now + 86400 * 2), "age_min": 1, "stale": False}
                      for a in ("system", "lukas", "steven")}}
    saved_ms = (MS.machine_account, MS.send_notice, MS.machine_runs, MS.switch_machine, MS.remote_step)
    guard_seen = []
    try:
        MS.machine_account = lambda a: ("lukas", None)
        MS.send_notice = lambda a, nt: (True, "")
        MS.machine_runs = lambda a: ([], None)
        MS.switch_machine = lambda *a: (True, "")
        MS.remote_step = lambda a, args, t: (guard_seen.append((a, args)) or (True, {"ok": True, "guard": None}))
        out = AP.push_machines(pm, frame, now, carry=False)
        check(n + ": each pass of push_machines runs guard_machine on the other machine",
              out["box"]["ok"] and guard_seen == [("box-wsl", {"do": "guard", "emergency_pct": 2})]
              and "guard" not in out["box"], (out, guard_seen))
        MS.remote_step = lambda a, args, t: (False, "no guard step there")
        out = AP.push_machines(pm, frame, now, carry=False)
        check(n + ": push_machines reports a failed remote guard as COULD NOT LOOK without failing the pass",
              out["box"]["ok"] and "COULD NOT LOOK" in (out["box"].get("guard") or "")
              and "no guard step" in (out["box"].get("guard") or ""), out)
    finally:
        MS.machine_account, MS.send_notice, MS.machine_runs, MS.switch_machine, MS.remote_step = saved_ms
    world()
    repo = HERE.parent.parent.parent
    for args, want in (({"do": "guard", "emergency_pct": 1}, lambda o: o.get("ok") is True and "guard" in o and o["guard"] is None),
                       ({"do": "route", "set": "lukas", "why": "t"}, lambda o: o["ok"] and o["route"]["account"] == "lukas"),
                       ({"do": "route"}, lambda o: o["ok"] and o["usable"] and o["route"]["account"] == "lukas"),
                       ({"do": "route", "set": "steven"}, lambda o: not o["ok"] and "no login" in o["why"])):
        r = subprocess.run([sys.executable, "-", json.dumps(args)], input=MS.REMOTE_STEP, cwd=str(repo),
                           capture_output=True, text=True, timeout=120)
        got = [ln[len("REMOTE_STEP "):] for ln in r.stdout.splitlines() if ln.startswith("REMOTE_STEP ")]
        out = json.loads(got[-1]) if got else {}
        check(n + ": the remote step %s runs there and answers" % json.dumps(args), bool(got) and want(out),
              (out, r.stderr[-300:]))


def dead_world(result, left_s=-60, steven=False):
    """world() with the route on lukas, whose access token ends `left_s` from now, and a switcher whose `warm` answers
    `result` ("renewed" also writes a new access token) and counts its calls. -> calls(): how many warms ran."""
    world()
    for a in ("lukas",) + (("steven",) if steven else ()):
        (ACC / a / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
            "refreshToken": "x", "expiresAt": (time.time() + left_s) * 1000,
            "refreshTokenExpiresAt": (time.time() + 86400 * 30) * 1000}}))
        (ACC / a / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": EMAIL[a]}}))
    AR.write_route("lukas", "test", by="plan")
    log = TMP / "warms"
    log.write_text("")
    exe = TMP / "claude-account-warm"
    exe.write_text("""#!%s
import json, sys, time
a = sys.argv[-1]
assert sys.argv[1:3] == ["--json", "warm"], sys.argv
open(%r, "a").write(a + "\\n")
res = json.loads(%r)
res = res.get(a, "renewed") if isinstance(res, dict) else res
p = %r + "/" + a + "/.credentials.json"
d = json.load(open(p))
if res == "renewed":
    d["claudeAiOauth"]["expiresAt"] = (time.time() + 28800) * 1000; json.dump(d, open(p, "w"))
if res == "blanked":            # what Claude Code 2.1.352 and claude-account do with a refused refresh token
    d["claudeAiOauth"].update(refreshToken="", expiresAt=0); json.dump(d, open(p, "w"))
    res = "failed-model"
print(json.dumps({"ok": not res.startswith("failed"), "results": {a: {"result": res}}}))
sys.exit(0 if not res.startswith("failed") else 1)
""" % (sys.executable, str(log), json.dumps(result), str(ACC)))
    exe.chmod(0o755)
    os.environ["RM_CLAUDE_ACCOUNT"] = str(exe)
    return lambda: log.read_text().split()


def t_a_route_never_stays_on_a_dead_login():
    """2026-12-31 on Guardian: the route stood on system, whose vault read fine (`claude auth status`: loggedIn true) and
    whose refresh failed; each run that started there from 12:30 to 1:03 PM PST ended on a 401 and nobody was told."""
    n = "a-route-never-stays-on-a-dead-login"
    route = lambda: (AR.read_route() or {}).get("account")  # noqa: E731
    try:
        calls = dead_world("failed-auth")
        d, why, rc = dir_cli()
        check(n + ": the new process starts on the machine login", rc == 0 and d == "", (rc, d, why))
        check(n + ": the route is moved there, by its own name", route() == "system"
              and AR.read_route()["by"] == "dead-login", AR.read_route())
        note = AR.dead_notes().get("lukas") or {}
        check(n + ": a note names the account, where new runs go and why", note.get("to") == "system"
              and "failed-auth" in note.get("why", ""), note)
        check(n + ": one test, one short model call", calls() == ["lukas"], calls())
        r = subprocess.run([sys.executable, str(HERE / "account_route.py"), "set", "lukas", "--why", "x"],
                           capture_output=True, text=True, timeout=60)
        check(n + ": `set` refuses the dead account and tests it no second time so soon", r.returncode == 2
              and "REFUSED" in r.stdout and route() == "system" and calls() == ["lukas"], (r.stdout, calls()))
        got = ACT.route_switch({"to": "lukas", "why": "test"}, "system")
        check(n + ": the plan's switch to it fails and never falls to the machine-wide `use`", got is not None
              and got["route"][0] == 1 and route() == "system", got)
        cred = json.loads((ACC / "lukas" / ".credentials.json").read_text())
        cred["claudeAiOauth"]["expiresAt"] += 1000
        (ACC / "lukas" / ".credentials.json").write_text(json.dumps(cred))
        check(n + ": a new sign-in or a refresh ends the note", AR.dead_notes() == {}, AR.dead_notes())

        calls = dead_world("renewed")
        d, why, _ = dir_cli()
        check(n + ": an idle login whose access token ran out is refreshed and used", d == str(ACC / "lukas")
              and calls() == ["lukas"] and route() == "lukas", (d, why, calls()))
        calls = dead_world("failed-auth", left_s=3600)
        d, _, _ = dir_cli()
        check(n + ": a login with a valid access token is not tested", d == str(ACC / "lukas") and calls() == [],
              (d, calls()))
        for res in ("failed-network", "failed-rate-limit"):
            calls = dead_world(res)
            d, _, _ = dir_cli()
            check(n + ": %s proves nothing about the login: the route stays" % res, d == str(ACC / "lukas")
                  and calls() == ["lukas"] and route() == "lukas" and AR.dead_notes() == {}, (d, calls()))

        dead_world("failed-auth")
        keep = {k: os.environ.pop(k, None) for k in ("RM_CLAUDE_ACCOUNT", "RM_UNDER_SELFTEST", "RM_DOOR_NO_LIVE_READS")}
        try:
            check(n + ": scratch vaults with no switcher of their own never reach the live switcher", AR._switcher() is None,
                  AR._switcher())
        finally:
            os.environ.update({k: v for k, v in keep.items() if v is not None})

        calls = dead_world("blanked")
        d, why, _ = dir_cli()
        note = AR.dead_notes().get("lukas") or {}
        check(n + ": a refused refresh token, which leaves a blank login, is a dead login whatever the switcher calls it",
              d == "" and route() == "system" and note.get("to") == "system" and calls() == ["lukas"], (d, why, note))
        AR.write_route("lukas", "test", by="hand")
        d, why, _ = dir_cli()
        check(n + ": a route that names a blank login is moved with no test", d == "" and route() == "system"
              and calls() == ["lukas"], (d, why, calls()))
        (ACC / "lukas" / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
            "refreshToken": "new", "expiresAt": (time.time() + 28800) * 1000}}))
        check(n + ": a new sign-in ends the note of a blank login", AR.dead_notes() == {}, AR.dead_notes())

        dead_world("failed-auth")
        os.environ["RM_RUN_ACCOUNT"] = "lukas"
        AR.write_route("system", "test", by="plan")
        d, _, _ = dir_cli()
        check(n + ": a run named for a dead account starts on the route, and the route is not touched", d == ""
              and AR.read_route()["by"] == "plan", (d, AR.read_route()))
        os.environ.pop("RM_RUN_ACCOUNT")

        real = AR.room
        try:
            dead_world({"lukas": "failed-auth"}, steven=True)
            (HOME / ".credentials.json").write_text("{}")
            AR.room = lambda: ["lukas", "steven"]
            got = AR.start()
            check(n + ": with no machine login the next account of the plan with room takes the route",
                  got["account"] == "steven" and route() == "steven", (got, AR.read_route()))
            dead_world("failed-auth", steven=True)
            (HOME / ".credentials.json").write_text("{}")
            got = AR.start()
            check(n + ": when no account answers the route stays, and the note says that new runs fail",
                  route() == "lukas" and AR.dead_notes()["lukas"]["to"] is None
                  and "no account" in AR.dead_notes()["lukas"]["why_not"], AR.dead_notes())
            dead_world({"lukas": "failed-auth"}, steven=True)
            (HOME / ".credentials.json").write_text("{}")
            (ACC / "lukas" / ".credentials.json").write_text("{}")
            got = AR.start()
            check(n + ": with no machine login a blank route never starts a process on the empty ~/.claude",
                  got["account"] == "steven" and got["dir"] == str(ACC / "steven"), got)
            dead_world({"lukas": "failed-auth"}, steven=True)
            (HOME / ".credentials.json").write_text("{}")
            (TMP / "out" / "HOLD").write_text("his hold")
            AR.start()
            check(n + ": under the plan's HOLD nothing moves; the note says so", route() == "lukas"
                  and "HOLD" in AR.dead_notes()["lukas"]["why_not"], AR.dead_notes())
        finally:
            AR.room = real
    finally:
        os.environ.pop("RM_CLAUDE_ACCOUNT", None)
        os.environ.pop("RM_RUN_ACCOUNT", None)


def t_a_dead_login_is_told_from_each_machine():
    """A following machine has no reader of its log: its note comes back with the guard step of each pass."""
    n = "a-dead-login-is-told-from-each-machine"
    import account_plan as AP
    import account_plan_machines as MS
    real_run = MS.subprocess.run
    calls = []
    MS.subprocess.run = lambda argv, **k: calls.append(argv) or subprocess.CompletedProcess(argv, 0, "", "")
    try:
        ok, said = MS.switch_machine("box-wsl", "box", "lukas",
                                     step=lambda a, args, t: (False, {"why": "its login is dead", "dead": True}))
        check(n + ": a machine that says the login is dead gets no `claude-account use`", not ok and not calls
              and "dead" in said, (ok, said, calls))
    finally:
        MS.subprocess.run = real_run
    try:
        dead_world("failed-auth")
        env = {**os.environ, "PYTHONPATH": "%s:%s" % (HERE, HERE.parent / "rimflow")}

        def step(args):
            r = subprocess.run([sys.executable, "-", json.dumps(args)], input=MS.REMOTE_STEP, capture_output=True,
                               text=True, timeout=120, env=env, cwd=str(HERE.parents[2]))
            return json.loads(r.stdout.split("REMOTE_STEP ")[-1]) if "REMOTE_STEP " in r.stdout else r.stderr
        got = step({"do": "guard", "emergency_pct": 1})
        note = ((got.get("guard") or {}).get("dead_logins") or {}).get("lukas") or {}
        check(n + ": the guard step of a pass tests the route there, moves it and brings the note back",
              got.get("ok") and note.get("to") == "system" and AR.read_route()["account"] == "system", got)
        got = step({"do": "route", "set": "lukas"})
        check(n + ": the route step there refuses the dead account by name", got.get("ok") is False
              and got.get("dead") is True, got)
    finally:
        os.environ.pop("RM_CLAUDE_ACCOUNT", None)

    try:
        dead_world("failed-auth")
        here = []
        for _ in range(2):
            ACT.tell_dead_logins(tell=lambda m, x: here.append((x["account"], x["to"])))
        check(n + ": the pass on this machine moves the route and tells it once", here == [("lukas", "system")]
              and AR.read_route()["account"] == "system", (here, AR.read_route()))
        dead_world("renewed")
        ACT.tell_dead_logins(tell=lambda m, x: here.append(x["account"]))
        check(n + ": a login that works is not told", len(here) == 1, here)
    finally:
        os.environ.pop("RM_CLAUDE_ACCOUNT", None)

    pm = AP.first_plan()
    pm["machines"] = {"box": {"ssh": "box-wsl"}}
    now, told = time.time(), []
    frame = {"now": now, "live": "system", "runs": 0, "switches": [],
             "rows": {a: {"source": "MEASURED", "week_pct_left": 60, "week_pct_used": 40,
                          "week_resets_at": AP.iso(now + 86400 * 2), "age_min": 1, "stale": False}
                      for a in ("system", "lukas", "steven")}}
    note = {"system": {"account": "system", "at": "2026-12-31T12:35:00-08:00", "to": "lukas", "why": "failed-auth"}}

    def one_pass(answer, t):
        return AP.push_machines(pm, frame, t, account_of=lambda a: ("lukas", None), send=lambda a, x: (True, ""),
                                runs_of=lambda a: ([], None), switch=lambda *a: (True, ""), carry=False,
                                guard=lambda a, e: answer, tell=lambda m, x: told.append((m, x["account"])))
    good = (True, json.dumps({"dead_logins": note}))
    one_pass(good, now)
    check(n + ": the pass tells a dead login of another machine", told == [("box", "system")], told)
    one_pass(good, now + 300)
    one_pass((False, "ssh timed out"), now + 600)
    one_pass(good, now + 900)
    check(n + ": once, also over a pass that could not look", told == [("box", "system")], told)
    check(n + ": ./acct status names it", "login of system" in " ".join(AP.machine_lines(pm, now + 900)),
          AP.machine_lines(pm, now + 900))
    one_pass((True, "null"), now + 1200)
    check(n + ": the line goes when the login works again", "login of" not in " ".join(AP.machine_lines(pm, now + 1200)))
    one_pass(good, now + 1500)
    check(n + ": a second death is told again", len(told) == 2, told)

    def broken(m, x):
        raise OSError("no log")
    told.clear()
    one_pass((True, "null"), now + 1800)
    out = AP.push_machines(pm, frame, now + 2100, account_of=lambda a: ("lukas", None), send=lambda a, x: (True, ""),
                           runs_of=lambda a: ([], None), switch=lambda *a: (True, ""), carry=False,
                           guard=lambda a, e: good, tell=broken)
    one_pass(good, now + 2400)
    check(n + ": a line that could not be written is tried again at the next pass", out["box"]["ok"]
          and told == [("box", "system")], (out, told))


def t_a_seat_window_starts_in_a_trusted_folder():
    """2026-12-22 8:59 PM PST on Archmagi: the Conductor's restart from lukas to system stopped at "Do you trust this
    folder?", because the vault it moved to had no entry for its folder."""
    n = "a-seat-window-starts-in-a-trusted-folder"
    seat, other, log = TMP / "seat_folder", TMP / "other_folder", TMP / "conductor_log.md"
    for d in (seat, other):
        d.mkdir(exist_ok=True)
    window = ["--name", "CONDUCTOR", "--model", "opus", "--effort", "high", "--remote-control", "CONDUCTOR", "wake"]
    env = {"RM_SEAT_WINDOW_FOLDERS": str(seat), "RM_CONDUCTOR_LOG": str(log)}
    vault, login = ACC / "lukas" / ".claude.json", HOME.parent / ".claude.json"

    def trusted(path):
        return sorted(k for k, v in json.loads(path.read_text()).get("projects", {}).items()
                      if v.get("hasTrustDialogAccepted") is True)

    def fresh(route):
        world()
        log.write_text("")
        AR.write_route(route, "test")

    fresh("lukas")
    login_before = login.read_text()
    rc, got = bounded(env, window, seat)
    cfg = json.loads(vault.read_text())
    check(n + ": the vault the window starts on trusts its folder", rc == 0 and trusted(vault) == [str(seat)]
          and got.get("CLAUDE_CONFIG_DIR") == str(ACC / "lukas"), (rc, cfg))
    check(n + ": the vault keeps its login record, the login's config is not touched, nothing is logged",
          cfg.get("oauthAccount") == {"emailAddress": EMAIL["lukas"]} and login.read_text() == login_before
          and log.read_text() == "", (cfg, log.read_text()))
    m0 = vault.stat().st_mtime_ns
    bounded(env, window, seat)
    check(n + ": a trusted folder is not written again", vault.stat().st_mtime_ns == m0)

    fresh("system")
    rc, got = bounded(env, window, seat)
    check(n + ": a window on the machine login is marked in the login's config", rc == 0
          and trusted(login) == [str(seat)] and trusted(vault) == [], (rc, trusted(login), trusted(vault)))

    fresh("lukas")
    rc, got = bounded(env, window, other)
    rc2, got2 = bounded(env, ["-p", "x"], seat)
    check(n + ": a folder that is no seat window's, or a run that opens no window, marks nothing",
          rc == 0 == rc2 and got.get("AGENT_SEAT") == got2.get("AGENT_SEAT") == "selftest" and trusted(vault) == [],
          (rc, rc2, trusted(vault)))

    for label, text, said in (("no config", None, "COULD NOT LOOK"), ("another shape", '{"projects": []}', "FAILED"),
                              ("a folder that takes no write", "{}", "FAILED")):
        fresh("lukas")
        own = TMP / "own_config"
        own.mkdir(exist_ok=True)
        (own / ".claude.json").unlink(missing_ok=True)
        if text is not None:
            (own / ".claude.json").write_text(text)
        own.chmod(0o555 if text == "{}" else 0o755)
        rc, got = bounded(dict(env, CLAUDE_CONFIG_DIR=str(own)), window, seat)
        own.chmod(0o755)
        now = (own / ".claude.json").read_text() if (own / ".claude.json").exists() else None
        check(n + ": %s: the window starts, the log says %s, the config is left as it was" % (label, said),
              rc == 0 and got.get("AGENT_SEAT") == "selftest" and now == text
              and " NEEDS CONDUCTOR: " in log.read_text() and said in log.read_text() and str(seat) in log.read_text(),
              (rc, now, log.read_text()))

    import folder_trust as FT
    import install_wt_seat_profiles as W
    import test_process
    real = test_process.under_test
    test_process.under_test = lambda: False
    try:
        folders = FT.window_folders()
    finally:
        test_process.under_test = real
    check(n + ": outside a test the folders are the seats' clones and the Messenger's home, and no other tile's",
          folders == [W.SEAT_CLONES["BENCH"][0], W.SEATS["MESSENGER"][3][0]], folders)


def bounded(extra, args=("-p", "x"), cwd=None):
    """Run claude_bounded.sh with a fake claude that prints its environment, in a fake scope."""
    b = TMP / "bin"
    b.mkdir(exist_ok=True)
    (b / "claude").write_text("#!/bin/sh\nenv\n")
    (b / "systemd-run").write_text('#!/bin/bash\nwhile [ $# -gt 0 ] && [ "$1" != -- ]; do shift; done\nshift; exec "$@"\n')
    (b / "systemctl").write_text("#!/bin/sh\nexit 0\n")
    for f in b.iterdir():
        f.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "RM_CLAUDE_ACCOUNT_ROUTED")}
    env.update(PATH="%s:%s" % (b, os.environ.get("PATH", "/usr/bin:/bin")), HOME=str(TMP / "home"),
               AGENT_SEAT="selftest", CLAUDE_CODE_TOOL_MEMORY_LIMIT="none", **extra)
    env.pop("RM_UNDER_SELFTEST", None)   # the launch reads the route of this test's plan dir (RM_SWITCH_PLAN_DIR)
    r = subprocess.run(["bash", str(HERE / "claude_bounded.sh"), *args], env=env, capture_output=True, text=True,
                       cwd=cwd, timeout=120, stdin=subprocess.DEVNULL)
    out = {}
    for ln in r.stdout.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            out[k] = v
    return r.returncode, out


def main():
    t_a_new_process_gets_the_route_account()
    t_a_direct_launch_gets_the_route_account()
    t_a_run_named_for_an_account_starts_there()
    t_an_inherited_route_off_is_dropped()
    t_the_login_account_gets_no_config_dir()
    t_a_caller_config_dir_is_kept()
    t_an_unusable_vault_falls_back_to_the_login()
    t_a_seat_window_starts_in_a_trusted_folder()
    t_a_vault_shares_the_state()
    t_a_lock_or_a_half_written_file_is_never_shared()
    t_the_user_mcp_servers_follow()
    t_a_vault_keeps_the_onboarding_state()
    t_no_merge_under_a_live_process()
    t_a_vault_in_use_shares_sessions_and_transcripts()
    t_a_real_skills_folder_in_a_vault_becomes_the_link()
    t_a_resume_starts_on_its_sessions_account()
    t_a_resume_on_another_account_starts_fresh()
    t_the_plan_switch_writes_the_route_not_use()
    t_the_old_switch_stays_the_fallback()
    t_a_route_switch_from_a_stopped_fleet_starts_it()
    t_local_readers_see_the_route()
    t_a_blank_login_is_no_login()
    t_the_stores_in_use_are_named()
    t_a_process_is_counted_by_its_account()
    t_an_ending_account_stops_only_its_own()
    t_one_seat_moves_at_a_time()
    t_another_machine_switches_per_process()
    t_a_route_never_stays_on_a_dead_login()
    t_a_dead_login_is_told_from_each_machine()
    print("%d FAIL" % len(FAILS) if FAILS else "ALL OK")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
