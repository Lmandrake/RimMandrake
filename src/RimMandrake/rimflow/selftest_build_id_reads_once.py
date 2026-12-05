#!/usr/bin/env python3
"""selftest_build_id_reads_once.py: judge_certificate.build_id reads a file again only when its stat stamp changed, and
its id stays the content hash it always was (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG).

The instance, Archmagi 2026-12-05 3:00 AM PST: one dry Maturation tick hashed 1,835 mod files (452 MB: textures, art
sources, defs) through certificate -> certify -> test_build -> build_id, every tick, inside the tick's 1G cgroup. Pages
that the WSL VM had evicted came back as page cache charged to the tick (+150 MB in under a second at the end of a tick).

Cases (page: design/specs/2026-12-05-build-id-reads-once/boundary.md):
  build-id-is-the-content-hash         the id equals a plain sha256 of the files' content, as before the cache (an
                                        independent hash in this test), cold and warm.
  build-id-reads-an-unchanged-file-once a second build_id over 50 unchanged files opens none of them, in this process
                                        and in a new process (the stamps persist in the clone's git dir).
  build-id-reads-a-changed-file        a file whose content changed (same size) gives a new id.
  build-id-never-trusts-a-racy-stamp   a file modified within RACY_S of its hash is hashed again on the next call.

    python3 src/RimMandrake/rimflow/selftest_build_id_reads_once.py
"""
import hashlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
import time
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_certificate as JC     # noqa: E402

FAILS = []


def ok(cond, what):
    print("  %s %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def plain_id(root, paths):
    """The id as build_id defined it before any cache: an independent copy of its content hash."""
    h = hashlib.sha256()
    for p in sorted(dict.fromkeys(str(x).rstrip("/") for x in paths)):
        full = os.path.join(root, p)
        h.update(("D %s\n" % p).encode())
        for d, dirs, files in os.walk(full):
            dirs[:] = sorted(x for x in dirs if x not in ("bin", "obj", "__pycache__", ".git"))
            for f in sorted(files):
                fp = os.path.join(d, f)
                with open(fp, "rb") as fh:
                    h.update(("  %s %s\n" % (os.path.relpath(fp, full), hashlib.sha256(fh.read()).hexdigest())).encode())
    return h.hexdigest()[:20]


def fixture(d, n=50):
    subprocess.run(["git", "init", "-q", d], check=True, timeout=60)
    mod = os.path.join(d, "src", "RimMandrake", "Fixture", "Textures")
    os.makedirs(mod)
    old = time.time() - 3600
    for i in range(n):
        p = os.path.join(mod, "tex%03d.png" % i)
        with open(p, "wb") as f:
            f.write(os.urandom(2048))
        os.utime(p, (old, old))
    time.sleep(getattr(JC, "RACY_S", 0) + 0.3)     # ctime is now: wait out the racy window, as a real file has
    return "src/RimMandrake/Fixture"


def opens_during(fn, under):
    seen, real = [], open

    def counting(path, *a, **k):
        if isinstance(path, str) and path.startswith(under):
            seen.append(path)
        return real(path, *a, **k)
    with mock.patch("builtins.open", side_effect=counting):
        got = fn()
    return got, len(seen)


def fresh_module():
    """Reset module state for the in-process cases."""
    return importlib.reload(JC)


def _read_batch(d, rel, count):
    under = os.path.join(d, "src")
    return [opens_during(lambda: JC.build_id(d, [rel]), under) for _ in range(count)]


def _child_reads(d, rel, count):
    result = subprocess.run(
        [sys.executable, __file__, "--read-batch", d, rel, str(count)],
        check=True, stdout=subprocess.PIPE, text=True, timeout=60,
    )
    # The child exits normally so the production exit hook writes the stamps.
    for line in result.stdout.splitlines():
        if line.startswith("reads: "):
            return json.loads(line[len("reads: "):])
    raise RuntimeError("child did not report its reads: %r" % result.stdout)


def _three_reads(d, rel):
    cold, warm = _child_reads(d, rel, 2)
    again, = _child_reads(d, rel, 1)
    ids, counts = zip(cold, warm, again)
    return ids, counts


def t_build_id_is_the_content_hash():
    with tempfile.TemporaryDirectory() as d:
        rel = fixture(d)
        want = plain_id(d, [rel])
        ids, _ = _three_reads(d, rel)
        ok(ids == (want, want, want),
           "build_id_is_the_content_hash: cold, warm and new-process ids equal the plain content hash (%r, %r)"
           % (ids, want))


def t_build_id_reads_an_unchanged_file_once():
    with tempfile.TemporaryDirectory() as d:
        rel = fixture(d)
        _, (n_cold, n_warm, n_new) = _three_reads(d, rel)
        ok(n_cold == 50, "build_id_reads_an_unchanged_file_once: the first call reads each file (%d)" % n_cold)
        ok(n_warm == 0, "build_id_reads_an_unchanged_file_once: a second call reads no unchanged file (%d)" % n_warm)
        ok(n_new == 0, "build_id_reads_an_unchanged_file_once: a new process reads no unchanged file (%d)" % n_new)


def t_build_id_reads_a_changed_file():
    with tempfile.TemporaryDirectory() as d:
        rel = fixture(d)
        jc = fresh_module()
        first = jc.build_id(d, [rel])
        p = os.path.join(d, rel, "Textures", "tex007.png")
        with open(p, "r+b") as f:
            f.write(b"\x00" * 16)       # same size, new content
        time.sleep(jc.RACY_S + 0.3)
        second = jc.build_id(d, [rel])
        ok(second != first and second == plain_id(d, [rel]),
           "build_id_reads_a_changed_file: a changed file gives the new content's id")


def t_build_id_never_trusts_a_racy_stamp():
    with tempfile.TemporaryDirectory() as d:
        rel = fixture(d, 3)
        p = os.path.join(d, rel, "Textures", "tex001.png")
        os.utime(p, None)               # modified now: inside RACY_S
        jc = fresh_module()
        jc.build_id(d, [rel])
        _, n = opens_during(lambda: jc.build_id(d, [rel]), p)
        ok(n == 1, "build_id_never_trusts_a_racy_stamp: a file modified within RACY_S is read again (%d)" % n)


def main():
    for t in (t_build_id_is_the_content_hash, t_build_id_reads_an_unchanged_file_once, t_build_id_reads_a_changed_file,
              t_build_id_never_trusts_a_racy_stamp):
        try:
            t()
        except Exception as e:      # noqa: BLE001  a case that raises is a FAIL with its cause, never a crash
            ok(False, "%s raised %s: %s" % (t.__name__[2:], type(e).__name__, e))
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--read-batch":
        root, rel, count = sys.argv[2:]
        print("reads: " + json.dumps(_read_batch(root, rel, int(count))))
    else:
        sys.exit(main())
