#!/usr/bin/env python3
"""selftest_steve_worker_deploy_prune.py - worker deploy pruning, memo invalidation, and traceback cause notes.

Page: design/specs/2026-12-25-worker-deploy-prune/boundary.md
Item: HARNESS_REPAIR_CAUSE_4E52E202_4

Tests every promise offline against a throwaway git repo and throwaway Mods folder using the real
deploy_custom_mods.main(); never touches a real game, live queue, or remote host. Exit 0 all pass, 1 on any failure.
"""
import contextlib
import io
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "testq"))

import deploy_custom_mods as D  # noqa: E402
import deploy_memo as M  # noqa: E402
import invalid_class as IC  # noqa: E402
import worker as W  # noqa: E402

FAILS = []
TIER = D.SRC_TIERS[0]
ABOUT = ('<?xml version="1.0" encoding="utf-8"?>\n'
         "<ModMetaData><packageId>mandrake.test.flowworks</packageId></ModMetaData>\n")


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"] + list(args),
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _make_attempt(home, d, sha, mod="FlowWorks", jid="J20261225T160000Z-abcdef"):
    a = object.__new__(W.Attempt)
    a.job = {
        "id": jid,
        "item": None,
        "mod": mod,
        "profile": "targeted",
        "source_sha": sha,
        "selector": {"chains": ["toggle_river_steam"]},
        "deploy": [],
    }
    a.res = {"modcheck_exit": 1, "rows": [], "counts": {}, "artifacts": []}
    a.d = d
    a.aid = jid + ".a1"
    a.logs = []
    a.say = lambda msg: a.logs.append(msg)
    a.companion = lambda: True
    a.cmd_down = lambda: "MOCK_GAME_DOWN"
    a.memo_mods = None
    return a


