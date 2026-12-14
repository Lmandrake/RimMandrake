#!/usr/bin/env python3
"""companion_stage.py - keep a FRESH JawaBench companion staged on SteveDesktop for origin/main. No LLM.

COMPANION_STAGE_FIX_JOBS_ARRIVE_STALE (and STEVE_COMPANION_WIRE_STAGE_HAND_CRANKED). The worker refuses a job whose
companion is not built from the job's sources (STEVE_COMPANION_FIX_DLL_STALE_NO_PRIORITIES), and the only thing that
staged one was a person. So each commit to the companion's sources failed every later job at deploy, and two filler
jobs tripped the brake (J20261101T215632Z-85a7de, J20261103T093058Z-dcd4da, J20261103T215041Z-3b04b3).

    companion_stage.py run      one pass; testq-tick.service runs it after its pull, before `tick` and `fill`
    companion_stage.py status   the live answer over ssh: wanted hash, inbox, game copy (exit 0 when ready)
    companion_stage.py proof    read-only: this fix held on the real lane (exit 0, else 1)

A pass hashes the companion sources at origin/main (companion_identity). Unchanged since the last staging: no ssh, no
build. Changed: if SteveDesktop's inbox or game copy already embeds that hash nothing is sent; otherwise build.py --gm
--instance <the first game that reads the project's RimWorld version> here (~14 s measured) and sync_test_mods.companion into the inbox, then read it back. A failed build is retried after
RETRY_S, not every tick. Reading: QHOME/companion_stage.json, rewritten every pass, state:
  staged       the wanted hash is on SteveDesktop (`how`: unchanged, present, built)
  unread       ssh could not read SteveDesktop: said, tried again next pass
  behind       this clone's sources are not origin/main's (a failed pull): nothing built
  failed       the build or the push failed (`reason`, `log`)
  unmeasured   the sources at origin/main could not be hashed

The filler reads that file (testq.companion_hold) and holds rather than spend a job, and `fill_plan` says so as verdict
`companion`, which the steward turns into a fault after a grace. No file at all means this tool never ran: no hold, and
the worker's own refusal still stands. Live, at admission, a filler job at a sha whose companion left SteveDesktop in
the meantime is cancelled (testq.admit), which the brake does not count.
"""
import argparse
import contextlib
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "infrastructure", "stevedesktop"))
sys.path.append(os.path.dirname(HERE))      # Utils: game_version, game_instance (after testq's own modules)
import schema as S  # noqa: E402
import sync_test_mods as M  # noqa: E402  (imports companion_identity)
import testq as T  # noqa: E402

CI = M.CI
STATE = "companion_stage.json"
LOG = "companion_stage.log"
# The last FAILED build's output, which no later build overwrites: the failure cites it (a success 15 min after the
# failure of 2026-12-14T08:43Z overwrote LOG and left the steward's alarm unreadable,
# STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_DBKZZP). One file: the next failure replaces it.
FAILED_LOG = "companion_stage.failed.log"
RECHECK = "companion_recheck.json"  # testq.admit saw origin/main's companion missing on SteveDesktop: probe, don't trust
RETRY_S = 1800              # a build that failed is not retried every tick
# budget: danger=a hung winbuild holds the testq tick (its queue on the shared stage lock included); never reached in the 14
# budget: days to 2026-11-24; no record of its run
BUILD_TIMEOUT_S = 420       # the tick's TimeoutStartSec is 900; winbuild queues on a shared stage lock
FIXED_AT = "2026-11-03T22:40:00Z"   # `proof` counts only jobs finished after this fix began
# budget: danger=an old proof read as a current one; ends no work: the proof reads old
PROOF_MAX_AGE_S = 7200
_READER = ("import re,sys\n"
           "for p in sys.argv[1:]:\n"
           "    try:\n"
           "        b=open(p,'rb').read()\n"
           "    except FileNotFoundError:\n"
           "        print('absent'); continue\n"
           "    m=re.search(rb'%s\\x40([0-9a-f]{64})',b)\n"
           "    print(m.group(1).decode() if m else 'none')\n" % CI.META_KEY)


def state():
    return T.read_json(T.q(STATE))


def wanted(rev="origin/main"):
    return CI.srchash_at(M.REPO, rev)


