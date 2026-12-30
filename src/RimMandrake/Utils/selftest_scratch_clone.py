#!/usr/bin/env python3
"""Selftest for scratch_clone.py — a throwaway seed/store/scratch tree under
/home/mandrake/rm/scratch/<SEAT>/ (ext4, never /tmp), every path env-overridden so the real
store and ~/.local/state/rm-objstore are never touched."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SEAT = "SELFTEST"
BASE = Path("/home/mandrake/rm/scratch") / os.environ.get("RM_SEAT", "BENCH") / f"_selftest_objstore_{os.getpid()}"
os.environ.update({
    "RM_SEAT": SEAT,
    "RM_OBJSTORE": str(BASE / "store.git"),
    "RM_OBJSTORE_SEED": str(BASE / "mirror.git"),
    "RM_SCRATCH_ROOT": str(BASE / "scratch"),
    "RM_OBJSTORE_STATE": str(BASE / "state"),
    "RM_OBJSTORE_SCAN": str(BASE / "scratch" / "*" / "*"),
    # a floor every test disk clears: the shipped 210 GB line refused every pool clone on SteveDesktop's 80 GB disk
    "RM_POOL_FLOOR_GB": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
})
import scratch_clone as sc  # noqa: E402

FAILS: list[str] = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL", msg)


def sh(*a, cwd=None):
    return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def commit_to_seed(work: Path, fname: str, text: str):
    (work / fname).parent.mkdir(parents=True, exist_ok=True)
    (work / fname).write_text(text)
    sh("git", "-C", str(work), "add", fname)
    sh("git", "-C", str(work), "commit", "-q", "-m", fname)
    sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with redirect_stdout(buf):
        r = fn(*a, **k)
    return r, buf.getvalue()


def cone_imports_check():
    """Every src/RimMandrake package that code in the default cone imports is in the cone too
    (RIMMANDRAKE_ADD_CONTRACTS_TO_SCRATCH_CLONE_DEFAULT_CONE: 12 rimflow/Utils files import `contracts`, outside
    BASE_CONE, so their selftests crashed with ModuleNotFoundError in every default helper clone). Reads HEAD's tree,
    so it sees the whole repo from a sparse clone."""
    import re
    repo = HERE.parents[2]
    pkgs = {p.split("/")[-1] for p in sh("git", "-C", str(repo), "ls-tree", "-d", "--name-only", "HEAD",
                                         "src/RimMandrake/").split("\n") if p}
    check(len(pkgs) > 5 and "contracts" in pkgs, f"the instrument sees src/RimMandrake's packages ({len(pkgs)})")
    cone_dirs = [d for d in sc.BASE_CONE if d.startswith("src/RimMandrake/")]
    files = [f for f in sh("git", "-C", str(repo), "ls-tree", "-r", "--name-only", "HEAD", *cone_dirs).split("\n")
             if f.endswith(".py")]
    missing = {}
    for f in files:
        text = sh("git", "-C", str(repo), "show", "HEAD:" + f)
        for n in re.findall(r"^\s*(?:from|import)\s+([A-Za-z_]\w*)", text, re.M):
            if n in pkgs and "src/RimMandrake/" + n not in sc.BASE_CONE:
                missing.setdefault(n, f)
    check(len(files) > 100, f"the scan read the cone's code ({len(files)} files)")
    check(not missing, f"packages the cone's code imports are outside BASE_CONE: {missing}")


def t_github_main_past_a_lagging_mirror_is_landed(work: Path, scr: Path, plant) -> None:
    """Page: design/specs/2026-12-03-unlanded-asks-github/boundary.md. Run inside main()'s fixture: `work` is the seed that
    the fixture mirror holds at its tip, `scr` the scratch seat folder, `plant` makes a --shared clone of `work` there."""
    import scratch_reap as sr
    # RIMMANDRAKE_TRUST_LANDED_TIP_MIRROR_LAG_CRIES_UNLANDED (seats incident 2026-12-03): a clone whose commit is on GitHub's
    # main but past the lagging mirror's tip read "14 commit(s) on no remote". Only GitHub itself, asked through the
    # MIRROR's own origin (never the clone's: its origin can be another local clone), proves that push.
    gh = BASE / "github.git"
    sh("git", "init", "-q", "--bare", "--initial-branch=main", str(gh))
    sh("git", "-C", str(work), "push", "-q", str(gh), "HEAD:refs/heads/main")
    mirror_tip = sh("git", "-C", str(BASE / "mirror.git"), "rev-parse", "refs/remotes/origin/main")
    lag_env = {**os.environ, "GIT_AUTHOR_DATE": "1700007000 +0000", "GIT_COMMITTER_DATE": "1700007000 +0000"}
    for n in ("lagged", "lagnot"):
        plant(n)
        subprocess.run(["git", "-C", str(scr / n), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
                        "-m", f"{n} work"], check=True, env=lag_env)
    sh("git", "-C", str(scr / "lagged"), "push", "-q", str(gh), "HEAD:refs/heads/main")     # on GitHub; the mirror lags
    # GitHub must also prove a landed ancestor when its main has moved on.
    github_tip = sh("git", "-C", str(gh), "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "later GitHub work")
    sh("git", "-C", str(gh), "update-ref", "refs/heads/main", github_tip)
    sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
    sr._TRUE_TIP.clear()
    check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "lagged")[0],
          f"with no origin on the mirror, nothing proves the push: held: {sc.clone_unlanded(scr / 'lagged')}")
    sh("git", "-C", str(BASE / "mirror.git"), "remote", "add", "origin", str(BASE / "github_gone.git"))
    sr._TRUE_TIP.clear()
    check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "lagged")[0],
          f"GitHub unreachable: the commit is held, never cleared: {sc.clone_unlanded(scr / 'lagged')}")
    sh("git", "-C", str(BASE / "mirror.git"), "remote", "set-url", "origin", str(gh))
    fetch_head = BASE / "mirror.git" / "FETCH_HEAD"
    previous_fetch = f"{mirror_tip}\t\tprevious fetch\n".encode()
    fetch_head.write_bytes(previous_fetch)
    list_refs = ("git", "-C", str(BASE / "mirror.git"), "for-each-ref", "--format=%(refname) %(objectname)")
    previous_refs = sh(*list_refs)
    sr._TRUE_TIP.clear()
    check(sc.clone_unlanded(scr / "lagged")[0] == [],
          f"an ancestor of GitHub's main past the lagging mirror is landed: {sc.clone_unlanded(scr / 'lagged')}")
    check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "lagnot")[0],
          f"a commit on no ref of GitHub is still held: {sc.clone_unlanded(scr / 'lagnot')}")
    sh("git", "-C", str(scr / "lagnot"), "update-ref", "refs/remotes/origin/main", "HEAD")
    check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "lagnot")[0],
          f"the clone's own tracking ref at its tip still proves nothing: {sc.clone_unlanded(scr / 'lagnot')}")
    lagged = scr / "lagged"
    sh("git", "-C", str(lagged), "fetch", "-q", str(scr / "lagnot"), "HEAD:refs/heads/unpublished")
    holds, _ = sc.clone_unlanded(lagged)
    check(holds == ["1 commit(s) on no remote"],
          f"GitHub covers main while the unpublished side branch stays held: {holds}")
    sh("git", "-C", str(lagged), "branch", "-D", "unpublished")
    # Main advances mid-process, but only a new process may ask GitHub for the new tip.
    lagnot = scr / "lagnot"
    sh("git", "-C", str(lagnot), "fetch", "-q", str(gh), "refs/heads/main")
    subprocess.run(["git", "-C", str(lagnot), "rebase", "-q", "--keep-empty", "--onto", github_tip, mirror_tip],
                   check=True, env=lag_env)
    sh("git", "-C", str(lagnot), "push", "-q", str(gh), "HEAD:refs/heads/main")
    holds, _ = sc.clone_unlanded(lagnot)
    check("1 commit(s) on no remote" in holds, f"a push past the cached GitHub tip stays held in this process: {holds}")
    check(sh(*list_refs) == previous_refs,
          "asking GitHub moves no ref of the mirror (mirror.py owns its sync)")
    check(fetch_head.is_file() and fetch_head.read_bytes() == previous_fetch,
          "asking GitHub leaves the mirror's FETCH_HEAD unchanged")


def t_a_published_twin_whose_shard_context_moved_is_landed(work: Path, scr: Path, plant) -> None:
    """Page: design/specs/2026-12-03-unlanded-asks-github/boundary.md. Run inside main()'s fixture, after the GitHub test.
    RIMMANDRAKE_EXCUSE_PUBLISHED_TWIN_WHOSE_REVIEW_FLAG_CONTEXT_MOVED (seats incident seats-20261206003720): ./publish re-made
    two direct-line commits on a newer main. Their code patch landed as it was, but each also appended a line to
    infrastructure/state/code_review/flags/BENCH.jsonl, and that append landed in another context. So the whole patch-id
    differed, and the clone read "2 commit(s) on no remote" though main held every line of it."""
    import scratch_reap as sr
    flags = "infrastructure/state/code_review/flags/BENCH.jsonl"
    subject = "direct fix with a review flag"
    cases = (("flagtwin", "fix\n", '{"flag":"mine"}\n'), ("flaglost", "fix\n", '{"flag":"never landed"}\n'),
             ("flagcode", "another fix\n", '{"flag":"mine"}\n'))
    for n, code, line in cases:
        c = plant(n)
        (c / flags).parent.mkdir(parents=True, exist_ok=True)
        (c / "fixed.py").write_text(code)
        (c / flags).write_text(line)
        sh("git", "-C", str(c), "add", "fixed.py", flags)
        subprocess.run(["git", "-C", str(c), "commit", "-q", "-m", subject], check=True,
                       env={**os.environ, "GIT_AUTHOR_DATE": "1700008000 +0000", "GIT_COMMITTER_DATE": "1700008000 +0000"})
    main_env = {**os.environ, "GIT_AUTHOR_DATE": "1700008100 +0000", "GIT_COMMITTER_DATE": "1700008100 +0000"}
    (work / flags).parent.mkdir(parents=True, exist_ok=True)
    (work / flags).write_text('{"flag":"another run landed first"}\n')
    sh("git", "-C", str(work), "add", flags)
    subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "another run's flag"], check=True, env=main_env)
    (work / "fixed.py").write_text("fix\n")
    (work / flags).write_text('{"flag":"another run landed first"}\n{"flag":"mine"}\n')
    sh("git", "-C", str(work), "add", "fixed.py", flags)
    subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", subject], check=True, env=main_env)
    sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
    sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
    sr._TRUE_TIP.clear()
    check(sc.clone_unlanded(scr / "flagtwin")[0] == [],
          f"a twin whose code main holds and whose shard lines main holds is landed: {sc.clone_unlanded(scr / 'flagtwin')}")
    check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "flaglost")[0],
          f"a twin whose shard line main lacks is held: {sc.clone_unlanded(scr / 'flaglost')}")
    check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "flagcode")[0],
          f"a same-subject commit whose code differs is held: {sc.clone_unlanded(scr / 'flagcode')}")


def t_clone_unlanded_batches_mirror_blob_checks(work: Path, scr: Path, plant) -> None:
    """Page: design/specs/2026-12-03-unlanded-asks-github/boundary.md (OPS_SEATS_READING_RESTORE_IMJA_SQKP).
    Verifies clone_unlanded checks many dirty files in O(1) git cat-file subprocesses while preserving verdicts."""
    import scratch_reap as sr
    shards = (
        ("infrastructure/state/ledger/events/BATCH_A.jsonl", '{"a":0}\n', '{"a":0}\n{"a":1}\n{"b":2}\n', '{"a":0}\n{"a":1}\n'),
        ("infrastructure/state/ledger/events/BATCH_B.jsonl", '{"c":0}\n', '{"c":0}\n{"c":3}\n{"d":4}\n', '{"c":0}\n{"c":3}\n'),
        ("infrastructure/state/code_review/BATCH_C.jsonl", '{"e":0}\n', '{"e":0}\n{"e":5}\n{"f":6}\n', '{"e":0}\n{"unlanded":9}\n'),
    )
    for rel, base_txt, _, _ in shards:
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        (work / rel).write_text(base_txt)
    sh("git", "-C", str(work), "add", ".")
    sh("git", "-C", str(work), "commit", "-q", "-m", "batch noise shard base")
    sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
    c = plant("batch_noise")
    for i in range(12):
        (work / f"bsame_{i:02d}.txt").write_text(f"landed {i}\n")
    for rel, _, landed_txt, _ in shards:
        (work / rel).write_text(landed_txt)
    sh("git", "-C", str(work), "add", ".")
    sh("git", "-C", str(work), "commit", "-q", "-m", "batch noise seed")
    sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
    for i in range(11):
        (c / f"bsame_{i:02d}.txt").write_text(f"landed {i}\n")
    # Symlink whose target has the exact mirror bytes of bsame_11.txt must stay held (lstat, not stat).
    sym_target = BASE / "sym_target_11.txt"
    sym_target.write_text("landed 11\n")
    os.symlink(sym_target, c / "bsame_11.txt")
    for i in range(5):
        (c / f"bdiff_{i:02d}.txt").write_text(f"local {i}\n")
    for rel, _, _, local_txt in shards:
        (c / rel).write_text(local_txt)
    (c / "a.txt").unlink()
    sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
    sr._TRUE_TIP.clear()
    real_git, calls = sr.git, []

    def spy(repo, *a, **kw):
        if "cat-file" in a:
            calls.append(a)
        return real_git(repo, *a, **kw)

    sr.git = spy
    try:
        holds, _ = sc.clone_unlanded(c)
    finally:
        sr.git = real_git
    check(holds == ["8 dirty file(s)"],
          f"11 mirror-identical + 2 held shards excused; 5 edits + 1 deletion + 1 symlink + 1 unlanded shard held: {holds}")
    check(len(calls) == 2,
          f"clone_unlanded uses 2 batched cat-file calls across 21 dirty paths incl. 3 shards (got {len(calls)}: {calls})")

    # A false clear and a false hold can cancel in the mixed count above.
    tip = sr.mirror_tips()[0]
    symlink = "bsame_11.txt"
    check(sc._filter_noise_on_mirror(c, [symlink], tip) == [symlink],
          "a symlink is held even when its target has the mirror's bytes")
    for rel, _, _, _ in shards[:2]:
        check(sc._filter_noise_on_mirror(c, [rel], tip) == [],
              f"a covered shard is excused on its own: {rel}")


def t_clone_unlanded_skips_unchecked_and_creating_clones(work: Path, scr: Path, plant) -> None:
    """Page: design/specs/2026-12-03-unlanded-asks-github/boundary.md (OPS_SEATS_READING_RESTORE_IMJA_SQKP).
    Verifies --no-checkout and actively creating clones do not report false dirty files, while real work stays held."""
    import fcntl
    from unittest.mock import patch
    import scratch_reap as sr
    sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
    sr._TRUE_TIP.clear()
    nc = scr / "no_checkout_unchecked"
    sh("git", "clone", "-q", "--shared", "--no-checkout", str(work), str(nc))
    with patch.object(subprocess, "Popen", wraps=subprocess.Popen) as spawned:
        holds, _ = sc.clone_unlanded(nc)
    check(holds == [], f"clean --no-checkout clone reads no dirty files: {holds}")
    status_calls = [call.args[0] for call in spawned.call_args_list if "status" in call.args[0]]
    check(not status_calls, f"clean --no-checkout clone skips git status: {status_calls}")
    (nc / "stray.txt").write_text("stray\n")
    check(any("dirty file(s)" in h for h in sc.clone_unlanded(nc)[0]),
          f"--no-checkout clone with a file outside .git still reads dirty: {sc.clone_unlanded(nc)}")
    (nc / "stray.txt").unlink()
    nc_env = {**os.environ, "GIT_AUTHOR_DATE": "1700009900 +0000", "GIT_COMMITTER_DATE": "1700009900 +0000"}
    unpushed_sha = subprocess.check_output(
        ["git", "-C", str(nc), "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "unpushed on no-checkout"],
        text=True, env=nc_env).strip()
    sh("git", "-C", str(nc), "update-ref", "HEAD", unpushed_sha)
    check(not (nc / ".git" / "index").exists() and sc.clone_unlanded(nc)[0] == ["1 commit(s) on no remote"],
          f"--no-checkout clone with an unpushed commit still holds the commit: {sc.clone_unlanded(nc)}")
    lk = plant("creating_flock")
    (lk / "a.txt").write_text("partial\n")
    lf = lk / ".git" / sc.CREATING_LOCK
    with open(lf, "a+") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(sc.clone_unlanded(lk)[0] == [],
              f"active creating lock flock reads clean: {sc.clone_unlanded(lk)}")
    check(sc.clone_unlanded(lk)[0] == ["1 dirty file(s)"],
          f"stale creating lock after holder exits still reads dirty: {sc.clone_unlanded(lk)}")


def t_a_scratch_clones_only_residue_is_a_transcript(work: Path, scr: Path, plant) -> None:
    """OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-13T11:54Z: a Codex fresh-reader clone under scratch/BENCH held one
    untracked conversations/*.md and rang disk.pool_breach; the pool path keeps such a record (transcript_kept), the scratch
    path did not. A record is kept, then not dirty; any other file beside it still is."""
    import scratch_reap as sr
    sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
    sr._TRUE_TIP.clear()
    os.environ["RM_POOL_ROOT"] = str(BASE / "pool_for_scratch_transcript")
    c = plant("transcript_only")
    (c / "conversations").mkdir(exist_ok=True)
    (c / "conversations" / "2026-12-13-1051-23e42e5b.md").write_text("a fresh reader's record\n")
    check(sc.clone_unlanded(c)[0] == [], f"a transcript alone strands no scratch clone: {sc.clone_unlanded(c)}")
    check(len(list((BASE / "transcripts").glob("2026-12-13-1051-23e42e5b-*.md"))) == 1, "and its bytes are kept")
    (c / "conversations" / "w.txt").write_text("not a record\n")
    check(sc.clone_unlanded(c)[0] == ["1 dirty file(s)"], f"a non-record beside it still strands: {sc.clone_unlanded(c)}")


def t_a_readers_fetch_does_not_restart_the_idle_clock(work: Path, scr: Path, plant) -> None:
    """OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-16T06:25Z: scratch/BENCH/cx-facing-capped-redraw-stubborn-* held 54
    untracked files and read stranded; a fixer's `git fetch` in it wrote .git/FETCH_HEAD, the idle clock restarted, the
    breach read 0 and the cause closed with no repair, then reopened (06:36Z, 06:48Z). A fetch is a read, not work."""
    c = BASE / "fetch_idle"
    sh("git", "clone", "-q", str(work), str(c))
    for n in (".git/HEAD", ".git/logs/HEAD", ".git/index", ".git/FETCH_HEAD"):
        if (c / n).exists():
            t0 = time.time() - 7300
            os.utime(c / n, (t0, t0))
    check(sc.clone_idle_s(c) >= sc.POOL_IDLE_S, "an aged clone reads idle")
    sh("git", "-C", str(c), "fetch", "-q", str(work))
    check((c / ".git" / "FETCH_HEAD").stat().st_mtime > time.time() - 60, "the fetch wrote FETCH_HEAD (the fault is planted)")
    check(sc.clone_idle_s(c) >= sc.POOL_IDLE_S, f"a reader's fetch does not restart the idle clock: {sc.clone_idle_s(c):.0f} s")
    (c / ".git" / "index").touch()
    check(sc.clone_idle_s(c) < 60, "work on the index still restarts it")


def t_an_export_under_git_init_is_no_helper_clone(work: Path) -> None:
    """OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-27T21:35Z: a live run filled scratch/BENCH/pl_today from `git
    archive`, ran `git init` in it for a build, and it rang disk.pool_breach as a stranded helper clone. No commit, no ref,
    no remote and nothing staged: it was cloned from nothing, and is loose files, which this scan never reads."""
    scr = BASE / "export_scratch"
    names = ("export", "export_staged", "export_remote", "export_committed")
    for n in names:
        sh("git", "init", "-q", str(scr / n))
        (scr / n / "src").mkdir()
        (scr / n / "src" / "only_here.cs").write_text("// " + n + "\n")
    sh("git", "-C", str(scr / "export_staged"), "add", "-A")
    sh("git", "-C", str(scr / "export_remote"), "remote", "add", "origin", str(work))
    subprocess.run(["git", "-C", str(scr / "export_committed"), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                    "--allow-empty", "-m", "export work"], check=True,
                   env={**os.environ, "GIT_AUTHOR_DATE": "1700007000 +0000", "GIT_COMMITTER_DATE": "1700007000 +0000"})
    t0 = time.time() - 7200
    for n in names:
        for f in [*(scr / n).rglob("*"), scr / n]:
            os.utime(f, (t0, t0))
    was = os.environ.get("RM_SCRATCH_ROOT")
    os.environ["RM_SCRATCH_ROOT"] = str(scr)
    try:
        ss = sc.scratch_stranded()
    finally:
        os.environ.pop("RM_SCRATCH_ROOT") if was is None else os.environ.update(RM_SCRATCH_ROOT=was)
    rows = {Path(r["path"]).name: r for r in ss["rows"]}
    got = {Path(p).name for p in ss["stranded"] if Path(p).parent == scr}
    check(rows.get("export", {}).get("not_a_clone") and "export" not in got,
          f"a bare `git init` over exported files is no stranded clone: {rows.get('export')}")
    check({"export_staged", "export_remote", "export_committed"} <= got,
          f"something staged, a remote or a commit still strands: {sorted(got)}")
    check(sc.clone_unlanded(scr / "export")[0] != [], "it still reads as holding files, so nothing deletes it as empty")


def sweep_dead_fixtures() -> None:
    """A run killed mid-way (SIGKILL, timeout) leaves its pid-named fixture under the live scratch root, where the live
    census reads its fixture clones as stranded work (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL: pool_breach 4 for hours
    from the dead run 3828116). Remove every sibling whose pid is gone."""
    for d in BASE.parent.glob("_selftest_objstore_*"):
        try:
            pid = int(d.name.rsplit("_", 1)[1])
            os.kill(pid, 0)
        except ProcessLookupError:
            shutil.rmtree(d, ignore_errors=True)
        except (ValueError, IndexError, PermissionError):
            pass


def main() -> int:
    sweep_dead_fixtures()
    BASE.mkdir(parents=True)
    try:
        work = BASE / "work"
        sh("git", "init", "-q", "-b", "main", str(work))
        # RIMMANDRAKE_SET_HELPER_CLONE_NOREPLY_GMAIL_SLIPS_ONTO_PUBLIC: a clone takes the seat clone's repo-local identity
        sh("git", "-C", str(work), "config", "user.email", "fixture+noreply@users.example")
        sh("git", "-C", str(work), "config", "user.name", "Fixture Seat")
        os.environ["RM_IDENTITY_FROM"] = str(work)
        sh("git", "init", "-q", "--bare", str(BASE / "mirror.git"))
        commit_to_seed(work, "a.txt", "one\n")
        commit_to_seed(work, "sub/b.txt", "two\n")
        sh("git", "-C", str(BASE / "mirror.git"), "repack", "-q", "-a", "-d")   # a pack to hard-link

        # transcript residue: noise already on origin is not unpushed work; a record is kept, then not unpushed; a record that
        # cannot be kept, ledger lines origin lacks, and real edits still are
        nz = BASE / "nz"
        sh("git", "clone", "-q", str(work), str(nz))
        (nz / "conversations").mkdir()
        (nz / "conversations" / "t.md").write_text("talk\n")
        kept = BASE / "transcripts"
        os.environ["RM_POOL_ROOT"] = str(BASE / "nopool")
        kept.write_text("in the way\n")     # no archive can be made: the record is all there is
        check(sc.clone_unpushed(nz) == ["dirty"], f"a transcript that cannot be kept is unpushed: {sc.clone_unpushed(nz)}")
        kept.unlink()
        check(sc.clone_unpushed(nz) == [], f"a transcript origin lacks is kept, not unpushed: {sc.clone_unpushed(nz)}")
        check([f.read_text() for f in kept.glob("t-*.md")] == ["talk\n"], "and its bytes are in the keep")
        (nz / "conversations" / "t.md").write_text("talk\nmore\n")
        check(sc.clone_unpushed(nz) == [] and len(list(kept.glob("t-*.md"))) == 2, "a grown record is kept again, the old one stays")
        (nz / "conversations" / "t.md").write_text("talk\n")
        (nz / "conversations" / "w.txt").write_text("not a record\n")
        check(sc.clone_unpushed(nz) == ["dirty"], "only a record is excused under conversations/")
        (nz / "conversations" / "w.txt").unlink()
        qd = nz / "infrastructure" / "state" / "queue"
        qd.mkdir(parents=True, exist_ok=True)
        (qd / "CLAUDE_X.md").write_text("<!-- generated by rimflow render — derived, do not edit -->\n# view\n")
        check(sc.clone_unpushed(nz) == [], f"an untracked generated queue view is derived, not work: {sc.clone_unpushed(nz)}")
        (qd / "HAND.md").write_text("# my notes\n")
        check(sc.clone_unpushed(nz) == ["dirty"], "a hand-written file under queue/ is still work")
        (qd / "HAND.md").unlink()
        (qd / "CLAUDE_X.md").unlink()
        del os.environ["RM_POOL_ROOT"]
        commit_to_seed(work, "conversations/t.md", "talk\n")
        sh("git", "-C", str(nz), "fetch", "-q")
        check(sc.clone_unpushed(nz) == [], f"a transcript origin holds is not: {sc.clone_unpushed(nz)}")
        (nz / "a.txt").write_text("edited\n")
        check(sc.clone_unpushed(nz) == ["dirty"], "a real edit alongside it still is")
        sh("git", "-C", str(nz), "checkout", "-q", "--", "a.txt")
        led = nz / "infrastructure/state/ledger/events"
        led.mkdir(parents=True)
        (led / "X.jsonl").write_text('{"a":1}\n{"a":2}\n')
        commit_to_seed(work, "infrastructure/state/ledger/events/X.jsonl", '{"a":1}\n{"a":2}\n{"a":3}\n')
        sh("git", "-C", str(nz), "fetch", "-q")
        check(sc.clone_unpushed(nz) == [], "ledger lines already on origin are not unpushed")
        (led / "X.jsonl").write_text('{"a":1}\n{"a":9}\n')
        check(sc.clone_unpushed(nz) == ["dirty"], "a ledger line origin lacks is")
        (led / "X.jsonl").write_text('{"a":1}\n{"a":2}\n')
        # a DLL rebuilt from the committed source (only the stamp's "# dll:" line moved, and it names the bytes on disk) is a
        # build product, not work: two certificate-rerun clones stranded on one 2026-12-15 (work_belt-20261215191905)
        import hashlib
        stamp = lambda dll, src: f"# project: M/M.csproj\n# dll: {hashlib.sha256(dll).hexdigest()}\n{src} f.cs\n"
        commit_to_seed(work, "m/A.dll", "old-bytes")
        commit_to_seed(work, "m/A.dll.srchash", stamp(b"old-bytes", "h1"))
        sh("git", "-C", str(nz), "fetch", "-q")
        sh("git", "-C", str(nz), "reset", "-q", "--hard", "origin/main")
        check(sc.clone_unpushed(nz) == [], f"the clone starts level with origin: {sc.clone_unpushed(nz)}")
        (nz / "m" / "A.dll").write_bytes(b"new-bytes")
        (nz / "m" / "A.dll.srchash").write_text(stamp(b"new-bytes", "h1"))
        check(sc.clone_unpushed(nz) == [], f"a DLL rebuilt from the committed source is not work: {sc.clone_unpushed(nz)}")
        (nz / "m" / "A.dll.srchash").write_text(stamp(b"new-bytes", "h2"))
        check(sc.clone_unpushed(nz) == ["dirty"], "a DLL built from other source is work")
        (nz / "m" / "A.dll.srchash").write_text(stamp(b"other", "h1"))
        check(sc.clone_unpushed(nz) == ["dirty"], "a stamp that does not name the bytes on disk proves nothing")
        sh("git", "-C", str(nz), "checkout", "-q", "--", "m/A.dll.srchash")
        check(sc.clone_unpushed(nz) == ["dirty"], "a DLL changed under an unchanged stamp is work")
        (nz / "m" / "A.dll").unlink()
        check(sc.clone_unpushed(nz) == ["dirty"], "a deleted DLL is work")
        sh("git", "-C", str(nz), "checkout", "-q", "--", "m")
        # a file a tool rewrote with the same bytes but lost its exec bit (665 .json files on main are 100755) holds no work:
        # IGN_NIGHT_ORDER stranded on that alone on 2026-12-15 (work_belt-20261215191905)
        commit_to_seed(work, "m/r.json", '{"r":1}\n')
        sh("git", "-C", str(work), "update-index", "--chmod=+x", "m/r.json")
        sh("git", "-C", str(work), "commit", "-q", "-m", "exec bit")
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sh("git", "-C", str(nz), "fetch", "-q")
        sh("git", "-C", str(nz), "reset", "-q", "--hard", "origin/main")
        os.chmod(nz / "m" / "r.json", 0o644)
        check("mode change 100755 => 100644" in sh("git", "-C", str(nz), "diff", "--summary"), "the fixture shows a mode-only change")
        check(sc.clone_unpushed(nz) == [], f"a mode-only change is not work: {sc.clone_unpushed(nz)}")
        (nz / "m" / "r.json").write_text('{"r":2}\n')
        check(sc.clone_unpushed(nz) == ["dirty"], "a content change beside a mode change is work")
        sh("git", "-C", str(nz), "checkout", "-q", "--", "m")
        (led / "X.jsonl").write_text('{"a":1}\n{"a":9}\n')

        r = sc.init()
        check(r["created"] and r["packs_linked"] >= 2, f"init hard-links seed packs: {r}")
        for k, v in sc.STORE_CONFIG.items():
            check(sh("git", "--git-dir", os.environ["RM_OBJSTORE"], "config", k) == v, f"store config {k}")
        # every helper clone borrows the store's commit graph: without one, an ancestor query walks the whole
        # history (measured 2026-12-06: 3.2 s in a helper clone, 0.02 s with the graph)
        info = Path(os.environ["RM_OBJSTORE"]) / "objects/info"
        check((info / "commit-graph").exists() or any((info / "commit-graphs").glob("*.graph")),
              "a store refresh leaves a commit graph for the borrowers")
        own, linked = sc.own_bytes(BASE / "store.git/objects/pack")
        check(linked > 0 and own == 0, f"init re-uses the seed packs, writes no duplicate: own={own}")
        ref = [0, 0]      # own_bytes walks with find: the same totals as the os.walk it replaced, hard links included
        for dp, _dn, fn in os.walk(BASE):
            for n in fn:
                st = os.lstat(os.path.join(dp, n))
                ref[st.st_nlink > 1] += st.st_blocks * 512
        walk, sc.os.walk = sc.os.walk, None      # only find's answer may pass: the os.walk fallback is shut off
        try:
            ob = sc.own_bytes(BASE)
        finally:
            sc.os.walk = walk
        check(ob == (ref[0], ref[1]) and ref[1] > 0, f"own_bytes {ob} == walk {ref}")
        check(sc._per_clone(lambda x: x * 2, list(range(20))) == [x * 2 for x in range(20)], "per-clone reads keep their order")

        rc, out = quiet(sc.clone, "selftest plain", "plain", False, [], False, False)
        dest = Path(out.strip())
        check(rc == 0 and dest == BASE / "scratch" / SEAT / "plain", f"clone path {out!r}")
        alt = (dest / ".git/objects/info/alternates").read_text().strip()
        check(os.path.realpath(alt) == os.path.realpath(BASE / "store.git/objects"),
              f"borrower points at the STORE: {alt}")
        check(sh("git", "-C", str(dest), "remote", "get-url", "origin") == sc.ORIGIN_URL, "origin is GitHub")
        # SCRATCH_CLONES_SHRINK_SPARSE_NOT_FULL: the default is the base cone, never the whole tree
        check((dest / "a.txt").exists() and not (dest / "sub/b.txt").exists(),
              "default clone is cone-sparse: root files, not the rest of the tree")
        cone = sh("git", "-C", str(dest), "sparse-checkout", "list").split("\n")
        check(cone == list(sc.BASE_CONE), f"default cone is BASE_CONE: {cone}")
        check(sc.cone_for(False, ["c/", "skills"], False) == ("sparse", list(sc.BASE_CONE) + ["c"]),
              "--sparse adds to the base cone, no duplicates")
        check(sc.cone_for(True, [], False) == ("checkout", []) and sc.cone_for(False, [], True) == ("no-checkout", []),
              "--checkout and --no-checkout are explicit opt-ins")
        for bad in ((True, ["c"], False), (True, [], True), (False, ["c"], True), (True, [], False, True)):
            try:
                sc.cone_for(*bad)
                check(False, f"conflicting modes refused: {bad}")
            except ValueError:
                pass
        rc, out = quiet(sc.clone, "selftest bare", "bare", False, [], False, False, True)
        check(rc == 0 and not (BASE / "scratch" / SEAT / "bare" / "a.txt").exists(), "--no-checkout has no tree")
        here = Path(__file__).resolve().parents[3]
        for doc in ("design/RimMandrake/GIT_WORKFLOW.md", "skills/clone-landing-commits/SKILL.md",
                    "infrastructure/agents/Agent_Policy.md"):
            txt = (here / doc).read_text()
            check("--sparse" in txt and "scratch_clone.py" in txt, f"{doc} tells helpers to clone sparse")

        rc, out = quiet(sc.clone, "selftest full", "full", True, [], False, False)
        check(rc == 0 and (BASE / "scratch" / SEAT / "full" / "sub/b.txt").read_text() == "two\n", "--checkout")
        # RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG: a slim clone holds every file but media
        commit_to_seed(work, "sub/pic.png", "a texture\n")
        commit_to_seed(work, "sub/deep/snd.wav", "a sound\n")
        rc, out = quiet(sc.clone, "selftest slim", "slim", False, [], False, False, False, True)
        sl = BASE / "scratch" / SEAT / "slim"
        listed = sh("git", "-C", str(sl), "ls-files").split("\n")
        check(rc == 0 and (sl / "a.txt").exists() and (sl / "sub/b.txt").exists() and not (sl / "sub/pic.png").exists()
              and not (sl / "sub/deep/snd.wav").exists() and "sub/pic.png" in listed and sc.is_slim(sl),
              "--slim: every text file in every folder, no media file on disk, media still tracked")
        check(not sh("git", "-C", str(sl), "status", "--porcelain"), "--slim: git status reads clean")
        check(sc.shape(sl, False) == "full" and (sl / "sub/pic.png").read_text() == "a texture\n" and not sc.is_slim(sl),
              "shape --full brings the media back")
        sc.shape(sl, True)
        check(not (sl / "sub/pic.png").exists() and (sl / "sub/b.txt").exists() and sc.is_slim(sl),
              "shape --slim leaves the media out again")
        # media of the named folders alone: each of about ten runs a day wrote the whole 6 GB for a few pictures (2026-12-27)
        rc, out = quiet(sc.main, ["shape", str(sl), "--media", "sub/deep"])
        check(rc == 0 and (sl / "sub/deep/snd.wav").exists() and not (sl / "sub/pic.png").exists() and sc.is_slim(sl),
              "shape --media brings back the media of the named folder alone, and the clone still reads as slim (%s)" % out.strip())
        rc, out = quiet(sc.main, ["shape", str(sl), "--media", "./sub/pic.png"])
        check(rc == 0 and (sl / "sub/pic.png").exists() and (sl / "sub/deep/snd.wav").exists() and (sl / "sub/b.txt").exists(),
              "shape --media adds a named file and keeps what was brought before")
        rc, out = quiet(sc.main, ["shape", str(sl), "--media", "sub/no_such"])
        check(rc == 1 and not (sl / "sub/no_such").exists(), "shape --media refuses a path that git does not list")
        check(not sh("git", "-C", str(sl), "status", "--porcelain"), "shape --media: git status reads clean")
        sc.shape(sl, True)
        check(not (sl / "sub/pic.png").exists() and sc.is_slim(sl), "shape --slim takes the named media away again")
        check(not sc.is_slim(BASE / "scratch" / SEAT / "full") and not sc.is_slim(BASE / "scratch" / SEAT / "plain"),
              "a full clone and a cone-sparse clone do not read as slim")
        rc, out = quiet(sc.main, ["shape", str(sl), "--media", "sub/deep", "--media", "sub/pic.png"])
        check(rc == 0 and (sl / "sub/pic.png").exists() and (sl / "sub/deep/snd.wav").exists(),
              "shape with two --media flags brings the media of both, not of the last alone")
        commit_to_seed(work, "c/d.txt", "three\n")       # store must pick this up on the next clone
        rc, out = quiet(sc.clone, "selftest sparse", "sparse", False, ["c"], False, False)
        sp = BASE / "scratch" / SEAT / "sparse"
        check(rc == 0 and (sp / "c/d.txt").exists() and not (sp / "sub/b.txt").exists(),
              "--sparse checks out only the cone and sees the refreshed store")
        check("c" in sh("git", "-C", str(sp), "sparse-checkout", "list").split("\n"), "--sparse dir is in the cone")
        rc, out = quiet(sc.clone, "selftest durable", "durable", False, [], False, True)
        check(rc == 0 and not (BASE / "scratch" / SEAT / "durable/.git/objects/info/alternates").exists(),
              "--dissociate leaves no alternates")
        rc, _ = quiet(sc.clone, "selftest dup", "plain", False, [], False, False)
        check(rc == 1, "existing destination refused")

        uses = sc.read_jsonl("uses.jsonl")
        check(len(uses) == 7, f"one record per use: {len(uses)}")
        need = {"ts", "seat", "purpose", "path", "wall_s", "git_dir_own_bytes", "full_clone_bytes",
                "objects_borrowed", "ok", "error"}
        check(need <= set(uses[0]), f"record fields missing: {need - set(uses[0])}")
        check(uses[0]["seat"] == SEAT and uses[0]["objects_borrowed"] > 0, "seat + borrowed objects recorded")
        check(uses[-1]["ok"] is False and "already exists" in uses[-1]["error"], "failure recorded with error")

        # A seat-clone gc cannot reach a store borrower; the store's own gc keeps everything.
        sh("git", "--git-dir", os.environ["RM_OBJSTORE"], "gc", "-q")
        s = sc.sample()
        check(s["borrowers_store"] == 5 and s["borrowers_seat"] == 0, f"borrowers counted: {s}")
        check(s["borrowers_broken"] == [] and s["fsck_sampled"], "healthy borrowers pass the check")
        check(s["disk_free_bytes"] > 0 and s["store_objects"] > 0, "store + disk recorded")

        # Corruption is detected and lands as an incident.
        objs = BASE / "store.git/objects"
        objs.rename(BASE / "objects.aside")
        s = sc.sample()
        (BASE / "objects.aside").rename(objs)
        check(len(s["borrowers_broken"]) == 5 and len(sc.read_jsonl("incidents.jsonl")) == 5,
              f"missing store objects become incidents: {s['borrowers_broken']}")

        rep = sc.report()
        check("corruption incidents" in rep and "VERDICT: BAD" in rep, "report verdict reflects incidents")
        check("6 / 1" in rep, "report counts uses")

        # The bounded pool: cap at creation, reuse before create, stranded work is an alarm and is never reused.
        pool = BASE / "scratch" / "pool"
        os.environ.update({"RM_SEAT": "pool", "RM_POOL_ROOT": str(pool), "RM_POOL_MAX_CLONES": "2",
                           "RM_POOL_STATE_GLOB": str(BASE / "nostate*.json")})

        def age(c: Path, secs: int):
            for n in (".git/HEAD", ".git/logs/HEAD", ".git/index", ".git/FETCH_HEAD"):
                if (c / n).exists():
                    t0 = (c / n).stat().st_mtime - secs
                    os.utime(c / n, (t0, t0))

        r1, _ = quiet(sc.clone, "pool test", "p1", True, [], False, False)
        r2, _ = quiet(sc.clone, "pool test", "p2", True, [], False, False)
        check(r1 == 0 and r2 == 0 and (pool / "p1").is_dir() and (pool / "p2").is_dir(), "pool clones under the cap are made")

        def ident(c: Path) -> str:
            return subprocess.run(["git", "-C", str(c), "config", "--local", "--get", "user.email"], capture_output=True,
                                  text=True).stdout.strip()
        check(ident(pool / "p1") == "fixture+noreply@users.example",
              f"a new clone commits as the seat clone's repo-local identity: {ident(pool / 'p1')!r}")
        rd = sc.pool_reading()
        check(rd["count"] == 2 and rd["breach"] == 0 and (sc.state_dir() / "pool.json").exists(), f"pool reading: {rd['count']}")
        r3, _ = quiet(sc.clone, "pool test", "p3", True, [], False, False)
        check(r3 == 1 and not (pool / "p3").exists(), "an over-cap attempt is REFUSED and makes no clone")
        check("POOL REFUSED" in (sc.read_jsonl("uses.jsonl")[-1].get("error") or ""), "the refusal is on the record")
        age(pool / "p1", 7200)
        r3, _ = quiet(sc.clone, "pool test", "p3", True, [], False, False)
        check(r3 == 0 and (pool / "p3").is_dir() and not (pool / "p1").exists() and sc.pool_reading()["count"] == 2,
              "at the cap an idle pushed clone is reused (renamed), not added")
        sh("git", "-C", str(pool / "p2"), "commit", "-q", "--allow-empty", "-m", "unpushed")
        age(pool / "p2", 7200)
        age(pool / "p3", 7200)
        rd = sc.pool_reading()
        check(rd["stranded"] == ["p2"] and rd["breach"] == 1, f"unpushed idle work is stranded and a breach: {rd['stranded']}")
        r4, _ = quiet(sc.clone, "pool test", "p4", True, [], False, False)
        check(r4 == 0 and (pool / "p4").is_dir() and (pool / "p2").is_dir()
              and sh("git", "-C", str(pool / "p2"), "log", "-1", "--format=%s") == "unpushed",
              "a clone with unpushed work is never reused")
        # Operations' cause 1, the blind checker's fixture: idle, not in use, at origin, a transcript its only residue
        (pool / "p4" / "conversations").mkdir(exist_ok=True)
        (pool / "p4" / "conversations" / "run.md").write_text("a run's record\n")
        age(pool / "p4", 7300)
        rd = sc.pool_reading()
        check(rd["stranded"] == ["p2"] and rd["breach"] == 1, f"a transcript alone strands nothing: {rd['stranded']}")
        # POOL_REUSE_FIX_CONSULT_GAG_STICKS: a help-* consult clone carries pushurl=read-only-consult; reuse must clear it
        sh("git", "-C", str(pool / "p4"), "remote", "set-url", "--push", "origin", "read-only-consult")
        sh("git", "-C", str(pool / "p4"), "config", "--local", "--unset", "user.email")     # made before the identity rule
        (pool / "p4" / ".git" / "rm-treecheck-left" / "src").mkdir(parents=True)     # a killed ./publish's checkout
        check(sc.pool_reuse(pool / "p6") == pool / "p6" and not (pool / "p4").exists(), "and blocks no reuse")
        check(not (pool / "p6" / ".git" / "rm-treecheck-left").exists(),
              "a reused clone sheds a killed publish's checkout (pool-reuse-sheds-the-clone)")
        check(ident(pool / "p6") == "fixture+noreply@users.example",
              f"a reused clone commits as the seat clone's repo-local identity: {ident(pool / 'p6')!r}")
        pu = subprocess.run(["git", "-C", str(pool / "p6"), "config", "--get-all", "remote.origin.pushurl"],
                            capture_output=True, text=True).stdout.strip()
        check(pu == "", f"a reused clone pushes to origin, not a consult's gag: pushurl={pu!r}")
        # POOL_STATE_COMMITS_PIN_CLONE_FOREVER: a trailing lesson commit is not stranded work; a clone a live item owns is not stranded
        (pool / "p6" / "infrastructure/state/lessons").mkdir(parents=True, exist_ok=True)
        (pool / "p6" / "infrastructure/state/lessons/l.md").write_text("a lesson\n")
        sh("git", "-C", str(pool / "p6"), "add", "infrastructure/state/lessons/l.md")
        sh("git", "-C", str(pool / "p6"), "commit", "-q", "-m", "lesson")
        check(sc.clone_unpushed(pool / "p6") == [] and sc.clone_unpushed(pool / "p6", strict=True) == ["commits"],
              "a state-only commit is not stranded work, but reuse (strict) never drops it")
        # POOL_STRANDED_FIX_LANDED_COMMITS_STILL_HOWL: origin holding a commit's content under another hash strands nothing
        hw = BASE / "howl"
        hw.mkdir()
        saved_root = os.environ["RM_POOL_ROOT"]
        os.environ["RM_POOL_ROOT"] = str(hw)
        sh("git", "clone", "-q", str(BASE / "mirror.git"), str(hw / "h1"))
        h1 = hw / "h1"
        sh("git", "-C", str(h1), "fetch", "-q", str(BASE / "mirror.git"), "+refs/remotes/origin/main:refs/remotes/origin/main")
        sh("git", "-C", str(h1), "checkout", "-q", "-B", "main", "refs/remotes/origin/main")

        def local(c, name, text, msg):
            (c / name).parent.mkdir(parents=True, exist_ok=True)
            (c / name).write_text(text)
            sh("git", "-C", str(c), "add", name)
            sh("git", "-C", str(c), "commit", "-q", "-m", msg)
        aged = lambda c: age(c, 7300)
        # 1. a real commit origin has not got is stranded, and a stale ref is levelled for nothing
        local(h1, "real.txt", "real\n", "real")
        aged(h1)
        check(sc.clone_unpushed(h1) == ["commits"], "a real commit is at risk")
        idle0 = sc.clone_idle_s(h1)
        check(sc.pool_reading()["stranded"] == ["h1"], "and stranded when idle")
        check(sc.clone_idle_s(h1) >= idle0 - 60 and sc.clone_idle_s(h1) >= sc.POOL_IDLE_S,
              "the reading's fetch does not restart the idle clock it reads")
        # 2. the same patch lands under another hash: only the fetch shows it, and then git cherry covers it
        local(work, "real.txt", "real\n", "real, landed by another hand")
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        check(sc.clone_unpushed(h1) == ["commits"], "against the stale ref it still reads at risk")
        rd = sc.pool_reading()
        check(rd["stranded"] == [] and rd["breach"] == 0, f"the reading fetches first, and a cherry-covered commit strands nothing: {rd['stranded']}")
        check(sc.clone_unpushed(h1) == [] and sc.clone_unpushed(h1, strict=True) == [], "a reuse's reset loses nothing either")
        # 2b. origin edited the file again since: the content differs now, only the patch id still shows it landed
        (h1 / "again.txt").write_text("first\n")
        sh("git", "-C", str(h1), "add", "again.txt")
        sh("git", "-C", str(h1), "commit", "-q", "-m", "again, here")
        local(work, "again.txt", "first\n", "again, landed")
        local(work, "again.txt", "first\nsecond\n", "again, edited on")
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sh("git", "-C", str(h1), "fetch", "-q", str(BASE / "mirror.git"), "+refs/remotes/origin/main:refs/remotes/origin/main")
        check(sc.clone_unpushed(h1) == [], "a landed patch origin has since edited on is covered by git cherry")
        # 2c. a tag every remote already reaches costs no `git cherry` (RELENTLESS_TICK_MEASURE_OUTLASTS_ITS_NAP: one per tag
        # per pool-reuse candidate, ~3 s each, inside the supervisor tick), and the answer for the asked commits is unchanged
        sh("git", "-C", str(h1), "tag", "landed-tag", "refs/remotes/origin/main")
        sh("git", "-C", str(h1), "tag", "mine-tag", "HEAD")
        asked = set(sh("git", "-C", str(h1), "rev-list", "--branches", "--tags", "--not", "--remotes").split())
        cherries = []
        real_run = sc.subprocess.run

        def counting(argv, *a, **k):
            if argv[:2] == ["git", "cherry"]:
                cherries.append(argv[-1])
            return real_run(argv, *a, **k)
        sc.subprocess.run = counting
        try:
            whole = sc.cherry_on_origin(h1)
            n_whole = len(cherries)
            del cherries[:]
            narrow = sc.cherry_on_origin(h1, asked)
        finally:
            sc.subprocess.run = real_run
        check(asked and narrow & asked == whole & asked, f"the narrowed cherry answers the asked commits alike: {narrow} vs {whole}")
        check("refs/tags/landed-tag" not in cherries and "refs/tags/mine-tag" in cherries and len(cherries) < n_whole,
              f"a ref reaching no asked commit is skipped, one reaching one is not: {cherries} of {n_whole}")
        check(sc.clone_unpushed(h1) == [], "and the clone still reads covered")
        sh("git", "-C", str(h1), "tag", "-d", "landed-tag", "mine-tag")
        # 2d. an archive tag (the belt's kept copy of a dirty tree) costs no `git cherry`: one cost ~25 s, a clone with 112 of
        # them ~40 min a pass; the disk family's sense pass was killed at its 1300 s limit twice on 2026-12-07 and disk,
        # scratch and the sense families read blind for over an hour. The pool alarm still counts an archived commit that
        # origin does not hold, and a content check still covers one origin holds.
        (h1 / "arch.txt").write_text("archived dirty tree\n")
        sh("git", "-C", str(h1), "add", "arch.txt")
        sh("git", "-C", str(h1), "commit", "-q", "-m", "archived dirty")
        sh("git", "-C", str(h1), "tag", "archive/dirty/t0", "HEAD")
        sh("git", "-C", str(h1), "reset", "-q", "--hard", "HEAD~1")
        arch_cherries = []

        def counting_arch(argv, *a, **k):
            if argv[:2] == ["git", "cherry"]:
                arch_cherries.append(argv[-1])
            return real_run(argv, *a, **k)
        sc.subprocess.run = counting_arch
        try:
            unp_arch = sc.clone_unpushed(h1)
        finally:
            sc.subprocess.run = real_run
        check(unp_arch == ["commits"] and not [r for r in arch_cherries if "archive/" in r],
              f"an archived commit origin lacks still counts, and costs no cherry: {unp_arch} {arch_cherries}")
        local(work, "arch.txt", "archived dirty tree\n", "arch, landed by another hand")
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sh("git", "-C", str(h1), "fetch", "-q", str(BASE / "mirror.git"), "+refs/remotes/origin/main:refs/remotes/origin/main")
        check(sc.clone_unpushed(h1) == [], "an archived commit whose content origin holds reads covered")
        sh("git", "-C", str(h1), "tag", "-d", "archive/dirty/t0")
        # 3. mixed real + ledger whose patch id differs (origin's ledger grew around it): covered by content, line by line
        led = "infrastructure/state/ledger/events/H.jsonl"
        sh("git", "-C", str(h1), "fetch", "-q", str(BASE / "mirror.git"), "+refs/remotes/origin/main:refs/remotes/origin/main")
        sh("git", "-C", str(h1), "checkout", "-q", "-B", "main", "refs/remotes/origin/main")
        local(h1, led, '{"h":1}\n{"h":2}\n', "ledger only, under another hash")
        (h1 / "mix.txt").write_text("mixed\n")
        sh("git", "-C", str(h1), "add", "mix.txt")
        sh("git", "-C", str(h1), "commit", "-q", "--amend", "-m", "mixed real and ledger")
        check(sc.clone_unpushed(h1) == ["commits"], "a mixed commit origin lacks is at risk")
        (work / "mix.txt").write_text("mixed\n")
        sh("git", "-C", str(work), "add", "mix.txt")
        (work / led).parent.mkdir(parents=True, exist_ok=True)
        (work / led).write_text('{"h":0}\n{"h":1}\n{"h":2}\n{"h":3}\n')
        sh("git", "-C", str(work), "add", led)
        sh("git", "-C", str(work), "commit", "-q", "-m", "landed with more ledger")
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sh("git", "-C", str(h1), "fetch", "-q", str(BASE / "mirror.git"), "+refs/remotes/origin/main:refs/remotes/origin/main")
        check("-" not in sh("git", "-C", str(h1), "cherry", "refs/remotes/origin/main", "main")[:1], "fixture: git cherry alone does not cover this one")
        check(sc.clone_unpushed(h1) == [] and sc.clone_unpushed(h1, strict=True) == [], "every path on origin, ledger by line: covered")
        # 4. what must still howl: a ledger line origin lacks, a real line beside covered ones, a deletion, an empty commit, a stack
        (h1 / led).write_text('{"h":1}\n{"h":2}\n{"h":9}\n')
        sh("git", "-C", str(h1), "add", led)
        sh("git", "-C", str(h1), "commit", "-q", "--amend", "-m", "mixed, with a line origin lacks")
        check(sc.clone_unpushed(h1, strict=True) == ["commits"], "one ledger line origin lacks keeps a mixed commit at risk")
        sh("git", "-C", str(h1), "reset", "-q", "--hard", "refs/remotes/origin/main")
        (h1 / "mix2.txt").write_text("not landed\n")
        (h1 / led).write_text('{"h":1}\n')
        sh("git", "-C", str(h1), "add", "mix2.txt", led)
        sh("git", "-C", str(h1), "commit", "-q", "-m", "a covered ledger line beside a real file")
        check(sc.clone_unpushed(h1) == ["commits"], "a real file origin lacks keeps a mixed commit at risk")
        sh("git", "-C", str(h1), "reset", "-q", "--hard", "refs/remotes/origin/main")
        sh("git", "-C", str(h1), "rm", "-q", "mix.txt")
        sh("git", "-C", str(h1), "commit", "-q", "-m", "a deletion")
        check(sc.clone_unpushed(h1) == ["commits"], "a deletion proves nothing")
        sh("git", "-C", str(h1), "reset", "-q", "--hard", "refs/remotes/origin/main")
        sh("git", "-C", str(h1), "commit", "-q", "--allow-empty", "-m", "empty")
        check(sc.clone_unpushed(h1) == ["commits"], "an empty commit proves nothing")
        sh("git", "-C", str(h1), "reset", "-q", "--hard", "refs/remotes/origin/main")
        local(h1, "real.txt", "real again\n", "unlanded edit")
        sh("git", "-C", str(h1), "revert", "--no-edit", "HEAD")
        check(sc.clone_unpushed(h1) == ["commits"], "a stack with one uncovered commit is at risk")
        sh("git", "-C", str(h1), "reset", "-q", "--hard", "refs/remotes/origin/main")
        # 5. a lesson commit origin holds is reusable too; one it lacks stays strict-only, as p6 above proves
        local(h1, "infrastructure/state/lessons/h.md", "lesson\n", "lesson here")
        check(sc.clone_unpushed(h1, strict=True) == ["commits"], "a lesson origin lacks: reuse still refuses")
        local(work, "infrastructure/state/lessons/h.md", "lesson\n", "lesson landed")
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sh("git", "-C", str(h1), "fetch", "-q", str(BASE / "mirror.git"), "+refs/remotes/origin/main:refs/remotes/origin/main")
        check(sc.clone_unpushed(h1, strict=True) == [], "a lesson origin holds: reuse may reset")
        # 6. a store that cannot be read leaves the verdict as it was: stranded, not silently clean
        local(h1, "real3.txt", "x\n", "real 3")
        aged(h1)
        store = os.environ["RM_OBJSTORE"]
        os.environ["RM_OBJSTORE"] = str(BASE / "no-such-store.git")
        check(sc.pool_reading()["stranded"] == ["h1"], "no store to fetch from: still stranded")
        os.environ["RM_OBJSTORE"] = store
        os.environ["RM_POOL_ROOT"] = saved_root
        # the item says lesson OR LEDGER: each kind alone, in its own clone, and one commit that also holds real work
        led_c = BASE / "ledger_only"
        sh("git", "clone", "-q", str(work), str(led_c))
        (led_c / "infrastructure/state/ledger/events").mkdir(parents=True, exist_ok=True)
        (led_c / "infrastructure/state/ledger/events/BENCH.jsonl").write_text('{"tail":"after the landing"}\n')
        sh("git", "-C", str(led_c), "add", "infrastructure/state/ledger/events/BENCH.jsonl")
        sh("git", "-C", str(led_c), "commit", "-q", "-m", "ledger tail")
        check(sc.clone_unpushed(led_c) == [], f"a ledger-only commit is not stranded work: {sc.clone_unpushed(led_c)}")
        check(sc.clone_unpushed(led_c, strict=True) == ["commits"], "and reuse (strict) never drops it")
        # SCRATCH_STRANDED_FIX_SHARDS_CRY_WOLF cause 2: a one-line clean-mark (code_review shard) commit held through a game wait
        cr_c = BASE / "review_only"
        sh("git", "clone", "-q", str(work), str(cr_c))
        (cr_c / "infrastructure/state/code_review").mkdir(parents=True, exist_ok=True)
        (cr_c / "infrastructure/state/code_review/BENCH.jsonl").write_text('{"clean":"x.py"}\n')
        sh("git", "-C", str(cr_c), "add", "infrastructure/state/code_review/BENCH.jsonl")
        sh("git", "-C", str(cr_c), "commit", "-q", "-m", "mark clean")
        check(sc.clone_unpushed(cr_c) == [], f"a clean-mark-only commit is not stranded work: {sc.clone_unpushed(cr_c)}")
        check(sc.clone_unpushed(cr_c, strict=True) == ["commits"], "and reuse (strict) never drops a clean mark")
        (led_c / "infrastructure/state/ledger/events/BENCH.jsonl").write_text('{"tail":"after the landing"}\n{"tail":"and more"}\n')
        (led_c / "mixed_real.txt").write_text("real work\n")
        sh("git", "-C", str(led_c), "add", "infrastructure/state/ledger/events/BENCH.jsonl", "mixed_real.txt")
        sh("git", "-C", str(led_c), "commit", "-q", "-m", "ledger and real work")
        check(sc.clone_unpushed(led_c) == ["commits"], f"a commit holding real work beside a ledger line is stranded: {sc.clone_unpushed(led_c)}")
        owner = BASE / "owner" / "items" / "I" / "state.json"
        owner.parent.mkdir(parents=True)
        os.environ["RM_POOL_STATE_GLOB"] = str(BASE / "owner" / "items" / "*" / "state.json")
        for live in ({"status": "game", "game": {"phase": "proving"}}, {"status": "queued"}, {"status": "running"}):
            owner.write_text(json.dumps({**live, "clone": str(pool / "p2")}))
            rd = sc.pool_reading()
            check(rd["stranded"] == [] and rd["breach"] == 0, f"a live item's clone is the belt's, not stranded ({live}): {rd['stranded']}")
        # POOL_STRANDS_SALVAGE_BLOCKED_HOLD_THE_BAG: release_parked carries all a put-down item holds, so one still here is the alarm
        for down in ({"status": "blocked"}, {"status": "held"}, {"status": "game"}, {"status": "game", "game": {"phase": "waiting"}}):
            owner.write_text(json.dumps({**down, "clone": str(pool / "p2")}))
            check(not sc.owned_by_item(pool / "p2") and sc.pool_reading()["stranded"] == ["p2"], f"a put-down item's clone still holding work is stranded ({down})")
        owner.write_text(json.dumps({"status": "done", "clone": str(pool / "p2")}))
        check(sc.pool_reading()["stranded"] == ["p2"], "a finished item owns nothing")
        # DISK_COLLECTOR_SHRINK_THOUSAND_FORKS_A_BEAT: a clone someone is using can never be stranded, so its unpushed work is
        # not read at all (that reading of every clone was ~1000 git spawns an ops_watch pass); the idle one still is.
        spawned, real_init = [], subprocess.Popen.__init__

        def counting(self, args, *a, **k):
            spawned.append((list(args) if isinstance(args, (list, tuple)) else [args], str(k.get("cwd") or "")))
            real_init(self, args, *a, **k)

        def git_in(c, fn):
            spawned.clear()
            subprocess.Popen.__init__ = counting
            try:
                rd = fn()
            finally:
                subprocess.Popen.__init__ = real_init
            return rd, sum(1 for args, cwd in spawned if args[0] == "git" and (cwd == str(c) or str(c) in args))
        p2 = pool / "p2"
        owner.write_text(json.dumps({"status": "running", "clone": str(p2)}))
        rd, n = git_in(p2, sc.pool_reading)
        check(n == 0 and "p2" in rd["busy"] and rd["stranded"] == [], f"an item-owned clone costs no git reading: {n} spawn(s), busy {rd['busy']}")
        owner.write_text(json.dumps({"status": "done", "clone": str(p2)}))
        idx = p2 / ".git" / "index"
        then = idx.stat().st_mtime
        os.utime(idx)       # touched now: under the idle hour
        rd, n = git_in(p2, sc.pool_reading)
        check(n == 0 and "p2" in rd["busy"] and rd["stranded"] == [], f"a clone touched within the hour costs no git reading: {n} spawn(s)")
        os.utime(idx, (then, then))
        rd, n = git_in(p2, sc.pool_reading)
        check(n > 0 and rd["stranded"] == ["p2"] and "p2" not in rd["busy"] and rd["breach"] == 1,
              f"the idle one is still read, stranded and a breach: {n} spawn(s), {rd['stranded']}")
        last = (sc.state_dir() / "pool.json").read_text()
        rd, n = git_in(pool, lambda: sc.pool_reading(risk=False))
        check(sum(1 for args, _ in spawned if args[0] == "git") == 0 and rd["stranded"] == [] and rd["count"] >= 2,
              f"a count-only reading spawns no git: {[a[:2] for a, _ in spawned]}")
        check((sc.state_dir() / "pool.json").read_text() == last, "and writes no pool.json over the full reading")
        # the DEFAULT glob, which every other check here overrides, must find what relentless's own Store writes
        sys.path.insert(0, str(HERE.parent / "rimflow"))
        import run_store as R
        check(str(sc.RM / "runs") == R.DEFAULT_ROOT, f"the store's root is relentless's: {sc.RM} {R.DEFAULT_ROOT}")
        # the two copies of "what a trailing commit may touch" must stay one list, or a clone relentless parks reads stranded here
        check(sc.POOL_STATE == R.POOL_STATE, f"scratch_clone's POOL_STATE is relentless's: {sc.POOL_STATE} {R.POOL_STATE}")
        check(sc.POOL_NOISE == R.POOL_NOISE, f"scratch_clone's POOL_NOISE is relentless's: {sc.POOL_NOISE} {R.POOL_NOISE}")
        real_rm, sc.RM = sc.RM, BASE / "rm"
        del os.environ["RM_POOL_STATE_GLOB"]
        store = R.Store(str(sc.RM / "runs"))
        st = R.new_state("I", 0, "t")
        st["clone"] = str(pool / "p2")
        store.save(st)
        check(sc.pool_state_files() == [store.p("items", "I", "state.json")], f"the default glob sees a real state file: {sc.pool_state_files()}")
        check(sc.owned_by_item(pool / "p2"), "and through it a real item owns its clone")
        sc.RM = real_rm
        # a pool root this process may not look at is not an empty pool (POOL_READING_FIX_LOCKED_READS_EMPTY)
        os.environ["RM_POOL_STATE_GLOB"] = str(BASE / "nostate*.json")
        wall = BASE / "wall"
        (wall / "clones").mkdir(parents=True)
        walled_root, os.environ["RM_POOL_ROOT"] = os.environ["RM_POOL_ROOT"], str(wall / "clones")
        sc.pool_reading()
        last = (sc.state_dir() / "pool.json").read_text()
        os.chmod(wall, 0)
        try:
            blocked = False
            try:
                sc.pool_reading()
            except sc.PoolUnreadable:
                blocked = True
            check(blocked, "a denied pool root raises PoolUnreadable, it does not read count=0")
            check((sc.state_dir() / "pool.json").read_text() == last, "and writes no reading over the last good one")
            rc, said = quiet(sc.main, ["pool"])
            check(rc == 3 and '"unreadable"' in said and '"last_reading"' in said, f"pool says unreadable and shows the last reading: {rc} {said[:200]}")
        finally:
            os.chmod(wall, 0o755)
        os.environ["RM_POOL_ROOT"] = str(BASE / "no" / "such" / "root")
        check(sc.pool_reading()["count"] == 0, "a missing root is still measured empty")
        os.environ["RM_POOL_ROOT"] = walled_root
        os.environ["RM_POOL_STATE_GLOB"] = str(BASE / "nostate*.json")
        os.environ["RM_POOL_MAX_CLONES"] = "9"
        os.environ["RM_POOL_FLOOR_GB"] = "1e9"      # a floor no disk has: the disk line refuses
        r5, _ = quiet(sc.clone, "pool test", "p5", True, [], False, False)
        check(r5 == 1 and not (pool / "p5").exists(), "the disk floor refuses too")
        check("disk floor" in (sc.read_jsonl("uses.jsonl")[-1].get("error") or ""), "and the refusal names the disk floor")
        os.environ["RM_POOL_FLOOR_GB"] = "1"

        # The shipped count line stays 16 (owner's card 2026-11-02); the GB line is the disk floor (selftest_pool_floor.py).
        _saved = {k: os.environ.pop(k, None) for k in ("RM_POOL_MAX_CLONES",)}
        try:
            check(sc.pool_cap() == 16, f"the clone count cap stays 16: {sc.pool_cap()}")
        finally:
            for k, v in _saved.items():
                if v is not None:
                    os.environ[k] = v

        # A helper's clone outside the pool: its unlanded work is an alarm too, and PROTECTED is no excuse for one.
        import scratch_reap as sr
        scr = BASE / "scratch" / "BENCH"
        os.environ.update({"SCRATCH_REAP_MIRRORS": str(BASE / "mirror.git"), "RM_SESSION_GLOB": str(BASE / "nosession*"),
                           "SCRATCH_REAP_PROTECTED": str(scr / "held"), "RM_SCRATCH_ROOT": str(scr)})
        sr._MIRROR_TIPS = sc._MAIN_PRINTS = None

        def plant(name: str) -> Path:
            c = scr / name
            sh("git", "clone", "-q", "--shared", str(work), str(c))
            sh("git", "-C", str(c), "update-ref", "refs/remotes/origin/main", "HEAD")
            return c

        def idle(c: Path):
            age(c, 7200)
            for f in c.rglob("*"):
                if ".git" not in f.parts and (f.is_file() or f.is_dir()):     # an untracked dir's own mtime is its age
                    t0 = f.stat().st_mtime - 7200
                    os.utime(f, (t0, t0))

        for n in ("pushed", "unpushed", "dirty", "built", "held", "fresh", "rewritten"):
            plant(n)
        subprocess.run(["git", "-C", str(scr / "unpushed"), "commit", "-q", "--allow-empty", "-m", "never pushed"], check=True,
                       env={**os.environ, "GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_DATE": "1700000000 +0000"})
        # a local tracking ref at the tip is what read as pushed before: only the mirror proves a push
        sh("git", "-C", str(scr / "unpushed"), "update-ref", "refs/remotes/origin/main", "HEAD")
        (scr / "dirty" / "a.txt").write_text("edited, never committed\n")
        (scr / "built" / "out.dll").write_text("built\n")
        (scr / "held" / "a.txt").write_text("held in PROTECTED\n")
        (scr / "fresh" / "a.txt").write_text("being worked on now\n")
        # main rewritten under the clone: same dates, new message and blobs, so the old commit is not reachable from the mirror
        cw = scr / "rewritten"
        (cw / "n.txt").write_text("old blob\n")
        sh("git", "-C", str(cw), "add", "n.txt")
        sh("git", "-C", str(cw), "commit", "-q", "-m", "before the rewrite")
        at, ct = sh("git", "-C", str(cw), "log", "-1", "--format=%at %ct").split()
        (work / "n.txt").write_text("rewritten blob\n")
        sh("git", "-C", str(work), "add", "n.txt")
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "after the rewrite"], check=True,
                       env={**os.environ, "GIT_AUTHOR_DATE": at + " +0000", "GIT_COMMITTER_DATE": ct + " +0000"})
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sr._MIRROR_TIPS = None
        sh("git", "-C", str(cw), "update-ref", "refs/remotes/origin/main", "HEAD")
        # RIMMANDRAKE_EXEMPT_LANDED_PRESYNC_BACKUPS_REBASE_HID_THE_PRINT: seat_sync rebases a clone's commit onto main and keeps
        # the original on a backup/*-pre-sync-* branch. The landed twin keeps the subject and the patch, not either time (both
        # moved 19-40 s, measured on two real twins), so the print misses it; a same-subject commit with another patch is work.
        # Review (gpt, 2026-11-15) caught three false clears and a crash, each planted here: a whitespace-only difference
        # (--stable patch-ids ignore it), work main landed and then reverted, and a subject holding a splitlines() separator.
        twins = (("rebased", "r.txt", "landed by a rebase\n", "work before the sync"),
                 ("authortwin", "r.txt", "never landed\n", "work before the sync"),
                 ("spacetwin", "s.txt", "a b\n", "space edit"),
                 ("reverted", "q.txt", "reverted work\n", "work later reverted"))
        for n, *_ in twins:
            plant(n)
        twin_env = {**os.environ, "GIT_AUTHOR_DATE": "1700000500 +0000", "GIT_COMMITTER_DATE": "1700000500 +0000"}
        for n, path, text, subject in twins:
            cb = scr / n
            sh("git", "-C", str(cb), "checkout", "-q", "-b", "backup/%s-pre-sync-20261115_125455-0000000" % n)
            (cb / path).write_text(text)
            sh("git", "-C", str(cb), "add", path)
            subprocess.run(["git", "-C", str(cb), "commit", "-q", "-m", subject], check=True, env=twin_env)
        main_env = {**twin_env, "GIT_AUTHOR_DATE": "1700000540 +0000", "GIT_COMMITTER_DATE": "1700000900 +0000"}
        for path, text, subject in (("r.txt", "landed by a rebase\n", "work before the sync"), ("s.txt", "ab\n", "space edit"),
                                    ("q.txt", "reverted work\n", "work later reverted"), ("o.txt", "odd\n", "odd\u2028subject")):
            (work / path).write_text(text)
            sh("git", "-C", str(work), "add", path)
            subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", subject], check=True, env=main_env)
            if path == "q.txt":
                subprocess.run(["git", "-C", str(work), "revert", "--no-edit", "HEAD"], check=True, env=main_env,
                               capture_output=True)
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
        # SCRATCH_STRANDED_FIX_SHARDS_CRY_WOLF cause 1: a helper's shard whose every line main holds, judged against the MIRROR
        # (each clone's own origin/main is left at plant time, before the lines landed: the stale ref of a --shared clone)
        led = "infrastructure/state/ledger/events/BENCH.jsonl"
        for n in ("shardlanded", "shardnew", "shardgone", "mainsame", "maindiff", "ledgertwin", "ledgernew", "ledgermixed"):
            plant(n)
        (work / led).parent.mkdir(parents=True, exist_ok=True)
        (work / led).write_text('{"a":1}\n{"b":2}\n{"c":3}\n')
        # RIMMANDRAKE_EXCUSE_STRANDED_FILES_MAIN_HOLDS_BYTE_FOR_BYTE: a dead session's dirty copy of what main landed under another hash
        (work / "landed.py").write_text("print('landed')\n")
        sh("git", "-C", str(work), "add", led, "landed.py")
        sh("git", "-C", str(work), "commit", "-q", "-m", "shard lines land")
        sh("git", "-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        sr._MIRROR_TIPS = None
        for n, text in (("shardlanded", '{"a":1}\n{"c":3}\n'), ("shardnew", '{"a":1}\n{"never":"landed"}\n')):
            (scr / n / led).parent.mkdir(parents=True, exist_ok=True)
            (scr / n / led).write_text(text)
        (scr / "shardgone" / "infrastructure/state/code_review").mkdir(parents=True)
        (scr / "shardgone" / "infrastructure/state/code_review/BENCH.jsonl").write_text('{"main":"has no such file"}\n')
        for n, text in (("mainsame", "print('landed')\n"), ("maindiff", "print('mine')\n")):
            (scr / n / "landed.py").write_text(text)
        # RIMMANDRAKE_EXCUSE_STRANDED_LEDGER_COMMIT_MAIN_HOLDS_ITS_LINES: a helper's COMMITTED ledger close whose line main landed
        # under another hash (its own ./publish re-made the commit on a newer main, so neither print nor patch-id matches).
        # Seen 2026-11-23: fix-launcher-publish-nothing-to-publish-20261122-170808 read stranded and the incident reached his rung.
        for n, text, extra in (("ledgertwin", '{"a":1}\n{"c":3}\n', None), ("ledgernew", '{"a":1}\n{"never":"landed"}\n', None),
                               ("ledgermixed", '{"a":1}\n', "mixed.txt")):
            (scr / n / led).parent.mkdir(parents=True, exist_ok=True)
            (scr / n / led).write_text(text)
            paths = [led]
            if extra:
                (scr / n / extra).write_text("code beside the ledger line\n")
                paths.append(extra)
            sh("git", "-C", str(scr / n), "add", *paths)
            # its own second: a print (author+committer time) main shares would excuse it before the ledger rule is asked
            subprocess.run(["git", "-C", str(scr / n), "commit", "-q", "-m", f"ledger: {n} close"], check=True,
                           env={**os.environ, "GIT_AUTHOR_DATE": "1700002000 +0000", "GIT_COMMITTER_DATE": "1700002000 +0000"})
        check(sr.disposable("infrastructure/state/art/sheets/flyer_gate_selftest.snapshot.json"), "selftest_flyer_gate's snapshot is disposable")
        check(not sc.noise_on_mirror(scr / "maindiff", "landed.py", sr.mirror_tips()[0]), "a non-noise path main lacks is never excused")
        # OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL: a live detached run keeps its Codex clones under rm/scratch/<its seat
        # dir>/ while it lands them one by one; 6 read stranded on 2026-11-25 while the run was alive. A clone whose seat
        # dir a live claude-seat scope names is the run's, not stranded. A bare seat (BENCH, the Conductor's, always live)
        # excuses nothing; a run that has ended excuses nothing.
        for n in ("BENCH-rm-detached-live-run/cxs-a", "BENCH-rm-detached-dead-run/cxs-b", "BENCHSEAT/own"):
            plant(n)
            subprocess.run(["git", "-C", str(scr / n), "commit", "-q", "--allow-empty", "-m", "codex " + n], check=True,
                           env={**os.environ, "GIT_AUTHOR_DATE": "1700003000 +0000", "GIT_COMMITTER_DATE": "1700003000 +0000"})
        check(sc.cgroup_seat("0::/user.slice/app.slice/claude-seat-BENCH-rm-detached-live-run-1795568216.scope/claude-code-bash\n")
              == "BENCH-rm-detached-live-run", "the seat a scope names, as scratch_clone.seat() names its dir")
        check(sc.cgroup_seat("0::/user.slice/app.slice/rm-foo.service\n") is None, "no claude-seat scope, no seat")
        _live = sc.live_seats
        sc.live_seats = lambda: {"BENCH-rm-detached-live-run", "BENCHSEAT"}
        for n in ("pushed", "unpushed", "dirty", "built", "held", "rewritten", "shardlanded", "shardnew", "shardgone",
                  "rebased", "authortwin", "spacetwin", "reverted", "mainsame", "maindiff", "ledgertwin", "ledgernew",
                  "ledgermixed", "BENCH-rm-detached-live-run/cxs-a", "BENCH-rm-detached-dead-run/cxs-b", "BENCHSEAT/own"):
            idle(scr / n)
        try:
            ss = sc.scratch_stranded()
        finally:
            sc.live_seats = _live
        rows = {Path(r["path"]).name: r for r in ss["rows"]}
        names = {Path(p).name for p in ss["stranded"]}
        check("cxs-a" in rows and not rows["cxs-a"]["stranded"] and rows["cxs-a"].get("owner_live"),
              f"a live run's clone is held, not stranded: {rows.get('cxs-a')}")
        check("cxs-b" in names, f"a clone whose run has ended is stranded: {rows.get('cxs-b')}")
        check("own" in names, f"a bare seat's clone is stranded though that seat is live: {rows.get('own')}")
        names -= {"cxs-b", "own"}
        check("mainsame" not in rows, f"a file main holds byte for byte is not work: {rows.get('mainsame')}")
        check(rows.get("maindiff", {}).get("holds") == ["1 dirty file(s)"], f"a file main holds otherwise is: {rows.get('maindiff')}")
        check(names == {"unpushed", "dirty", "held", "shardnew", "shardgone", "authortwin", "spacetwin", "reverted", "maindiff",
                        "ledgernew", "ledgermixed"},
              f"exactly the unlanded idle clones are stranded: {sorted(names)}")
        check("ledgertwin" not in rows, f"a committed ledger shard whose every line main holds is not work: {rows.get('ledgertwin')}")
        for n, why in (("ledgernew", "a committed ledger line main lacks"), ("ledgermixed", "a ledger commit that also carries code")):
            check("1 commit(s) on no remote" in rows.get(n, {}).get("holds", []), f"{why} is held: {rows.get(n)}")
        check("rebased" not in rows, f"a pre-sync backup whose rebased twin main holds is not work: {rows.get('rebased')}")
        check("1 commit(s) on no remote" in rows.get("authortwin", {}).get("holds", []),
              f"a same-subject commit with another patch is held: {rows.get('authortwin')}")
        for n, why in (("spacetwin", "a twin differing only in whitespace"), ("reverted", "work main landed and then reverted")):
            check("1 commit(s) on no remote" in rows.get(n, {}).get("holds", []), f"{why} is held: {rows.get(n)}")
        check("shardlanded" not in rows, f"a shard whose lines main holds is not work, stale origin ref or not: {rows.get('shardlanded')}")
        check(rows.get("shardnew", {}).get("holds") == ["1 dirty file(s)"], f"a shard line main lacks is held: {rows.get('shardnew')}")
        check("1 commit(s) on no remote" in rows.get("unpushed", {}).get("holds", []), f"the commit is named: {rows.get('unpushed')}")
        check("fresh" in rows and not rows["fresh"]["stranded"], "work edited a minute ago is held but not stranded yet")
        check("pushed" not in names and "built" not in names and "rewritten" not in names, "pushed, built and rewritten stay silent")
        check((sc.state_dir() / "scratch_stranded.json").exists(), "the reading is written where the alarm says")
        # 2026-12-02, fifth pool ring of the day: a Gemini outside-reviewer clone had PUSHED its outside-review/* branch (the
        # tracking ref says "update by push") but the mirror holds only main, so the pushed review commit read as unlanded.
        # A tracking ref under origin/outside-review/ proves that push; a bare local branch, and a tracking ref of any other
        # branch (origin/main at an unpushed tip is the planted case above), still prove nothing.
        _env = {**os.environ, "GIT_AUTHOR_DATE": "1700006100 +0000", "GIT_COMMITTER_DATE": "1700006100 +0000"}
        sh("git", "-C", str(scr / "pushed"), "checkout", "-q", "-b", "outside-review/y")
        subprocess.run(["git", "-C", str(scr / "pushed"), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
                        "-m", "review line"], check=True, env=_env)
        sh("git", "-C", str(scr / "pushed"), "checkout", "-q", "main")
        check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "pushed")[0],
              f"an outside-review branch nobody pushed is held: {sc.clone_unlanded(scr / 'pushed')}")
        sh("git", "-C", str(scr / "pushed"), "update-ref", "refs/remotes/origin/outside-review/y", "outside-review/y")
        check(sc.clone_unlanded(scr / "pushed")[0] == [],
              f"an outside-review branch whose push the tracking ref records is landed: {sc.clone_unlanded(scr / 'pushed')}")
        # seats incident 2026-11-25: a clone of ANOTHER repo (the Codex lane's MandrakeWorkflows-dev clone) read "1787 commits on
        # no remote" because only the RimMandrake mirror was asked. Its own pushed commits are landed; its unpushed one is held.
        fbare, fseed = BASE / "foreign.git", BASE / "foreign_seed"
        sh("git", "init", "-q", "--bare", "--initial-branch=main", str(fbare))
        sh("git", "clone", "-q", str(fbare), str(fseed))
        for i in range(2):     # their own seconds: a print main shares would excuse the commit before the repo is asked
            subprocess.run(["git", "-C", str(fseed), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", f"foreign {i}"],
                           check=True, env={**os.environ, "GIT_AUTHOR_DATE": f"170000{5000 + i} +0000", "GIT_COMMITTER_DATE": f"170000{5000 + i} +0000"})
        sh("git", "-C", str(fseed), "push", "-q", "origin", "HEAD:refs/heads/main")
        sh("git", "clone", "-q", str(fbare), str(scr / "foreign"))
        check(sc.clone_unlanded(scr / "foreign")[0] == [], f"a foreign repo's pushed commits are landed: {sc.clone_unlanded(scr / 'foreign')}")
        # 2026-12-01, three pool rings: a Codex job clone whose main is landed keeps backup/* branches (the line before a repair,
        # kept on purpose); every local branch was counted as work. A backup branch is a copy, not the work line; any other
        # side branch is still held.
        def _side(branch: str, msg: str, at: str) -> None:
            env = {**os.environ, "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at}
            sh("git", "-C", str(scr / "foreign"), "checkout", "-q", "-b", branch)
            subprocess.run(["git", "-C", str(scr / "foreign"), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                            "--allow-empty", "-m", msg], check=True, env=env)
            sh("git", "-C", str(scr / "foreign"), "checkout", "-q", "main")
        _side("backup/pre-repair", "backup line", "1700005700 +0000")
        check(sc.clone_unlanded(scr / "foreign")[0] == [], f"a backup/* branch is a copy, not work: {sc.clone_unlanded(scr / 'foreign')}")
        _side("outside-review/x", "review line", "1700005800 +0000")
        check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "foreign")[0],
              f"a side branch that is not a backup is still held: {sc.clone_unlanded(scr / 'foreign')}")
        sh("git", "-C", str(scr / "foreign"), "branch", "-q", "-D", "outside-review/x")
        subprocess.run(["git", "-C", str(scr / "foreign"), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "unpushed foreign"],
                       check=True, env={**os.environ, "GIT_AUTHOR_DATE": "1700005900 +0000", "GIT_COMMITTER_DATE": "1700005900 +0000"})
        check("1 commit(s) on no remote" in sc.clone_unlanded(scr / "foreign")[0], "a foreign repo's unpushed commit is held")
        t_github_main_past_a_lagging_mirror_is_landed(work, scr, plant)
        t_a_published_twin_whose_shard_context_moved_is_landed(work, scr, plant)
        t_clone_unlanded_batches_mirror_blob_checks(work, scr, plant)
        t_clone_unlanded_skips_unchecked_and_creating_clones(work, scr, plant)
        t_a_scratch_clones_only_residue_is_a_transcript(work, scr, plant)
        t_a_readers_fetch_does_not_restart_the_idle_clock(work, scr, plant)
        t_an_export_under_git_init_is_no_helper_clone(work)
        sr_git, sr.git = sr.git, lambda *a, **k: subprocess.CompletedProcess(a, 128, "", "fatal: planted")
        try:
            check("unreadable" in " ".join(sc.clone_unlanded(scr / "pushed")[0]), "a clone that cannot be read is held, not clean")
        finally:
            sr.git = sr_git
    finally:
        shutil.rmtree(BASE, ignore_errors=True)
    cone_imports_check()
    print(f"selftest_scratch_clone: {'FAIL ' + str(len(FAILS)) if FAILS else 'OK'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
