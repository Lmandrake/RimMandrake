#!/usr/bin/env python3
"""selftest_dispatch_clone_sync.py: the tick's clone keeps its ledger lines and stays level with origin/main
(RIMMANDRAKE_UNSTICK_TICK_CLONE_TWO_LINES_BLOCK_EVERY_PULL).

The instance, 2026-11-26: at 4:11 AM PST the tick wrote a run.end and a session.id into ExplosiveKnockback's
ledger/DISPATCH.jsonl in /home/mandrake/rm/dispatch. A steward in another clone had appended a stage line to the same
shard on origin at 4:08 AM PST, so origin_views refused the landing ("not a prefix ... pull before landing"), and no
tick tried again. The two lines stayed uncommitted. Each later origin commit that also appended to that shard (the
pass commit 902fc06e35, 9:41 AM PST) made the clone's `git pull --ff-only` refuse, and the clone sat 68 behind.

Each case is real git against a local bare origin, with the real land.sh and seat_sync.py:
  land-ledger-lands-beside-a-peer-append   a peer appended to the same DISPATCH shard on origin; the tick's
                                            land_ledger still lands its own line, both lines are on origin, and the
                                            clone is level and clean after.
  sync-clone-lands-unlanded-lines-and-moves an unlanded line sits in the clone and origin appended to the same file
                                            (the fixture shows `git pull --ff-only` refusing it); sync_clone keeps
                                            both lines, lands the local one and moves the clone level.
  sync-clone-moves-past-a-dirty-view        nothing is unlanded but a derived view is dirty and origin rewrites it
                                            (the ff-only pull refuses); sync_clone still moves the clone level.
  sync-clone-moves-past-a-deleted-file      a tracked file is missing from the clone and origin changes it (the
                                            2026-12-02 ring); sync_clone puts it back and moves level, and a real
                                            dirty edit that overlaps keeps its bytes.

`--at REV` replays maturation_dispatch.py as it was at commit REV (the rest of the repo stays as now): the class
guard of OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW is shown red on the 2026-11-26 instance with `--at ccfbc2b57e`, the
parent of the fix db97e6c7e4.

Page: design/specs/2026-11-26-tick-clone-sync/boundary.md

    python3 src/RimMandrake/rimflow/selftest_dispatch_clone_sync.py [--at REV]
"""
import os
import shutil
import subprocess
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation_dispatch as MD     # noqa: E402
import modledger as ML               # noqa: E402

FAILS = []


def replay_at(rev):
    """-> maturation_dispatch as it was at `rev`, with __file__ the real path, so its paths resolve into this repo."""
    import types
    rel = "src/RimMandrake/rimflow/maturation_dispatch.py"
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    src = subprocess.run(["git", "-C", root, "show", "%s:%s" % (rev, rel)], capture_output=True, text=True, check=True,
                         timeout=60, stdin=subprocess.DEVNULL).stdout
    mod = types.ModuleType("maturation_dispatch")
    mod.__file__ = os.path.join(root, rel)
    sys.modules["maturation_dispatch"] = mod
    exec(compile(src, "%s@%s" % (rel, rev), "exec"), mod.__dict__)
    return mod


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


class Fixture:
    """A bare origin, a peer clone and the tick's clone, with the repo's .gitattributes (merge=union on the shards)."""

    def __init__(self, mod):
        self.tmp = tempfile.mkdtemp(prefix="dispatch_clone_sync_")
        self.mod = mod
        self.rel = "design/concepts/%s/ledger" % mod
        self.origin = os.path.join(self.tmp, "origin.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.origin], check=True, timeout=120)
        self.peer = self.clone("peer")
        attrs = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), ".gitattributes")
        shutil.copy(attrs, os.path.join(self.peer, ".gitattributes"))
        ML.grant(self.peer, mod, "L1", version="1")
        self.git(self.peer, "add", ".gitattributes", self.rel)
        self.git(self.peer, "commit", "-q", "-m", "fixture: lease granted")
        self.git(self.peer, "push", "-q", "origin", "HEAD:main")
        self.root = self.clone("dispatch")

    def git(self, repo, *a):
        r = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, timeout=120)
        return r.stdout.strip() if r.returncode == 0 else None

    def clone(self, name):
        d = os.path.join(self.tmp, name)
        subprocess.run(["git", "clone", "-q", self.origin, d], check=True, capture_output=True, timeout=120)
        for k, v in (("user.name", "selftest"), ("user.email", "selftest@example.invalid"), ("commit.gpgsign", "false")):
            self.git(d, "config", k, v)
        return d

    def peer_appends(self, move):
        """A steward's maturation.py in another clone: one DISPATCH stage line on the same shard, pushed."""
        self.git(self.peer, "pull", "-q", "--rebase", "origin", "main")
        eid, _ = ML.append(self.peer, self.mod, "DISPATCH", "stage.accepted", "stage", env_writer=None,
                           body={"from": "in_game", "to": "pre_human", "by": "BENCH", "move": move,
                                 "at": "2026-11-26T04:08:48-08:00"})
        self.git(self.peer, "add", self.rel)
        self.git(self.peer, "commit", "-q", "-m", "fixture: a steward appends to the same DISPATCH shard")
        ok(self.git(self.peer, "push", "-q", "origin", "HEAD:main") is not None, "fixture: the peer line is on origin")
        return eid

    def origin_shard(self):
        self.git(self.root, "fetch", "-q", "origin", "main")
        return self.git(self.root, "show", "origin/main:%s/DISPATCH.jsonl" % self.rel) or ""

    def level_and_clean(self):
        self.git(self.root, "fetch", "-q", "origin", "main")
        counts = self.git(self.root, "rev-list", "--left-right", "--count", "HEAD...origin/main")
        dirty = self.git(self.root, "status", "--porcelain", "--", self.rel + "/DISPATCH.jsonl")
        return counts, dirty

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def t_land_ledger_lands_beside_a_peer_append():
    """land_ledger refused on 2026-11-26 4:11 AM PST: origin's DISPATCH.jsonl held a peer's line the clone lacked."""
    fx = Fixture("CloneSyncLandFixture")
    try:
        peer_id = fx.peer_appends(1)
        ML.grant(fx.root, fx.mod, "L2")                 # the tick's own line, blind to the peer's
        mine = [e["id"] for e in ML.read(fx.root, fx.mod) if e.get("_shard") == "DISPATCH"][-1]
        got = MD.land_ledger(fx.root, [fx.mod], "run L2 on %s granted" % fx.mod)
        print("     land_ledger -> %s" % got)
        shard = fx.origin_shard()
        ok(str(got).startswith("PUBLISHED"), "land_ledger_lands_beside_a_peer_append: it lands (read %s)" % got)
        ok(peer_id in shard and mine in shard,
           "land_ledger_lands_beside_a_peer_append: origin holds the peer's line and the tick's line")
        counts, dirty = fx.level_and_clean()
        ok(counts == "0\t0" and not dirty,
           "land_ledger_lands_beside_a_peer_append: the clone is level and its shard clean (counts %r, dirty %r)"
           % (counts, dirty))
    finally:
        fx.close()