# Steve2's own install, under its data folder (game_instance.py env b; worker.mods_dir): Steve2 deploys from the shared
# inbox or this copy, never Steve1's game (OPS_STEVE_DIAGNOSE_INVALID_SHARE_UKDG: J20261207T154015Z-2600a4 and
# J20261213T105331Z-d6ef53 were admitted to Steve2 on Steve1's copy and died `companion STALE`)
STEVE2_GAME = os.environ.get("STEVE2_GAME_WSL") or os.path.join(os.path.dirname(T.STEVE2_SAVES), "game")


def remote_paths(host=None):
    """The copies a job on HOST's game can deploy from: the inbox the stager fills, and that game's own copy."""
    if host == T.STEVE2:
        game = STEVE2_GAME
    elif host in T.EXTRA_GAMES:
        game = "%s/%s/game" % (T.INSTANCES_WSL, T.EXTRA_GAMES[host]["letter"])
    else:
        game = M.GAME
    return {"inbox": M.INBOX + "/" + CI.DLL_NAME, "game": game + "/BridgeTools/JawaBench/" + CI.DLL_NAME}


def probe(host=None):
    """-> {"inbox": hash|"none"|"absent", "game": ...} as embedded on SteveDesktop for HOST's game (Steve1 by default),
    or None when it could not be read. A remote python, because a size or a sha256 cannot say which sources built a DLL."""
    paths = remote_paths(host)
    cmd = "python3 -c %s %s %s" % (shlex.quote(_READER), shlex.quote(paths["inbox"]), shlex.quote(paths["game"]))
    try:
        # budget: danger=a hung ssh holds the testq tick; its reach leaves no record; no record of its run
        r = subprocess.run(M.SSH + [cmd], capture_output=True, text=True, timeout=120)
    except (subprocess.TimeoutExpired, OSError):
        return None
    lines = r.stdout.split()
    if r.returncode or len(lines) != 2 or not all(x in ("none", "absent") or (len(x) == 64 and set(x) <= set("0123456789abcdef"))
                                                  for x in lines):
        return None
    return {"inbox": lines[0], "game": lines[1]}


def compile_game():
    """-> (the first game of this machine whose install reads the project's RimWorld major.minor, None) or (None, why
    not). The companion is built for the project's version (SteveDesktop's lane runs Steve2 on it), never against the
    csproj's default folder, which is game a's and may be another version: from 2026-12-03 1:38 PM PST ArchBig was 1.7
    and every pass failed (RIMMANDRAKE_FIX_COMPANION_BUILD_FAILS_ON_ARCHBIG_ONE_SEVEN)."""
    import game_version as GV
    try:
        hits, seen = GV.games_reading()
        if hits:
            return hits[0][0], None
        return None, "no game of this machine reads RimWorld %s, the companion's version: %s" % (GV.expected(), seen)
    except (GV.CouldNotLook, OSError, ValueError) as e:   # game_instance.InstanceError is a ValueError
        return None, "the RimWorld versions of this machine's games could not be read: %s" % e


def build():
    """Build the companion in this clone for compile_game() -> None, or why not. TESTQ_COMPANION_BUILD replaces the
    build.py part of the command (selftests); the game is chosen either way."""
    game, why = compile_game()
    if not game:
        return why
    cmd = os.environ.get("TESTQ_COMPANION_BUILD")
    argv = shlex.split(cmd) if cmd else [sys.executable, os.path.join(M.REPO, "src", "RimMandrake", "bridgetools", "build.py"), "--gm"]
    argv += ["--instance", game]
    try:
        with open(T.q(LOG), "w") as f:
            r = subprocess.run(argv, stdout=f, stderr=subprocess.STDOUT, cwd=M.REPO, timeout=BUILD_TIMEOUT_S)
    except (subprocess.TimeoutExpired, OSError) as e:
        return "build did not finish: %s (%s)" % (str(e)[:200], keep_failed_log())
    return None if r.returncode == 0 else "build.py exit %d (%s)" % (r.returncode, keep_failed_log())


def keep_failed_log():
    """Copy LOG to FAILED_LOG -> the path that holds the failed build's output now (LOG itself if the copy failed)."""
    try:
        shutil.copyfile(T.q(LOG), T.q(FAILED_LOG))
        return T.q(FAILED_LOG)
    except OSError:
        return T.q(LOG)


