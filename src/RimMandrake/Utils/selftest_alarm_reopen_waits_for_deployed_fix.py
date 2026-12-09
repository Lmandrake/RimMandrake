#!/usr/bin/env python3
"""selftest_alarm_reopen_waits_for_deployed_fix.py -- OPS_STEVE_SEATS_RESTORE_QTWK_NZXC: a closed alarm item reopens only
on a reading made by code that holds the commit its close names.

The instance: STEVE_SEATS's item closed 2026-12-01T20:44:28Z at 87fa2ff1a0 (the seat probe's ready pattern took an
interactive seat's footer pill). The deployed ops_watch clone (/home/mandrake/rm/dispatch on Archmagi) could not
fast-forward (a dirty file overlapped origin's change) and took 87fa2ff1a0 only at 21:01Z. At 20:51:28Z its pass, still on
the old pattern, read 79.7 min absent and logged "reopen_closed_still_crossed": a death of the fix that the fix never
had a chance at. The class: any closed alarm item, read again by a pass whose code lacks the close's commit.

Real rules, real ops_watch.run_alarms, with `fix_deployed` handed in ({item: closing sha} judged against the running code):
- closed, the running code lacks the close's commit: held, no reopen (the instance);
- the same item, the running code holds the commit and the reading still crosses: reopened (the fix died);
- fix_deployed unknown for the item (None): reopens, as before;
- code_holds() on a real git repo: an ancestor of HEAD is held, a commit off HEAD is lacking, an unknown sha is None.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
TMP = Path(tempfile.mkdtemp(prefix="selftest_alarm_reopen_deployed_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_DATA_ROOT"] = str(TMP / "data")
(TMP / "ops").mkdir()
import ops_watch as OW      # noqa: E402

FAILS = []
RULES = OW.load_rules()
for _t in RULES["targets"]:     # never the real Conductor log
    if _t.get("conductor_log"):
        _t["conductor_log"] = str(TMP / "conductor_log.md")
OW.mint_name = lambda tag, known, prefix: prefix + "_TEST"
AID = "STEVE_SEATS:steve.seats_absent_min"
KEY = AID.split(":", 1)[1]
CLOSE = OW.epoch("2026-12-01T20:44:28Z")
FIX = "87fa2ff1a08afb77574c454f834b14b72ff0e084"


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def reset():
    for n in ("alarms.json", "alarms_log.jsonl", "causes.json"):
        p = OW.ops_dir() / n
        if p.exists():
            p.unlink()


def point(v):
    return OW.M(v, "min a Steve seat has been absent", said="seat-runner absent", uptime_min=3000.0)


class Bench:
    def __init__(self, t):
        self.t, self.sent, self.filed = t, [], set()

    def filer(self, todo, conf):
        self.sent = list(todo)
        self.filed |= {a["name"] for a in todo if not a.get("note_only")}
        return {a["name"]: None for a in todo}

    def read(self, v, open_ids, at, **kw):
        self.t = at
        self.sent = []
        try:
            return OW.run_alarms({KEY: point(v)}, RULES, self.t, self.filed | {"SOME_ITEM"}, self.filer, open_ids,
                                 {}, **kw)
        except TypeError as e:
            ok(False, "run_alarms takes fix_deployed (is the close's commit in the running code?): %s" % e)
            return None


def reopened(b, item):
    return any(a["name"] == item and a.get("reopen") and not a.get("note_only") for a in b.sent)


def filed_item(b):
    st = b.read(46.3, None, OW.epoch("2026-12-01T20:18:04Z"))
    cur = (st or {}).get(AID) or {}
    ok(cur.get("state") == "OPEN" and cur.get("item"), "the absent seat files an item")
    return cur.get("item")


def test_instance_holds_until_deployed():
    reset()
    b = Bench(0)
    item = filed_item(b)
    st = b.read(79.7, set(), OW.epoch("2026-12-01T20:51:28Z"), fix_deployed=lambda i: False if i == item else None)
    ok(st is not None and not reopened(b, item),
       "closed 20:44:28Z at 87fa2ff1a0, read 20:51:28Z by code without it: no reopen (the instance)")
    st = b.read(80.0, set(), OW.epoch("2026-12-01T21:05:00Z"), fix_deployed=lambda i: True)
    ok(st is not None and reopened(b, item), "the code holds the fix and the seat is still absent: reopened")


def test_unknown_is_unchanged():
    reset()
    b = Bench(0)
    item = filed_item(b)
    b.read(79.7, set(), OW.epoch("2026-12-01T20:51:28Z"), fix_deployed=lambda i: None)
    ok(reopened(b, item), "whether the code holds the fix is unknown: a closed item still reopens, as before")


def test_code_holds_on_real_git():
    holds = getattr(OW, "code_holds", None)
    if holds is None:
        ok(False, "ops_watch.code_holds(root, sha) exists")
        return
    repo = TMP / "repo"
    repo.mkdir()

    def git(*a):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                              capture_output=True, text=True, check=True).stdout.strip()
    git("init", "-q", "-b", "main")
    (repo / "f").write_text("1")
    git("add", "f")
    git("commit", "-qm", "one")
    base = git("rev-parse", "HEAD")
    git("checkout", "-qb", "side")
    (repo / "f").write_text("2")
    git("commit", "-qam", "two")
    off = git("rev-parse", "HEAD")
    git("checkout", "-q", "main")
    ok(holds(repo, base) is True, "a commit in HEAD's history: held")
    ok(holds(repo, off) is False, "a commit the clone has but HEAD lacks (the dispatch clone that could not move): lacking")
    ok(holds(repo, "0" * 40) is None, "a sha this clone does not know: unknown (None), never lacking")
    ok(holds(repo, None) is None and holds(TMP / "no_repo", base) is None, "no sha, or no repo: unknown (None)")


def test_code_holds_reads_runner_overlay_pointer():
    import verified_pointer as VP
    repo = TMP / "runner_repo"
    rm_root = TMP / "runner_root"
    repo.mkdir()
    rm_root.mkdir()

    def git(*a):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                              capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q", "-b", "main")
    code = repo / "src/RimMandrake/Utils/sample.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text("x = 1\n", encoding="utf-8")
    git("add", "src/RimMandrake/Utils/sample.py")
    git("commit", "-qm", "v1")
    v1 = git("rev-parse", "HEAD")

    code.write_text("x = 2\n", encoding="utf-8")
    git("add", "src/RimMandrake/Utils/sample.py")
    git("commit", "-qm", "v2")
    v2 = git("rev-parse", "HEAD")

    git("config", VP.MARK_KEY, "true")
    VP.write(v1, str(rm_root), why="fixture v1")
    VP.lay(str(repo), str(rm_root), say=lambda _m: None)
    ok(OW.code_holds(repo, v1) is True, "runner clone with v1 overlay holds v1")
    ok(OW.code_holds(repo, v2) is False, "runner clone with v1 overlay over v2 HEAD lacks v2")

    (repo / ".git" / VP.OVERLAY_FILE).write_text("{corrupt\n", encoding="utf-8")
    ok(OW.code_holds(repo, v2) is None, "corrupt overlay in runner clone returns None (unknown)")

    (repo / ".git" / VP.OVERLAY_FILE).unlink()
    git("config", "--unset", VP.MARK_KEY)
    ok(OW.code_holds(repo, v2) is True, "non-runner clone holds HEAD commit v2")


if __name__ == "__main__":
    for fn in (test_instance_holds_until_deployed, test_unknown_is_unchanged, test_code_holds_on_real_git,
               test_code_holds_reads_runner_overlay_pointer):
        fn()
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    sys.exit(1 if FAILS else 0)
