#!/usr/bin/env python3
"""selftest_stage_act_lands_on_its_base: the promises of design/specs/2026-12-11-stage-act-lands-on-its-base/boundary.md,
one test per promise, each named as the promise is. A tick act (maturation_autonomy._move_and_land) lands a stage move
only while origin still holds the files the move was made from; land.sh's LAND_EXPECT is the check, inside its
fetch-build-push loop. Found by trial C (design/specs/2026-11-29-one-week-of-mods/trial_c_result.md): on a tick clone
whose sync was refused, a replayed act landed with `land.sh -m` and wrote its stale stage record over origin's, and a
run's move that had landed in between was lost.

Offline, on temp roots: a scratch bare origin, the real land.sh and seat_sync.py, no claude, unit, bridge or real
landing."""
import json
import os
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_tick_game_only_exit as G     # noqa: E402  its _root(): a pilot mod at offline_build sent from Stage 6
import maturation as M                       # noqa: E402
import maturation_autonomy as A              # noqa: E402

os.environ.pop("RM_STAGE_LAND", None)        # G sets it to 0 for its own cases; the tick's real sync runs here
UT = os.path.join(os.path.dirname(HERE), "Utils")
LAND = os.path.join(UT, "land.sh")
TMP = tempfile.mkdtemp(prefix="stage_act_base_")
REL = "design/concepts/%s/%s" % (G.PILOT, M.RECORD)


def git(cwd, *a):
    r = subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout.strip()


