#!/usr/bin/env python3
"""selftest_companion_stage.py - COMPANION_STAGE_FIX_JOBS_ARRIVE_STALE: a companion source commit is staged by itself, and
the filler holds rather than spend a job while it is not. A temp git repo, the real reader over a local fake ssh, a fake
build; no network and no dotnet."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []
BUILD = r'''
import os, sys
sys.path.insert(0, os.environ["BT_DIR"])
import companion_identity as CI
open(os.environ["BT_COUNT"], "a").write("x")
with open(os.environ["BT_ARGV"], "w") as f:
    f.write(" ".join(sys.argv[1:]))
if os.path.exists(os.environ["BT_FAIL"]):
    with open(os.environ["BT_FAIL"]) as f:
        print(f.read().strip())
    sys.exit(1)
h = CI.srchash_worktree(os.environ["BT_REPO"])
if os.path.exists(os.environ["BT_WRONG"]):
    h = "0" * 64
CI.write_fixture(os.path.join(os.environ["BT_ART"], CI.DLL_NAME), h)
'''
FAKE_SSH = r'''
import os, subprocess, sys
if os.path.exists(os.environ["FAKE_SSH_DOWN"]):
    sys.stderr.write("ssh: no route\n"); sys.exit(255)
open(os.environ["FAKE_SSH_LOG"], "a").write("x")
sys.exit(subprocess.run(["bash", "-c", sys.argv[-1]]).returncode)
'''
NOTE_3B04B3 = ("companion STALE JawaBench.BridgeTools.dll not built from this job's sources (embedded d3ad4023cbcb, want "
               "1c4d3873ecae, staged copy STALE); fix: build.py --gm at the job's sha, then sync_test_mods.py --apply on "
               "Archmagi (stages it in TESTQ_HOME/companion/; the next job installs it with the game down)")


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t"] + list(args),
                          capture_output=True, text=True, check=True).stdout.strip()


def t_a_chains_job_follows_origin_main(e):
    j = e.pending(e.sha1, "BENCH")
    e.T.admit({})
    got = e.ran_at(j["id"])
    check(e.same(got, e.sha_new), "a chains job whose companion left origin/main runs at origin/main: %s" % got)

def t_a_follower_waits_for_its_companion(e):
    e.started.clear()
    sha_next = e.commit(e.tool, "class G {}\n")
    j = e.pending(e.sha1, "BENCH")
    e.T.admit({})
    check(not e.started and e.T.where(j["id"]) == "pending" and "not on Guardian" in str(e.T.read_json(e.T.q(e.T.ADMISSION_WAITS))),
          "a follower waits while origin/main's companion is not staged")
    rec = e.C.run_pass()
    e.T.admit({})
    got = e.started == [j["id"]] and e.ran_at(j["id"])
    check(got and e.same(got, sha_next), "and runs at origin/main once it is staged: %s %s" % (rec["state"], e.started))
    return sha_next

def _tied_kinds(e):
    """-> the build tied kinds [(what, sha, job fields)] at e.sha1 (a companion that left origin/main), made once."""
    if getattr(e, "kinds", None):
        return e.kinds
    git(e.repo, "checkout", "-q", "-b", "side", e.sha1)
    with open(os.path.join(e.repo, "side.txt"), "w") as f:
        f.write("x")
    git(e.repo, "add", "-A")
    git(e.repo, "commit", "-q", "-m", "side")
    side = git(e.repo, "rev-parse", "--short", "HEAD")
    git(e.repo, "checkout", "-q", "main")
    e.kinds = (("a visit's job", e.sha1, {"visit": "v"}), ("a proof build", e.sha1, {"proof_build": ["Mock"]}),
               ("a checks job", e.sha1, {"selector": {"checks": ["c"]}}),
               ("a proofs job", e.sha1, {"selector": {"proofs": ["A1"]}}), ("a job at an unpublished sha", side, {}))
    return e.kinds


def _tied(e, sha, kw):
    """One pending build tied job, alone in the queue: a job left running would stop the next admit."""
    e.started.clear()
    for st in ("pending", "running", "cancelled"):
        for f in os.listdir(e.T.q(st)):
            os.remove(e.T.q(st, f))
    j = e.S.make_job("Mock", {"chains": ["c1"]}, "guard", "BENCH", sha)
    j.update(kw)
    e.S.dump(j, e.T.q("pending", j["id"] + ".json"))
    return j


def t_a_build_tied_job_keeps_its_sha(e):
    with open(e.game_dll, "rb") as f:
        kept = f.read()
    e.CI.write_fixture(e.game_dll, e.C.wanted(e.sha1))     # its own companion is on SteveDesktop: it can pass deploy
    try:
        for what, sha, kw in _tied_kinds(e):
            j = _tied(e, sha, kw)
            e.T.admit({})
            got = e.started == [j["id"]] and e.ran_at(j["id"])
            check(got == sha, "%s whose own companion is on SteveDesktop runs at its own sha: %s" % (what, got))
    finally:
        with open(e.game_dll, "wb") as f:
            f.write(kept)


def t_each_game_is_judged_by_the_copies_it_deploys_from(e):
    # Steve2 deploys from the shared inbox or its own game copy, never Steve1's game copy: J20261213T105331Z-d6ef53 (and
    # J20261207T154015Z-2600a4) were admitted to Steve2 because Steve1's game held their companion, and died INVALID
    # DEPLOY `companion STALE` (OPS_STEVE_DIAGNOSE_INVALID_SHARE_UKDG, 2026-12-13)
    real, sent2 = e.T.remote, []
    e.T.remote = lambda args, stdin=None, timeout=180, host=None: (sent2.append((host, json.loads(stdin)["id"])),
                                                                    (0, {"attempt": "B1"}))[1]
    with open(e.game_dll, "rb") as f:
        kept = f.read()
    with open(e.inbox, "rb") as f:
        kept_inbox = f.read()
    try:
        e.CI.write_fixture(e.game_dll, e.C.wanted(e.sha1))     # on Steve1's game only: Steve2 cannot use it
        j = _tied(e, e.sha1, {"selector": {"proofs": ["A1"]}})
        e.T.admit({}, host=e.T.STEVE2)
        rec = e.T.read_json(e.T.q("cancelled", j["id"] + ".json")) or {}
        check(not sent2 and e.T.where(j["id"]) == "cancelled" and "left origin/main" in str(rec.get("reason")),
              "on Steve2, a build tied job whose companion is only on Steve1's game is cancelled unspent: %s %s"
              % (sent2, rec.get("reason")))
        with open(e.game_dll, "wb") as f:
            f.write(kept)
        os.makedirs(os.path.dirname(e.game2_dll), exist_ok=True)
        e.CI.write_fixture(e.game2_dll, e.C.wanted(e.sha1))    # on Steve2's own game only: Steve2 can use it, Steve1 cannot
        j = _tied(e, e.sha1, {"selector": {"proofs": ["A1"]}})
        e.T.admit({}, host=e.T.STEVE2)
        check(sent2 == [(e.T.STEVE2, j["id"])] and e.ran_at(j["id"]) == e.sha1,
              "on Steve2, a build tied job whose companion is on Steve2's own game runs at its own sha: %s" % sent2)
        sent2.clear()
        j = _tied(e, e.sha1, {"selector": {"proofs": ["A1"]}})
        e.T.admit({})
        rec = e.T.read_json(e.T.q("cancelled", j["id"] + ".json")) or {}
        check(not sent2 and e.T.where(j["id"]) == "cancelled" and "left origin/main" in str(rec.get("reason")),
              "on Steve1, a build tied job whose companion is only on Steve2's game is cancelled unspent: %s %s"
              % (sent2, rec.get("reason")))
        os.remove(e.game2_dll)
        e.CI.write_fixture(e.inbox, e.C.wanted(e.sha1))
        sent2.clear()
        j = _tied(e, e.sha1, {"selector": {"proofs": ["A1"]}})
        e.T.admit({}, host=e.T.STEVE2)
        check(sent2 == [(e.T.STEVE2, j["id"])] and e.ran_at(j["id"]) == e.sha1,
              "on Steve2, a build tied job whose companion is only in the shared inbox runs at its own sha: %s" % sent2)
    finally:
        with open(e.inbox, "wb") as f:
            f.write(kept_inbox)
        e.T.remote = real
        with open(e.game_dll, "wb") as f:
            f.write(kept)
        if os.path.exists(e.game2_dll):
            os.remove(e.game2_dll)
        _tied(e, e.sha1, {})
        os.remove(e.T.q("pending", os.listdir(e.T.q("pending"))[0]))


def t_steve3_is_judged_by_its_own_copy(e):
    root = e.T.INSTANCES_WSL
    remote = e.T.remote
    e.T.INSTANCES_WSL = os.path.join(e.repo, "instances")
    e.T.remote = lambda *a, **kw: (0, {"attempt": "C1"})
    game = os.path.join(e.T.INSTANCES_WSL, "c", "game", "BridgeTools", "JawaBench", e.CI.DLL_NAME)
    with open(e.game_dll, "rb") as f:
        kept = f.read()
    try:
        want = e.C.wanted(e.sha1)
        e.CI.write_fixture(e.game_dll, want)
        j = _tied(e, e.sha1, {"selector": {"proofs": ["A1"]}})
        e.T.admit({}, host=e.T.STEVE3)
        check(e.T.where(j["id"]) == "cancelled", "Steve1's copy alone cannot admit a job to Steve3")
        with open(e.game_dll, "wb") as f:
            f.write(kept)
        e.CI.write_fixture(game, want)
        j = _tied(e, e.sha1, {"selector": {"proofs": ["A1"]}})
        e.T.admit({}, host=e.T.STEVE3)
        check(e.T.where(j["id"]) == "running" and e.ran_at(j["id"]) == e.sha1,
              "Steve3's own copy admits a job at its original sha")
    finally:
        with open(e.game_dll, "wb") as f:
            f.write(kept)
        e.T.INSTANCES_WSL, e.T.remote = root, remote
        j = _tied(e, e.sha1, {})
        os.remove(e.T.q("pending", j["id"] + ".json"))


def t_a_build_tied_job_whose_companion_left_origin_main_is_cancelled_unspent(e):
    # OPS_STEVE_DIAGNOSE_INVALID_SHARE_UKDG: 4 such jobs of 2026-11-24/26 were sent and died INVALID DEPLOY `companion
    # STALE` (the stager stages origin/main's companion only), and two of them stopped Steve1 for 30 min
    for what, sha, kw in _tied_kinds(e):
        j = _tied(e, sha, kw)
        e.T.admit({})
        rec = e.T.read_json(e.T.q("cancelled", j["id"] + ".json")) or {}
        check(not e.started and e.T.where(j["id"]) == "cancelled" and "left origin/main" in str(rec.get("reason"))
              and rec.get("job", {}).get("source_sha") == sha,
              "%s whose companion left origin/main is cancelled unspent, at its own sha, with the reason: %s %s"
              % (what, e.started, rec.get("reason")))
    _tied(e, e.sha1, {})        # empties the queue again, whatever the admission did
    os.remove(e.T.q("pending", os.listdir(e.T.q("pending"))[0]))


def t_a_companion_hold_ages_from_the_stagers_last_pass(C, T, state_path, now):
    """RIMMANDRAKE_JOIN_STEVE_LANE_IDLE_ITEMS_SEVEN_EACH_WAIT_ALONE: 2026-11-26 to 27, seven IDLE_EMPTY faults at once on
    'sources at origin/main hash X, the stager last saw Y', each cleared by the stager's next pass. Their grace ran from
    the record's `since`, the staging of days before. Called while origin/main holds a source commit the stager has not
    seen (its record is of the pass before that commit)."""
    st = C.state()
    with open(state_path, "w") as f:
        json.dump(dict(st, since=st["epoch"] - 3 * 86400), f)
    plan = T.fill_plan("Mock", 1, 200, now=now)
    check(plan["verdict"] == "companion" and plan.get("since") == st["epoch"],
          "a hold of sources the stager has not seen ages from the stager's last pass, not from an old staging: "
          "since=%s, last pass %s" % (plan.get("since"), st["epoch"]))
    with open(state_path, "w") as f:
        json.dump(st, f)


OLD, NEW = "1.6.4871 rev590\n", "1.7.5028 rev893\n"


def _version(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def t_the_stage_builds_against_a_game_of_the_companions_version(e):
    """RIMMANDRAKE_FIX_COMPANION_BUILD_FAILS_ON_ARCHBIG_ONE_SEVEN: from 2026-12-03 1:38 PM PST ArchBig was RimWorld 1.7,
    and each pass built for game a against Steam's folder and failed ("Assembly-CSharp.dll not found"). Fake installs:
    game a (Steam's) reads 1.7, game b's own copy reads 1.6, the project expects 1.6."""
    with open(e.argv_file, "w") as f:
        f.write("")
    e.commit(e.tool, "class V16 {}\n")
    n = e.count("count")
    rec = e.C.run_pass()
    with open(e.argv_file) as f:
        argv = f.read().split()
    at = argv[argv.index("--instance") + 1] if "--instance" in argv[:-1] else None
    check(rec["state"] == "staged" and rec.get("how") == "built" and e.count("count") == n + 1 and at == "b",
          "with game a on 1.7 and game b's copy on 1.6, the stage builds for game b: %s, build argv %s" % (
              rec.get("state"), argv))
    _version(e.b_version, NEW)
    try:
        e.commit(e.tool, "class V17 {}\n")
        n = e.count("count")
        rec = e.C.run_pass()
        why = str(rec.get("reason"))
        check(rec["state"] == "failed" and e.count("count") == n and "1.6" in why and why.count("1.7.5028") == 2,
              "no game reads 1.6: failed, no build, the reason names each game and its version: %s %s" % (
                  rec["state"], why[:300]))
        _version(e.b_version, "not a version\n")
        rec = e.C.run_pass(time.time() + e.C.RETRY_S + 1)
        why = str(rec.get("reason"))
        check(rec["state"] == "failed" and e.count("count") == n and "could not" in why,
              "a version that cannot be read: failed, no build, said: %s" % why[:300])
    finally:
        _version(e.b_version, OLD)
    rec = e.C.run_pass(time.time() + 2 * e.C.RETRY_S + 2)
    check(rec["state"] == "staged" and e.count("count") == n + 1, "game b on 1.6 again: staged: %s" % rec.get("state"))

    _version(e.a_version, OLD)
    try:
        e.commit(e.tool, "class BothV16 {}\n")
        n = e.count("count")
        rec = e.C.run_pass()
        with open(e.argv_file) as f:
            argv = f.read().split()
        at = argv[argv.index("--instance") + 1] if "--instance" in argv[:-1] else None
        check(rec["state"] == "staged" and e.count("count") == n + 1 and at == "a",
              "with ArchBig and ArchSmall both on 1.6, the stage builds for ArchBig: %s, build argv %s" %
              (rec["state"], argv))
    finally:
        _version(e.a_version, NEW)


def t_a_failed_builds_output_outlives_the_next_build(failed_rec):
    """Called after a later build succeeded. STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_DBKZZP: the steward's alarm cited
    companion_stage.log, which the next build (15 min later, a success) overwrote, so the failure's cause could not be
    read. The path that the failed record names keeps the failed build's output."""
    named = failed_rec.get("log") or ""
    kept = open(named).read() if os.path.isfile(named) else ""
    check("CS0246" in kept and named in failed_rec["reason"],
          "a failed build's output outlives the next build, at the path its reason names: %s %r" % (named, kept[-80:]))


def main():
    tmp = tempfile.mkdtemp(prefix="rf_cstage_")
    repo, art, steve, qh = (os.path.join(tmp, d) for d in ("repo", "art", "steve", "q"))
    bt_dir = os.path.abspath(os.path.join(HERE, "..", "..", "bridgetools"))
    flags = {k: os.path.join(tmp, k) for k in ("count", "fail", "wrong", "down", "sshlog")}
    build_py, ssh_py = os.path.join(tmp, "b.py"), os.path.join(tmp, "s.py")
    with open(build_py, "w") as f:
        f.write(BUILD)
    with open(ssh_py, "w") as f:
        f.write(FAKE_SSH)
    led, items, pulse = os.path.join(tmp, "ledger", "events.jsonl"), os.path.join(tmp, "items"), os.path.join(tmp, "pulse")
    for d in (os.path.dirname(led), items, pulse, art, qh):
        os.makedirs(d)
    open(led, "w").close()
    # the games of a fake machine: game a (Steam's) on 1.7, game b's own copy on 1.6, the project on 1.6
    steamapps, inst = os.path.join(tmp, "steamapps"), os.path.join(tmp, "instances")
    b_version = os.path.join(inst, "b", "game", "Version.txt")
    a_version = os.path.join(steamapps, "common", "RimWorld", "Version.txt")
    _version(a_version, NEW)
    _version(b_version, OLD)
    _version(os.path.join(tmp, "expected.txt"), "1.6\n")
    _version(os.path.join(tmp, "game_versions.json"), '{"games": {}}')
    for k in ("RM_GAME_INSTANCE", "RM_GAME_INSTANCES"):
        os.environ.pop(k, None)
    os.environ.update(RM_STEAMAPPS=steamapps, RM_INSTANCES_ROOT=inst, RM_HOST="archmagi",
                      RM_RIMWORLD_VERSION_FILE=os.path.join(tmp, "expected.txt"),
                      RM_GAME_VERSIONS_FILE=os.path.join(tmp, "game_versions.json"),
                      RM_GAME_BACKUPS_ROOT=os.path.join(tmp, "storage"), BT_ARGV=os.path.join(tmp, "argv"))
    os.environ.update(
        TESTQ_QUEUE=qh, STEVE_TESTQ_HOME=steve + "/testq", STEVE_GAME_WSL=steve + "/game", STEVE_WSL="fake",
        STEVE2_GAME_WSL=steve + "/game_b",
        TESTQ_SSH="%s %s" % (sys.executable, ssh_py), FAKE_SSH_DOWN=flags["down"], FAKE_SSH_LOG=flags["sshlog"],
        TESTQ_COMPANION_BUILD="%s %s" % (sys.executable, build_py), BT_DIR=bt_dir, BT_COUNT=flags["count"],
        BT_FAIL=flags["fail"], BT_WRONG=flags["wrong"], BT_REPO=repo, BT_ART=art, TESTQ_INGEST_PUSH="0",
        RIMFLOW_LEDGER=led, RIMFLOW_ITEMS=items, RM_PULSE_STATE=pulse, TESTQ_STEWARD_WAKE="0")
    for k in ("RIMFLOW_SEAT", "CLAUDE_PROJECT_DIR", "TESTQ_FILL_MODS"):
        os.environ.pop(k, None)
    sys.path.insert(0, HERE)
    import companion_stage as C
    import brake_release as BR
    import schema as S
    import steward as W
    T, M, CI = C.T, C.M, C.CI
    M.REPO, M.ARTIFACT, T.REPO = repo, art, repo
    W.tick_timer_state = lambda: "active"
    T.fill_rank = lambda mod, n, now, today=None, exclude=(): {"verdict": "pick", "pick": ["c1"], "purpose": "guard",
                                                               "row_items": {}, "text": "would queue c1", "dry": []}
    T.ensure_dirs()
    src = os.path.join(repo, *CI.SRC_REL.split("/"))
    os.makedirs(src)
    subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)

    def commit(name, text):
        path = os.path.join(repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "c")
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        return git(repo, "rev-parse", "--short", "HEAD")

    def same(a, b):
        return git(repo, "rev-parse", a) == git(repo, "rev-parse", b)

    def count(k):
        return os.path.getsize(flags[k]) if os.path.exists(flags[k]) else 0

    def state_file():
        return T.q(C.STATE)

    tool = CI.SRC_REL + "/Tools.cs"
    sha0 = commit(tool, "class A {}\n")

    # ---------------------------------------------- no stager yet: no hold, the worker's refusal stands
    check(T.companion_hold() is None, "no record: the stager never ran, no hold")
    check(T.companion_unready({"source_sha": sha0}) is None, "no record: no admission gate")

    # ---------------------------------------------- the staging itself
    rec = C.run_pass()
    inbox = os.path.join(steve, "testq", "companion", CI.DLL_NAME)
    check(rec["state"] == "staged" and rec["how"] == "built" and count("count") == 1, "first pass builds: %s" % rec)
    with open(inbox, "rb") as f:
        check(CI.embedded(f.read()) == C.wanted(), "the inbox DLL embeds origin/main's source hash")
    check(C.probe()["inbox"] == C.wanted() and C.probe()["game"] == "absent", "the remote reader sees inbox and game")
    check(T.companion_hold() is None, "staged: no hold")
    ssh_before = count("sshlog")
    rec = C.run_pass()
    check(rec["how"] == "unchanged" and count("count") == 1 and count("sshlog") == ssh_before,
          "unchanged sources: no build and no ssh on a tick: %s" % rec.get("how"))
    with open(state_file()) as f:
        check(json.load(f)["epoch"] >= rec["epoch"], "the reading is rewritten every pass")
    commit("docs/readme.txt", "not a companion source\n")
    rec = C.run_pass()
    check(rec["how"] == "unchanged" and count("count") == 1, "a commit elsewhere builds nothing")

    # ---------------------------------------------- the incident: a commit to the companion's sources
    sha1 = commit(tool, "class B {}\n")
    why = T.companion_hold()
    check(why and "companion hold" in why, "a source commit before the pass: held: %s" % why)
    now = time.time()
    plan = T.fill_plan("Mock", 1, 200, now=now)
    check(plan["verdict"] == "companion", "fill_plan says companion, not pick: %s" % plan["verdict"])
    t_a_companion_hold_ages_from_the_stagers_last_pass(C, T, state_file(), now)
    r = T.cmd_fill(type("A", (), dict(mod="Mock", n=1, cap=200))())
    check(r == 0 and not os.listdir(T.q("pending")), "the filler spends no job on it")

    # ---------------------------------------------- admission: ANY job whose companion is not staged waits, not only
    # the filler's (RIMMANDRAKE_HOLD_PENDING_BATCH_AFTER_DELIVERY_DEATH: 17 helper jobs of 5 mods died one after another
    # on 2026-11-12 17:13-18:03 UTC, all `companion STALE ... want 7539f4942fa6`, because the gate covered the filler alone)
    ids = {}

    def pend(name, sha, prio, by="BENCH"):
        j = S.make_job("Mock", {"chains": ["c1"]}, "guard", by, sha)
        j.update(priority=prio)
        S.dump(j, T.q("pending", j["id"] + ".json"))
        ids[name] = j["id"]
    starts, real_remote = [], T.remote
    T.remote = lambda args, stdin=None, timeout=180: (starts.append(
        [n for n, i in ids.items() if i == json.loads(stdin)["id"]][0]) or (0, {"attempt": "A%d" % len(starts)}))
    try:
        pend("JF", sha1, 95, by=T.FILLER)
        pend("JA", sha1, 90)
        pend("JB", sha0, 50)
        T.admit({})
        check(not starts and T.where(ids["JF"]) == "cancelled",
              "a filler job at an unstaged companion is still cancelled at admission: starts %s" % starts)
        ssh_before = count("sshlog")
        T.admit({})
        waits = T.read_json(T.q(T.ADMISSION_WAITS)) or {}
        check(starts == ["JB"] and T.where(ids["JA"]) == "pending" and T.where(ids["JB"]) == "running",
              "a helper job at origin/main's unstaged companion stays pending and the next job, staged, is admitted: %s"
              % starts)
        check(ids["JA"] in waits and "companion for %s not on Guardian" % sha1 in waits[ids["JA"]]["reason"],
              "the wait and its reason are recorded: %s" % waits)
        check(count("sshlog") - ssh_before == 1, "one SteveDesktop probe per admission pass, not one per job: %d"
              % (count("sshlog") - ssh_before))
        import io
        import contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            T.cmd_list(type("A", (), {"state": "pending"})())
        check("waits: companion for %s" % sha1 in out.getvalue(), "testq.py list shows why it waits: %r"
              % out.getvalue()[-200:])
        T.move(ids["JB"], "running", "done", {"job": T.read_json(T.q("running", ids["JB"] + ".json"))["job"], "result": {}})
        with open(inbox, "rb") as f:
            kept = f.read()
        CI.write_fixture(inbox, C.wanted(sha1))     # staged by hand: the stager's own build is counted below
        T.admit({})
        with open(inbox, "wb") as f:
            f.write(kept)
        waits = T.read_json(T.q(T.ADMISSION_WAITS)) or {}
        check(starts == ["JB", "JA"] and ids["JA"] not in waits,
              "once its companion is staged the waiting job is admitted and its wait cleared: %s %s" % (starts, waits))
        for st in ("running", "done", "cancelled"):
            for f in os.listdir(T.q(st)):
                os.remove(T.q(st, f))
        if os.path.exists(T.q(T.ADMISSION_WAITS)):
            os.remove(T.q(T.ADMISSION_WAITS))
        if os.path.exists(T.q("train.json")):
            os.remove(T.q("train.json"))
    finally:
        T.remote = real_remote
    rec = C.run_pass()
    check(rec["state"] == "staged" and rec["how"] == "built" and count("count") == 2, "the next pass stages it: %s" % rec)
    check(T.companion_hold() is None and T.fill_plan("Mock", 1, 200, now=now)["verdict"] == "pick",
          "and the filler picks again")

    # ---------------------------------------------- already there in one game: the other game still needs the inbox
    commit(tool, "class C {}\n")
    CI.write_fixture(os.path.join(steve, "game", "BridgeTools", "JawaBench", CI.DLL_NAME), C.wanted())
    state = C.state()
    S.dump(dict(state, want=C.wanted(), game=C.wanted()), state_file())
    import contextlib as _cl, io as _io
    with _cl.redirect_stdout(_io.StringIO()):
        status_rc = C.main(["status"])
    check(status_rc == 1, "status exits 1 when only Steve1's game copy matches and inbox is stale: rc=%s" % status_rc)
    rec = C.run_pass()
    check(rec["state"] == "staged" and rec["how"] == "built" and rec["inbox"] == C.wanted() and count("count") == 3,
          "Steve1's fresh copy does not replace staging the common inbox: %s" % rec)
    with _cl.redirect_stdout(_io.StringIO()):
        status_rc_after = C.main(["status"])
    check(status_rc_after == 0, "status exits 0 once the shared inbox matches: rc=%s" % status_rc_after)

    # ---------------------------------------------- failures hold, and say so
    commit(tool, "class D {}\n")
    with open(flags["fail"], "w") as f:
        f.write("CS0103\n")
    rec = C.run_pass()
    check(rec["state"] == "failed" and "build.py exit 1" in rec["reason"] and count("count") == 4, "a failed build: %s" % rec)
    check("failed" in (T.companion_hold() or ""), "a failed build holds the filler")
    rec = C.run_pass()
    check(rec["state"] == "failed" and count("count") == 4, "not rebuilt every tick")
    since = rec["since"]
    ls = W.lane_state(time.time(), ["Mock"])
    check(ls["state"] == "IDLE_EMPTY" and "filler held" in ls["reason"] and ls["fault_at"] == since + W.COMPANION_GRACE_S,
          "the steward reads a held filler as a fault after a grace: %s" % ls["reason"][:60])
    with open(flags["fail"], "w") as f:
        f.write("CS0246\n")
    rec = C.run_pass(time.time() + C.RETRY_S + 1)
    check(rec["state"] == "failed" and count("count") == 5, "retried after RETRY_S")
    failed_rec = rec
    os.remove(flags["fail"])
    open(flags["wrong"], "w").close()
    rec = C.run_pass(time.time() + 2 * C.RETRY_S + 2)
    check(rec["state"] == "failed" and "not fresh" in rec["reason"], "a build that is not fresh is never pushed: %s" % rec["reason"][:60])
    os.remove(flags["wrong"])
    rec = C.run_pass(time.time() + 3 * C.RETRY_S + 3)
    check(rec["state"] == "staged" and T.companion_hold() is None, "the fix clears the hold")
    t_a_failed_builds_output_outlives_the_next_build(failed_rec)

    commit(tool, "class E {}\n")
    open(flags["down"], "w").close()
    n = count("count")
    rec = C.run_pass()
    check(rec["state"] == "unread" and count("count") == n and T.companion_hold(), "ssh down: unread, not staged, no build")
    check(C.probe() is None, "the reader says None, never 'absent', when it cannot read")
    os.remove(flags["down"])
    with open(os.path.join(src, "Tools.cs"), "w") as f:
        f.write("class Dirty {}\n")
    behind_at = time.time()
    rec = C.run_pass(behind_at)
    check(rec["state"] == "behind" and count("count") == n, "a worktree off origin/main builds nothing: %s" % rec["state"])
    next_pass = behind_at + 60
    C.run_pass(next_pass)
    plan = T.fill_plan("Mock", 1, 200, now=next_pass)
    check(plan["verdict"] == "companion" and plan.get("since") == behind_at,
          "a second behind pass keeps the first pass's hold time: since=%s, first pass=%s"
          % (plan.get("since"), behind_at))
    git(repo, "checkout", "-q", "--", tool)
    check(C.run_pass()["state"] == "staged", "level again: staged")

    # ---------------------------------------------- a staged record whose copies left SteveDesktop: admission's wait
    # makes the stager look again instead of trusting its "unchanged" shortcut (Codex review of
    # RIMMANDRAKE_HOLD_PENDING_BATCH_AFTER_DELIVERY_DEATH: else the job would wait for good while the stager says staged)
    game_dll = os.path.join(steve, "game", "BridgeTools", "JawaBench", CI.DLL_NAME)
    CI.write_fixture(inbox, "1" * 64)
    CI.write_fixture(game_dll, "1" * 64)
    jw = S.make_job("Mock", {"chains": ["c1"]}, "guard", "BENCH", git(repo, "rev-parse", "--short", "HEAD"))
    S.dump(jw, T.q("pending", jw["id"] + ".json"))
    went, real_remote = [], T.remote
    T.remote = lambda args, stdin=None, timeout=180: (went.append(json.loads(stdin)["id"]), (0, {"attempt": "AW"}))[1]
    try:
        T.admit({})
        check(not went and T.where(jw["id"]) == "pending" and os.path.exists(T.q(C.RECHECK)),
              "the staged companion gone from SteveDesktop: the job waits and the stager is asked to look again")
        n = count("count")
        rec = C.run_pass()
        check(rec["state"] == "staged" and rec["how"] == "built" and count("count") == n + 1
              and not os.path.exists(T.q(C.RECHECK)), "the next pass probes, restages, and clears the ask: %s" % rec)
        T.admit({})
        check(went == [jw["id"]] and not (T.read_json(T.q(T.ADMISSION_WAITS)) or {}),
              "and the waiting job is admitted: %s" % went)
        rec = C.run_pass()
        check(rec["how"] == "unchanged", "with no ask the stager keeps its shortcut: %s" % rec.get("how"))
    finally:
        T.remote = real_remote
        for f in os.listdir(T.q("running")):
            os.remove(T.q("running", f))
        for f in (T.ADMISSION_WAITS, "train.json"):
            if os.path.exists(T.q(f)):
                os.remove(T.q(f))

    # ---------------------------------------------- the admission gate
    sha_new = git(repo, "rev-parse", "--short", "HEAD")
    started = []
    T.remote = lambda args, stdin=None, timeout=180: (started.append(json.loads(stdin)["id"]), (0, {"attempt": "A1"}))[1]

    def pending(sha, by):
        j = S.make_job("Mock", {"chains": ["c1"]}, "guard", by, sha)
        S.dump(j, T.q("pending", j["id"] + ".json"))
        return j

    j = pending(sha1, T.FILLER)
    T.admit({})
    check(T.where(j["id"]) == "cancelled" and not started, "a filler job at a sha whose companion left is cancelled unspent")
    j = pending(sha1, "BENCH")
    T.admit({})
    check(started == [j["id"]], "a hand job is not the gate's: the worker judges it")
    os.remove(T.q("running", j["id"] + ".json"))
    started.clear()

    # RIMMANDRAKE_DIAGNOSE_FLOWWORKS_PUMPS_GIVE_NO_PRESSURE_FOUR_RUNS: two FlowWorks jobs of 2026-11-24 waited behind
    # others, a newer companion was staged, and both died INVALID DEPLOY at an older sha that was on origin/main
    def ran_at(jid):
        sha = T.read_json(T.q("running", jid + ".json"))["job"]["source_sha"]
        os.remove(T.q("running", jid + ".json"))
        return sha

    e = types.SimpleNamespace(T=T, S=S, C=C, repo=repo, tool=tool, sha1=sha1, sha_new=sha_new, started=started, pending=pending,
                              commit=commit, same=same, ran_at=ran_at, CI=CI, game_dll=game_dll, inbox=inbox,
                              game2_dll=os.path.join(steve, "game_b", "BridgeTools", "JawaBench", CI.DLL_NAME))
    t_a_chains_job_follows_origin_main(e)
    sha_new = t_a_follower_waits_for_its_companion(e)
    t_a_build_tied_job_keeps_its_sha(e)
    t_each_game_is_judged_by_the_copies_it_deploys_from(e)
    t_steve3_is_judged_by_its_own_copy(e)
    t_a_build_tied_job_whose_companion_left_origin_main_is_cancelled_unspent(e)
    started.clear()
    j = pending(sha_new, T.FILLER)
    T.admit({})
    check(started == [j["id"]], "a filler job at the staged sources runs")
    os.remove(T.q("running", j["id"] + ".json"))

    # ---------------------------------------------- the brake: a recorded cause, released only once staged
    def res(outcome, cause, note):
        return {"result": {"outcome": outcome, "cause": cause, "note": note}, "finished": S.utcnow()}
    check(T.nonfault_cause(res("INVALID", "DEPLOY", NOTE_3B04B3), []) == "companion_stale",
          "the worker's own stale note is a recorded cause")
    check(T.nonfault_cause(res("INVALID", "DEPLOY", "deploy failed: exit 1"), []) is None, "any other deploy death is a fault")
    check(T.nonfault_cause(res("INVALID", "CANARY", NOTE_3B04B3), []) is None, "that note on another cause excuses nothing")
    for k in ("MISSING", "UNSTAMPED"):
        check(T.nonfault_cause(res("INVALID", "DEPLOY", "companion %s JawaBench.BridgeTools.dll not" % k), []) == "companion_stale",
              "%s too" % k)

    for i in (0, 1):
        j = S.make_job("Mock", {"chains": ["c1"]}, "guard", T.FILLER, sha1)
        j["id"], j["submitted"] = "J%d" % i, "2026-11-03T1%d:00:00Z" % i
        S.dump({"job": j, "result": {"outcome": "INVALID", "cause": "DEPLOY", "note": NOTE_3B04B3},
                "finished": "2026-11-03T1%d:05:00Z" % i}, T.q("done", j["id"] + ".json"))
    sent = []
    BR.submit = lambda mod, req: (sent.append(req), (0, '{"job": "Jc"}'))[1]
    good = T.read_json(state_file())
    S.dump(dict(good, state="failed", reason="dotnet"), state_file())
    rec = BR.decide(time.time(), ["Mock"])
    check(rec["state"] == "wait" and "companion hold" in rec["reason"] and not sent, "no canary while not staged: %s" % rec["state"])
    S.dump(good, state_file())
    rec = BR.decide(time.time(), ["Mock"])
    check(rec["state"] == "released" and len(sent) == 1, "staged: the one canary goes: %s" % rec.get("reason"))

    # ---------------------------------------------- the proof reads the real shapes
    ok, _ = C.proof()
    check(not ok, "proof: no job passed deploy FRESH yet: FAIL")
    fin = "2030-01-01T00:00:00Z"

    def filler_done(jid, finished, comp_state, where="top"):
        rec = {"job": dict(S.make_job("Mock", {"chains": ["c1"]}, "guard", T.FILLER, sha_new), id=jid),
               "result": {"outcome": "DONE", "deployed": {"companion": {"state": comp_state}}}}
        if where == "top":
            rec["finished"] = finished
        elif where == "result":
            rec["result"]["finished"] = finished
        S.dump(rec, T.q("done", jid + ".json"))

    def only_job_clause_red(msg):
        """Everything else in the proof is green, so what is red is the job clause, not a neighbour."""
        ok, lines = C.proof()
        red = [x for x in lines if x.startswith("FAIL")]
        check(not ok and len(red) == 1 and "no filler job" in red[0], "%s: %s" % (msg, red))

    S.dump({"state": "RUNNING", "reason": "x", "jobs": []}, T.q("steward.json"))
    # G2: the item's bar is companion FRESH, and a filler job that got no further than a stale companion is the incident
    for comp_state in ("STALE", "MISSING", "UNSTAMPED", "UNMEASURED"):
        filler_done("Jnotfresh", fin, comp_state)
        only_job_clause_red("proof: a filler job with companion %s is not the proof: FAIL" % comp_state)
    # G3: the contract's `after this fix`: a FRESH filler job before FIXED_AT proves nothing about the fix
    filler_done("Jnotfresh", "2026-11-03T22:39:59Z", "FRESH")
    only_job_clause_red("proof: a filler job FRESH one second before FIXED_AT: FAIL")
    filler_done("Jnotfresh", "2026-11-03T09:30:58Z", "FRESH", where="result")
    only_job_clause_red("proof: the same, its time in result.finished: FAIL")
    filler_done("Jnotfresh", None, "FRESH", where="nowhere")
    only_job_clause_red("proof: a FRESH filler job with no finish time at all: FAIL")
    filler_done("Jnotfresh", "2026-11-03T22:40:01Z", "FRESH")
    check(C.proof()[0], "proof: the same job one second after FIXED_AT: PASS, so those reds were the clause")
    os.remove(T.q("done", "Jnotfresh.json"))
    os.remove(T.q("steward.json"))

    j = S.make_job("Mock", {"chains": ["c1"]}, "guard", "Operations.canary", sha_new)
    j["id"] = "Jfresh"
    S.dump({"job": j, "finished": fin, "result": {"outcome": "DONE", "deployed": {"companion": {"state": "FRESH"}}}},
           T.q("done", "Jfresh.json"))
    S.dump({"state": "RUNNING", "reason": "x", "jobs": []}, T.q("steward.json"))
    check(not C.proof()[0], "proof: a canary alone is not the filler reaching the lane: FAIL")
    j = dict(j, requested_by=T.FILLER)
    S.dump({"job": j, "finished": fin, "result": {"outcome": "DONE", "deployed": {"companion": {"state": "FRESH"}}}},
           T.q("done", "Jfresh.json"))
    S.dump({"state": "BRAKED", "reason": "tail", "jobs": ["J0", "J1"]}, T.q("steward.json"))
    ok, lines = C.proof()
    check(not ok, "proof: the brake that began this still holds: FAIL: %s" % lines[-1][:40])
    S.dump({"state": "RUNNING", "reason": "x", "jobs": []}, T.q("steward.json"))
    ok, lines = C.proof()
    check(ok, "proof: fresh job, lane out of BRAKED, stager alive: PASS: %s" % lines)
    j2 = dict(j, id="Jnew")
    S.dump({"job": j2, "finished": "2031-01-01T00:00:00Z", "result": {"outcome": "INVALID", "cause": "CANARY"}}, T.q("done", "Jnew.json"))
    S.dump({"state": "BRAKED", "reason": "later", "jobs": ["Jnew"]}, T.q("steward.json"))
    check(C.proof()[0], "proof: a later brake on newer jobs is a new incident")
    for jobs, msg in ((["J0", "Jnew"], "a tail reaching back before the proving job"), ([], "a brake naming no jobs"),
                      (["Jgone"], "a brake naming a job with no record"),
                      (["Jgone", "Jnew"], "a tail with one unreadable job")):
        S.dump({"state": "BRAKED", "reason": "tail", "jobs": jobs}, T.q("steward.json"))
        check(not C.proof()[0], "proof: %s is still this brake: FAIL" % msg)
    S.dump({"state": "RUNNING", "reason": "x", "jobs": []}, T.q("steward.json"))

    # G1: the contract's `current for origin/main's companion sources`
    def only_current_clause_red(msg):
        ok, lines = C.proof()
        red = [x for x in lines if x.startswith("FAIL")]
        check(not ok and len(red) == 1 and "stager current" in red[0], "%s: %s" % (msg, red))

    check(C.proof()[0], "proof: green before the source commit")
    live = T.read_json(state_file())
    S.dump(dict(live, want="a" * 64), state_file())
    check(T.companion_hold() is not None, "a record staged for other sources holds the filler")
    only_current_clause_red("proof: a staged, recent record for other sources: FAIL")
    S.dump(live, state_file())
    commit(tool, "class F {}\n")
    only_current_clause_red("proof: a companion source commit the stager has not seen: FAIL")
    rec = C.run_pass()
    check(rec["state"] == "staged" and rec["how"] == "built" and C.proof()[0], "proof: the next pass stages it: PASS: %s" % rec.get("how"))
    head = git(repo, "rev-parse", "refs/remotes/origin/main")
    live = T.read_json(state_file())
    git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    only_current_clause_red("proof: origin/main cannot be hashed: FAIL, never a pass by default")
    S.dump(dict(live, want=None), state_file())
    check(not C.proof()[0], "proof: nothing hashed and no want on the record is not a match")
    S.dump(live, state_file())
    git(repo, "update-ref", "refs/remotes/origin/main", head)
    check(C.proof()[0], "proof: origin/main back: PASS")
    check(not C.proof(time.time() + C.PROOF_MAX_AGE_S + 60)[0], "proof: a stager gone silent: FAIL")
    S.dump(dict(T.read_json(state_file()), state="failed"), state_file())
    check(not C.proof()[0], "proof: a failing stager: FAIL")

    e.count, e.argv_file = count, os.environ["BT_ARGV"]
    e.a_version, e.b_version = a_version, b_version
    t_the_stage_builds_against_a_game_of_the_companions_version(e)

    # ---------------------------------------------- the unit
    # the unit text lives in Utils/systemd/ since 76bd31f806 (testq.UNITS is gone), its clone path literal
    unit = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "systemd",
                             "testq-tick.service")).read()
    pull = "verified_pointer.py sync" if "verified_pointer.py sync" in unit else "pull -q"   # the runner clone's sync
    pos = [unit.find(x) for x in (pull, "companion_stage.py run", "testq.py tick", "testq.py fill")]
    check(min(pos) >= 0 and pos == sorted(pos), "the tick unit stages after its pull, before admit and fill")
    check(re.search(r"ExecStart=-/home/mandrake/ClaudeWork/python/py \S+/src/RimMandrake/Utils/testq/companion_stage\.py", unit),
          "a stager crash does not stop the tick")

    shutil.rmtree(tmp, ignore_errors=True)
    print("RESULT: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
