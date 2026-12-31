#!/usr/bin/env python3
"""Selftest: scratch_reap.py takes an old clone of any repo whose work GitHub holds, and keeps one whose work it lacks.

Boundary: design/specs/2026-12-31-reaper-asks-github/boundary.md. "GitHub" here is a bare repo on disk that a global
`url.<dir>.insteadOf` names, so no case reaches the network. Three clones stood refused on 2026-12-30 with 28.4 GB:
a full clone of HanSolo, a shallow one, and a blob:none clone of RimMandrake."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import selftest_scratch_reap as T  # noqa: E402
from selftest_own_dirs import own_dir  # noqa: E402
from selftest_scratch_reap import R, age, check, clone, commit, dated, git, run_reaper  # noqa: E402

URL = "git@github.com:Lmandrake/Other.git"
WHEN = "2026-12-28T10:00:00Z"
SHAPES = {"full": (), "shallow": ("--depth", "1"), "blobless": ("--filter=blob:none",)}


def files(c: Path) -> dict[str, bytes | None]:
    if not c.exists():
        return {}
    dot = c / ".git"
    out: dict[str, bytes | None] = {}
    for p in sorted(dot.rglob("*")):
        rel = str(p.relative_to(dot))
        if p.is_symlink():
            out[rel] = os.readlink(p).encode("utf-8", "surrogateescape")
        elif p.is_file():
            out[rel] = hashlib.sha256(p.read_bytes()).digest()
        else:
            out[rel] = None
    return out


def judged(root: Path, rows: dict, n: str, goes: bool, promise: str):
    r = rows[n]
    check((r["verdict"] == "DELETED") is goes and (root / n).exists() is not goes, f"{promise}: {n}: {r['verdict']} {r['why'][:1]}")
    check(not r.get("archive"), f"{promise}: {n}: nothing was archived")


def t_github_unread_proves_nothing(td: Path, root: Path, names: list[str]):
    run_reaper()                                          # populate github_proof first: cached refs must prove nothing
    check(bool(list((td / "state" / "github_proof").glob("*.git"))), "github-unread-proves-nothing: proof repo was populated first")
    (td / "gh").rename(td / "gh_away")
    run_reaper("--apply")
    check(all((root / n).exists() for n in names), "github-unread-proves-nothing: GitHub cannot be reached, so every clone stays")
    (td / "gh_away").rename(td / "gh")


def t_a_pushed_branch_is_landed(work: Path, gone: dict):
    """The branch then leaves GitHub, so the next pass must keep the clone: an old answer proves nothing."""
    _, rows = run_reaper()
    check(rows["dropped_branch"]["verdict"] == "DELETE", "a-pushed-branch-is-landed: a branch on GitHub proves its commit")
    git(work, "push", "-q", "origin", "--delete", "side")
    gone["dropped_branch"] = False


def t_landed_clone_of_any_shape_goes(root: Path, gone: dict, rows: dict):
    for n in (n for n, goes in gone.items() if goes):
        judged(root, rows, n, True, "landed-clone-of-any-shape-goes")


def t_unlanded_work_stays(root: Path, gone: dict, rows: dict):
    for n in (n for n, goes in gone.items() if not goes):
        judged(root, rows, n, False, "unlanded-work-stays")
    kept = Path(rows["dirty"].get("archive") or root) / "dirty.tar.gz"
    check(rows["dirty"]["verdict"] == "DELETED" and kept.is_file(), "unlanded-work-stays: a landed clone's uncommitted file is archived first")


def t_asking_writes_nothing_in_the_clone(root: Path, before: dict, gone: dict):
    stay = [n for n in gone if not gone[n]]
    check({n: before[n] for n in stay} == {n: files(root / n) for n in stay},
          "asking-writes-nothing-in-the-clone: a clone that stays has the exact files and bytes it had")


def t_the_proof_repo_holds_no_copy_of_the_clone(state: Path):
    size = sum(p.stat().st_size for p in state.rglob("*") if p.is_file())
    check(size < 3_000_000, f"the-proof-repo-holds-no-copy-of-the-clone: state is {size} bytes")
    proof = sorted((state / "github_proof").glob("*.git"))
    check(len(proof) == 1 and git(proof[0], "config", "maintenance.auto") == "false" and git(proof[0], "config", "gc.auto") == "0",
          "the-proof-repo-holds-no-copy-of-the-clone: one repo, and no maintenance that packs borrowed objects")
    types = git(proof[0], "cat-file", "--batch-all-objects", "--batch-check=%(objecttype)").splitlines()
    check(not (proof[0] / "objects/info/alternates").exists() and "blob" not in types,
          "the-proof-repo-holds-no-copy-of-the-clone: no alternates and no blobs stored in the proof repo")


def main() -> int:
    lock = None if os.environ.get("SCRATCH_REAP_SELFTEST_ONCE") else T.serial_lock()   # noqa: F841  held for the run
    with own_dir("scratch_reap_github_proof", dir="/tmp") as tds:
        td = Path(tds)
        (td / "gh/Lmandrake").mkdir(parents=True)
        cfg = td / "gitconfig"
        cfg.write_text(f'[url "file://{td}/gh/"]\n\tinsteadOf = git@github.com:\n[init]\n\tdefaultBranch = main\n')
        os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                          GIT_CONFIG_GLOBAL=str(cfg))
        ours, hub, root = td / "ours.git", td / "gh/Lmandrake/Other.git", td / "root"
        for b in (ours, hub):
            subprocess.run(["git", "init", "-q", "--bare", str(b)], check=True)
        for k in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
            git(hub, "config", k, "true")
        seed = clone(ours, td / "seed")
        commit(seed, "a.txt", "ours")
        (seed / "mirror_big.bin").write_bytes(os.urandom(3_500_000))
        git(seed, "add", "--", "mirror_big.bin")
        git(seed, "commit", "-q", "-m", "big mirror blob")
        git(seed, "push", "-q", "origin", "HEAD:main")
        work = clone(URL, td / "work")
        commit(work, "hist.txt", "only in history")
        git(work, "rm", "-q", "hist.txt")
        git(work, "commit", "-q", "-m", "drop historical file")
        for i in range(4):
            commit(work, f"f{i}.txt", f"theirs {i}")
        git(work, "push", "-q", "origin", "HEAD:main")
        root.mkdir()
        st = td / "corpus/infrastructure/state"
        for x in ("handoffs", "ledger/events", "items/closed"):
            (st / x).mkdir(parents=True)
        (st / "canon.yml").write_text("start_savegame: x.rws\n")
        (td / "tr/-proj").mkdir(parents=True)
        (td / "archive").mkdir()
        os.environ.update(SCRATCH_REAP_CORPUS=str(td / "corpus"), SCRATCH_REAP_STATE=str(td / "state"),
                          SCRATCH_REAP_TTL_HOURS="24", SCRATCH_REAP_MIRRORS=str(ours), SCRATCH_REAP_TRANSCRIPTS=str(td / "tr"),
                          SCRATCH_REAP_PROTECTED=str(td / "protected"), SCRATCH_REAP_ROOTS=str(root),
                          SCRATCH_REAP_SCAN=str(root), LEFTOVERS_ARCHIVE_ROOT=str(td / "archive"))
        R.Ctx.global_holds = lambda self: []
        R.BUNDLE_CAP = R.RESIDUE_CAP = R.BROKEN_CAP = 1       # nothing can be archived: a clone goes only when proved landed

        def made(name: str, *how: str, src: str = URL) -> Path:
            subprocess.run(["git", "clone", "-q", *how, src, str(root / name)], check=True, capture_output=True)
            return root / name

        def twin(c: Path, name: str, there: str, here: str):
            """The clone commits `here`; GitHub gets the same author, time and subject on a newer main, with `there`."""
            dated(c, name, here, f"add {name}", WHEN)
            git(work, "pull", "-q", "--rebase", "origin", "main")
            commit(work, f"between_{name}", f"someone else before {name}")
            dated(work, name, there, f"add {name}", WHEN, committed="2026-12-28T11:00:00Z")
            git(work, "push", "-q", "origin", "HEAD:main")

        gone = {}                                             # name -> it goes
        for shape, how in SHAPES.items():
            made(f"{shape}_landed", *how)
            twin(made(f"{shape}_rebased", *how), f"{shape}_r.txt", "same", "same")
            commit(made(f"{shape}_unlanded", *how), "mine.txt", "only here")
            gone.update({f"{shape}_landed": True, f"{shape}_rebased": True, f"{shape}_unlanded": False})
        twin(made("twin_other_content"), "o.txt", "what GitHub holds", "what only the clone holds")
        c = made("reflog_only")
        commit(c, "lost.txt", "reset away, on no remote")
        git(c, "reset", "-q", "--hard", "HEAD~1")
        c = made("own_tag")
        git(c, "tag", "-a", "note", "-m", "the only copy of this note")
        c = made("stashed")
        (c / "f0.txt").write_text("stashed work\n")
        git(c, "stash", "-q")
        c = made("dirty")
        (c / "f0.txt").write_text("not committed\n")
        # a branch that GitHub held in the first pass and dropped before the second
        git(work, "checkout", "-q", "-b", "side")
        commit(work, "side.txt", "on a side branch")
        git(work, "push", "-q", "origin", "side")
        c = made("dropped_branch")
        git(c, "checkout", "-q", "side")
        # a large incompressible blob on GitHub pushed after cloning so dropping --filter=tree:0 breaks the size cap
        git(work, "checkout", "-q", "-b", "heavy", "main")
        (work / "heavy.bin").write_bytes(os.urandom(3_500_000))
        git(work, "add", "--", "heavy.bin")
        git(work, "commit", "-q", "-m", "heavy blob on GitHub")
        git(work, "push", "-q", "origin", "heavy")
        # an origin that is a path on this disk proves nothing, also when the clone's own config calls it GitHub
        local = clone(ours, td / "local_other")
        commit(local, "l.txt", "pushed to a local path alone")
        made("local_origin", src=str(local))
        c = made("own_config_redirect", src=str(local))
        git(c, "remote", "set-url", "origin", URL)
        git(c, "config", f"url.{local}.insteadOf", URL)
        gone.update(dict.fromkeys(("twin_other_content", "reflog_only", "own_tag", "stashed", "local_origin",
                                   "own_config_redirect"), False))
        for d in root.iterdir():
            age(d)

        missing = subprocess.run(["git", "-C", str(root / "blobless_landed"), "rev-list", "--all", "--objects", "--missing=print"],
                                 capture_output=True, text=True, check=True, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}).stdout
        check(any(ln.startswith("?") for ln in missing.splitlines()),
              "landed-clone-of-any-shape-goes: blobless clone genuinely lacks historical blobs")
        before = {d.name: files(d) for d in root.iterdir()}
        t_github_unread_proves_nothing(td, root, sorted(before))
        t_a_pushed_branch_is_landed(work, gone)
        rc, rows = run_reaper("--apply")
        check(rc == 0, "the pass ends clean")
        t_landed_clone_of_any_shape_goes(root, gone, rows)
        t_unlanded_work_stays(root, gone, rows)
        t_asking_writes_nothing_in_the_clone(root, before, gone)
        t_the_proof_repo_holds_no_copy_of_the_clone(td / "state")
    print("FAILED: " + "; ".join(T.FAILS) if T.FAILS else "ALL PASS")
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