def t_sync_clone_lands_unlanded_lines_and_moves():
    """The tick's clone held two unlanded lines; origin appended to the same file; the ff-only pull refused for 30 min."""
    fx = Fixture("CloneSyncPullFixture")
    try:
        ML.grant(fx.root, fx.mod, "L2")                 # a line a refused landing left in the worktree
        mine = [e["id"] for e in ML.read(fx.root, fx.mod) if e.get("_shard") == "DISPATCH"][-1]
        peer_id = fx.peer_appends(1)
        r = subprocess.run(["git", "-C", fx.root, "pull", "-q", "--ff-only", "origin", "main"], capture_output=True,
                           text=True, timeout=120)
        ok(r.returncode != 0, "fixture: `git pull --ff-only` refuses this clone, as on 2026-11-26 (rc %d)" % r.returncode)
        sync = getattr(MD, "sync_clone", None)
        got = sync(fx.root) if sync else "no sync_clone in maturation_dispatch"
        print("     sync_clone -> %s" % got)
        shard = fx.origin_shard()
        ok(peer_id in shard and mine in shard,
           "sync_clone_lands_unlanded_lines_and_moves: origin holds the peer's line and the clone's unlanded line")
        here = open(os.path.join(fx.root, fx.rel, "DISPATCH.jsonl"), encoding="utf-8").read()
        ok(peer_id in here and mine in here, "sync_clone_lands_unlanded_lines_and_moves: the clone keeps both lines")
        counts, dirty = fx.level_and_clean()
        ok(counts == "0\t0" and not dirty,
           "sync_clone_lands_unlanded_lines_and_moves: the clone moved level and its shard is clean (counts %r, "
           "dirty %r)" % (counts, dirty))
    finally:
        fx.close()


def t_sync_clone_moves_past_a_dirty_view():
    """Nothing unlanded, but a derived view in the clone is dirty and origin's next commit rewrites it: the ff-only pull
    refuses, and sync_clone must still move the clone (the view takes origin's bytes; the next append prints it)."""
    fx = Fixture("CloneSyncViewFixture")
    try:
        view = os.path.join(fx.root, fx.rel, "views", "state.md")
        with open(view, "a", encoding="utf-8") as fh:
            fh.write("a half-written view line\n")
        fx.peer_appends(1)
        r = subprocess.run(["git", "-C", fx.root, "pull", "-q", "--ff-only", "origin", "main"], capture_output=True,
                           text=True, timeout=120)
        ok(r.returncode != 0, "fixture: `git pull --ff-only` refuses the dirty view (rc %d)" % r.returncode)
        sync = getattr(MD, "sync_clone", None)
        got = sync(fx.root) if sync else "no sync_clone in maturation_dispatch"
        print("     sync_clone -> %s" % got)
        fx.git(fx.root, "fetch", "-q", "origin", "main")
        counts = fx.git(fx.root, "rev-list", "--left-right", "--count", "HEAD...origin/main")
        ok(counts == "0\t0", "sync_clone_moves_past_a_dirty_view: the clone moved level (counts %r)" % counts)
    finally:
        fx.close()


def t_sync_clone_holds_before_it_fetches():
    """A git fetch or commit in the tick's clone started git's automatic packing inside the tick's 1 GB unit: one tick
    took 13 min 24 s and swapped 7.1 GB (2026-11-27 12:47 AM PST). sync_clone writes the hold (gc.auto=0,
    maintenance.auto=false) into the clone before its seat_sync fetches (RIMMANDRAKE_UNHOOK_GIT_PACKING_FROM_TICK_TOOK_13_MIN)."""
    fx = Fixture("CloneSyncHoldFixture")
    seen = {}
    real = MD.seat_sync

    def spy(root):
        seen["at_fetch"] = (fx.git(root, "config", "--local", "gc.auto"), fx.git(root, "config", "--local",
                                                                                  "maintenance.auto"))
        return real(root)
    try:
        MD.seat_sync = spy
        got = MD.sync_clone(fx.root)
        print("     sync_clone -> %s" % got)
        ok(seen.get("at_fetch") == ("0", "false"),
           "sync_clone_holds_before_it_fetches: the clone holds gc.auto=0 and maintenance.auto=false when seat_sync "
           "fetches (read %r)" % (seen.get("at_fetch"),))
        ok((fx.git(fx.root, "config", "--local", "gc.auto"), fx.git(fx.root, "config", "--local", "maintenance.auto"))
           == ("0", "false"), "sync_clone_holds_before_it_fetches: the hold stays after sync_clone")
    finally:
        MD.seat_sync = real
        fx.close()


def t_sync_clone_checks_only_incoming_paths():
    """The sync's preview and carry read only paths the move can rewrite. A clean filter records actual reads of
    an unrelated dirty file; the original checks read it repeatedly despite discarding its answer afterwards."""
    import seat_sync as S
    import shlex
    from pathlib import Path

    fx = Fixture("CloneSyncIncomingFixture")
    try:
        # An ordinary Git pathspec for near also matches this unrelated sibling.
        near, far = "near[1].txt", "near1.txt"
        base = "one\ntwo\nthree\nfour\nfive\nsix\nseven\neight\nnine\n"
        _peer_writes(fx, near, base, "fixture: incoming base")
        _peer_writes(fx, far, base, "fixture: unrelated base")
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        # This filter is identity: its log measures reads without changing Git's answer.
        log = Path(fx.tmp, "filter.log")
        attrs = Path(fx.root, ".git", "info", "attributes")
        attrs.write_text(f"{far} filter=seen\n", encoding="utf-8")
        fx.git(fx.root, "config", "filter.seen.clean", "echo read >> " + shlex.quote(str(log)) + "; cat")
        _peer_writes(fx, near, base.replace("five", "upstream"), "fixture: incoming edit")
        fx.git(fx.root, "fetch", "-q", "origin", "main")
        Path(fx.root, near).write_text(base.replace("one", "ours"), encoding="utf-8")
        Path(fx.root, far).write_text("unrelated local edit\n", encoding="utf-8")
        g = S.Git(fx.root)
        log.write_text("", encoding="utf-8")
        plan = S.plan(g)
        # A fresh carry read must still notice a late edit to an incoming file.
        with Path(fx.root, near).open("a", encoding="utf-8") as fh:
            fh.write("late\n")
        items, stuck = S.dirty_merges(g, plan["head"], plan["up"], plan["keep"])
        reads = log.read_text(encoding="utf-8").splitlines()
        ok(not reads, "sync_clone_checks_only_incoming_paths: unrelated file reads = %d (must be 0)" % len(reads))
        park = Path(fx.tmp, "carry")
        park.mkdir()
        for item in items:
            S._carry(g, item, park)
        ok(not stuck and plan["merge"] == [near]
           and Path(fx.root, near).read_text(encoding="utf-8") == base.replace("one", "ours").replace("five", "upstream") + "late\n"
           and Path(fx.root, far).read_text(encoding="utf-8") == "unrelated local edit\n",
           "sync_clone_checks_only_incoming_paths: literal incoming path merges with late edits and unrelated bytes stay")
        # An index-only change must be seen even when the worktree goes back to HEAD's bytes.
        fx.git(fx.root, "--literal-pathspecs", "add", "--", near)
        Path(fx.root, near).write_text(base, encoding="utf-8")
        changing = {near, *["absent-%d" % n for n in range(1200)]}
        expected = (set(g.lines("diff", "--name-only", "-z", "HEAD"))
                    | set(g.lines("diff", "--cached", "--name-only", "-z", plan["head"]))) & changing
        calls, real_run = [], g.run

        def bounded(*a, **kw):
            calls.append(a)
            if len(a) > 600:
                raise OSError(7, "Argument list too long")
            return real_run(*a, **kw)

        with mock.patch.object(g, "run", bounded):
            ok(g.dirty_paths(plan["head"], []) == set() and not calls,
               "sync_clone_checks_only_incoming_paths: an empty incoming set runs no dirty scan")
            got = g.dirty_paths(plan["head"], changing)
        ok(got == expected == {near} and len(calls) == 6,
           "sync_clone_checks_only_incoming_paths: bounded literal batches retain index-only changes (%d calls)" % len(calls))
    finally:
        fx.close()


