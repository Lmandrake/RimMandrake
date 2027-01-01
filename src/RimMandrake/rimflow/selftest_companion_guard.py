#!/usr/bin/env python3
"""selftest_companion_guard.py - the promises of design/specs/2026-12-16-old-companion-claim-guard/boundary.md, one test each.

Each case plants a companion DLL with a source stamp (companion_identity.write_fixture, plus the build commit the SDK
stamps) and judges it against a throwaway git repository that holds companion sources (RM_COMPANION_REPO). The doors
run for real: `game_lock.py claim|run|wait` on throwaway locks (selftest_game_lock's Box, a test ledger, so a game's DLL
is the one RM_COMPANION_DLL_<LETTER> names), scene.py's open on the fake world and scene_world.lock_take on a Box, and
`companion_guard.py status` with the other machine behind a stub that replaces ssh (RM_FAR_SSH).
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
BT = os.path.join(os.path.dirname(HERE), "bridgetools")
for _p in (HERE, UTILS, BT):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import selftest_game_lock as SG   # noqa: E402  (its Box, sleeper, kill; its main() is not run on import)
from selftest_game_lock import Box, sleeper, kill  # noqa: E402
import companion_identity as CI   # noqa: E402

GL = SG.GL
TMP = SG.TMP
CG = os.path.join(HERE, "companion_guard.py")
FAILS = []
OLD_HASH = "0" * 64
SRC = "src/RimMandrake/bridgetools/JawaBench.BridgeTools"


def check(cond, msg, detail=""):
    print(("ok   " if cond else "FAIL ") + msg + ("" if cond else "  %s" % (detail,))[:1500])
    if not cond:
        FAILS.append(msg)
    return bool(cond)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, check=True).stdout.strip()


class Repo:
    """A throwaway repository: c1 adds the companion sources, c2 changes only another file, c3 changes the companion."""

    def __init__(self):
        self.d = os.path.join(TMP, "repo%d" % (len(os.listdir(TMP)) + 1))
        os.makedirs(os.path.join(self.d, SRC))
        git(self.d, "init", "-q")
        git(self.d, "config", "user.email", "t@t")
        git(self.d, "config", "user.name", "t")
        self.c1 = self.commit({SRC + "/Tools.cs": "class A {}\n"}, "c1")
        self.c2 = self.commit({"README.md": "not the companion\n"}, "c2")
        git(self.d, "branch", "later")
        git(self.d, "checkout", "-q", "later")
        self.c3 = self.commit({SRC + "/Tools.cs": "class A { int b; }\n"}, "c3")
        git(self.d, "checkout", "-q", self.c2)       # HEAD is c2; c3 lives on `later`

    def commit(self, files, msg):
        for rel, text in files.items():
            p = os.path.join(self.d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        git(self.d, "add", "-A")
        git(self.d, "commit", "-q", "-m", msg)
        return git(self.d, "rev-parse", "HEAD")

    def at(self, rev):
        return CI.srchash_at(self.d, rev)


def plant(path, src_hash, build_commit=None):
    """A stand-in companion: the source stamp, and the build commit as the SDK writes AssemblyInformationalVersion."""
    CI.write_fixture(path, src_hash)
    if build_commit:
        with open(path, "ab") as f:
            f.write(("1.0.0+%s" % build_commit).encode("utf-16-le") + b"\x00\x00")
    return path


def box(repo, b_hash=None, b_commit=None):
    """A throwaway Archmagi whose ArchSmall (b) holds a companion stamped b_hash (None: no stamp; "": no file)."""
    bx = Box()
    dll = os.path.join(bx.d, "dll_b", CI.DLL_NAME)
    if b_hash != "":
        plant(dll, b_hash, b_commit)
    bx.env.update(RM_COMPANION_REPO=repo.d, RM_COMPANION_DLL_B=dll)
    return bx


def guard():
    import companion_guard
    return companion_guard


# ----------------------------------------------------------------------------------------------------------------------
def t_a_claim_of_a_game_with_an_old_companion_is_refused_with_its_repair():
    repo = Repo()
    bx = box(repo, OLD_HASH)
    r = bx.gl("claim", "ArchSmall", "--for", "a test")
    out = r.stdout + r.stderr
    check(r.returncode == 4, "a claim of an old companion exits 4", out)
    check("OLD" in out and "REPAIR: python3 src/RimMandrake/bridgetools/build.py --gm --apply --instance ArchSmall" in out,
          "the refusal names OLD and the build.py repair for that game", out)
    check(bx.lock(bx.b) is None, "the lock stays free after the refusal", bx.lock(bx.b))


def t_a_claim_of_a_game_with_the_current_companion_is_taken():
    repo = Repo()
    bx = box(repo, repo.at(repo.c2))
    s = sleeper()
    r = bx.gl("claim", "ArchSmall", "--for", "a test", pid=s.pid)
    check(r.returncode == 0 and "CLAIMED" in r.stdout, "a claim of the current companion is taken", r.stdout + r.stderr)
    kill(s)


def t_a_commit_that_changes_no_companion_source_keeps_a_game_current():
    repo = Repo()
    G = guard()
    dll = plant(os.path.join(TMP, "c1_build", CI.DLL_NAME), repo.at(repo.c1), repo.c1)
    v = G.judge(G.facts_of(dll, True), repo=repo.d, ref=repo.c2, fetch=False)
    check(v["state"] == "CURRENT", "a build of c1 reads CURRENT at c2 (c2 changes no companion source)", v)
    v = G.judge(G.facts_of(dll, True), repo=repo.d, ref=repo.c3, fetch=False)
    check(v["state"] == "OLD", "a build of c1 reads OLD at c3 (c3 changes the companion)", v)


def t_a_clean_build_of_a_later_commit_reads_current():
    repo = Repo()
    G = guard()
    dll = plant(os.path.join(TMP, "c3_build", CI.DLL_NAME), repo.at(repo.c3), repo.c3)
    v = G.judge(G.facts_of(dll, True), repo=repo.d, ref=repo.c2, fetch=False)
    check(v["state"] == "CURRENT" and v.get("covered_by") == repo.c3,
          "a clean build of the later c3 reads CURRENT against c2, held by c3", v)
    dirty = plant(os.path.join(TMP, "c3_dirty", CI.DLL_NAME), OLD_HASH, repo.c3)
    v = G.judge(G.facts_of(dirty, True), repo=repo.d, ref=repo.c2, fetch=False)
    check(v["state"] == "OLD", "a build stamped c3 whose sources are not c3's reads OLD", v)


def t_the_four_answers_are_told_apart():
    repo = Repo()
    G = guard()
    d = os.path.join(TMP, "four")
    cur = plant(os.path.join(d, "cur", CI.DLL_NAME), repo.at(repo.c2))
    old = plant(os.path.join(d, "old", CI.DLL_NAME), OLD_HASH)
    unstamped = plant(os.path.join(d, "unstamped", CI.DLL_NAME), None)
    missing = os.path.join(d, "missing", CI.DLL_NAME)
    got = {k: G.judge(G.facts_of(p, True), repo=repo.d, ref=repo.c2, fetch=False)
           for k, p in (("cur", cur), ("old", old), ("unstamped", unstamped), ("missing", missing))}
    check([got[k]["state"] for k in ("cur", "old", "unstamped", "missing")] == ["CURRENT", "OLD", "UNREAD", "NONE"],
          "current, old, no stamp and no DLL read CURRENT, OLD, UNREAD, NONE", got)
    check("no source stamp" in got["unstamped"]["line"], "UNREAD names its cause (no source stamp)", got["unstamped"])
    v = G.judge(G.facts_of(cur, True), repo=os.path.join(d, "not_a_repo"), ref="HEAD", fetch=False)
    check(v["state"] == "UNREAD" and "current companion source" in v["line"],
          "a current source that cannot be hashed reads UNREAD, by name", v)
    check(G.refusal_code(got["old"]) == 4 and G.refusal_code(got["missing"]) == 4
          and G.refusal_code(got["unstamped"]) == 2 and G.refusal_code(got["cur"]) is None,
          "OLD and NONE refuse exit 4, UNREAD exit 2, CURRENT passes", got)
    gone = G.facts_of(os.path.join(d, "no_install", CI.DLL_NAME), False)
    check(G.judge(gone, repo=repo.d, ref=repo.c2, fetch=False)["state"] == "NOT A LIVE GAME",
          "a game with no install here reads NOT A LIVE GAME", gone)


def t_run_is_refused_and_runs_nothing():
    repo = Repo()
    bx = box(repo, OLD_HASH)
    marker = os.path.join(bx.d, "ran")
    r = bx.gl("run", "ArchSmall", "--for", "a test", "--", "touch", marker)
    check(r.returncode == 4 and not os.path.exists(marker), "run on an old companion exits 4 and CMD never starts",
          r.stdout + r.stderr)


def t_despite_old_companion_passes_the_guard():
    repo = Repo()
    bx = box(repo, OLD_HASH)
    s = sleeper()
    r = bx.gl("claim", "ArchSmall", "--for", "install the companion", "--despite-old-companion", "it installs it",
              pid=s.pid)
    check(r.returncode == 0 and "it installs it" in r.stderr, "despite-old-companion takes the game and says why",
          r.stdout + r.stderr)
    kill(s)


def t_a_take_already_held_is_not_checked():
    repo = Repo()
    bx = box(repo, OLD_HASH)
    s = sleeper()
    r = bx.gl("claim", "ArchSmall", "--for", "held", "--despite-old-companion", "the test's holder", pid=s.pid)
    again = bx.gl("claim", "ArchSmall", "--for", "held", pid=s.pid)
    check(r.returncode == 0 and again.returncode == 0 and "already held" in again.stdout,
          "a re-entrant claim of a held game passes whatever its companion", again.stdout + again.stderr)
    kill(s)


def t_wait_ends_at_once_when_every_wanted_game_is_old():
    repo = Repo()
    bx = box(repo, OLD_HASH)
    t0 = time.time()
    r = bx.gl("wait", "ArchSmall", "--for", "a test", timeout=60)
    check(r.returncode == 4 and time.time() - t0 < 30 and "REPAIR:" in r.stdout + r.stderr,
          "wait for an old game ends at once with exit 4 and the repair", (r.returncode, r.stdout + r.stderr))


def t_scene_open_refuses_old_companion():
    import selftest_scene_library as SL
    W = SL.world()
    W.lock_code = 4
    e = SL.refused("OLD_COMPANION", SL.scene.open, "ArchSmall")
    check("planted 4" in e.repair, "scene.open refuses OLD_COMPANION with the claim's line as repair", e.repair)
    repo = Repo()
    bx = box(repo, OLD_HASH)
    code = ("import sys; sys.path.insert(0, %r); import scene_world as w; r = object.__new__(w.RealWorld)"
            ".lock_take('b', 'scene.open a test'); print(r['code']); print(r['line'])" % UTILS)
    p = subprocess.run([sys.executable, "-c", code], env=bx.env, capture_output=True, text=True, timeout=120)
    check(p.stdout.split("\n")[0] == "4" and "REPAIR:" in p.stdout, "scene_world.lock_take claims with the guard on",
          p.stdout + p.stderr)


def far_world(repo, near_hashes, far_hashes):
    """-> the near box (Archmagi) whose ssh reaches a far box (SteveDesktop) through the stub."""
    import selftest_game_wait as SW
    near, far = Box(), Box()
    far.env.update(RM_HOST="stevedesktop", RM_COMPANION_REPO=repo.d)
    for k in ("RM_FAR_SSH", "RM_FAR_STUB_ENV"):
        far.env.pop(k, None)
    for bx, hashes in ((near, near_hashes), (far, far_hashes)):
        for letter, h in hashes.items():
            p = os.path.join(bx.d, "dll_" + letter, CI.DLL_NAME)
            if h != "":
                plant(p, h)
            bx.env["RM_COMPANION_DLL_" + letter.upper()] = p
    envf = os.path.join(near.d, "far_env.json")
    with open(envf, "w", encoding="utf-8") as f:
        json.dump(far.env, f)
    near.env.update(RM_FAR_SSH="%s %s" % (sys.executable, SW.STUB), RM_FAR_STUB_ENV=envf, RM_COMPANION_REPO=repo.d,
                    RM_FAR_CLONE_STEVEDESKTOP=SW.FAR_CLONE, RM_FAR_CLONE_ARCHMAGI=SW.FAR_CLONE)
    return near


def t_status_prints_one_line_for_each_game():
    repo = Repo()
    cur = repo.at(repo.c2)
    near = far_world(repo, {"a": cur, "b": cur}, {"a": cur, "b": OLD_HASH, "c": "", "d": ""})
    r = subprocess.run([sys.executable, CG, "status", "--no-fetch"], env=near.env, capture_output=True, text=True,
                       timeout=120)
    import game_names
    names = [g[0] for g in game_names.GAMES]
    lines = [x for x in r.stdout.splitlines() if x.split(":")[0] in names]
    want = dict({n: "NONE" for n in names},     # Steve3 and on: no companion was planted
                ArchBig="CURRENT", ArchSmall="CURRENT", Steve1="CURRENT", Steve2="OLD")
    got = {x.split(":")[0]: x.split(":")[1].split()[0] for x in lines}
    check(len(lines) == len(names) and got == want and r.returncode == 1,
          "status prints every game of game_names.GAMES, the far ones over ssh, and exits 1 on an old game", r.stdout + r.stderr)
    check("--instance Steve2" in r.stdout, "the old far game's line carries its repair", r.stdout)
    near.env["RM_FAR_SSH"] = "false"
    r = subprocess.run([sys.executable, CG, "status", "--no-fetch"], env=near.env, capture_output=True, text=True,
                       timeout=120)
    got = {x.split(":")[0]: x.split(":")[1].split()[0] for x in r.stdout.splitlines() if x.startswith("Steve")}
    check(got == {n: "UNREAD" for n in game_names.names_on("stevedesktop")} and r.returncode == 2,
          "a far machine that does not answer reads UNREAD for each of its games, exit 2", r.stdout + r.stderr)


def t_the_far_command_sources_steve_env_on_stevedesktop_only():
    import game_wait
    old = os.environ.pop("RM_FAR_SSH", None)
    try:
        to_arch = " ".join(game_wait._far_cmd("archmagi", "true"))
        to_steve = " ".join(game_wait._far_cmd("stevedesktop", "true"))
    finally:
        if old is not None:
            os.environ["RM_FAR_SSH"] = old
    check("testcentre_env.sh" not in to_arch and "testcentre_env.sh" in to_steve,
          "only a far command to SteveDesktop sources its environment file", (to_arch, to_steve))


def t_a_clone_behind_origin_fetches_once_on_unknown_build_commit():
    G = guard()
    base = os.path.join(TMP, "behind_origin")
    bare, pusher, clone1, clone2 = [os.path.join(base, n) for n in ("origin.git", "pusher", "clone1", "clone2")]
    os.makedirs(bare)
    git(bare, "init", "--bare", "-q")
    git(bare, "symbolic-ref", "HEAD", "refs/heads/main")
    os.makedirs(os.path.join(pusher, SRC))
    git(pusher, "init", "-q")
    git(pusher, "config", "user.email", "t@t")
    git(pusher, "config", "user.name", "t")
    git(pusher, "checkout", "-q", "-B", "main")
    with open(os.path.join(pusher, SRC, "Tools.cs"), "w", encoding="utf-8") as f:
        f.write("class A {}\n")
    git(pusher, "add", "-A")
    git(pusher, "commit", "-q", "-m", "c1")
    c1 = git(pusher, "rev-parse", "HEAD")
    git(pusher, "remote", "add", "origin", bare)
    git(pusher, "push", "-q", "origin", "main")
    subprocess.run(["git", "clone", "-q", bare, clone1], check=True)
    subprocess.run(["git", "clone", "-q", bare, clone2], check=True)
    with open(os.path.join(pusher, SRC, "Tools.cs"), "w", encoding="utf-8") as f:
        f.write("class A { int fetched; }\n")
    git(pusher, "add", "-A")
    git(pusher, "commit", "-q", "-m", "c_new")
    c_new = git(pusher, "rev-parse", "HEAD")
    git(pusher, "push", "-q", "origin", "main")
    dll_new = plant(os.path.join(base, "new", CI.DLL_NAME), CI.srchash_at(pusher, c_new), c_new)
    dll_old = plant(os.path.join(base, "old", CI.DLL_NAME), CI.srchash_at(pusher, c1), c1)
    v = G.judge(G.facts_of(dll_new, True), repo=clone1, fetch=True)
    check(v["state"] == "CURRENT" and v.get("ref") == "origin/main" and v.get("ref_commit") == c_new,
          "a behind clone fetches origin main once on an unknown build commit and reads CURRENT", v)
    v_old = G.judge(G.facts_of(dll_old, True), repo=clone1, fetch=False)
    check(v_old["state"] == "OLD" and v_old.get("ref") == "origin/main",
          "a build matching only an older local HEAD reads OLD against origin/main", v_old)
    bx = Box()
    bx.env.update(RM_COMPANION_REPO=clone2, RM_COMPANION_DLL_B=dll_new)
    s = sleeper()
    r = bx.gl("claim", "ArchSmall", "--for", "a test", pid=s.pid)
    check(r.returncode == 0 and "CLAIMED" in r.stdout,
          "claim on a behind clone fetches origin main once and takes a game holding the newer build", r.stdout + r.stderr)
    kill(s)


BUILD_STUB = '''import os, sys
sys.path.insert(0, os.environ["TEST_BT"])
import companion_identity as CI
open(os.environ["TEST_LOG"], "a").write(" ".join(sys.argv[1:]) + "|" + os.path.abspath(__file__) + "\\n")
if os.environ.get("TEST_BUILD_FAILS"):
    sys.exit("BUILD FAILED: planted")
CI.write_fixture(os.environ["RM_COMPANION_DLL_B"], os.environ["TEST_WANT"])
'''


def install_world(b_hash, fails=False, up=False):
    """companion_guard.install(ArchSmall) in this process: a throwaway origin whose build.py is a stub that writes the
    stamp it was told -> (code, its lines, the stub's calls, the DLL, the scratch folder)."""
    from unittest import mock
    G = guard()
    repo = Repo()
    repo.commit({"src/RimMandrake/bridgetools/build.py": BUILD_STUB}, "the stub builder")
    d = os.path.join(TMP, "install%d" % (len(os.listdir(TMP)) + 1))
    dll, log, scratch = os.path.join(d, "dll", CI.DLL_NAME), os.path.join(d, "log"), os.path.join(d, "scratch")
    os.makedirs(scratch)
    if b_hash == "":            # no companion at all: only its folder, for the stub to write into
        os.makedirs(os.path.dirname(dll))
    else:
        plant(dll, b_hash)
    env = {"RM_COMPANION_REPO": repo.d, "RM_COMPANION_DLL_B": dll, "TEST_BT": BT, "TEST_LOG": log,
           "TEST_WANT": repo.at("HEAD"), "RM_SCRATCH_ROOT": scratch, "TEST_BUILD_FAILS": "1" if fails else ""}
    if b_hash == "want":
        plant(dll, repo.at("HEAD"))
    said = []
    with mock.patch.dict(os.environ, env), mock.patch.object(G, "_up", lambda letter: up):
        rc = G.install("ArchSmall", why="a test", out=said.append)
        state = G.judge(G.facts("b"), fetch=False)["state"]
    calls = open(log).read().splitlines() if os.path.exists(log) else []
    return rc, "\n".join(said), calls, state, scratch, repo


def t_install_puts_the_current_companion_into_an_old_game():
    rc, said, calls, state, scratch, repo = install_world(OLD_HASH)
    check(rc == 0 and state == "CURRENT", "install on an old game exits 0 and the game reads CURRENT", (rc, state, said))
    check(len(calls) == 1 and "--apply" in calls[0] and "--instance ArchSmall" in calls[0], "build.py deploys to that game", calls)
    check(bool(calls) and not calls[0].split("|")[1].startswith(repo.d), "it builds from an export, never in the clone", calls)
    check(os.listdir(scratch) == [], "the export is gone afterwards", os.listdir(scratch))
    import build            # on Guardian no game has Oracle or RimDefDump: an export without their DLLs did not compile
    need = ["src/RimMandrake/" + folder for _e, _p, folder, dll in build._REFERENCE_DIRS if dll]
    check(len(need) > 1 and set(need) <= set(guard().EXPORT), "the export has every committed DLL that the builder refers to", need)


def t_install_puts_the_companion_into_a_game_that_has_none():
    rc, said, calls, state, scratch, _r = install_world("")
    check(rc == 0 and state == "CURRENT", "install on a game with no companion exits 0 and it reads CURRENT", (rc, state, said))
    check(len(calls) == 1 and "--instance ArchSmall" in calls[0], "build.py deploys once to the game with no companion", calls)
    check(os.listdir(scratch) == [], "the export for a game with no companion is gone too", os.listdir(scratch))


def t_install_on_a_current_game_builds_nothing():
    rc, said, calls, state, _s, _r = install_world("want", up=True)
    check(rc == 0 and calls == [] and "CURRENT" in said, "install on a current game builds nothing, also while it is up", (rc, said, calls))


def t_install_leaves_a_running_game_alone():
    rc, said, calls, state, _s, _r = install_world(OLD_HASH, up=True)
    check(rc == 75 and calls == [] and state == "OLD" and "is up" in said,
          "install on an old game that is up exits 75, says so and builds nothing", (rc, said, calls, state))


def t_an_install_whose_build_fails_says_so_and_cleans_up():
    rc, said, calls, state, scratch, _r = install_world(OLD_HASH, fails=True)
    check(rc == 1 and "BUILD FAILED: planted" in said and state == "OLD", "a failed build exits 1 with the builder's own line",
          (rc, said, state))
    check(os.listdir(scratch) == [], "the export of a failed build is gone too", os.listdir(scratch))


def main():
    for t in (t_install_puts_the_current_companion_into_an_old_game,
              t_install_puts_the_companion_into_a_game_that_has_none,
              t_install_on_a_current_game_builds_nothing,
              t_install_leaves_a_running_game_alone,
              t_an_install_whose_build_fails_says_so_and_cleans_up,
              t_a_claim_of_a_game_with_an_old_companion_is_refused_with_its_repair,
              t_a_claim_of_a_game_with_the_current_companion_is_taken,
              t_a_commit_that_changes_no_companion_source_keeps_a_game_current,
              t_a_clean_build_of_a_later_commit_reads_current,
              t_the_four_answers_are_told_apart,
              t_run_is_refused_and_runs_nothing,
              t_despite_old_companion_passes_the_guard,
              t_a_take_already_held_is_not_checked,
              t_wait_ends_at_once_when_every_wanted_game_is_old,
              t_scene_open_refuses_old_companion,
              t_status_prints_one_line_for_each_game,
              t_the_far_command_sources_steve_env_on_stevedesktop_only,
              t_a_clone_behind_origin_fetches_once_on_unknown_build_commit):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a test that cannot run is a failure by name, never a pass
            check(False, "%s ran to its end" % t.__name__, "%s: %s" % (type(e).__name__, e))
    for p in SG.SLEEPERS:
        if p.poll() is None:
            p.kill()
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
