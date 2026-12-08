#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_QUIET_CLONE_RETURN_NOTICE_WITH_NOTHING_LEFT.

Spec: design/specs/2026-12-07-one-decider/tickets.md (section RIMMANDRAKE_QUIET_CLONE_RETURN_NOTICE_WITH_NOTHING_LEFT).
Boundary: design/specs/2026-12-06-pipeline-integration/boundary.md (§CLONE RETURN BUNDLES).

Runs the real detached_helper.return_clone, run_store.Effects.bundle_clone / remove_clone, handoff_record,
handoff_routes.json, and run_end_wake code against temporary git clones, a temporary ledger, a temporary hand-off
journal, a temporary Conductor log, and a fake clock. Never writes live state.
"""
import atexit
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))
for _p in (HERE, SRC, os.path.join(SRC, "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"
_TMP = tempfile.mkdtemp(prefix="rm-accept-clone-return-")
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

T0 = 1796700000.0
T0_DT = dt.datetime.fromtimestamp(T0, dt.timezone.utc)


def _git(cwd, *args):
    r = subprocess.run(
        ["git", "-c", "user.name=selftest", "-c", "user.email=selftest@example.com", *args],
        cwd=str(cwd), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60,
    )
    if r.returncode != 0:
        raise RuntimeError("git %s failed: %s %s" % (" ".join(args), r.stdout, r.stderr))
    return r.stdout


class ScenarioEnv:
    """Isolated temp ledger, hand-off journal, writer state, Conductor log, wake state, and clone pool."""

    def __init__(self, name, writer_state="live"):
        self.root = Path(_TMP) / name
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)
        self.state_dir = self.root / "state"
        self.pool = self.root / "pool"
        self.clones = self.pool / "clones"
        self.ledger = self.root / "ledger.jsonl"
        self.journal = self.root / "handoffs.jsonl"
        self.log = self.root / "conductor.log"
        self.state_dir.mkdir(parents=True)
        self.clones.mkdir(parents=True)
        self.log.write_text("", encoding="utf-8")
        self.ledger.write_text("", encoding="utf-8")
        self.activate()
        self.set_writer(writer_state)
        self._init_wake_cursor()

    def activate(self):
        os.environ["RM_DISPATCHER_STATE"] = str(self.state_dir)
        os.environ["RM_DETACHED_POOL"] = str(self.pool)
        os.environ["RM_CONDUCTOR_LOG"] = str(self.log)
        os.environ["RM_HANDOFF_JOURNAL"] = str(self.journal)
        os.environ["RIMFLOW_LEDGER"] = str(self.ledger)
        os.environ.pop("RM_HANDOFF_WRITERS", None)
        LM.EVENTS = str(self.ledger)

    def set_writer(self, state):
        t = HR.load_routes()
        wpath = self.root / HR.WRITERS_FILE
        since = HR.iso(T0_DT - dt.timedelta(hours=1))
        data = {
            "writers": {
                w: {"state": state if w == "detached_helper" else t["writers"][w],
                    "since": since, "why": "selftest", "by": "selftest"}
                for w in t["writers"]
            },
            "last": {},
        }
        wpath.write_text(json.dumps(data, indent=1), encoding="utf-8")

    def _init_wake_cursor(self):
        RW.doorbell._write_json_atomic(
            RW.armed_path(str(self.state_dir)),
            {"pid": 1, "window_pid": 4242, "session_id": "S-accept", "armed_at": T0},
        )
        RW.init_log_cursor(str(self.log), root=str(self.state_dir), clock=lambda: T0)

    def add_ticket(self, item, closed=True):
        evs = [
            {"seat": "BENCH", "event": "file", "id": item, "for": "BENCH", "title": item,
             "kind": "task", "needs": "offline", "ts": "2026-12-07T00:00:00Z", "tsn": 1},
        ]
        if closed:
            evs.append({
                "seat": "BENCH", "event": "close", "id": item, "sha": "0123456789abcdef",
                "noCode": "done", "reason": "done", "ts": "2026-12-07T01:00:00Z", "tsn": 2,
            })
        with self.ledger.open("a", encoding="utf-8") as f:
            for e in evs:
                f.write(json.dumps(e) + "\n")

    def make_clone_record(self, item, clone_path=None, unit=None):
        clone = Path(clone_path) if clone_path else (self.clones / (item + ".det"))
        clone.mkdir(parents=True, exist_ok=True)
        unit = unit or DH.unit_name("BENCH", item, int(T0))
        rec = {
            "unit": unit, "seat": "BENCH", "item": item, "clone": str(clone),
            "clone_how": "made fixture", "status": "finished", "ended": T0,
            "at": T0 - 60, "result": "success (exit 0)",
        }
        DH.write_record(rec, str(self.state_dir))
        return unit, clone

    def make_git_clone(self, item):
        """Create a real bare origin + pool clone <item>.det with .gitignore and a tracked file."""
        origin = self.root / ("origin_" + item + ".git")
        _git(self.root, "init", "--bare", str(origin))
        clone = self.clones / (item + ".det")
        _git(self.root, "clone", str(origin), str(clone))
        (clone / ".gitignore").write_text("*.tmp\nbuild_cache/\n", encoding="utf-8")
        (clone / "src" / "RimMandrake").mkdir(parents=True, exist_ok=True)
        (clone / "src" / "RimMandrake" / "work.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(clone, "add", ".gitignore", "src/RimMandrake/work.py")
        _git(clone, "commit", "-m", "initial")
        _git(clone, "branch", "-M", "main")
        _git(clone, "push", "-u", "origin", "main")
        return clone

    def real_evictor(self):
        store = RS.Store(str(self.pool))
        fx = RS.Effects({"runner": "claude", "warm_clones": 0}, store)

        def evict(item, clone, before=None):
            out = fx.remove_clone({"clone": clone, "item": item}, before)
            if os.path.isdir(clone):
                return out, "the clone stayed"
            return out, None
        return evict

    def fake_runner(self):
        calls = []

        def run(argv, **kw):
            calls.append(list(argv))
            if argv and argv[0] == "./publish":
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED abcdef1234567\n", "")
            return subprocess.CompletedProcess(argv, 0, "", "")
        return calls, run

    def poll_wake(self):
        ticks = iter(range(0, 10)).__next__
        return RW.wait(
            "S-accept", 4242, root=str(self.state_dir), me=99,
            clock=lambda: ticks(), sleep=lambda _s: None, max_wait=3,
            alive=lambda pid: pid == 4242, log_path=str(self.log),
            state=lambda: "== STATE",
        )

    def clone_records(self, clone):
        if not self.journal.exists():
            return []
        return [
            r for r in HR.state(HR.read_events(str(self.journal))).values()
            if r.get("about") == "clone:" + str(clone)
        ]

    def log_text(self):
        return self.log.read_text(encoding="utf-8")


def empty_patches_are_quiet():
    """Scenario: empty_patches_are_quiet — empty diff.patch and real.patch produce no log line and no wake."""
    env = ScenarioEnv("empty_patches_are_quiet", writer_state="live")
    item = "RIMMANDRAKE_ACCEPT_EMPTY_PATCHES"
    env.add_ticket(item, closed=True)
    unit, clone = env.make_clone_record(item)
    bundle_dir = env.root / "bundles" / "empty-bundle"
    bundle_dir.mkdir(parents=True)
    (bundle_dir / "HEAD").write_text("0123456789abcdef\n", encoding="utf-8")
    (bundle_dir / "diff.patch").write_bytes(b"")
    (bundle_dir / "real.patch").write_bytes(b"")

    def evict(_item, c, before=None):
        if before:
            before(str(bundle_dir))
        shutil.rmtree(c)
        return str(bundle_dir), None

    calls, run = env.fake_runner()
    rc, detail = DH.return_clone(
        unit, now=T0 + 10, runner=run, evictor=evict,
        busy=lambda _c: False, publish_ledger=True,
        root=str(env.state_dir), log_path=str(env.log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc == 0, "return_clone failed: %s" % detail
    recs = env.clone_records(clone)
    assert len(recs) == 1, "expected 1 hand-off record for empty bundle, got %r" % recs
    assert recs[0]["kind"] == "clone returned clean", "expected kind 'clone returned clean', got %r" % recs[0]
    assert recs[0]["to"] == "nobody", "empty bundle must route to nobody, got %r" % recs[0]["to"]
    log = env.log_text()
    assert not log.strip(), "empty bundle must write no Conductor log line, got %r" % log
    code, wake_txt = env.poll_wake()
    assert code == 0, "empty bundle must trigger no wake, got code=%d text=%r" % (code, wake_txt)
    notes = [c for c in calls if len(c) > 2 and c[2] == "note"]
    assert not notes, "empty bundle must not publish a false leftovers ledger note, got %r" % notes

    # Switch check: switching detached_helper back to shadow brings the old Conductor log line back.
    HR.set_writer("detached_helper", "shadow", "rollback check", "selftest",
                  now=T0_DT + dt.timedelta(minutes=1), journal=str(env.journal))
    item2 = "RIMMANDRAKE_ACCEPT_EMPTY_SHADOW"
    env.add_ticket(item2, closed=True)
    unit2, clone2 = env.make_clone_record(item2, unit=DH.unit_name("BENCH", item2, int(T0) + 60))
    rc2, _ = DH.return_clone(
        unit2, now=T0 + 70, runner=run, evictor=evict,
        busy=lambda _c: False, publish_ledger=False,
        root=str(env.state_dir), log_path=str(env.log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc2 == 0
    assert "returned, leftovers bundled" in env.log_text(), (
        "shadow switch did not restore old Conductor log line: %r" % env.log_text()
    )


def unlanded_work_reaches_the_conductor_once():
    """Scenario: unlanded_work_reaches_the_conductor_once — real unlanded diff reaches Conductor once with patch paths and changed files."""
    env = ScenarioEnv("unlanded_work_reaches_the_conductor_once", writer_state="live")
    item = "RIMMANDRAKE_ACCEPT_UNLANDED_WORK"
    env.add_ticket(item, closed=True)
    clone = env.make_git_clone(item)
    # Modify a tracked file without committing/landing it.
    (clone / "src" / "RimMandrake" / "work.py").write_text("VALUE = 42\n", encoding="utf-8")
    unit, _ = env.make_clone_record(item, clone_path=clone)

    # Also post a simultaneous pending finish wake for the same unit to prove run_end_wake does not swallow
    # the clone-return leftovers line while still waking once.
    out_file = env.root / (unit + ".out.json")
    out_file.write_text(json.dumps({"result": "Finished run."}), encoding="utf-8")
    RW.post(unit, "success (exit 0)", str(out_file), item=item, root=str(env.state_dir),
            alive=lambda pid: pid == 4242, now=T0 + 5)

    _, run = env.fake_runner()
    rc, detail = DH.return_clone(
        unit, now=T0 + 10, runner=run, evictor=env.real_evictor(),
        busy=lambda _c: False, publish_ledger=False,
        root=str(env.state_dir), log_path=str(env.log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc == 0, "return_clone failed: %s" % detail
    bundle = DH.read_record(unit, str(env.state_dir)).get("bundle")
    assert bundle and os.path.isdir(bundle), "expected real bundle dir, got %r" % bundle
    recs = env.clone_records(clone)
    assert len(recs) == 1, "expected exactly 1 hand-off record, got %r" % recs
    rec = recs[0]
    assert rec["kind"] == "clone returned, leftovers bundled", rec
    assert rec["to"] == "Conductor", "unlanded work must route to Conductor, got %r" % rec["to"]
    ev_text = rec.get("evidence") or ""
    assert "diff.patch" in ev_text and "real.patch" in ev_text, "patch paths missing from evidence: %r" % ev_text
    assert "src/RimMandrake/work.py" in ev_text, "changed file missing from evidence: %r" % ev_text

    log = env.log_text()
    matching = [ln for ln in log.splitlines() if "DETACHED RUN ENDED" in ln or "NEEDS CONDUCTOR" in ln]
    assert len(matching) == 1, "expected exactly 1 Conductor log line, got %d: %r" % (len(matching), matching)
    assert "src/RimMandrake/work.py" in matching[0], "changed file missing from Conductor log line: %r" % matching[0]
    assert "real.patch" in matching[0] or "diff.patch" in matching[0], (
        "patch path missing from Conductor log line: %r" % matching[0]
    )

    code, wake_txt = env.poll_wake()
    assert code == 2, "unlanded work must wake the Conductor, got code=%d" % code
    assert "src/RimMandrake/work.py" in wake_txt, "wake text dropped clone-return changed files: %r" % wake_txt
    assert "leftovers bundled" in wake_txt, "wake text dropped clone-return line: %r" % wake_txt

    # Second poll and second return_clone must produce no second wake and no second record.
    code2, wake_txt2 = env.poll_wake()
    assert code2 == 0, "second poll woke again: %r" % wake_txt2
    rc2, _ = DH.return_clone(
        unit, now=T0 + 20, runner=run, evictor=env.real_evictor(),
        busy=lambda _c: False, publish_ledger=False,
        root=str(env.state_dir), log_path=str(env.log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc2 == 0 and len(env.clone_records(clone)) == 1


def unreadable_bundle_is_not_quiet():
    """Scenario: unreadable_bundle_is_not_quiet — missing or unreadable bundle reaches Conductor marked COULD NOT LOOK."""
    env = ScenarioEnv("unreadable_bundle_is_not_quiet", writer_state="live")

    # Case 1: bundle directory does not exist on disk.
    item1 = "RIMMANDRAKE_ACCEPT_MISSING_BUNDLE"
    env.add_ticket(item1, closed=True)
    unit1, clone1 = env.make_clone_record(item1)
    missing = str(env.root / "bundles" / "does-not-exist")

    def evict_missing(_item, c, before=None):
        shutil.rmtree(c)
        return missing, None

    _, run = env.fake_runner()
    rc1, detail1 = DH.return_clone(
        unit1, now=T0 + 10, runner=run, evictor=evict_missing,
        busy=lambda _c: False, publish_ledger=False,
        root=str(env.state_dir), log_path=str(env.log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc1 == 0, detail1
    recs1 = env.clone_records(clone1)
    assert len(recs1) == 1 and recs1[0]["to"] == "Conductor", "missing bundle must route to Conductor: %r" % recs1
    assert "COULD NOT LOOK" in (recs1[0].get("evidence") or ""), "missing COULD NOT LOOK in evidence: %r" % recs1[0]
    assert "COULD NOT LOOK" in env.log_text(), "missing COULD NOT LOOK in Conductor log: %r" % env.log_text()
    code1, wake1 = env.poll_wake()
    assert code1 == 2 and "COULD NOT LOOK" in wake1, "unreadable bundle must wake with COULD NOT LOOK: %r" % wake1

    # Case 2: bundle directory exists, but real.patch is unreadable (chmod 000).
    item2 = "RIMMANDRAKE_ACCEPT_UNREADABLE_PATCH"
    env.add_ticket(item2, closed=True)
    unit2, clone2 = env.make_clone_record(item2, unit=DH.unit_name("BENCH", item2, int(T0) + 30))
    locked_bundle = env.root / "bundles" / "locked-bundle"
    locked_bundle.mkdir(parents=True)
    (locked_bundle / "diff.patch").write_bytes(b"")
    locked_patch = locked_bundle / "real.patch"
    locked_patch.write_text("diff --git a/x.py b/x.py\n", encoding="utf-8")
    os.chmod(locked_patch, 0)
    try:
        def evict_locked(_item, c, before=None):
            shutil.rmtree(c)
            return str(locked_bundle), None

        rc2, detail2 = DH.return_clone(
            unit2, now=T0 + 40, runner=run, evictor=evict_locked,
            busy=lambda _c: False, publish_ledger=False,
            root=str(env.state_dir), log_path=str(env.log),
            scan=lambda u, since=None: ([], None),
        )
    finally:
        os.chmod(locked_patch, stat.S_IRUSR | stat.S_IWUSR)
    assert rc2 == 0, detail2
    recs2 = env.clone_records(clone2)
    assert len(recs2) == 1 and recs2[0]["to"] == "Conductor", "unreadable patch must route to Conductor: %r" % recs2
    assert "COULD NOT LOOK" in (recs2[0].get("evidence") or ""), "missing COULD NOT LOOK in evidence: %r" % recs2[0]
    code2, wake2 = env.poll_wake()
    assert code2 == 2 and "COULD NOT LOOK" in wake2, "unreadable patch must wake with COULD NOT LOOK: %r" % wake2


def ignored_files_alone_are_quiet():
    """Scenario: ignored_files_alone_are_quiet — real bundle with only ignored files (ignored.tar) is quiet."""
    env = ScenarioEnv("ignored_files_alone_are_quiet", writer_state="live")
    item = "RIMMANDRAKE_ACCEPT_IGNORED_ONLY"
    env.add_ticket(item, closed=True)
    clone = env.make_git_clone(item)
    # Create only gitignored files in the clone.
    (clone / "scratch_output.tmp").write_text("derived cache data\n", encoding="utf-8")
    unit, _ = env.make_clone_record(item, clone_path=clone)

    calls, run = env.fake_runner()
    rc, detail = DH.return_clone(
        unit, now=T0 + 10, runner=run, evictor=env.real_evictor(),
        busy=lambda _c: False, publish_ledger=True,
        root=str(env.state_dir), log_path=str(env.log),
        scan=lambda u, since=None: ([], None),
    )
    assert rc == 0, "return_clone failed: %s" % detail
    bundle = DH.read_record(unit, str(env.state_dir)).get("bundle")
    assert bundle and os.path.isfile(os.path.join(bundle, "ignored.tar")), (
        "expected real bundle containing ignored.tar, got %r" % bundle
    )
    assert os.path.getsize(os.path.join(bundle, "diff.patch")) == 0
    assert os.path.getsize(os.path.join(bundle, "real.patch")) == 0

    recs = env.clone_records(clone)
    assert len(recs) == 1, "expected 1 hand-off record for ignored-only bundle, got %r" % recs
    assert recs[0]["kind"] == "clone returned clean", recs[0]
    assert recs[0]["to"] == "nobody", "ignored-only bundle must route to nobody, got %r" % recs[0]["to"]
    log = env.log_text()
    assert not log.strip(), "ignored-only bundle must write no Conductor log line, got %r" % log
    code, wake_txt = env.poll_wake()
    assert code == 0, "ignored-only bundle must trigger no wake, got code=%d text=%r" % (code, wake_txt)
    notes = [c for c in calls if len(c) > 2 and c[2] == "note"]
    assert not notes, "ignored-only bundle must not publish a false leftovers ledger note, got %r" % notes


SCENARIOS = (
    empty_patches_are_quiet,
    unlanded_work_reaches_the_conductor_once,
    unreadable_bundle_is_not_quiet,
    ignored_files_alone_are_quiet,
)


def main():
    fails = []
    for fn in SCENARIOS:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception as e:  # noqa: BLE001
            fails.append(fn.__name__)
            print("FAIL %s: %s: %s" % (fn.__name__, type(e).__name__, e))
    if fails:
        print("FAILED (%d/%d): %s" % (len(fails), len(SCENARIOS), ", ".join(fails)))
        return 1
    print("ALL PASS (%d/%d) selftest_accept_clone_return.py" % (len(SCENARIOS), len(SCENARIOS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