def _peer_writes(fx, rel, text, msg):
    fx.git(fx.peer, "pull", "-q", "--rebase", "origin", "main")
    full = os.path.join(fx.peer, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text)
    fx.git(fx.peer, "add", rel)
    fx.git(fx.peer, "commit", "-q", "-m", msg)
    ok(fx.git(fx.peer, "push", "-q", "origin", "HEAD:main") is not None, "fixture: %s is on origin" % msg)


def t_sync_clone_moves_past_a_deleted_file():
    """The 2026-12-02 ring (19.5 min > 15, 1:59 PM PST): src/RimMandrake/rimflow/selftest_gemini_worker_slots.py went
    missing from the tick's clone, and origin's next commit changed it, so every seat_sync refused ("really overlap
    upstream's change") and the clone sat 77 behind (4 local ledger commits ahead, so no ff-only pull could move it). A deletion holds no bytes: sync_clone puts HEAD's file back and
    moves the clone level. A real dirty EDIT that overlaps upstream keeps its bytes (seat_sync still refuses it)."""
    fx = Fixture("CloneSyncDeleteFixture")
    gone, edited = "src/gone_here.py", "src/edited_here.py"
    try:
        _peer_writes(fx, gone, "v1\n", "fixture: add the file that goes missing")
        _peer_writes(fx, edited, "v1\n", "fixture: add the file edited in the clone")
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        ML.grant(fx.root, fx.mod, "L2")
        mine = [e["id"] for e in ML.read(fx.root, fx.mod) if e.get("_shard") == "DISPATCH"][-1]
        fx.git(fx.root, "add", fx.rel)
        ok(fx.git(fx.root, "commit", "-q", "-m", "fixture: local ledger commit") is not None,
           "fixture: the tick has a local ledger commit")
        # The commit's bytes have landed, but under a different SHA, as seat_sync requires.
        fx.git(fx.peer, "fetch", "-q", fx.root, "HEAD")
        ok(fx.git(fx.peer, "cherry-pick", "-x", "FETCH_HEAD") is not None,
           "fixture: the peer replays the local ledger commit")
        os.remove(os.path.join(fx.root, gone))
        _peer_writes(fx, gone, "v2 from origin\n", "fixture: origin changes the missing file")
        pull = fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        ahead, behind = fx.git(fx.root, "rev-list", "--left-right", "--count", "HEAD...origin/main").split()
        ok(pull is None and int(ahead) > 0 and int(behind) > 0,
           "fixture: the diverged clone refuses git pull --ff-only (ahead %s, behind %s)" % (ahead, behind))
        got = MD.sync_clone(fx.root)
        print("     sync_clone -> %s" % got)
        fx.git(fx.root, "fetch", "-q", "origin", "main")
        counts = fx.git(fx.root, "rev-list", "--left-right", "--count", "HEAD...origin/main")
        ok(counts == "0\t0", "sync_clone_moves_past_a_deleted_file: the clone moved level (counts %r)" % counts)
        try:
            with open(os.path.join(fx.root, gone), encoding="utf-8") as fh:
                now = fh.read()
        except OSError as e:
            now = "missing: %s" % e
        ok(now == "v2 from origin\n", "sync_clone_moves_past_a_deleted_file: the file holds origin's bytes (%r)" % now)
        ok(any(e["id"] == mine for e in ML.read(fx.root, fx.mod)),
           "sync_clone_moves_past_a_deleted_file: the clone keeps the local ledger entry")
        ok(not fx.git(fx.root, "status", "--porcelain", "--", gone),
           "sync_clone_moves_past_a_deleted_file: the file is clean after")
        with open(os.path.join(fx.root, edited), "w", encoding="utf-8") as fh:
            fh.write("a peer's real edit\n")
        _peer_writes(fx, edited, "v2 from origin\n", "fixture: origin changes the edited file")
        got = MD.sync_clone(fx.root)
        print("     sync_clone (real edit) -> %s" % got)
        with open(os.path.join(fx.root, edited), encoding="utf-8") as fh:
            kept = fh.read()
        ok(kept == "a peer's real edit\n",
           "sync_clone_moves_past_a_deleted_file: a real dirty edit keeps its bytes (%r)" % kept)
    finally:
        fx.close()


def t_sync_clone_drops_a_stale_old_version():
    """The 2026-12-04 instance (RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN): at about 6:35 PM PST the
    tick's clone took older committed bytes of 19 files into its working tree, and every later sync carried them as
    if they were edits (merge3 of the old bytes onto each new origin commit), so the timers ran stale code: at 7:25 PM
    PST src/RimMandrake/rimflow/outside_review_lander.py held its 910d66d63d bytes and detached_helper.py its
    986c987a55 bytes, under a HEAD with both landed fixes. A file whose bytes are an older committed version of itself
    holds nothing of its own: sync_clone puts HEAD's bytes back, and the move gives it origin's. A dirty edit whose
    bytes no commit holds keeps them."""
    fx = Fixture("CloneSyncStaleFixture")
    real = ("src/RimMandrake/rimflow/outside_review_lander.py", "src/RimMandrake/rimflow/detached_helper.py")
    edit = "src/RimMandrake/rimflow/edited_in_place.py"
    lines = ["line %d\n" % i for i in range(20)]

    def text(**ch):
        return "".join(ch.get("l%d" % i, x) for i, x in enumerate(lines))
    try:
        for rel in real + (edit,):
            _peer_writes(fx, rel, text(), "fixture: add %s" % rel)
        for rel in real:
            _peer_writes(fx, rel, text(l2="the landed fix\n"), "fixture: the fix of %s lands" % rel)
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        for rel in real:        # the stale bytes: the version before the fix, every byte in git
            with open(os.path.join(fx.root, rel), "w", encoding="utf-8") as fh:
                fh.write(text())
        with open(os.path.join(fx.root, edit), "w", encoding="utf-8") as fh:
            fh.write(text(l3="an edit no commit holds\n"))
        for rel in real + (edit,):
            _peer_writes(fx, rel, text(l2="the landed fix\n", l15="a later origin change\n") if rel in real
                         else text(l15="a later origin change\n"), "fixture: origin moves %s on" % rel)
        got = MD.sync_clone(fx.root)
        print("     sync_clone (stale old versions) -> %s" % got)
        fx.git(fx.root, "fetch", "-q", "origin", "main")
        counts = fx.git(fx.root, "rev-list", "--left-right", "--count", "HEAD...origin/main")
        ok(counts == "0\t0", "sync_clone_drops_a_stale_old_version: the clone moved level (counts %r)" % counts)
        for rel in real:
            with open(os.path.join(fx.root, rel), encoding="utf-8") as fh:
                now = fh.read()
            ok(now == text(l2="the landed fix\n", l15="a later origin change\n"),
               "sync_clone_drops_a_stale_old_version: %s holds origin's bytes, the landed fix included" % rel)
            ok(not fx.git(fx.root, "status", "--porcelain", "--", rel),
               "sync_clone_drops_a_stale_old_version: %s is clean after" % rel)
        with open(os.path.join(fx.root, edit), encoding="utf-8") as fh:
            kept = fh.read()
        ok(kept == text(l3="an edit no commit holds\n", l15="a later origin change\n"),
           "sync_clone_drops_a_stale_old_version: an edit whose bytes no commit holds is kept (carried) (%r)" % kept[:80])
    finally:
        fx.close()


