#!/usr/bin/env python3
"""Unit tests for the clone-return bundle promises of design/specs/2026-12-06-pipeline-integration/boundary.md.

Item: RIMMANDRAKE_QUIET_CLONE_RETURN_NOTICE_WITH_NOTHING_LEFT.
One unit test per stated promise, with the exact promise name (`t_<promise>`), plus a stays-green test for kept
clones and ordinary run-end wake deduplication. Never writes live state.
"""
import atexit
import datetime as dt
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))
for _p in (HERE, SRC, os.path.join(SRC, "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"
_TMP = tempfile.mkdtemp(prefix="rm-unit-clone-return-")
atexit.register(lambda: shutil.rmtree(_TMP, ignore_errors=True))

os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "boot_state")
os.environ["RM_DETACHED_POOL"] = os.path.join(_TMP, "boot_pool")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "boot_conductor.log")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "boot_handoffs.jsonl")
os.environ.pop("RM_HANDOFF_WRITERS", None)

import detached_helper as DH  # noqa: E402
import handoff_record as HR  # noqa: E402
import model as LM  # noqa: E402
import run_end_wake as RW  # noqa: E402
import run_store as RS  # noqa: E402

T0 = 1796705000.0
T0_DT = dt.datetime.fromtimestamp(T0, dt.timezone.utc)


def _setup_env(name, writer_state="live"):
    root = Path(_TMP) / name
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    state_dir = root / "state"
    pool = root / "pool"
    clones = pool / "clones"
    ledger = root / "ledger.jsonl"
    journal = root / "handoffs.jsonl"
    log = root / "conductor.log"
    state_dir.mkdir(parents=True)
    clones.mkdir(parents=True)
    log.write_text("", encoding="utf-8")
    ledger.write_text("", encoding="utf-8")
    os.environ["RM_DISPATCHER_STATE"] = str(state_dir)
    os.environ["RM_DETACHED_POOL"] = str(pool)
    os.environ["RM_CONDUCTOR_LOG"] = str(log)
    os.environ["RM_HANDOFF_JOURNAL"] = str(journal)
    os.environ["RIMFLOW_LEDGER"] = str(ledger)
    os.environ.pop("RM_HANDOFF_WRITERS", None)
    LM.EVENTS = str(ledger)
    t = HR.load_routes()
    since = HR.iso(T0_DT - dt.timedelta(hours=1))
    (root / HR.WRITERS_FILE).write_text(json.dumps({
        "writers": {
            w: {"state": writer_state if w == "detached_helper" else t["writers"][w],
                "since": since, "why": "unit", "by": "selftest"}
            for w in t["writers"]
        },
        "last": {},
    }, indent=1), encoding="utf-8")
    return root, state_dir, pool, clones, ledger, journal, log


def _add_item(ledger, item, closed=True):
    evs = [
        {"seat": "BENCH", "event": "file", "id": item, "for": "BENCH", "title": item,
         "kind": "task", "needs": "offline", "ts": "2026-12-07T00:00:00Z", "tsn": 1},
    ]
    if closed:
        evs.append({
            "seat": "BENCH", "event": "close", "id": item, "sha": "0123456789abcdef",
            "noCode": "done", "reason": "done", "ts": "2026-12-07T01:00:00Z", "tsn": 2,
        })
    with ledger.open("a", encoding="utf-8") as f:
        for e in evs:
            f.write(json.dumps(e) + "\n")


def _make_run(state_dir, clones, item, unit_offset=0):
    clone = clones / (item + ".det")
    clone.mkdir(parents=True, exist_ok=True)
    unit = DH.unit_name("BENCH", item, int(T0) + unit_offset)
    DH.write_record({
        "unit": unit, "seat": "BENCH", "item": item, "clone": str(clone),
        "clone_how": "made fixture", "status": "finished", "ended": T0 + unit_offset,
        "at": T0 + unit_offset - 60, "result": "success (exit 0)",
    }, str(state_dir))
    return unit, clone


def _make_tar(path, members):
    with tarfile.open(path, "w") as tf:
        for name, data in members.items():
            info = tarfile.TarInfo(name=name)
            raw = data.encode("utf-8") if isinstance(data, str) else data
            info.size = len(raw)
            tf.addfile(info, io.BytesIO(raw))


def _ok_runner(argv, **kw):
    return subprocess.CompletedProcess(argv, 0, "", "")


