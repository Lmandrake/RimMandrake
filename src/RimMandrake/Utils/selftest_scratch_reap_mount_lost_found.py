#!/usr/bin/env python3
"""selftest_scratch_reap_mount_lost_found.py -- a mounted volume's root-owned lost+found does not globally hold the reaper.

Page: design/specs/2026-12-13-reap-mount-lost-found/boundary.md. Item:
RIMMANDRAKE_RUN_SCRATCH_REAPER_ON_STEVEDESKTOP_BY_TIMER_DISK_FILLED. Instance: on 2026-12-12 23:08 PST SteveDesktop
mounted an ext4 work disk at /home/mandrake/rmbig (inside SCRATCH_REAP_SCAN=%h:/tmp); mkfs.ext4 created root-owned 0700
/home/mandrake/rmbig/lost+found, causing Borrows._harmless to return False and globally holding every reap run so
last_ok_run.json never refreshed."""
import json
import os
import shutil
import stat
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import scratch_reap as R  # noqa: E402

FAILS: list[str] = []


def check(ok: bool, what: str):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def _with_env(updates: dict[str, str]):
    saved = {k: os.environ.get(k) for k in updates}
    os.environ.update(updates)
    return saved


def _restore_env(saved: dict[str, str | None]):
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def _make_base() -> Path:
    # Keep fixture outside /tmp so same-uid unreadable dirs are not excused as /tmp selftest residue.
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    cache.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="selftest_mount_lf_", dir=cache))


def t_mount_root_lost_and_found_is_harmless(base: Path):
    scan = base / "home"
    reap_root = scan / "rm" / "scratch"
    mnt = scan / "rmbig"
    lf = mnt / "lost+found"
    state = base / "state"
    reap_root.mkdir(parents=True)
    lf.mkdir(parents=True)
    state.mkdir(parents=True)

    saved = _with_env(
        {
            "SCRATCH_REAP_SCAN": str(scan),
            "SCRATCH_REAP_ROOTS": str(reap_root),
            "SCRATCH_REAP_STATE": str(state),
            "SCRATCH_REAP_TMP": "",
            "RM_RUN_TMP_ROOT": "",
            "LEFTOVERS_ARCHIVE_ROOT": str(base),
        }
    )
    real_lstat = os.lstat
    real_ismount = os.path.ismount
    lf_str = str(lf)
    mnt_real = os.path.realpath(str(mnt))

    def fake_lstat(p, *a, **k):
        st = real_lstat(p, *a, **k)
        if os.fspath(p) == lf_str:
            return types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFDIR | 0o700)
        return st

    def fake_ismount(p):
        if os.path.realpath(os.fspath(p)) == mnt_real:
            return True
        return real_ismount(p)

    os.chmod(lf, 0)
    os.lstat = fake_lstat
    os.path.ismount = fake_ismount
    try:
        check(
            R.Borrows._harmless(f"find: '{lf}': Permission denied"),
            "mount-root-lost-and-found-is-harmless: straight-quoted mount lost+found is harmless",
        )
        check(
            R.Borrows._harmless(f"find: \u2018{lf}\u2019: Permission denied"),
            "mount-root-lost-and-found-is-harmless: curly-quoted mount lost+found is harmless",
        )
        b = R.Borrows()
        check(
            b.hold == [],
            f"mount-root-lost-and-found-is-harmless: Borrows() leaves hold empty (got {b.hold!r})",
        )
        check(
            any(lf_str in ln for ln in b.blind),
            f"mount-root-lost-and-found-is-harmless: Borrows() records lost+found in blind (got {b.blind!r})",
        )
        last_ok = state / "last_ok_run.json"
        last_ok.write_text('{"end_epoch": 0}')
        # Keep host process and disk health readings from affecting this apply run.
        with (
            patch.object(R, "proc_entries", return_value=[]),
            patch.object(R.Live, "_listeners"),
            patch.object(R, "transcripts_fresh", return_value={}),
            patch.object(R, "measure", return_value={}),
        ):
            R.main(["--apply", "--json"])
        check(
            json.loads(last_ok.read_text()).get("end_epoch", 0) > 0,
            "mount-root-lost-and-found-is-harmless: last_ok_run.json refreshes when only mount lost+found is unreadable",
        )
    finally:
        os.lstat = real_lstat
        os.path.ismount = real_ismount
        os.chmod(lf, 0o700)
        _restore_env(saved)


def t_non_mount_lost_and_found_stays_a_hold(base: Path):
    scan = base / "home_nonmount"
    reap_root = scan / "rm" / "scratch"
    lf = scan / "regular_dir" / "lost+found"
    reap_root.mkdir(parents=True)
    lf.mkdir(parents=True)

    saved = _with_env({"SCRATCH_REAP_SCAN": str(scan), "SCRATCH_REAP_ROOTS": str(reap_root)})
    real_lstat = os.lstat
    lf_str = str(lf)

    def fake_lstat(p, *a, **k):
        st = real_lstat(p, *a, **k)
        if os.fspath(p) == lf_str:
            return types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFDIR | 0o700)
        return st

    os.chmod(lf, 0)
    os.lstat = fake_lstat
    try:
        check(
            not R.Borrows._harmless(f"find: '{lf}': Permission denied"),
            "non-mount-lost-and-found-stays-a-hold: _harmless refuses root lost+found outside a mount point",
        )
        b = R.Borrows()
        check(
            any(lf_str in ln for ln in b.hold),
            f"non-mount-lost-and-found-stays-a-hold: Borrows() puts non-mount lost+found in hold (got {b.hold!r})",
        )
    finally:
        os.lstat = real_lstat
        os.chmod(lf, 0o700)
        _restore_env(saved)