def t_restore_stale_reads_history_once_in_its_own_cgroup():
    """RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG, Archmagi 2026-12-05 1:07 AM PST: each tick ran one
    `git log -n 200 HEAD -- <path>` per dirty file (237 MB peak RSS each against the clone's 11 GB pack) and then a
    `rev-parse <commit>^:<path>` per commit of that history, all inside the tick's 1G cgroup, whose page cache kept the
    pack pages that the log read. restore_stale reads each dirty file's history with one git call through
    own_cgroup.run, so its git calls do not grow with the file's history, and still finds the old version."""
    import own_cgroup
    fx = Fixture("CloneSyncHistoryFixture")
    rel, rel2 = "src/RimMandrake/rimflow/long_history.py", "src/RimMandrake/rimflow/short_history.py"
    try:
        for i in range(12):
            _peer_writes(fx, rel, "version %d\n" % i, "fixture: %s v%d" % (rel, i))
        for i in range(3):
            _peer_writes(fx, rel2, "version %d\n" % i, "fixture: %s v%d" % (rel2, i))
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        calls, scoped_logs, direct_logs = [], [], []
        inside_scope = False
        real_run, real_scoped = subprocess.run, own_cgroup.run

        def counting(argv, *a, **k):
            if isinstance(argv, list) and argv[:1] == ["git"]:
                calls.append(argv)
                if not inside_scope and "log" in argv:
                    direct_logs.append(argv)
            return real_run(argv, *a, **k)

        def in_scope(argv, *a, **k):
            nonlocal inside_scope
            if argv[:1] == ["git"] and "log" in argv:
                scoped_logs.append(argv)
            inside_scope = True
            try:
                return real_scoped(argv, *a, **k)
            finally:
                inside_scope = False

        def git_calls(text_of):
            for r, t in text_of.items():
                with open(os.path.join(fx.root, r), "w", encoding="utf-8") as fh:
                    fh.write(t)
            calls.clear()
            scoped_logs.clear()
            direct_logs.clear()
            with mock.patch.object(subprocess, "run", counting), mock.patch.object(own_cgroup, "run", in_scope):
                got = MD.restore_stale(fx.root)
            fx.git(fx.root, "checkout", "--", rel, rel2)
            return got, len(calls)
        _, long_n = git_calls({rel: "bytes no commit holds\n"})
        _, short_n = git_calls({rel2: "bytes no commit holds\n"})
        ok(long_n == short_n, "restore_stale_reads_history_once: git calls do not grow with the history (12 versions: "
           "%d calls, 3 versions: %d)" % (long_n, short_n))
        got, _ = git_calls({rel: "version 4\n"})
        ok(got.ok and got.value == [rel], "restore_stale_reads_history_once: an older version is still found (%r)" % (got,))
        ok(len(scoped_logs) == 1 and "--raw" in scoped_logs[0] and not direct_logs,
           "restore_stale_reads_history_once: exactly one git log --raw runs through own_cgroup.run "
           "(scoped %r, direct %r)" % (scoped_logs, direct_logs))
    finally:
        fx.close()


def t_restore_stale_leaves_the_verified_overlay():
    """RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG, Archmagi 2026-12-05 1:45 AM PST: ~/rm/dispatch is a
    runner clone (verified_pointer.py, the owner's card of 2026-12-04 "Land first, pointer guards"): after each sync its
    code paths that the last-verified pointer holds older take the pointer's bytes. Each tick's restore_stale read those
    13 overlaid files as stale old versions, ran a history read for each, and put HEAD's unverified bytes back until
    the next sync laid the overlay again. A path that holds the overlay's bytes is the pointer's code, not a stale file:
    restore_stale leaves it."""
    import json as _json
    fx = Fixture("CloneSyncOverlayFixture")
    rel = "src/RimMandrake/rimflow/overlaid.py"
    try:
        _peer_writes(fx, rel, "verified\n", "fixture: %s verified" % rel)
        _peer_writes(fx, rel, "landed, not yet verified\n", "fixture: %s lands" % rel)
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        with open(os.path.join(fx.root, rel), "w", encoding="utf-8") as fh:
            fh.write("verified\n")          # the overlay: the pointer's bytes, an older committed version
        blob = fx.git(fx.root, "hash-object", "--", rel)
        head = fx.git(fx.root, "rev-parse", "HEAD:" + rel)
        gitdir = fx.git(fx.root, "rev-parse", "--absolute-git-dir")
        with open(os.path.join(gitdir, "rm-verified-overlay.json"), "w", encoding="utf-8") as fh:
            _json.dump({"pointer": "0" * 40, "head": "0" * 40, "at": "", "paths": {rel: {"p": blob, "h": head}}}, fh)
        got = MD.restore_stale(fx.root)
        with open(os.path.join(fx.root, rel), encoding="utf-8") as fh:
            now = fh.read()
        ok(got.ok and got.value == [], "restore_stale_leaves_the_verified_overlay: nothing is put back (%r)" % (got,))
        ok(now == "verified\n", "restore_stale_leaves_the_verified_overlay: the overlaid path keeps the pointer's bytes "
           "(%r)" % now)
    finally:
        fx.close()