def stage(want):
    """Build and push -> None, or why not."""
    why = build()
    if why:
        return why
    v = CI.verdict(os.path.join(M.ARTIFACT, CI.DLL_NAME), M.REPO, "HEAD", want=want)
    if v["state"] != "FRESH":
        return "the build is not fresh: " + CI.describe(v)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc = M.companion(True)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        return "push failed: %s" % str(e)[:200]
    if rc:
        return "sync_test_mods.companion refused: " + out.getvalue().strip()[-300:]
    got = probe()
    if not got or got.get("inbox") != want:
        return "pushed, but SteveDesktop's inbox does not read back %s: %s" % (want[:12], got)
    return None


def decide(now, recheck=False):
    """-> the record of this pass (run's body; the record carries `at`, the epoch this state and want began)."""
    prev = state() or {}
    try:
        sha = subprocess.run(["git", "-C", M.REPO, "rev-parse", "--short", "origin/main"], capture_output=True, text=True,
                             timeout=60, check=True).stdout.strip()
        want = wanted()
    except (OSError, subprocess.SubprocessError) as e:
        return {"state": "unmeasured", "want": None, "reason": str(e)}
    rec = {"want": want, "sha": sha}
    if want is None:
        return dict(rec, state="unmeasured", reason="cannot hash %s at origin/main in %s" % (CI.SRC_REL, M.REPO))
    if prev.get("state") == "staged" and prev.get("inbox") == want and not recheck:
        return dict(rec, inbox=want, state="staged", how="unchanged", staged_at=prev.get("staged_at"))
    got = probe()
    if got is None:
        return dict(rec, state="unread", reason="could not read SteveDesktop over ssh")
    rec.update(got)
    if got.get("inbox") == want:
        return dict(rec, state="staged", how="present", staged_at=S.utcnow())
    if prev.get("state") == "failed" and prev.get("want") == want and now - (prev.get("tried") or 0) < RETRY_S:
        return dict(rec, state="failed", reason=prev.get("reason"), tried=prev.get("tried"), log=prev.get("log"))
    try:
        here = CI.srchash_worktree(M.REPO)
    except OSError as e:
        return dict(rec, state="unmeasured", reason="cannot read companion source: %s" % e)
    if here != want:
        return dict(rec, state="behind", reason="%s is not at origin/main's companion sources" % M.REPO)
    why = stage(want)
    if why:
        T.log("companion_stage: %s FAILED: %s" % (want[:12], why))
        return dict(rec, state="failed", reason=why, tried=now, log=T.q(FAILED_LOG) if T.q(FAILED_LOG) in why else T.q(LOG))
    T.log("companion_stage: staged %s (origin/main %s)" % (want[:12], sha))
    return dict(rec, inbox=want, state="staged", how="built", staged_at=S.utcnow())


def run_pass(now=None):
    now = time.time() if now is None else now
    prev = state() or {}
    path = T.q(RECHECK)
    claimed = "%s.reading.%d" % (path, os.getpid())
    try:
        os.replace(path, claimed)
        recheck = True
    except FileNotFoundError:
        recheck = False
    rec = None
    try:
        rec = decide(now, recheck=recheck)
    finally:
        if recheck:
            if rec is None or "inbox" not in rec:
                try:
                    os.link(claimed, path)  # keep the ask unless a newer one arrived during the probe
                except FileExistsError:
                    pass
            os.unlink(claimed)
    same = (prev.get("state"), prev.get("want")) == (rec["state"], rec["want"])
    rec.update(ts=S.utcnow(), epoch=now, since=prev.get("since", now) if same else now)
    S.dump(rec, T.q(STATE))
    return rec


def hold_reason(st, rev="origin/main"):
    """Why the filler may not submit at `rev` given the record `st`, or None. Reads no ssh: fill_plan runs every tick."""
    want = wanted(rev)
    if want is None:
        return "companion hold: cannot hash its sources at %s" % rev
    if st.get("want") != want:
        return "companion hold: sources at %s hash %s, the stager last saw %s" % (rev, want[:12], (st.get("want") or "none")[:12])
    if st.get("state") != "staged":
        return "companion hold: %s for %s: %s" % (st.get("state"), want[:12], str(st.get("reason"))[:200])
    return None


def hold_since(st, rev="origin/main"):
    """-> the epoch a companion hold began, for the steward's grace (COMPANION_GRACE_S), or None. Sources that the stager
    has not seen changed after its last pass, so that pass (`epoch`) is the start, never the record's `since`, the
    staging of days before (seven faults at once, 2026-11-26 to 27, each cleared by the stager's next pass)."""
    want = wanted(rev)
    if want is not None and st.get("want") != want:
        return st.get("epoch") or st.get("since")
    return st.get("since")