def t_empty_bundle_writes_no_conductor_line():
    """Promise: empty_bundle_writes_no_conductor_line."""
    root, state_dir, pool, clones, ledger, journal, log = _setup_env("empty_bundle", writer_state="live")

    # 1. inspect_bundle recognizes empty diff.patch + real.patch and ignored.tar alone as empty.
    b_empty = root / "b_empty"
    b_empty.mkdir()
    (b_empty / "HEAD").write_text("abc123\n", encoding="utf-8")
    (b_empty / "diff.patch").write_bytes(b"")
    (b_empty / "real.patch").write_bytes(b"")
    info_empty = RS.inspect_bundle(str(b_empty))
    assert info_empty["status"] == "empty" and not info_empty["patches"] and not info_empty["changed_files"], info_empty

    b_ign = root / "b_ignored"
    b_ign.mkdir()
    (b_ign / "HEAD").write_text("abc123\n", encoding="utf-8")
    (b_ign / "diff.patch").write_bytes(b"")
    (b_ign / "real.patch").write_bytes(b"")
    _make_tar(b_ign / "ignored.tar", {"build/cache.tmp": "x"})
    info_ign = RS.inspect_bundle(str(b_ign))
    assert info_ign["status"] == "empty" and info_ign["ignored_only"] is True, info_ign

    # 2. Router table routes "clone returned clean" to nobody (for both open and closed tickets).
    table = HR.load_routes()
    for st in ("open", "done"):
        to, _act, row = HR.route({
            "writer": "detached_helper", "ticket": "T_EMPTY", "ticket_state": st,
            "about": "clone:/pool/T_EMPTY.det", "kind": "clone returned clean",
            "outcome": "info", "reason": "-", "try": 1,
        }, table)
        assert to == "nobody" and row == "clone-returned-clean", (st, to, row)

    # 3. Real return_clone with live detached_helper writes no Conductor log line and routes record to nobody.
    item = "RIMMANDRAKE_UNIT_EMPTY_BUNDLE"
    _add_item(ledger, item, closed=False)
    unit, clone = _make_run(state_dir, clones, item)
    rc, _ = DH.return_clone(
        unit, now=T0 + 5, runner=_ok_runner,
        evictor=lambda _i, c, before=None: (shutil.rmtree(c), (str(b_empty), None))[1],
        busy=lambda _c: False, publish_ledger=False, root=str(state_dir), log_path=str(log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc == 0
    assert log.read_text(encoding="utf-8") == "", "empty bundle wrote to Conductor log: %r" % log.read_text()
    recs = [r for r in HR.state(HR.read_events(str(journal))).values() if r.get("about") == "clone:" + str(clone)]
    assert len(recs) == 1 and recs[0]["to"] == "nobody" and recs[0]["kind"] == "clone returned clean", recs


def t_unlanded_work_is_never_quiet():
    """Promise: unlanded_work_is_never_quiet."""
    root, state_dir, pool, clones, ledger, journal, log = _setup_env("unlanded_bundle", writer_state="live")

    # 1. inspect_bundle detects unlanded work across patches, deleted, real_untracked.tar, commits.bundle, index.patch.
    b_patch = root / "b_patch"
    b_patch.mkdir()
    patch_text = (
        "diff --git a/src/alpha.py b/src/alpha.py\n"
        "--- a/src/alpha.py\n+++ b/src/alpha.py\n@@ -1,2 +1,3 @@\n-old\n+new\n+++ b/phantom.py\n"
    )
    (b_patch / "diff.patch").write_text(patch_text, encoding="utf-8")
    (b_patch / "real.patch").write_text(patch_text, encoding="utf-8")
    info_p = RS.inspect_bundle(str(b_patch))
    assert info_p["status"] == "unlanded", info_p
    assert str(b_patch / "diff.patch") in info_p["patches"] and str(b_patch / "real.patch") in info_p["patches"], info_p
    assert info_p["changed_files"] == ["src/alpha.py"], info_p

    b_del = root / "b_deleted"
    b_del.mkdir()
    (b_del / "diff.patch").write_bytes(b"")
    (b_del / "real.patch").write_bytes(b"")
    (b_del / "deleted").write_text("src/removed.py\0src/gone.py", encoding="utf-8")
    info_d = RS.inspect_bundle(str(b_del))
    assert info_d["status"] == "unlanded" and info_d["changed_files"] == ["src/removed.py", "src/gone.py"], info_d

    b_untr = root / "b_untracked"
    b_untr.mkdir()
    (b_untr / "diff.patch").write_bytes(b"")
    (b_untr / "real.patch").write_bytes(b"")
    _make_tar(b_untr / "real_untracked.tar", {"./src/brand_new.py": "print(1)\n", ".codex/hooks.json": "{}\n"})
    info_u = RS.inspect_bundle(str(b_untr))
    assert info_u["status"] == "unlanded", info_u
    assert info_u["changed_files"] == ["src/brand_new.py", ".codex/hooks.json"], info_u

    b_commits = root / "b_commits"
    b_commits.mkdir()
    (b_commits / "diff.patch").write_bytes(b"")
    (b_commits / "real.patch").write_bytes(b"")
    (b_commits / "commits.bundle").write_bytes(b"# v2 git bundle\n0123456789abcdef HEAD\n\n")
    info_c = RS.inspect_bundle(str(b_commits))
    assert info_c["status"] == "unlanded" and str(b_commits / "commits.bundle") in info_c["artifacts"], info_c

    b_idx = root / "b_index"
    b_idx.mkdir()
    (b_idx / "diff.patch").write_bytes(b"")
    (b_idx / "real.patch").write_bytes(b"")
    (b_idx / "index.patch").write_text("diff --git a/src/staged.py b/src/staged.py\n+staged\n", encoding="utf-8")
    info_i = RS.inspect_bundle(str(b_idx))
    assert info_i["status"] == "unlanded" and "src/staged.py" in info_i["changed_files"], info_i

    # 2. Router table routes "clone returned, leftovers bundled" to Conductor even on a closed ticket.
    table = HR.load_routes()
    for st in ("open", "done"):
        to, _act, row = HR.route({
            "writer": "detached_helper", "ticket": "T_WORK", "ticket_state": st,
            "about": "clone:/pool/T_WORK.det", "kind": "clone returned, leftovers bundled",
            "outcome": "info", "reason": "-", "try": 1,
        }, table)
        assert to == "Conductor" and row == "clone-returned-leftovers", (st, to, row)

    # 3. return_clone writes 1 record to Conductor and 1 Conductor log line with patch paths and changed files.
    item = "RIMMANDRAKE_UNIT_UNLANDED_WORK"
    _add_item(ledger, item, closed=True)
    unit, clone = _make_run(state_dir, clones, item)
    rc, _ = DH.return_clone(
        unit, now=T0 + 5, runner=_ok_runner,
        evictor=lambda _i, c, before=None: (shutil.rmtree(c), (str(b_patch), None))[1],
        busy=lambda _c: False, publish_ledger=False, root=str(state_dir), log_path=str(log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc == 0
    recs = [r for r in HR.state(HR.read_events(str(journal))).values() if r.get("about") == "clone:" + str(clone)]
    assert len(recs) == 1 and recs[0]["to"] == "Conductor", recs
    assert "src/alpha.py" in recs[0]["evidence"] and str(b_patch / "real.patch") in recs[0]["evidence"], recs[0]
    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if "DETACHED RUN ENDED" in ln]
    assert len(lines) == 1 and "src/alpha.py" in lines[0] and str(b_patch / "real.patch") in lines[0], lines

    # 4. run_end_wake._log_take does not drop a clone-return leftovers line even when a wake carried its unit's end.
    RW.init_log_cursor(str(log), root=str(state_dir), clock=lambda: T0)
    RW.advance_log_cursor(str(log), 0, inode=os.stat(str(log)).st_ino, root=str(state_dir), at=T0)
    _delivered(RW, state_dir, unit)
    taken = RW._log_take(str(log), root=str(state_dir))
    assert "src/alpha.py" in taken and "leftovers bundled" in taken, taken


def _delivered(RW, state_dir, unit):
    """A run-end wake of this unit that the window took, posted after every line of the fixture."""
    RW.doorbell._write_json_atomic(os.path.join(RW.wake_dir(str(state_dir)), "delivered", unit + ".json"),
                                   {"unit": unit, "at": time.time() + 86400 * 365})


def t_unreadable_bundle_is_never_quiet():
    """Promise: unreadable_bundle_is_never_quiet."""
    root, state_dir, pool, clones, ledger, journal, log = _setup_env("unreadable_bundle", writer_state="live")

    # 1. Missing directory -> could_not_look.
    missing = str(root / "no_such_bundle")
    info_m = RS.inspect_bundle(missing)
    assert info_m["status"] == "could_not_look" and "COULD NOT LOOK" in info_m["why"], info_m

    # 2. Unreadable directory (chmod 000) -> could_not_look.
    b_dir = root / "no_perm_dir"
    b_dir.mkdir()
    os.chmod(b_dir, 0)
    try:
        info_dir = RS.inspect_bundle(str(b_dir))
    finally:
        os.chmod(b_dir, stat.S_IRWXU)
    assert info_dir["status"] == "could_not_look" and "COULD NOT LOOK" in info_dir["why"], info_dir

    # 3. Unreadable patch file (chmod 000) -> could_not_look.
    b_file = root / "no_perm_patch"
    b_file.mkdir()
    (b_file / "diff.patch").write_bytes(b"")
    rp = b_file / "real.patch"
    rp.write_text("diff --git a/x.py b/x.py\n", encoding="utf-8")
    os.chmod(rp, 0)
    try:
        info_file = RS.inspect_bundle(str(b_file))
    finally:
        os.chmod(rp, stat.S_IRUSR | stat.S_IWUSR)
    assert info_file["status"] == "could_not_look" and "COULD NOT LOOK" in info_file["why"], info_file

    # 4. Corrupt real_untracked.tar -> could_not_look.
    b_corrupt = root / "corrupt_tar"
    b_corrupt.mkdir()
    (b_corrupt / "diff.patch").write_bytes(b"")
    (b_corrupt / "real.patch").write_bytes(b"")
    (b_corrupt / "real_untracked.tar").write_bytes(b"not a valid tar archive")
    info_tar = RS.inspect_bundle(str(b_corrupt))
    assert info_tar["status"] == "could_not_look" and "COULD NOT LOOK" in info_tar["why"], info_tar

    # 4b. Corrupt ignored.tar -> could_not_look (never quiet on a corrupt tar file).
    b_corrupt_ign = root / "corrupt_ignored_tar"
    b_corrupt_ign.mkdir()
    (b_corrupt_ign / "diff.patch").write_bytes(b"")
    (b_corrupt_ign / "real.patch").write_bytes(b"")
    (b_corrupt_ign / "ignored.tar").write_bytes(b"not a valid tar archive")
    info_ign_tar = RS.inspect_bundle(str(b_corrupt_ign))
    assert info_ign_tar["status"] == "could_not_look" and "COULD NOT LOOK" in info_ign_tar["why"], info_ign_tar

    # 5. return_clone routes unreadable bundle to Conductor with COULD NOT LOOK in record and log.
    item = "RIMMANDRAKE_UNIT_UNREADABLE_BUNDLE"
    _add_item(ledger, item, closed=True)
    unit, clone = _make_run(state_dir, clones, item)
    rc, _ = DH.return_clone(
        unit, now=T0 + 5, runner=_ok_runner,
        evictor=lambda _i, c, before=None: (shutil.rmtree(c), (missing, None))[1],
        busy=lambda _c: False, publish_ledger=False, root=str(state_dir), log_path=str(log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc == 0
    recs = [r for r in HR.state(HR.read_events(str(journal))).values() if r.get("about") == "clone:" + str(clone)]
    assert len(recs) == 1 and recs[0]["to"] == "Conductor" and "COULD NOT LOOK" in recs[0]["evidence"], recs
    assert "COULD NOT LOOK" in log.read_text(encoding="utf-8"), log.read_text(encoding="utf-8")


def t_kept_clone_and_plain_run_end_dedup_stay_unchanged():
    """Stays-green: a kept clone still routes to detached_helper and plain DETACHED RUN ENDED lines still dedup."""
    root, state_dir, pool, clones, ledger, journal, log = _setup_env("stays_green", writer_state="live")
    item = "RIMMANDRAKE_UNIT_STAYS_GREEN"
    _add_item(ledger, item, closed=True)
    unit, clone = _make_run(state_dir, clones, item)
    rc, _ = DH.return_clone(
        unit, now=T0 + 5, runner=_ok_runner,
        evictor=lambda _i, c, before=None: (None, "fixture eviction kept"),
        busy=lambda _c: False, publish_ledger=False, root=str(state_dir), log_path=str(log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc == 1 and clone.is_dir()
    recs = [r for r in HR.state(HR.read_events(str(journal))).values() if r.get("about") == "clone:" + str(clone)]
    assert len(recs) == 1 and recs[0]["to"] == "detached_helper" and recs[0]["reason"] == "clone-kept", recs

    # Plain DETACHED RUN ENDED line (not clone return) is still deduped by run_end_wake._log_take when a wake carried the end.
    log.write_text("2026-12-07T10:00:00Z — DETACHED RUN ENDED: %s ended success\n" % unit, encoding="utf-8")
    RW.advance_log_cursor(str(log), 0, inode=os.stat(str(log)).st_ino, root=str(state_dir), at=T0)
    _delivered(RW, state_dir, unit)
    taken = RW._log_take(str(log), root=str(state_dir))
    assert taken == "", "plain DETACHED RUN ENDED line should still be deduped, got %r" % taken


def main():
    fails = []
    for fn in (
        t_empty_bundle_writes_no_conductor_line,
        t_unlanded_work_is_never_quiet,
        t_unreadable_bundle_is_never_quiet,
        t_kept_clone_and_plain_run_end_dedup_stay_unchanged,
    ):
        name = fn.__name__[2:]
        try:
            fn()
            print("PASS %s" % name)
        except Exception as e:  # noqa: BLE001
            fails.append(name)
            print("FAIL %s: %s: %s" % (name, type(e).__name__, e))
    if fails:
        print("FAILED (%d): %s" % (len(fails), ", ".join(fails)))
        return 1
    print("ALL PASS (selftest_clone_return.py)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