def t_restore_stale_leaves_unrecorded_pointer_code():
    """Archmagi 2026-12-09 06:51-06:53 AM PST (OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW): when seat_sync moved HEAD
    past bf924e4eda under protected paths and then aborted on a displaced commit before overlay.apply() updated
    rm-verified-overlay.json, the 4 newly-protected files still held the verified pointer's bytes on disk but were
    absent from VP.laid_paths(). The next tick's restore_stale saw them as stale old versions and checked out
    unverified HEAD (bf924e4eda) bytes, which refused every sync for 60+ minutes.
    In a runner clone, restore_stale must leave any code/rules path whose bytes match the live or overlay pointer,
    even when rm-verified-overlay.json does not list it; genuinely older non-pointer code and non-code files are
    still restored; an unreadable pointer.json or rm-verified-overlay.json returns could_not_look."""
    import json as _json
    fx = Fixture("CloneSyncUnrecordedOverlayFixture")
    code_ptr = "src/RimMandrake/Utils/unrecorded_verified.py"
    overlay_code_ptr = "src/RimMandrake/Utils/unrecorded_overlay_ptr.py"
    rules_ptr = "src/RimMandrake/rimflow/list_dispatch.json"
    code_old = "src/RimMandrake/Utils/genuinely_stale.py"
    data_rel = "design/concepts/CloneSyncUnrecordedOverlayFixture/note.md"
    rm_root = os.path.join(fx.tmp, "rm_root")
    ptr_file = os.path.join(rm_root, "tip-check", "pointer.json")
    os.makedirs(os.path.dirname(ptr_file), exist_ok=True)
    saved_root = os.environ.get("PUBLISH_RM_ROOT")
    try:
        os.environ["PUBLISH_RM_ROOT"] = rm_root
        _peer_writes(fx, code_old, "very old\n", "fixture: old version of genuinely_stale.py")
        _peer_writes(fx, code_old, "overlay version\n", "fixture: overlay version of genuinely_stale.py")
        _peer_writes(fx, overlay_code_ptr, "overlay pointer v1\n", "fixture: overlay pointer version")
        fx.git(fx.peer, "pull", "-q", "--ff-only", "origin", "main")
        overlay_sha = fx.git(fx.peer, "rev-parse", "HEAD")
        _peer_writes(fx, code_ptr, "verified pointer v1\n", "fixture: pointer version of unrecorded_verified.py")
        _peer_writes(fx, overlay_code_ptr, "live pointer v2\n", "fixture: live pointer version of overlay file")
        _peer_writes(fx, rules_ptr, "{\"load_line\": 14}\n", "fixture: pointer version of held rules file")
        _peer_writes(fx, code_old, "pointer version\n", "fixture: pointer version of genuinely_stale.py")
        _peer_writes(fx, data_rel, "data v1\n", "fixture: pointer version of data file")
        fx.git(fx.peer, "pull", "-q", "--ff-only", "origin", "main")
        pointer_sha = fx.git(fx.peer, "rev-parse", "HEAD")
        with open(ptr_file, "w", encoding="utf-8") as fh:
            _json.dump({"sha": pointer_sha, "at": "2026-12-09T14:46:21+00:00", "why": "fixture"}, fh)
        _peer_writes(fx, code_ptr, "unverified head v2\n", "fixture: unverified change to unrecorded_verified.py")
        _peer_writes(fx, overlay_code_ptr, "unverified head v3\n", "fixture: unverified change to overlay file")
        _peer_writes(fx, rules_ptr, "{\"load_line\": 99}\n", "fixture: unverified change to held rules file")
        _peer_writes(fx, code_old, "unverified head v2\n", "fixture: unverified change to genuinely_stale.py")
        _peer_writes(fx, data_rel, "data v2\n", "fixture: newer data file")
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        fx.git(fx.root, "config", "rm.runsVerified", "true")
        gitdir = fx.git(fx.root, "rev-parse", "--absolute-git-dir")
        overlay_file = os.path.join(gitdir, "rm-verified-overlay.json")
        # Stale overlay record names overlay_sha and lists none of these paths (HEAD moved, overlay.apply() never ran):
        # - code_ptr holds the live verified pointer's bytes (must NOT be overwritten with unverified HEAD)
        # - overlay_code_ptr holds the overlay record's pointer bytes (must NOT be overwritten with unverified HEAD)
        # - rules_ptr is a held rules file holding the live pointer's bytes (must NOT be overwritten with unverified HEAD)
        # - code_old holds a genuinely older non-pointer version (MUST still be restored to HEAD)
        # - data_rel is a non-code file holding an older version (MUST still be restored to HEAD)
        with open(overlay_file, "w", encoding="utf-8") as fh:
            _json.dump({"pointer": overlay_sha, "head": overlay_sha, "at": "", "paths": {}}, fh)
        with open(os.path.join(fx.root, code_ptr), "w", encoding="utf-8") as fh:
            fh.write("verified pointer v1\n")
        with open(os.path.join(fx.root, overlay_code_ptr), "w", encoding="utf-8") as fh:
            fh.write("overlay pointer v1\n")
        with open(os.path.join(fx.root, rules_ptr), "w", encoding="utf-8") as fh:
            fh.write("{\"load_line\": 14}\n")
        with open(os.path.join(fx.root, code_old), "w", encoding="utf-8") as fh:
            fh.write("very old\n")
        with open(os.path.join(fx.root, data_rel), "w", encoding="utf-8") as fh:
            fh.write("data v1\n")
        got = MD.restore_stale(fx.root)
        with open(os.path.join(fx.root, code_ptr), encoding="utf-8") as fh:
            ptr_now = fh.read()
        with open(os.path.join(fx.root, overlay_code_ptr), encoding="utf-8") as fh:
            overlay_now = fh.read()
        with open(os.path.join(fx.root, rules_ptr), encoding="utf-8") as fh:
            rules_now = fh.read()
        with open(os.path.join(fx.root, code_old), encoding="utf-8") as fh:
            old_now = fh.read()
        with open(os.path.join(fx.root, data_rel), encoding="utf-8") as fh:
            data_now = fh.read()
        ok(got.ok and code_ptr not in got.value,
           "restore_stale_leaves_unrecorded_pointer_code: unrecorded pointer code is not put back (%r)" % (got,))
        ok(ptr_now == "verified pointer v1\n",
           "restore_stale_leaves_unrecorded_pointer_code: unrecorded pointer code keeps verified bytes (%r)" % ptr_now)
        ok(got.ok and overlay_code_ptr not in got.value and overlay_now == "overlay pointer v1\n",
           "restore_stale_leaves_unrecorded_pointer_code: unrecorded overlay-pointer code keeps overlay pointer bytes "
           "(%r, %r)" % (got, overlay_now))
        ok(got.ok and rules_ptr not in got.value and rules_now == "{\"load_line\": 14}\n",
           "restore_stale_leaves_unrecorded_pointer_code: unrecorded held rules file keeps verified bytes (%r, %r)"
           % (got, rules_now))
        ok(got.ok and code_old in got.value and old_now == "unverified head v2\n",
           "restore_stale_leaves_unrecorded_pointer_code: genuinely stale non-pointer code is still restored (%r, %r)"
           % (got, old_now))
        ok(got.ok and data_rel in got.value and data_now == "data v2\n",
           "restore_stale_leaves_unrecorded_pointer_code: non-code file holding older bytes is still restored (%r, %r)"
           % (got, data_now))
        # Unreadable pointer.json in a runner clone returns could_not_look instead of silently overwriting code.
        with open(ptr_file, "w", encoding="utf-8") as fh:
            fh.write("{corrupt json\n")
        blind = MD.restore_stale(fx.root)
        with open(os.path.join(fx.root, code_ptr), encoding="utf-8") as fh:
            ptr_after_blind = fh.read()
        ok(not blind.ok and getattr(blind, "kind", None) == "could_not_look" and ptr_after_blind == "verified pointer v1\n",
           "restore_stale_leaves_unrecorded_pointer_code: unreadable pointer.json returns could_not_look and leaves "
           "verified code untouched (%r, %r)" % (blind, ptr_after_blind))
        # Unreadable rm-verified-overlay.json in a runner clone also returns could_not_look and leaves code untouched.
        with open(ptr_file, "w", encoding="utf-8") as fh:
            _json.dump({"sha": pointer_sha, "at": "2026-12-09T14:46:21+00:00", "why": "fixture"}, fh)
        with open(overlay_file, "w", encoding="utf-8") as fh:
            fh.write("{corrupt overlay\n")
        blind_ov = MD.restore_stale(fx.root)
        with open(os.path.join(fx.root, code_ptr), encoding="utf-8") as fh:
            ptr_after_ov = fh.read()
        ok(not blind_ov.ok and getattr(blind_ov, "kind", None) == "could_not_look" and ptr_after_ov == "verified pointer v1\n",
           "restore_stale_leaves_unrecorded_pointer_code: unreadable rm-verified-overlay.json returns could_not_look "
           "and leaves verified code untouched (%r, %r)" % (blind_ov, ptr_after_ov))
    finally:
        if saved_root is None:
            os.environ.pop("PUBLISH_RM_ROOT", None)
        else:
            os.environ["PUBLISH_RM_ROOT"] = saved_root
        fx.close()