def ask_recheck(why):
    """testq.admit: a job waits for origin/main's companion while the last record says it is staged. The record's
    `unchanged` shortcut would never look again, so the next pass probes SteveDesktop (and restages)."""
    st = state() or {}
    if st.get("state") == "staged" and st.get("want") == wanted() and not os.path.exists(T.q(RECHECK)):
        S.dump({"at": S.utcnow(), "why": why}, T.q(RECHECK))
        T.log("companion_stage: recheck asked: %s" % why)


def unready_at(sha, read=None):
    """Live: why a job at `sha` cannot pass deploy, or None (also when that cannot be read: the worker still judges).
    READ replaces probe() (testq.admit reads SteveDesktop once per pass, however many jobs it weighs)."""
    want = wanted(sha)
    got = (read or probe)() if want else None
    if not got or want in got.values():
        return None
    return "companion for %s not on SteveDesktop: its sources hash %s, inbox %s, game %s" % (
        sha, want[:12], got["inbox"][:12], got["game"][:12])


def proof(now=None):
    """-> (ok, [lines]). The item's own bar: a filler job passed deploy FRESH (a canary proves the lane, not that the
    filler reaches it), the lane left BRAKED, and the stager is alive and current for origin/main's companion sources
    (a stale local origin/main reads as not current: fetch first). A later, unrelated brake (its tail newer than the
    proving job) does not un-prove this fix."""
    now = time.time() if now is None else now
    lines, ok = [], True
    st = state() or {}
    age = now - (st.get("epoch") or 0)
    good = st.get("state") == "staged" and age < PROOF_MAX_AGE_S
    ok &= good
    lines.append("%s stager: %s want %s, %.0f s old" % ("ok  " if good else "FAIL", st.get("state"), str(st.get("want"))[:12], age))
    want = wanted()         # a stager that stopped following source changes stays `staged` and recent until PROOF_MAX_AGE_S
    current = want is not None and st.get("want") == want
    ok &= current
    lines.append("%s stager current: origin/main's companion sources hash %s, the stager last saw %s" % (
        "ok  " if current else "FAIL", str(want)[:12], str(st.get("want"))[:12]))
    since = S.parse_ts(FIXED_AT)
    best = None
    for rec in T.records("done"):
        job, res = T.job_of(rec), rec.get("result") or {}
        comp = (res.get("deployed") or {}).get("companion") or {}
        if job.get("requested_by") != T.FILLER or comp.get("state") != "FRESH":
            continue
        try:
            fin = S.parse_ts(rec.get("finished") or res["finished"])
        except (KeyError, TypeError, ValueError):
            continue
        if fin > since and (best is None or fin > best[0]):
            best = (fin, job["id"], job["requested_by"], res.get("outcome"))
    ok &= bool(best)
    lines.append(("ok   job %s (%s) passed deploy with companion FRESH, outcome %s" % best[1:]) if best else
                 "FAIL no filler job has passed deploy with companion FRESH since %s" % FIXED_AT)
    sj = T.read_json(T.q("steward.json")) or {}
    held = sj.get("state") == "BRAKED"
    if held and best:
        fins = []
        for j in sj.get("jobs") or []:
            r = T.read_json(T.q("done", str(j) + ".json")) or {}
            try:
                fins.append(S.parse_ts(r.get("finished") or r["result"]["finished"]))
            except (KeyError, TypeError, ValueError):
                fins.append(0)
        held = not fins or min(fins) < best[0]      # a tail from the proving job on is a new brake, not this one
    ok &= not held
    lines.append("%s steve.state %s: %s" % ("FAIL" if held else "ok  ", sj.get("state"), str(sj.get("reason"))[:160]))
    return ok, lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("verb", nargs="?", default="run", choices=("run", "status", "proof"))
    a = ap.parse_args(argv)
    if a.verb == "run":
        rec = run_pass()
        print("companion_stage: %s %s %s" % (rec["state"], str(rec["want"])[:12], rec.get("how") or rec.get("reason") or ""))
        return 0
    if a.verb == "status":
        want, got = wanted(), probe()
        print(json.dumps({"want": want, "steve": got, "record": state()}, sort_keys=True))
        return 0 if want and got and got.get("inbox") == want else 1
    ok, lines = proof()
    print("\n".join(lines))
    print("PROOF " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