def world():
    """-> (origin, tick clone): a bare origin and the tick's clone of it, holding G._root()'s tree."""
    root, _ = G._root()
    base = tempfile.mkdtemp(prefix="w_", dir=TMP)
    origin = os.path.join(base, "origin.git")
    git(base, "init", "-q", "--bare", "-b", "main", origin)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "selftest@example.invalid")
    git(root, "config", "user.name", "selftest")
    with open(os.path.join(root, ".gitignore"), "w") as f:
        f.write("design/concepts/*/.stage_move.lock\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    git(root, "remote", "add", "origin", origin)
    git(root, "push", "-q", "origin", "main")
    git(root, "fetch", "-q", "origin")
    git(root, "branch", "-q", "-u", "origin/main")
    return origin, root


def on_origin(origin, rel=REL):
    r = subprocess.run(["git", "--git-dir", origin, "show", "main:" + rel], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def moves(origin):
    text = on_origin(origin)
    return [(m.get("from"), m.get("to"), m.get("at")) for m in json.loads(text).get("moves") or []] if text else None


def snap(root):
    d = os.path.join(root, "design", "concepts", G.PILOT)
    out = {}
    for top, _, fs in os.walk(d):
        for n in fs:
            if n != ".stage_move.lock":
                with open(os.path.join(top, n), "rb") as f:
                    out[os.path.relpath(os.path.join(top, n), root)] = f.read()
    return out


def act(root):
    """The tick's game-only exit, planned at offline_build, landed by its own default landing (land.sh)."""
    return A.gameonly_and_land(root, G.PILOT, [G.LIVE_A, G.LIVE_B], now=100, stage="offline_build")


def run_lands_next_move(origin):
    """A run's clone makes the record's next move (the visit's road back, in_game -> in_game) and pushes it."""
    run = tempfile.mkdtemp(prefix="run_", dir=TMP)
    git(TMP, "clone", "-q", origin, run)
    git(run, "config", "user.email", "selftest@example.invalid")
    git(run, "config", "user.name", "selftest")
    rec = M.load(run, G.PILOT)
    res = {"ok": True, "verdict": {"passed": []}, "revision": (rec["stage"], rec.get("version"), len(rec["moves"]))}
    M._write_advance(run, G.PILOT, "in_game", "BENCH", "selftest: the run's road back opens the next visit", res)
    git(run, "add", "-A", "design")
    git(run, "commit", "-q", "-m", "the run's own move")
    git(run, "push", "-q", "origin", "main")


def t_an_act_on_a_stale_clone_never_overwrites_origins_record():
    """The tick's clone did not see origin's newer record (its sync was refused by a local commit); a run then moved
    the record on origin. The act made on the stale clone is no move: MovedMeanwhile, the files put back, and origin
    keeps the run's move."""
    origin, root = world()
    with open(os.path.join(root, "unlanded.txt"), "w") as f:
        f.write("a local commit not on origin\n")
    git(root, "add", "unlanded.txt")
    git(root, "commit", "-q", "-m", "unlanded local commit")
    run_lands_next_move(origin)
    want = moves(origin)
    was = snap(root)
    try:
        out = "landed: %s" % act(root)
    except A.MovedMeanwhile as e:
        out = "MovedMeanwhile: %s" % str(e)[:160]
    except Exception as e:  # noqa: BLE001
        out = "%s: %s" % (type(e).__name__, str(e)[:160])
    got = moves(origin)
    return out.startswith("MovedMeanwhile") and got == want and snap(root) == was, (out, want, got)


def t_an_act_on_a_level_clone_lands_as_today():
    """A clone level with origin: the act lands its move, as before."""
    origin, root = world()
    try:
        out = act(root)
    except Exception as e:  # noqa: BLE001
        out = "%s: %s" % (type(e).__name__, e)
    got = moves(origin) or []
    return (str(out).startswith("PUBLISHED") and len(got) == 3 and got[-1][:2] == ("offline_build", "in_game")
            and json.loads(on_origin(origin))["stage"] == "in_game"), (out, got)


def _land(root, paths, expect=None):
    env = dict(os.environ, LAND_REPO=root)
    env.pop("LAND_EXPECT", None)
    env.pop("RM_ROLE_UNIT", None)
    if expect is not None:
        env["LAND_EXPECT"] = expect
    return subprocess.run([LAND, "-m", "selftest landing"] + paths, cwd=root, capture_output=True, text=True,
                          timeout=300, env=env)


def _blob(root, rel):
    return git(root, "rev-parse", "HEAD:" + rel)


def t_land_expect_refuses_a_path_origin_changed():
    """land.sh with LAND_EXPECT lines `<blob> <path>`: a path whose blob on origin is not the one named (`absent` for a
    path origin does not hold) exits 2, names the path and pushes nothing. When every named blob is origin's, it lands."""
    origin, root = world()
    base = _blob(root, REL)
    run_lands_next_move(origin)          # origin's record is no longer `base`
    tip = git(root, "ls-remote", "origin", "refs/heads/main").split()[0]
    with open(os.path.join(root, REL), "a") as f:
        f.write("\n")
    r1 = _land(root, [REL], expect="%s %s" % (base, REL))
    after1 = git(root, "ls-remote", "origin", "refs/heads/main").split()[0]
    refused = (r1.returncode == 2 and "REFUSED" in r1.stderr and REL in r1.stderr and after1 == tip)
    # the base named right: origin's blob now, and `absent` for a new file
    git(root, "fetch", "-q", "origin")
    now_blob = git(root, "rev-parse", "origin/main:" + REL)
    new = "design/concepts/%s/version/selftest_new.txt" % G.PILOT
    with open(os.path.join(root, new), "w") as f:
        f.write("new\n")
    r2 = _land(root, [new], expect="absent %s" % new)
    r3 = _land(root, [new], expect="absent %s" % new)       # origin holds it now: `absent` is no longer true
    r4 = _land(root, [REL], expect="%s %s" % (now_blob, REL))
    return (refused and r2.returncode == 0 and r3.returncode == 2 and r4.returncode == 0), (
        r1.returncode, r1.stderr[-200:], r2.returncode, r2.stderr[-200:], r3.returncode, r4.returncode,
        r4.stderr[-200:])


def _push_race(rewind):
    origin, root = world()
    old = git(origin, "rev-parse", "main")
    run_lands_next_move(origin)
    new = git(origin, "rev-parse", "main")
    before, after = (new, old) if rewind else (old, new)
    git(origin, "update-ref", "refs/heads/main", before)
    blob = git(origin, "rev-parse", before + ":" + REL)
    with open(os.path.join(root, REL), "a") as f:
        f.write("\n")
    move = shlex.join(["git", "--git-dir", origin, "update-ref", "refs/heads/main", after, before])
    if rewind:
        # Rewind before receive-pack advertises its tip, where a plain push can still fast-forward.
        script = os.path.join(root, ".git", "receive-race")
        with open(script, "w") as f:
            f.write("#!/bin/sh\nset -eu\n" + move + '\nexec git-receive-pack "$@"\n')
        os.chmod(script, 0o755)
        git(root, "config", "remote.origin.receivepack", script)
    else:
        script = os.path.join(root, ".git", "hooks", "pre-push")
        with open(script, "w") as f:
            f.write('#!/bin/sh\nset -eu\nrm -- "$0"\n' + move + "\n")
        os.chmod(script, 0o755)
    r = _land(root, [REL], expect="%s %s" % (blob, REL))
    tip = git(origin, "rev-parse", "main")
    return (r.returncode == 2 and "REFUSED" in r.stderr and "changed '%s' since" % REL in r.stderr and tip == after,
            (r.returncode, r.stdout, r.stderr[-400:], tip, after))


def t_land_expect_refuses_a_rewind_before_push():
    return _push_race(rewind=True)


def t_land_expect_checks_the_base_again_after_a_push_race():
    return _push_race(rewind=False)


def t_a_landing_without_expect_lands_as_today():
    """With no LAND_EXPECT, land.sh -m lands the working-tree bytes on origin's tip, as before."""
    origin, root = world()
    run_lands_next_move(origin)
    with open(os.path.join(root, "design", "concepts", G.PILOT, "journal.md"), "a") as f:
        f.write("- a line\n")
    r = _land(root, ["design/concepts/%s/journal.md" % G.PILOT])
    return r.returncode == 0 and "PUBLISHED" in r.stdout, (r.returncode, r.stderr[-200:])




def main():
    fails = 0
    tests = [t_an_act_on_a_stale_clone_never_overwrites_origins_record, t_an_act_on_a_level_clone_lands_as_today,
             t_land_expect_refuses_a_path_origin_changed, t_land_expect_refuses_a_rewind_before_push,
             t_land_expect_checks_the_base_again_after_a_push_race, t_a_landing_without_expect_lands_as_today]
    for t in tests:
        try:
            ok, got = t()
        except Exception as e:  # noqa: BLE001
            ok, got = False, "%s: %s" % (type(e).__name__, e)
        print("%s  %s%s" % ("PASS" if ok else "FAIL", t.__name__, "" if ok else "  got: %s" % (got,)))
        fails += 0 if ok else 1
    print("%d of %d passed" % (len(tests) - fails, len(tests)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