def t_foreign_non_lost_and_found_at_mount_stays_a_hold(base: Path):
    scan = base / "home_other"
    reap_root = scan / "rm" / "scratch"
    mnt = scan / "rmbig"
    other = mnt / "root_secret"
    reap_root.mkdir(parents=True)
    other.mkdir(parents=True)

    saved = _with_env({"SCRATCH_REAP_SCAN": str(scan), "SCRATCH_REAP_ROOTS": str(reap_root)})
    real_lstat = os.lstat
    real_ismount = os.path.ismount
    other_str = str(other)
    mnt_real = os.path.realpath(str(mnt))

    def fake_lstat(p, *a, **k):
        st = real_lstat(p, *a, **k)
        if os.fspath(p) == other_str:
            return types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFDIR | 0o700)
        return st

    def fake_ismount(p):
        if os.path.realpath(os.fspath(p)) == mnt_real:
            return True
        return real_ismount(p)

    os.lstat = fake_lstat
    os.path.ismount = fake_ismount
    try:
        check(
            not R.Borrows._harmless(f"find: '{other}': Permission denied"),
            "foreign-non-lost-and-found-at-mount-stays-a-hold: root dir not named lost+found at mount stays a hold",
        )
    finally:
        os.lstat = real_lstat
        os.path.ismount = real_ismount
        _restore_env(saved)


def t_own_unreadable_lost_and_found_stays_a_hold(base: Path):
    scan = base / "home_own"
    reap_root = scan / "rm" / "scratch"
    mnt = scan / "rmbig"
    lf = mnt / "lost+found"
    reap_root.mkdir(parents=True)
    lf.mkdir(parents=True)

    saved = _with_env({"SCRATCH_REAP_SCAN": str(scan), "SCRATCH_REAP_ROOTS": str(reap_root)})
    real_ismount = os.path.ismount
    mnt_real = os.path.realpath(str(mnt))

    def fake_ismount(p):
        if os.path.realpath(os.fspath(p)) == mnt_real:
            return True
        return real_ismount(p)

    os.path.ismount = fake_ismount
    try:
        check(
            not any(r == lf or r in lf.parents for r in [Path("/tmp"), *R.roots()]),
            "own-unreadable-lost-and-found-stays-a-hold: fixture sits outside /tmp and reap roots",
        )
        check(
            not R.Borrows._harmless(f"find: '{lf}': Permission denied"),
            "own-unreadable-lost-and-found-stays-a-hold: same-uid lost+found at mount stays a hold",
        )
    finally:
        os.path.ismount = real_ismount
        _restore_env(saved)


def t_non_dir_lost_and_found_at_mount_stays_a_hold(base: Path):
    scan = base / "home_sym"
    reap_root = scan / "rm" / "scratch"
    mnt = scan / "rmbig"
    target = scan / "elsewhere"
    reap_root.mkdir(parents=True)
    mnt.mkdir(parents=True)
    target.mkdir(parents=True)
    sym = mnt / "lost+found"
    sym.symlink_to(target)

    saved = _with_env({"SCRATCH_REAP_SCAN": str(scan), "SCRATCH_REAP_ROOTS": str(reap_root)})
    real_lstat = os.lstat
    real_ismount = os.path.ismount
    sym_str = str(sym)
    mnt_real = os.path.realpath(str(mnt))

    def fake_lstat(p, *a, **k):
        st = real_lstat(p, *a, **k)
        if os.fspath(p) == sym_str:
            return types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFLNK | 0o777)
        return st

    def fake_ismount(p):
        if os.path.realpath(os.fspath(p)) == mnt_real:
            return True
        return real_ismount(p)

    os.lstat = fake_lstat
    os.path.ismount = fake_ismount
    try:
        check(
            not R.Borrows._harmless(f"find: '{sym}': Permission denied"),
            "non-dir-lost-and-found-at-mount-stays-a-hold: root symlink named lost+found at mount stays a hold",
        )
    finally:
        os.lstat = real_lstat
        os.path.ismount = real_ismount
        _restore_env(saved)


def main() -> int:
    base = _make_base()
    try:
        for fn in (
            t_mount_root_lost_and_found_is_harmless,
            t_non_mount_lost_and_found_stays_a_hold,
            t_foreign_non_lost_and_found_at_mount_stays_a_hold,
            t_own_unreadable_lost_and_found_stays_a_hold,
            t_non_dir_lost_and_found_at_mount_stays_a_hold,
        ):
            fn(base)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"FAILED: {len(FAILS)}" if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
