#!/usr/bin/env python3
"""Selftest of scratch_clone.py dedupe: a borrower drops the objects its alternates already hold, and loses none it
needs. Page: design/specs/2026-11-22-clone-pool-disk-floor/boundary.md (promise borrowers-keep-no-copy-of-the-store).
A throwaway seed, store and borrowers under ~/.cache; every path env-overridden, so the real store is never touched.

    python3 selftest_scratch_dedupe.py      exit 0 green, 1 a red
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
BASE = Path(tempfile.mkdtemp(prefix="dedupe-", dir=os.path.expanduser("~/.cache")))
os.environ.update({
    "RM_OBJSTORE": str(BASE / "store.git"), "RM_OBJSTORE_SEED": str(BASE / "mirror.git"),
    "RM_OBJSTORE_STATE": str(BASE / "state"), "RM_OBJSTORE_SCAN": str(BASE / "seats" / "*"),
    "RM_POOL_ROOT": str(BASE / "pool"), "RM_SCRATCH_ROOT": str(BASE / "scratch"), "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
})
import scratch_clone as sc  # noqa: E402

FAILS = []


def check(ok, what):
    print("%s %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def g(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout.strip()


def objects_mb(repo):
    o = sc.objects_dir(Path(repo))
    return sum(f.stat().st_blocks * 512 for f in o.rglob("*") if f.is_file()) / 1e6


def full_copy_borrowing(src, dest, alt):
    """A clone that holds every object itself (as a seat clone that fetched while the store was stale does), then
    borrows from `alt`. Its own commit on top, which no other store holds. -> that commit's sha."""
    g("clone", "-q", "--no-local", "--no-hardlinks", str(src), str(dest))
    (dest / ".git" / "objects" / "info" / "alternates").write_text(str(alt) + "\n")
    (dest / "mine.txt").write_text(os.urandom(200000).hex())
    g("-C", str(dest), "add", "mine.txt")
    g("-C", str(dest), "commit", "-q", "-m", "mine, on no remote")
    return g("-C", str(dest), "rev-parse", "HEAD")


def t_borrowers_keep_no_copy_of_the_store():
    limit, sc.DEDUPE_GROWTH_MB = sc.DEDUPE_GROWTH_MB, 0       # each borrower is due: these clones hold a few MB
    try:
        _borrowers_keep_no_copy_of_the_store()
    finally:
        sc.DEDUPE_GROWTH_MB = limit