def t_restore_deleted_leaves_the_verified_overlay():
    """OPS_STEVE_RUNNER_SYNC_RESTORE_AAED: when a runner clone overlays a newly-added unverified code or held rules file
    as absent (either recorded in rm-verified-overlay.json or absent at the verified pointer after an interrupted sync)
    and origin/main later edits that file, restore_deleted must leave it absent rather than checking out unverified HEAD
    bytes. A deleted file that exists at the pointer, or a deleted non-code file, is still restored; an unreadable
    pointer.json or rm-verified-overlay.json returns could_not_look and leaves the file untouched."""
    import json as _json
    fx = Fixture("CloneSyncDeletedOverlayFixture")
    recorded_added = "src/RimMandrake/rimflow/overlay_added_recorded.py"
    unrecorded_added = "src/RimMandrake/rimflow/overlay_added_unrecorded.py"
    rules_added = "src/RimMandrake/rimflow/list_dispatch.json"
    verified_deleted = "src/RimMandrake/rimflow/verified_code_deleted.py"
    data_deleted = "design/concepts/CloneSyncDeletedOverlayFixture/deleted_note.md"
    rm_root = os.path.join(fx.tmp, "rm_root")
    ptr_file = os.path.join(rm_root, "tip-check", "pointer.json")
    os.makedirs(os.path.dirname(ptr_file), exist_ok=True)
    saved_root = os.environ.get("PUBLISH_RM_ROOT")
    try:
        os.environ["PUBLISH_RM_ROOT"] = rm_root
        _peer_writes(fx, verified_deleted, "verified v1\n", "fixture: verified code at pointer")
        _peer_writes(fx, data_deleted, "data v1\n", "fixture: data at pointer")
        fx.git(fx.peer, "pull", "-q", "--ff-only", "origin", "main")
        overlay_sha = fx.git(fx.peer, "rev-parse", "HEAD")
        # recorded_added exists at the live pointer_sha, so only the overlay record (laid_paths / overlay_sha) hides it.
        _peer_writes(fx, recorded_added, "added v1\n", "fixture: add recorded unverified code")
        fx.git(fx.peer, "pull", "-q", "--ff-only", "origin", "main")
        pointer_sha = fx.git(fx.peer, "rev-parse", "HEAD")
        with open(ptr_file, "w", encoding="utf-8") as fh:
            _json.dump({"sha": pointer_sha, "at": "2026-12-09T23:19:56+00:00", "why": "fixture"}, fh)
        _peer_writes(fx, unrecorded_added, "added unrecorded v1\n", "fixture: add unrecorded unverified code")
        _peer_writes(fx, rules_added, "{\"load_line\": 14}\n", "fixture: add unverified held rules file")
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        fx.git(fx.root, "config", "rm.runsVerified", "true")
        head_sha = fx.git(fx.root, "rev-parse", "HEAD")
        rec_blob = fx.git(fx.root, "rev-parse", "HEAD:" + recorded_added)
        gitdir = fx.git(fx.root, "rev-parse", "--absolute-git-dir")
        overlay_file = os.path.join(gitdir, "rm-verified-overlay.json")
        with open(overlay_file, "w", encoding="utf-8") as fh:
            _json.dump({
                "pointer": overlay_sha,
                "head": head_sha,
                "at": "",
                "paths": {recorded_added: {"p": None, "h": rec_blob, "mode": None}},
            }, fh)
        # Simulate overlaid-absent code/rules files missing on disk, plus a genuinely deleted verified code and data file.
        for rel in (recorded_added, unrecorded_added, rules_added, verified_deleted, data_deleted):
            os.remove(os.path.join(fx.root, rel))
        # Origin edits all five so restore_deleted considers all five.
        _peer_writes(fx, recorded_added, "added v2\n", "fixture: origin edits recorded unverified code")
        _peer_writes(fx, unrecorded_added, "added unrecorded v2\n", "fixture: origin edits unrecorded unverified code")
        _peer_writes(fx, rules_added, "{\"load_line\": 99}\n", "fixture: origin edits unverified held rules file")
        _peer_writes(fx, verified_deleted, "verified v2\n", "fixture: origin edits verified code")
        _peer_writes(fx, data_deleted, "data v2\n", "fixture: origin edits data")
        fx.git(fx.root, "fetch", "-q", "origin")

        got = MD.restore_deleted(fx.root)
        ok(got.ok and recorded_added not in got.value and not os.path.lexists(os.path.join(fx.root, recorded_added)),
           "restore_deleted_leaves_the_verified_overlay: recorded absent overlay path stays absent (%r)" % (got,))
        ok(got.ok and unrecorded_added not in got.value and not os.path.lexists(os.path.join(fx.root, unrecorded_added)),
           "restore_deleted_leaves_the_verified_overlay: unrecorded pointer-absent code stays absent (%r)" % (got,))
        ok(got.ok and rules_added not in got.value and not os.path.lexists(os.path.join(fx.root, rules_added)),
           "restore_deleted_leaves_the_verified_overlay: unrecorded pointer-absent held rules file stays absent (%r)"
           % (got,))
        ok(got.ok and verified_deleted in got.value and os.path.isfile(os.path.join(fx.root, verified_deleted)),
           "restore_deleted_leaves_the_verified_overlay: deleted file present at pointer is still restored (%r)" % (got,))
        ok(got.ok and data_deleted in got.value and os.path.isfile(os.path.join(fx.root, data_deleted)),
           "restore_deleted_leaves_the_verified_overlay: deleted non-code file is still restored (%r)" % (got,))

        # Unreadable pointer.json returns could_not_look and leaves absent code/rules untouched.
        with open(ptr_file, "w", encoding="utf-8") as fh:
            fh.write("{corrupt\n")
        blind = MD.restore_deleted(fx.root)
        ok(not blind.ok and getattr(blind, "kind", None) == "could_not_look"
           and not os.path.lexists(os.path.join(fx.root, recorded_added))
           and not os.path.lexists(os.path.join(fx.root, unrecorded_added))
           and not os.path.lexists(os.path.join(fx.root, rules_added)),
           "restore_deleted_leaves_the_verified_overlay: unreadable pointer.json returns could_not_look (%r)" % (blind,))

        # Unreadable rm-verified-overlay.json also returns could_not_look and leaves absent code/rules untouched.
        with open(ptr_file, "w", encoding="utf-8") as fh:
            _json.dump({"sha": pointer_sha, "at": "2026-12-09T23:19:56+00:00", "why": "fixture"}, fh)
        with open(overlay_file, "w", encoding="utf-8") as fh:
            fh.write("{corrupt overlay\n")
        blind_ov = MD.restore_deleted(fx.root)
        ok(not blind_ov.ok and getattr(blind_ov, "kind", None) == "could_not_look"
           and not os.path.lexists(os.path.join(fx.root, recorded_added))
           and not os.path.lexists(os.path.join(fx.root, unrecorded_added))
           and not os.path.lexists(os.path.join(fx.root, rules_added)),
           "restore_deleted_leaves_the_verified_overlay: unreadable rm-verified-overlay.json returns could_not_look "
           "(%r)" % (blind_ov,))
    finally:
        if saved_root is None:
            os.environ.pop("PUBLISH_RM_ROOT", None)
        else:
            os.environ["PUBLISH_RM_ROOT"] = saved_root
        fx.close()


def t_restore_deleted_names_a_git_fault():
    """restore_deleted tells 'nothing missing' (probe_result value([])) from a git failure (could_not_look), and
    sync_clone names that failure in its reading when seat_sync refused."""
    fx = Fixture("CloneSyncRestoreFaultFixture")
    gone = "src/gone_locked.py"
    try:
        clean = MD.restore_deleted(fx.root)
        ok(getattr(clean, "ok", None) is True and list(clean) == [],
           "restore_deleted_names_a_git_fault: nothing missing is a looked empty list (%r)" % (clean,))
        not_repo = os.path.join(fx.tmp, "not_a_repo")
        os.makedirs(not_repo, exist_ok=True)
        blind = MD.restore_deleted(not_repo)
        ok(getattr(blind, "ok", None) is False and getattr(blind, "kind", None) == "could_not_look",
           "restore_deleted_names_a_git_fault: a git failure returns could_not_look, never [] (%r)" % (blind,))
        _peer_writes(fx, gone, "v1\n", "fixture: add file that goes missing under a lock")
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        os.remove(os.path.join(fx.root, gone))
        _peer_writes(fx, gone, "v2\n", "fixture: origin changes the missing file")
        real_sync = MD.seat_sync
        lock_path = os.path.join(fx.root, ".git", "index.lock")

        def refuse_then_lock(root):
            res = real_sync(root)
            with open(lock_path, "w", encoding="utf-8") as fh:
                fh.write("held\n")
            return res

        try:
            MD.seat_sync = refuse_then_lock
            got = MD.sync_clone(fx.root)
        finally:
            MD.seat_sync = real_sync
            if os.path.exists(lock_path):
                os.remove(lock_path)
        print("     sync_clone (locked restore) -> %s" % got)
        ok("restore_deleted: COULD NOT LOOK:" in got,
           "restore_deleted_names_a_git_fault: sync_clone names the git failure instead of reading it as [] (%r)" % got)
    finally:
        fx.close()