def t_worker_deploy_prunes_foreign_game_only_files():
    """Promise: worker-deploy-prunes-foreign-game-only-files."""
    tmp = tempfile.mkdtemp(prefix="worker_deploy_prune_")
    old_runner, old_clone, old_home = W.RUNNER, W.CLONE, W.HOME
    old_closure = W.deploy_closure
    old_src, old_hold, old_mods, old_cfg = D.SRC_ROOT, D.HOLD_FILE, D._MODS, D._CONFIG
    old_env = {k: os.environ.get(k) for k in ("TESTQ_CMD_DEPLOY", "TESTQ_DEPLOY_MEMO", "TESTQ_MODS_DIR")}
    try:
        repo = os.path.join(tmp, "repo")
        game_mods = os.path.join(tmp, "game_mods")
        home = os.path.join(tmp, "home")
        att_dir = os.path.join(home, "attempts", "J1.a1")
        os.makedirs(att_dir, exist_ok=True)

        # Repo has FlowWorks 0.2.x (About, Keep.xml, v2 DLL); never tracked RM_DigRig.xml or Held.xml.
        fw_src = os.path.join(repo, "src", TIER, "FlowWorks")
        write(os.path.join(fw_src, "About", "About.xml"), ABOUT)
        write(os.path.join(fw_src, "Defs", "Keep.xml"), "<Defs><ThingDef><defName>RM_Keep</defName></ThingDef></Defs>\n")
        write(os.path.join(fw_src, "Assemblies", "FlowWorks.dll"), "DLL_V2_ORIGIN_MAIN")
        write(os.path.join(repo, "src", "DEPLOY_HOLD.txt"), "FlowWorks/Defs/Held.xml # held for test\n")
        write(os.path.join(repo, "src", "RimMandrake", "Utils", "deploy_custom_mods.py"), "# stub\n")
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")
        sha = git(repo, "rev-parse", "HEAD")

        # Game folder has HanSolo 0.3.0 leftovers (never in repo git history) plus a held file.
        fw_dst = os.path.join(game_mods, "FlowWorks")
        write(os.path.join(fw_dst, "About", "About.xml"), ABOUT)
        write(os.path.join(fw_dst, "Defs", "Keep.xml"), "<Defs><ThingDef><defName>RM_Keep</defName></ThingDef></Defs>\n")
        write(os.path.join(fw_dst, "Assemblies", "FlowWorks.dll"), "DLL_V3_HANSOLO")
        write(os.path.join(fw_dst, "Defs", "DigRig", "RM_DigRig.xml"), "<Defs><ThingDef><defName>RM_DigRig</defName></ThingDef></Defs>\n")
        write(os.path.join(fw_dst, "Defs", "Held.xml"), "<Defs><ThingDef><defName>RM_Held</defName></ThingDef></Defs>\n")

        cfg = os.path.join(tmp, "ModsConfig.xml")
        write(cfg, "<ModsConfigData><activeMods><li>mandrake.test.flowworks</li></activeMods></ModsConfigData>\n")

        W.RUNNER = W.CLONE = repo
        W.HOME = home
        W.deploy_closure = lambda mod, clone=None: []
        os.environ.pop("TESTQ_CMD_DEPLOY", None)
        os.environ["TESTQ_DEPLOY_MEMO"] = "0"
        os.environ["TESTQ_MODS_DIR"] = game_mods

        D.SRC_ROOT = os.path.join(repo, "src")
        D.HOLD_FILE = os.path.join(repo, "src", "DEPLOY_HOLD.txt")
        D._MODS = [game_mods]
        D._CONFIG = [cfg]

        cmds = []

        def fake_sh(cmd, log_name=None, timeout=None):
            cmds.append(cmd)
            if cmd == "MOCK_GAME_DOWN":
                return 0, "stopped"
            redir = None
            raw = cmd
            if " > " in cmd:
                raw, rhs = cmd.split(" > ", 1)
                redir = shlex.split(rhs)[0]
            argv = shlex.split(raw)
            assert argv[0] == "python3" and argv[1].endswith("deploy_custom_mods.py"), "unexpected cmd: %s" % cmd
            buf = io.StringIO()
            old_argv = sys.argv
            sys.argv = ["deploy_custom_mods.py"] + argv[2:]
            try:
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    rc = D.main()
            finally:
                sys.argv = old_argv
            out = buf.getvalue()
            if redir:
                write(redir, out)
            return rc, out[-300:]

        a = _make_attempt(home, att_dir, sha)
        a.sh = fake_sh
        ok1 = a.deploy_release()

        check(ok1 is True, "deploy_release succeeds on foreign game-only drift: res=%s" % a.res)
        plan_cmds = [c for c in cmds if "deploy_custom_mods.py" in c and "--apply" not in c]
        apply_cmds = [c for c in cmds if "deploy_custom_mods.py" in c and "--apply" in c]
        check(len(plan_cmds) == 1 and "--prune" in plan_cmds[0],
              "deploy_release passes --prune on plan command: %s" % plan_cmds)
        check(len(apply_cmds) == 1 and "--prune" in apply_cmds[0],
              "deploy_release passes --prune on --apply command: %s" % apply_cmds)
        check(not os.path.exists(os.path.join(fw_dst, "Defs", "DigRig", "RM_DigRig.xml")),
              "foreign never-tracked game-only XML is pruned by deploy_release")
        check(open(os.path.join(fw_dst, "Assemblies", "FlowWorks.dll"), encoding="utf-8").read() == "DLL_V2_ORIGIN_MAIN",
              "repo DLL replaces foreign DLL")
        check(os.path.exists(os.path.join(fw_dst, "Defs", "Keep.xml")),
              "repo-tracked Defs/Keep.xml stays in place")
        check(os.path.exists(os.path.join(fw_dst, "Defs", "Held.xml")),
              "STAYS GREEN: game-only file in DEPLOY_HOLD.txt survives --apply --prune")

        # Second run on the now-clean folder must see no drift and skip game-down and --apply.
        cmds.clear()
        a2 = _make_attempt(home, att_dir, sha, jid="J20261225T160500Z-abcdef")
        a2.sh = fake_sh
        ok2 = a2.deploy_release()
        check(ok2 is True and cmds == plan_cmds and "MOCK_GAME_DOWN" not in cmds,
              "STAYS GREEN: clean in-sync folder skips game-down and --apply: cmds=%s" % cmds)
    finally:
        W.RUNNER, W.CLONE, W.HOME = old_runner, old_clone, old_home
        W.deploy_closure = old_closure
        D.SRC_ROOT, D.HOLD_FILE, D._MODS, D._CONFIG = old_src, old_hold, old_mods, old_cfg
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def t_deploy_memo_misses_pre_prune_entries():
    """Promise: deploy-memo-misses-pre-prune-entries."""
    tmp = tempfile.mkdtemp(prefix="worker_memo_prune_")
    old_runner, old_clone, old_home = W.RUNNER, W.CLONE, W.HOME
    old_env = {k: os.environ.get(k) for k in ("TESTQ_CMD_DEPLOY", "TESTQ_DEPLOY_MEMO", "TESTQ_MODS_DIR")}
    try:
        repo = os.path.join(tmp, "repo")
        game_mods = os.path.join(tmp, "game_mods")
        home = os.path.join(tmp, "home")
        os.makedirs(home, exist_ok=True)

        write(os.path.join(repo, "src", TIER, "FlowWorks", "About", "About.xml"), ABOUT)
        write(os.path.join(repo, "src", TIER, "FlowWorks", "Defs", "Keep.xml"), "<Defs/>\n")
        write(os.path.join(repo, "src", "RimMandrake", "Utils", "deploy_custom_mods.py"), "# tool\n")
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")
        sha = git(repo, "rev-parse", "HEAD")

        # Game folder with hybrid foreign XML already recorded by an older (non-pruning) worker.
        write(os.path.join(game_mods, "FlowWorks", "About", "About.xml"), ABOUT)
        write(os.path.join(game_mods, "FlowWorks", "Defs", "Keep.xml"), "<Defs/>\n")
        write(os.path.join(game_mods, "FlowWorks", "Defs", "DigRig", "RM_DigRig.xml"), "<Defs/>\n")

        W.RUNNER = W.CLONE = repo
        W.HOME = home
        os.environ.pop("TESTQ_CMD_DEPLOY", None)
        os.environ["TESTQ_DEPLOY_MEMO"] = "1"
        os.environ["TESTQ_MODS_DIR"] = game_mods

        key_now = M.key_for(W.S, repo, sha, ["FlowWorks"], os.path.join(repo, "src"))
        check(key_now is not None and key_now.get("prune") is True,
              "deploy_memo.key_for includes prune=True: %s" % key_now)

        # Write a legacy (pre-prune) memo with the exact same tree, tool, and game_sig.
        legacy_key = {k: v for k, v in (key_now or {}).items() if k != "prune"}
        sig = M.game_sig(game_mods, ["FlowWorks"])
        mp = os.path.join(home, "deploy_memo.json")
        M.save(mp, legacy_key, sig, {"FlowWorks": {"dll_sha256": "d", "defs_sha256": "e", "files": 3}}, "J_OLD")

        a = _make_attempt(home, home, sha)
        check(not a.memo_hit(["FlowWorks"]),
              "legacy pre-prune deploy_memo.json misses Attempt.memo_hit (forces pruned deploy)")

        # After a pruned deploy saves the new memo, an unchanged repeat still hits.
        a.memo_save({"FlowWorks": {"dll_sha256": "d", "defs_sha256": "e", "files": 2}})
        a2 = _make_attempt(home, home, sha, jid="J20261225T161000Z-abcdef")
        check(a2.memo_hit(["FlowWorks"]),
              "STAYS GREEN: post-prune deploy_memo.json hits Attempt.memo_hit on unchanged repeat")

        # Changing src/DEPLOY_HOLD.txt without touching FlowWorks, deploy_custom_mods.py, or game_mods must miss
        # the memo, so adding or removing a hold on a game-only file forces a pruned deploy.
        write(os.path.join(repo, "src", "DEPLOY_HOLD.txt"), "FlowWorks/Defs/DigRig/RM_DigRig.xml # held for test\n")
        git(repo, "add", "src/DEPLOY_HOLD.txt")
        git(repo, "commit", "-qm", "hold FlowWorks/Defs/DigRig/RM_DigRig.xml")
        sha_held = git(repo, "rev-parse", "HEAD")

        a3 = _make_attempt(home, home, sha_held, jid="J20261225T161500Z-abcdef")
        check(not a3.memo_hit(["FlowWorks"]),
              "adding src/DEPLOY_HOLD.txt misses Attempt.memo_hit")
        a3.memo_save({"FlowWorks": {"dll_sha256": "d", "defs_sha256": "e", "files": 3}})
        a3b = _make_attempt(home, home, sha_held, jid="J20261225T161600Z-abcdef")
        check(a3b.memo_hit(["FlowWorks"]),
              "STAYS GREEN: unchanged src/DEPLOY_HOLD.txt hits Attempt.memo_hit")

        write(os.path.join(repo, "src", "DEPLOY_HOLD.txt"), "# hold lifted\n")
        git(repo, "add", "src/DEPLOY_HOLD.txt")
        git(repo, "commit", "-qm", "lift FlowWorks/Defs/DigRig/RM_DigRig.xml hold")
        sha_unheld = git(repo, "rev-parse", "HEAD")

        a4 = _make_attempt(home, home, sha_unheld, jid="J20261225T162000Z-abcdef")
        check(not a4.memo_hit(["FlowWorks"]),
              "removing a hold in src/DEPLOY_HOLD.txt misses Attempt.memo_hit (forces pruned deploy)")
    finally:
        W.RUNNER, W.CLONE, W.HOME = old_runner, old_clone, old_home
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def t_worker_no_sheet_note_names_traceback_exception():
    """Promise: worker-no-sheet-note-names-traceback-exception."""
    tmp = tempfile.mkdtemp(prefix="worker_traceback_note_")
    try:
        # Exact log shape of J20261225T143215Z-be6ee8.a1: Traceback -> LaunchGateRefused -> atexit lines.
        tb_log = "\n".join([
            "[modcheck] FlowWorks TARGETED: 2 of 97 chains: toggle_river_steam, toggle_river_steam_pyrelands",
            "Traceback (most recent call last):",
            '  File "\\\\wsl.localhost\\Ubuntu\\home\\mandrake\\rm\\runner\\src\\RimMandrake\\Utils\\modcheck\\cli.py", line 640, in <module>',
            "    sys.exit(main())",
            '  File "\\\\wsl.localhost\\Ubuntu\\home\\mandrake\\rm\\runner\\src\\RimMandrake\\Utils\\modcheck\\runner.py", line 154, in ensure_playing_map',
            '    raise LaunchGateRefused("launch gate REFUSES to start a map: %s" % "; ".join(gate["problems"]))',
            "runner.LaunchGateRefused: launch gate REFUSES to start a map: 15 missing type(s) of our own: RimMandrake.FlowWorks.Building_RM_DigRig",
            "[scene-telemetry] RUN cli.py run --drivers on FlowWorks ends in 4.9s: 3 calls (0 failed), paused under polling 0.0s, reading CANNOT TELL: unread site: the site journal holds no reading in this run's window",
            "[bridge split] 47.3 s wall: load 0.0 / ticks 0.0 / reads 0.4 / other 0.0 / outside calls 46.9 s",
        ]) + "\n"
        att_dir = os.path.join(tmp, "a1")
        write(os.path.join(att_dir, "modcheck.log"), tb_log)
        a = _make_attempt(tmp, att_dir, "0" * 40)
        ok = a.read_sheet(tb_log[-300:])
        note = a.res.get("note") or ""
        klass, key = IC.classify(a.res)
        check(ok is False and "first: runner.LaunchGateRefused: launch gate REFUSES to start a map: 15 missing type(s)" in note,
              "no-sheet note leads with closing traceback exception, not 'Traceback': %s" % note)
        check((klass, key) == (IC.DELIVERY, "launch_gate_missing_type"),
              "invalid_class classifies LaunchGateRefused no-sheet note as DELIVERY/launch_gate_missing_type: %s/%s"
              % (klass, key))

        # STAYS GREEN: a REFUSED line before any traceback still wins as first.
        ref_log = "\n".join([
            "Graffiti   REFUSED  validated must-show lines no component claims: line_a",
            "Traceback (most recent call last):",
            "  File 'x.py', line 1, in <module>",
            "RuntimeError: boom",
            "tail noise " + "x" * 260,
        ]) + "\n"
        att_dir2 = os.path.join(tmp, "a2")
        write(os.path.join(att_dir2, "modcheck.log"), ref_log)
        a2 = _make_attempt(tmp, att_dir2, "0" * 40)
        a2.read_sheet(ref_log[-300:])
        note2 = a2.res.get("note") or ""
        check("first: Graffiti   REFUSED  validated must-show lines no component claims: line_a" in note2,
              "STAYS GREEN: REFUSED line before traceback still leads note: %s" % note2)

        # STAYS GREEN: truncated traceback with no closing exception falls back to Traceback line.
        trunc_log = "Traceback (most recent call last):\n  File 'x.py', line 1, in <module>\n    do_work()\n"
        att_dir3 = os.path.join(tmp, "a3")
        write(os.path.join(att_dir3, "modcheck.log"), trunc_log)
        a3 = _make_attempt(tmp, att_dir3, "0" * 40)
        a3.read_sheet(trunc_log[-300:])
        note3 = a3.res.get("note") or ""
        check("first: Traceback (most recent call last):" in note3,
              "STAYS GREEN: truncated traceback falls back to Traceback header: %s" % note3)

        # HARNESS_REPAIR_CAUSE_17704C88_2: UTF-16LE stderr from wsl.exe embeds NUL bytes into modcheck.log;
        # read_sheet strips them so result.json's note is readable and never crashes ingest with embedded null byte.
        utf16_msg = "".join(ch + "\x00" for ch in "A connection attempt failed: Wsl/Service/WSAETIMEDOUT")
        nul_log = "Traceback (most recent call last):\nRuntimeError: modlist_swap.py --minimal --apply FAILED: " + utf16_msg + "\n"
        att_dir4 = os.path.join(tmp, "a4")
        write(os.path.join(att_dir4, "modcheck.log"), nul_log)
        a4 = _make_attempt(tmp, att_dir4, "0" * 40)
        a4.read_sheet(nul_log[-300:])
        note4 = a4.res.get("note") or ""
        check("\x00" not in note4 and "A connection attempt failed: Wsl/Service/WSAETIMEDOUT" in note4,
              "read_sheet strips embedded NUL bytes from UTF-16LE stderr in no-sheet note: %r" % note4)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    t_worker_deploy_prunes_foreign_game_only_files()
    t_deploy_memo_misses_pre_prune_entries()
    t_worker_no_sheet_note_names_traceback_exception()
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