def _borrowers_keep_no_copy_of_the_store():
    work = BASE / "work"
    g("init", "-q", "-b", "main", str(work))
    for i in range(3):
        (work / ("f%d.bin" % i)).write_text(os.urandom(400000).hex())      # 2.4 MB the store will hold
        g("-C", str(work), "add", "-A")
        g("-C", str(work), "commit", "-q", "-m", "c%d" % i)
    g("init", "-q", "--bare", str(BASE / "mirror.git"))
    g("-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
    sc.init()
    store_objects = sc.store_path() / "objects"
    (BASE / "seats").mkdir()
    (BASE / "pool").mkdir()
    seat = BASE / "seats" / "runner"
    mine = full_copy_borrowing(work, seat, store_objects)
    # Kept check trees can borrow packed objects that no ref of the seat reaches.
    orphan = subprocess.run(["git", "-C", str(seat), "hash-object", "-w", "--stdin"],
                            input="only the seat holds this blob", capture_output=True, text=True,
                            check=True).stdout.strip()
    subprocess.run(["git", "-C", str(seat), "pack-objects", "-q", ".git/objects/pack/pack"],
                   input=orphan + "\n", capture_output=True, text=True, check=True)
    g("-C", str(seat), "prune-packed")
    assert not (sc.objects_dir(seat) / orphan[:2] / orphan[2:]).exists(), orphan
    g("-C", str(seat), "cat-file", "-e", orphan)
    pooled = BASE / "pool" / "SOME_ITEM.det"
    pmine = full_copy_borrowing(work, pooled, store_objects)
    mid = BASE / "seats" / "mid.git"                                   # the mirror's shape: bare, borrows the store
    g("clone", "-q", "--bare", "--shared", str(sc.store_path()), str(mid))
    chained = BASE / "seats" / "bench"
    cmine = full_copy_borrowing(work, chained, mid / "objects")
    alone = BASE / "seats" / "alone"
    g("clone", "-q", "--no-local", str(work), str(alone))             # borrows nothing: not the store's to judge
    before = {p: objects_mb(p) for p in (seat, pooled, chained, alone)}

    rec = sc.dedupe()
    after = {p: objects_mb(p) for p in (seat, pooled, chained, alone)}
    done = {d["repo"] for d in rec["done"]}
    check(subprocess.run(["git", "-C", str(seat), "cat-file", "-e", orphan]).returncode == 0,
          "borrowers-keep-no-copy-of-the-store: dedupe keeps a packed unreachable object that only the seat holds")
    check(str(seat) in done and str(pooled) in done and str(chained) in done
          and all(after[p] < before[p] / 4 for p in (seat, pooled, chained)),
          "borrowers-keep-no-copy-of-the-store: a seat clone, a pool clone and a clone that borrows the store through "
          "another repo drop the objects the store holds (MB before %s, after %s)"
          % ({p.name: round(before[p], 1) for p in before}, {p.name: round(after[p], 1) for p in after}))
    store_ids = sc._object_ids(sc.store_path())
    for repo in (seat, pooled, chained):
        objects = sc.objects_dir(repo)
        object_format = g("-C", str(repo), "rev-parse", "--show-object-format")
        packed = set()
        for index in (objects / "pack").glob("*.idx"):
            with index.open("rb") as contents:
                entries = subprocess.check_output(["git", "show-index", f"--object-format={object_format}"],
                                                  stdin=contents)
            packed.update(line.split()[1] for line in entries.splitlines())
        loose = {oid for oid in store_ids if (objects / oid[:2].decode() / oid[2:].decode()).is_file()}
        duplicates = (packed & store_ids) | loose
        check(not duplicates, f"borrowers-keep-no-copy-of-the-store: {repo.name} retains no store objects "
                              f"({len(duplicates)} duplicates)")
    ok = True
    for repo, sha in ((seat, mine), (pooled, pmine), (chained, cmine)):
        r = subprocess.run(["git", "-C", str(repo), "fsck", "--connectivity-only", "--no-dangling"],
                           capture_output=True, text=True)
        ok = ok and r.returncode == 0 and g("-C", str(repo), "cat-file", "-t", sha) == "commit" \
            and len(g("-C", str(repo), "show", sha + ":mine.txt")) == 400000
    check(ok, "borrowers-keep-no-copy-of-the-store: each one still reads its whole history and its own commit, "
              "which the store does not hold")
    named = sc.dedupe([alone])
    check(str(alone) not in done and abs(after[alone] - before[alone]) < 0.01 and not named["done"]
          and [s["repo"] for s in named["skipped"]] == [str(alone)],
          "borrowers-keep-no-copy-of-the-store: a repo whose alternates do not reach the store is left as it is "
          "(%s)" % rec["skipped"])
    check(rec["freed_gb"] >= 0 and (sc.state_dir() / "dedupe.jsonl").is_file(),
          "borrowers-keep-no-copy-of-the-store: the run is recorded with the bytes it freed (%s GB)" % rec["freed_gb"])
    broken = BASE / "pool" / "BROKEN.det"
    (broken / ".git" / "objects" / "info").mkdir(parents=True)
    (broken / ".git" / "objects" / "info" / "alternates").write_text(str(store_objects) + "\n")
    rec = sc.dedupe([broken, seat])
    check(any(f["repo"] == str(broken) for f in rec["failed"]) and str(seat) in {d["repo"] for d in rec["done"]},
          "borrowers-keep-no-copy-of-the-store: a repo git cannot repack is reported failed, and the others are "
          "still done (%s)" % [f["repo"] for f in rec["failed"]])
    check(sc.main(["dedupe"]) == 1, "borrowers-keep-no-copy-of-the-store: the command exits 1 when one failed")
    shutil.rmtree(broken)
    check(sc.main(["dedupe"]) == 0, "borrowers-keep-no-copy-of-the-store: and 0 when none failed")


def t_a_borrower_waits_until_it_grew():
    """Uses the clones and the record of the test before it."""
    seat, pooled = BASE / "seats" / "runner", BASE / "pool" / "SOME_ITEM.det"
    new = BASE / "pool" / "NEW_ITEM.det"        # no record of a repack: on Guardian each such clone bought a whole pass
    full_copy_borrowing(BASE / "work", new, sc.store_path() / "objects")
    calls, real, limit = [], sc.anchor_store, sc.DEDUPE_GROWTH_MB
    sc.anchor_store = lambda: calls.append(1) or real()
    try:
        rec = sc.dedupe()
        check(not calls and not rec["done"] and not rec["failed"]
              and {str(seat), str(pooled), str(new)} <= {w["repo"] for w in rec["waits"]},
              "a-borrower-waits-until-it-grew: no borrower grew, so none is repacked and the store is not read "
              "(done %s, store reads %d)" % ([d["repo"] for d in rec["done"]], len(calls)))
        shutil.rmtree(new)
        sc.DEDUPE_GROWTH_MB = 1
        (seat / "new.bin").write_text(os.urandom(1500000).hex())
        blob = g("-C", str(seat), "hash-object", "-w", "new.bin")
        rec = sc.dedupe()
        check([d["repo"] for d in rec["done"]] == [str(seat)] and len(calls) == 1
              and str(pooled) in {w["repo"] for w in rec["waits"]}
              and g("-C", str(seat), "cat-file", "-t", blob) == "blob",
              "a-borrower-waits-until-it-grew: the one that grew past the limit is repacked after one read of the store, "
              "and it keeps its own object (done %s, store reads %d)" % ([d["repo"] for d in rec["done"]], len(calls)))
    finally:
        sc.anchor_store, sc.DEDUPE_GROWTH_MB = real, limit


def t_the_store_keeps_every_object_in_few_packs():
    """Each refresh and each clone's fetch writes one pack into the store, and gc.auto=0 packs nothing: 2357 packs and
    65,501 loose objects (54 GB) rolled into 2 packs (12 GB) on Archmagi, 2026-12-13
    (RIMMANDRAKE_WIN_DISK_ROOM_ON_ARCHMAGI_FLOOR_HIT_ALL_DAY)."""
    st = sc.store_path()
    work = BASE / "work"
    if not hasattr(sc, "repack_store"):
        check(False, "the-store-keeps-every-object-in-few-packs: scratch_clone has repack_store")
        return
    for i in range(6):                                  # six refreshes: six packs, as the live store gains one a fetch
        (work / ("r%d.txt" % i)).write_text(os.urandom(20000).hex())
        g("-C", str(work), "add", "-A")
        g("-C", str(work), "commit", "-q", "-m", "r%d" % i)
        g("-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
        g("-C", str(st), "-c", "fetch.unpackLimit=1", "fetch", "-q", "--no-tags", str(BASE / "mirror.git"),
          "+refs/remotes/origin/main:refs/remotes/origin/main")
    lost = []
    for i in range(3):                                  # what no ref reaches: a borrower may still read it
        lone = subprocess.run(["git", "-C", str(st), "hash-object", "-w", "--stdin"], input="packed-%d" % i,
                              capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", str(st), "pack-objects", "-q", "objects/pack/pack"], input=lone + "\n",
                       capture_output=True, text=True, check=True)
        lost.append(lone)
    loose = subprocess.run(["git", "-C", str(st), "hash-object", "-w", "--stdin"], input="loose and unreachable",
                           capture_output=True, text=True, check=True).stdout.strip()
    # A loose duplicate would let a repack discard a packed object without losing it in this test.
    g("-C", str(st), "prune-packed")
    for oid in lost:
        assert not (st / "objects" / oid[:2] / oid[2:]).exists(), oid
        g("-C", str(st), "cat-file", "-e", oid)
    assert (st / "objects" / loose[:2] / loose[2:]).is_file(), loose
    every = g("-C", str(st), "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").split()
    packs_before = len(list((st / "objects" / "pack").glob("*.pack")))
    rec = sc.repack_store()
    packs_after = len(list((st / "objects" / "pack").glob("*.pack")))
    check(packs_before >= 8 and packs_after < packs_before / 2 and rec.get("repack_packs_after") == packs_after,
          "the-store-keeps-every-object-in-few-packs: the store's packs roll up (%d packs before, %d after; %s)"
          % (packs_before, packs_after, rec))
    missing = [o for o in every + lost + [loose]
               if subprocess.run(["git", "-C", str(st), "cat-file", "-e", o]).returncode]
    check(not missing, "the-store-keeps-every-object-in-few-packs: every object stays, reachable or not (%d of %d gone)"
          % (len(missing), len(every)))
    loose_left = int(dict(ln.split(": ") for ln in g("-C", str(st), "count-objects", "-v").splitlines())["count"])
    check(loose_left == 0, "the-store-keeps-every-object-in-few-packs: no loose object stays loose (%d)" % loose_left)
    import fcntl
    with open(st.parent / (st.name + ".repack.lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        held = sc.repack_store()
    check("skipped" in str(held.get("repack", "")),
          "the-store-keeps-every-object-in-few-packs: a second repack while one runs does nothing (%s)" % held)
    rec = sc.sample()
    check("repack_packs_after" in rec and not rec.get("repack_error"),
          "the-store-keeps-every-object-in-few-packs: the hourly sample repacks the store and records it (%s)"
          % {k: v for k, v in rec.items() if k.startswith("repack")})


def hostile(st):
    """What a hand can do to the store, STORE_CONFIG or not."""
    for a in (("reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all"), ("repack", "-a", "-d", "-q"),
              ("prune", "--expire=now"), ("gc", "--prune=now", "-q")):
        g("-C", str(st), *a)


def durable(name, origin=None):
    """A seat's clone: it holds the whole history itself, has a commit on a branch, one that only its reflog reaches, one
    loose and one packed object that nothing reaches. -> (path, every object it reads)."""
    work, c = BASE / "work", BASE / "roles" / name
    g("clone", "-q", "--no-local", "--no-hardlinks", str(work), str(c))
    g("-C", str(c), "remote", "set-url", "origin", origin or sc.ORIGIN_URL)
    for f in ("branch", "reflog"):
        (c / (f + ".txt")).write_text(os.urandom(20000).hex())
        g("-C", str(c), "add", "-A")
        g("-C", str(c), "commit", "-q", "-m", f)
        if f == "branch":
            g("-C", str(c), "branch", "side")
        g("-C", str(c), "reset", "-q", "--hard", "HEAD~1")
    for i, packed in ((0, True), (1, False)):
        lone = subprocess.run(["git", "-C", str(c), "hash-object", "-w", "--stdin"], input="nothing reaches %s %d" % (name, i),
                              capture_output=True, text=True, check=True).stdout.strip()
        if packed:
            subprocess.run(["git", "-C", str(c), "pack-objects", "-q", ".git/objects/pack/pack"], input=lone + "\n",
                           capture_output=True, text=True, check=True)
    g("-C", str(c), "prune-packed")
    return c, sc._object_ids(c)


def reads_all(c, ids):
    r = subprocess.run(["git", "-C", str(c), "fsck", "--full"], capture_output=True, text=True)
    return not (ids - sc._object_ids(c)) and r.returncode == 0


def t_a_durable_clone_shares_the_store_and_loses_nothing():
    name = "a-durable-clone-shares-the-store-and-loses-nothing: "
    st, work = sc.store_path(), BASE / "work"
    # An object the store holds and no ref of it reaches; the clone holds it too (the store's packs came from the mirror).
    blob = os.urandom(30000).hex()
    c, _ = durable("Conductor")
    for r in (c, st):
        lone = subprocess.run(["git", "-C", str(r), "hash-object", "-w", "--stdin"], input=blob, capture_output=True,
                              text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", str(r), "pack-objects", "-q", str(sc.objects_dir(r) / "pack" / "pack")],
                       input=lone + "\n", capture_output=True, text=True, check=True)
        g("-C", str(r), "prune-packed")
    ids, before = sc._object_ids(c), objects_mb(c)
    rec = sc.share(c)
    after = objects_mb(c)
    check(rec["shared"] and after < before / 4 and lone.encode() in ids,
          name + "its own copy of the history goes (%.1f MB to %.1f; %s)" % (before, after, rec.get("why")))
    check(reads_all(c, ids), name + "it reads every object it read before, reached or not (%d)" % len(ids))
    check(not (c / ".git/objects" / sc.ASIDE).exists() and not (c / ".git/objects/maintenance.lock").exists(),
          name + "no pack stays aside and git's lock is given back")
    hostile(st)
    sc.repack_store()
    check(reads_all(c, ids), name + "a hand's reflog expiry, repack -a -d, prune and gc --prune=now in the store, and the "
          "hourly roll-up, take no object that the clone needs")
    (work / "later.txt").write_text(os.urandom(200000).hex())                # the history goes on
    g("-C", str(work), "add", "-A")
    g("-C", str(work), "commit", "-q", "-m", "later")
    g("-C", str(work), "push", "-q", str(BASE / "mirror.git"), "HEAD:refs/remotes/origin/main")
    g("-C", str(c), "-c", "fetch.unpackLimit=1", "fetch", "-q", str(work), "+HEAD:refs/remotes/origin/main")
    grown = objects_mb(c)
    sc.refresh()
    import clone_pack
    clone_pack.pack(c)
    check(grown > after + 0.2 and objects_mb(c) < after + 0.1,
          name + "the hourly pack drops the copy that a fetch left (%.2f MB, %.2f, then %.2f)" % (after, grown, objects_mb(c)))
    hostile(st)
    check(reads_all(c, ids), name + "and the clone still reads everything")
    again = sc.share(c)
    check(again["shared"] and reads_all(c, ids), name + "a second share changes nothing (%s)" % again.get("why"))


def t_a_share_that_would_lose_an_object_is_put_back():
    name = "a-share-that-would-lose-an-object-is-put-back: "
    c, ids = durable("Designer")
    before, real = objects_mb(c), sc.DROP_COPIES
    for what, bad in (("a repack that drops what nothing reaches", ("repack", "-a", "-d", "-l", "-q")),
                      ("a repack that fails", ("repack", "--no-such-option"))):
        sc.DROP_COPIES = bad
        try:
            rec = sc.share(c)
        finally:
            sc.DROP_COPIES = real
        check(not rec["shared"] and rec.get("why") and reads_all(c, ids) and objects_mb(c) > before * 0.9,
              name + "%s: the packs come back and every object is read (%s)" % (what, rec.get("why")))
    aside = c / ".git/objects" / sc.ASIDE                                    # a share that a kill cut after its repack
    aside.mkdir()
    for f in (c / ".git/objects/pack").glob("pack-*"):
        os.link(f, aside / f.name)
    g("-C", str(c), "repack", "-a", "-d", "-l", "-q")
    rec = sc.share(c)
    check(rec["shared"] and reads_all(c, ids) and not aside.exists(),
          name + "a share that was killed half-way is finished by the next one (%s)" % rec.get("why"))


def t_a_share_leaves_alone_what_it_may_not_touch():
    name = "a-share-leaves-alone-what-it-may-not-touch: "
    foreign, _ = durable("Foreign", origin="git@github.com:x/y.git")
    busy, _ = durable("Busy")
    (busy / ".git/objects/maintenance.lock").touch()
    lent, _ = durable("Lent")
    (lent / ".git/objects/info/alternates").write_text(str(busy / ".git/objects") + "\n")
    for c, word in ((foreign, "origin"), (busy, "maintenance"), (lent, "another place"), (sc.store_path(), "no .git")):
        before = objects_mb(c)
        rec = sc.share(c)
        check(not rec["shared"] and word in rec["why"] and objects_mb(c) == before, name + "%s: %s" % (c.name, rec["why"]))
    check((busy / ".git/objects/maintenance.lock").exists(), name + "the lock of another git stays")
    check(sc.main(["share", str(foreign)]) == 1, name + "the command exits 1 when a clone was not shared")


def t_every_durable_clone_borrows_and_is_checked():
    name = "every-durable-clone-borrows-and-is-checked: "
    scan = os.environ.pop("RM_OBJSTORE_SCAN")
    try:
        pats = sc.scan_patterns()
    finally:
        os.environ["RM_OBJSTORE_SCAN"] = scan
    check(str(sc.RM / "*") in pats and str(sc.RM / "roles" / "*") in pats,
          name + "the hourly borrower check looks at the seat clones and the role clones (%s)" % pats[:3])
    sys.path.insert(0, str(HERE.parent / "rimflow"))
    import role_clones as RC
    real, RC.ROOT, seen = RC.ROOT, str(BASE / "made"), []

    def runner(argv, **kw):
        seen.append(argv)
        os.makedirs(os.path.join(kw["env"]["RM_SCRATCH_ROOT"], kw["env"]["RM_SEAT"], argv[argv.index("--name") + 1], ".git"))
        return subprocess.CompletedProcess(argv, 0, "", "")
    try:
        ok, where = RC.ensure("Newrole", runner=runner)
    finally:
        RC.ROOT = real
    check(ok and "clone" in seen[0] and "--dissociate" not in seen[0],
          name + "a new role clone is made as a borrower, with no 13 GB copy of its own (%s)" % where)


def t_no_copy_goes_when_the_store_cannot_be_read():
    name = "no-copy-goes-when-the-store-cannot-be-read: "
    c, ids = durable("Runner")
    (c / ".git/objects/info/alternates").write_text(str(sc.store_path() / "objects") + "\n")
    before, real = objects_mb(c), sc.anchor_store

    def broken():
        raise RuntimeError("git fsck of the store exits 2")
    sc.anchor_store = broken
    try:
        rec = sc.dedupe([c])
    finally:
        sc.anchor_store = real
    check(rec["failed"] and not rec["done"] and objects_mb(c) == before, name + "%s" % rec["failed"])


def main():
    try:
        for t in (t_borrowers_keep_no_copy_of_the_store, t_a_borrower_waits_until_it_grew,
                  t_the_store_keeps_every_object_in_few_packs,   # in this order:
                  t_a_durable_clone_shares_the_store_and_loses_nothing,         # the later ones use the first one's store
                  t_a_share_that_would_lose_an_object_is_put_back, t_a_share_leaves_alone_what_it_may_not_touch,
                  t_every_durable_clone_borrows_and_is_checked, t_no_copy_goes_when_the_store_cannot_be_read):
            try:
                t()
            except Exception as e:          # a crash is a red, named
                check(False, "%s crashed: %s: %s" % (t.__name__[2:].replace("_", "-"), type(e).__name__, e))
    finally:
        shutil.rmtree(BASE, ignore_errors=True)
    print("RESULT: %s" % ("GREEN" if not FAILS else "RED, %d failing" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