def t_stale_clone_names_sync_cause():
    """RIMMANDRAKE_FIX_POINTER_OVERLAY_NEW_FILE_STALLS_DISPATCH_CLONE: when a tick holds launches on stale_clone,
    its Needs Conductor / journal stale_clone line and mod row why name the sync refusal (for example an overlay
    import mismatch) as the cause; when clone_sync is absent, no empty cause clause is printed."""
    clone = {"measured": True, "behind": 5, "ahead": 0, "behind_min": 36.0, "level_pac": "2:50 PM"}
    mismatch = (
        "sync: REFUSED: overlay files do not import together (1 mismatch(es)): "
        "src/RimMandrake/rimflow/fresh_read_gemini.py -> src/RimMandrake/rimflow/fresh_read_beside.py: "
        "cannot import name 'finish_repair'"
    )
    fn = getattr(MD, "stale_clone_line", None)
    ok(callable(fn), "stale_clone_names_sync_cause: maturation_dispatch.stale_clone_line exists")
    if callable(fn):
        line = fn(clone, mismatch)
        ok(line.startswith("stale_clone:") and "overlay files do not import together" in line
           and "fresh_read_gemini.py" in line and "fresh_read_beside.py" in line,
           "stale_clone_names_sync_cause: stale_clone_line names the import mismatch (%s)" % line)
        plain = fn(clone, None)
        ok(plain.startswith("stale_clone:") and "cause:" not in plain,
           "stale_clone_names_sync_cause: no cause clause when clone_sync is absent (%s)" % plain)


    import json

    # Importing the shared fixture loads selftest_maturation_dispatch, which stubs pilot_ledger.
    with mock.patch.object(MD, "pilot_ledger"), mock.patch.dict(os.environ):
        import selftest_tick_names_steve_games as T

    env_was = {k: os.environ.get(k) for k in T.ENV_KEYS}
    rec_was = MD.DH.read_record
    try:
        T.setup()
        T.set_blocks(T.W["root"], "Pyrelands", [])
        cfg = T.W["two"]
        now = T.SM.INGAME_CLOCK
        os.makedirs(T.W["sd"], exist_ok=True)
        with open(os.path.join(T.W["sd"], "state.json"), "w", encoding="utf-8") as fh:
            json.dump({"clone": {"behind_since": now - 36 * 60}}, fh)
        launch = mock.Mock(side_effect=AssertionError("a stale clone must hold the visit"))
        fx = dict(T.W["fx"], facts=lambda: T.facts_for(cfg), clone=lambda: (5, 0),
                  clone_head=lambda: None, sync_clone=lambda: mismatch, router_binds=False, launch=launch)
        rd = MD.tick(T.W["root"], cfg, True, fx=fx, now=now, page=False)
        row = rd["mods"]["Pyrelands"]
        ok(row["decision"] == "stale_clone" and mismatch in row["why"] and not launch.called,
           "stale_clone_names_sync_cause: the held mod's why names the sync refusal (%s)" % row["why"])
        ok(any(line.startswith("stale_clone:") and mismatch in line for line in rd["needs_conductor"]),
           "stale_clone_names_sync_cause: the tick's Needs Conductor line names the sync refusal")
    finally:
        T.restore(env_was, rec_was)


def t_sync_clone_survives_reset_lock_and_fetch_race():
    """OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW (Archmagi 2026-12-09 23:11:53 PST and 23:43:33 PST):
    Under verified_pointer protected paths, a failed reset --mixed after read-tree -m -u base target must roll back
    read-tree's index/worktree changes (and retry transient .git/index.lock contention) instead of leaving target blobs
    staged under an unmoved HEAD where every next sync_clone wedges on 'really overlap upstream's change'. Concurrent
    fetch ref-update races ('incorrect old value provided') also retry cleanly."""
    import json as _json
    utils_dir = os.path.join(os.path.dirname(HERE), "Utils")
    if utils_dir not in sys.path:
        sys.path.insert(0, utils_dir)
    import seat_sync as SS

    fx = Fixture("CloneSyncResetLockFixture")
    code_rel = "src/RimMandrake/rimflow/protected_guard_mod.py"
    shard_rel = "infrastructure/state/ledger/events/OWNER.jsonl"
    ctrl_rel = "infrastructure/state/control/snapshot.json"
    add_rel = "design/specs/reset_rollback_probe.md"
    rm_root = os.path.join(fx.tmp, "rm_root")
    ptr_file = os.path.join(rm_root, "tip-check", "pointer.json")
    os.makedirs(os.path.dirname(ptr_file), exist_ok=True)
    saved_root = os.environ.get("PUBLISH_RM_ROOT")
    saved_step = getattr(SS, "LOCK_RETRY_STEP_S", None)
    try:
        os.environ["PUBLISH_RM_ROOT"] = rm_root
        _peer_writes(fx, code_rel, "verified v1\n", "fixture: add protected code")
        _peer_writes(fx, shard_rel, '{"e":1}\n', "fixture: add OWNER shard")
        _peer_writes(fx, ctrl_rel, '{"rev":1}\n', "fixture: add snapshot")
        fx.git(fx.peer, "pull", "-q", "--ff-only", "origin", "main")
        ptr_sha = fx.git(fx.peer, "rev-parse", "HEAD")
        with open(ptr_file, "w", encoding="utf-8") as fh:
            _json.dump({"sha": ptr_sha, "at": "2026-12-10T07:00:00+00:00", "why": "fixture"}, fh)
        fx.git(fx.root, "pull", "-q", "--ff-only", "origin", "main")
        fx.git(fx.root, "config", "rm.runsVerified", "true")

        # Advance origin: protected code + union shard + modified control file + added spec file.
        _peer_writes(fx, code_rel, "unverified v2\n", "fixture: unverified code change")
        _peer_writes(fx, shard_rel, '{"e":1}\n{"e":2}\n', "fixture: shard append 2")
        _peer_writes(fx, ctrl_rel, '{"rev":2}\n', "fixture: snapshot rev 2")
        _peer_writes(fx, add_rel, "# added spec\n", "fixture: add spec")

        head_before = fx.git(fx.root, "rev-parse", "HEAD")
        real_run = SS.Git.run

        def fail_mixed(self, *a, **kw):
            if len(a) >= 3 and a[0] == "reset" and "--mixed" in a:
                raise SS.Refused("git reset -q --mixed failed: fatal: simulated ref failure")
            return real_run(self, *a, **kw)

        SS.Git.run = fail_mixed
        try:
            rc_fail = SS.main(["--repo", fx.root])
        finally:
            SS.Git.run = real_run

        staged = [p for p in (fx.git(fx.root, "diff", "--cached", "--name-only", "HEAD") or "").splitlines() if p]
        ctrl_after_rb = open(os.path.join(fx.root, ctrl_rel), encoding="utf-8").read()
        ok(rc_fail == 1 and fx.git(fx.root, "rev-parse", "HEAD") == head_before,
           "sync_clone_survives_reset_lock_and_fetch_race: simulated reset --mixed refusal leaves HEAD unmoved")
        ok(not staged and not os.path.exists(os.path.join(fx.root, add_rel)) and ctrl_after_rb == '{"rev":1}\n',
           "sync_clone_survives_reset_lock_and_fetch_race: rollback leaves no staged files, stray added file, or "
           "unreverted modified file (staged=%r, added_exists=%s, ctrl=%r)"
           % (staged, os.path.exists(os.path.join(fx.root, add_rel)), ctrl_after_rb))

        # Origin advances again on shard + control file, then transient fetch races (with publish-fetch.lock held)
        # and index.lock contention on update-index, read-tree -m -u, and reset --mixed happen during sync.
        _peer_writes(fx, shard_rel, '{"e":1}\n{"e":2}\n{"e":3}\n', "fixture: shard append 3")
        _peer_writes(fx, ctrl_rel, '{"rev":3}\n', "fixture: snapshot rev 3")

        import fcntl as _fcntl
        gitdir = fx.git(fx.root, "rev-parse", "--absolute-git-dir")
        fetch_lock_path = os.path.join(gitdir, "publish-fetch.lock")
        fetch_lock_held = [False]
        fetch_races, update_races, readtree_races, mixed_races = [0], [0], [0], [0]

        def flaky(self, *a, **kw):
            if a and a[0] == "fetch":
                if os.path.exists(fetch_lock_path):
                    fd = os.open(fetch_lock_path, os.O_RDWR)
                    try:
                        try:
                            _fcntl.flock(fd, _fcntl.LOCK_EX | _fcntl.LOCK_NB)
                        except BlockingIOError:
                            fetch_lock_held[0] = True
                        else:
                            _fcntl.flock(fd, _fcntl.LOCK_UN)
                    finally:
                        os.close(fd)
                if fetch_races[0] == 0:
                    fetch_races[0] += 1
                    raise SS.Refused(
                        "git fetch -q origin failed: error: fetching ref refs/remotes/origin/main failed: "
                        "incorrect old value provided"
                    )
                if fetch_races[0] == 1:
                    fetch_races[0] += 1
                    raise SS.Refused(
                        "git fetch -q origin failed: error: cannot lock ref 'refs/remotes/origin/main': "
                        "is at %s but expected %s" % (ptr_sha, head_before)
                    )
            if a and a[0] == "update-index" and update_races[0] < 1:
                update_races[0] += 1
                raise SS.Refused(
                    "git update-index -z --index-info failed: fatal: Unable to create '%s/.git/index.lock': "
                    "File exists." % fx.root
                )
            if len(a) >= 3 and a[0] == "read-tree" and "-m" in a and "-u" in a and readtree_races[0] < 1:
                readtree_races[0] += 1
                raise SS.Refused(
                    "git read-tree -m -u failed: fatal: Unable to create '%s/.git/index.lock': File exists." % fx.root
                )
            if len(a) >= 3 and a[0] == "reset" and "--mixed" in a and mixed_races[0] < 1:
                mixed_races[0] += 1
                raise SS.Refused(
                    "git reset -q --mixed failed: fatal: Unable to create '%s/.git/index.lock': File exists." % fx.root
                )
            return real_run(self, *a, **kw)

        SS.Git.run = flaky
        if saved_step is not None:
            SS.LOCK_RETRY_STEP_S = 0.001
        try:
            rc_ok = SS.main(["--repo", fx.root])
        finally:
            SS.Git.run = real_run
            if saved_step is not None:
                SS.LOCK_RETRY_STEP_S = saved_step

        counts = fx.git(fx.root, "rev-list", "--left-right", "--count", "HEAD...origin/main")
        ok(rc_ok == 0 and counts == "0\t0" and fetch_lock_held[0]
           and fetch_races[0] == 2 and update_races[0] == 1 and readtree_races[0] == 1 and mixed_races[0] == 1,
           "sync_clone_survives_reset_lock_and_fetch_race: clone moves level through publish-fetch.lock + transient "
           "fetch/index.lock races (rc=%d, counts=%r, fetch_lock_held=%s, fetch=%d, update=%d, readtree=%d, mixed=%d)"
           % (rc_ok, counts, fetch_lock_held[0], fetch_races[0], update_races[0], readtree_races[0], mixed_races[0]))
        ok(open(os.path.join(fx.root, code_rel), encoding="utf-8").read() == "verified v1\n",
           "sync_clone_survives_reset_lock_and_fetch_race: protected code keeps verified pointer bytes")
    finally:
        if saved_root is None:
            os.environ.pop("PUBLISH_RM_ROOT", None)
        else:
            os.environ["PUBLISH_RM_ROOT"] = saved_root
        fx.close()


def t_clock_restarts_when_the_clone_pulls_beside_a_local_commit():
    """OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW (Archmagi 2026-12-10 12:17-12:42 PM PST): the tick's clone pulled new
    origin/main 25 times, never more than 124 s apart, while a ledger commit of its own waited for its push each time a
    tick looked. The clock counted "ahead" as never moved, read 17.8 min behind, and stale_clone held every launch.
    The clock restarts when the clone's origin base moves; local commits alone never restart it."""
    fx = Fixture("CloneSyncPulledFixture")
    try:
        st, t0 = {}, 1_800_000_000

        def peer_lands(n):
            fx.git(fx.peer, "commit", "-q", "--allow-empty", "-m", "fixture: peer %d" % n)
            ok(fx.git(fx.peer, "push", "-q", "origin", "HEAD:main") is not None, "fixture: peer %d is on origin" % n)

        def read(now):
            return MD.clone_reading(st, now, MD.clone_counts(fx.root), head=MD._head_sha(MD.clone_head(fx.root)))

        fx.git(fx.root, "commit", "-q", "--allow-empty", "-m", "ledger: fixture note not yet pushed")
        peer_lands(0)
        got = read(t0)
        ok((got["behind"], got["ahead"]) == (1, 1), "fixture: the instrument sees 1 behind, 1 ahead (%s)" % got)
        worst = 0.0
        for n in range(1, 5):
            ok(fx.git(fx.root, "pull", "-q", "--rebase", "origin", "main") is not None, "fixture: pull %d" % n)
            peer_lands(n)
            got = read(t0 + 400 * n)
            worst = max(worst, got["behind_min"])
        ok(got["ahead"] == 1 and worst == 0.0,
           "a clone that pulls between ticks is not stale, whatever it holds unpushed (worst %s min)" % worst)
        for n in range(5, 8):
            fx.git(fx.root, "commit", "-q", "--allow-empty", "-m", "ledger: fixture note %d" % n)
            got = read(t0 + 1600 + 400 * (n - 4))
        ok(got["behind_min"] == 20.0,
           "a clone that pulls nothing keeps counting, though its own commits move HEAD (%s min)" % got["behind_min"])
    finally:
        fx.close()


def main(argv):
    global MD
    if "--at" in argv:
        rev = argv[argv.index("--at") + 1]
        MD = replay_at(rev)
        print("     maturation_dispatch.py replayed at %s" % rev)
    saved = {k: os.environ.pop(k, None) for k in ("RM_STAGE_LAND", "LAND_SYNC", "RM_MODLEDGER_WRITER")}
    try:
        t_land_ledger_lands_beside_a_peer_append()
        t_sync_clone_lands_unlanded_lines_and_moves()
        t_sync_clone_moves_past_a_dirty_view()
        t_sync_clone_holds_before_it_fetches()
        t_sync_clone_checks_only_incoming_paths()
        t_sync_clone_moves_past_a_deleted_file()
        t_sync_clone_drops_a_stale_old_version()
        t_restore_stale_reads_history_once_in_its_own_cgroup()
        t_restore_stale_leaves_the_verified_overlay()
        t_restore_stale_leaves_unrecorded_pointer_code()
        t_restore_deleted_leaves_the_verified_overlay()
        t_restore_deleted_names_a_git_fault()
        t_stale_clone_names_sync_cause()
        t_sync_clone_survives_reset_lock_and_fetch_race()
        t_clock_restarts_when_the_clone_pulls_beside_a_local_commit()
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
