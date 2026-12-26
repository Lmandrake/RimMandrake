#!/usr/bin/env python3
"""selftest_steve_worker_attest_enomem.py - worker attest and deploy_memo drvfs ENOMEM handling.

Page: design/specs/2026-12-26-worker-attest-enomem/boundary.md
Item: HARNESS_REPAIR_CAUSE_78CDF8FD

Tests every promise offline against throwaway temporary folders with injected OSError(errno.ENOMEM)
faults and mocked time.sleep; never touches a real game, live queue, or remote host. Exit 0 all pass, 1 on failure.
"""
import builtins
import errno
import hashlib
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "testq"))

import deploy_memo as M  # noqa: E402
import worker as W  # noqa: E402

FAILS = []


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def write_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def reference_game_sig(mods_dir, names):
    """Reference os.walk signature (exact pre-fix algorithm on a fault-free tree)."""
    h = hashlib.sha256()
    for m in sorted(names):
        root = os.path.join(mods_dir, m)
        if not os.path.isdir(root):
            return None
        h.update(b"\0mod\0" + m.encode())
        for dp, dn, fn in os.walk(root):
            dn.sort()
            for f in sorted(fn):
                full = os.path.join(dp, f)
                st = os.stat(full)
                h.update(("%s\0%d\0%d\n" % (os.path.relpath(full, root).replace(os.sep, "/"), st.st_size,
                                            st.st_mtime_ns)).encode())
    return h.hexdigest()


class FlakyStream:
    """Wrap a raw stream so a chosen read call fails transiently (or persistently) with ENOMEM."""

    def __init__(self, inner, fail_on_reads, err=errno.ENOMEM):
        self.inner = inner
        self.fail_on_reads = list(fail_on_reads)
        self.err = err
        self.read_calls = 0
        self.chunk_sizes = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.inner.close()

    def read(self, n=-1):
        self.read_calls += 1
        self.chunk_sizes.append(n)
        if self.fail_on_reads and self.fail_on_reads[0] == self.read_calls:
            self.fail_on_reads.pop(0)
            raise OSError(self.err, os.strerror(self.err))
        if self.fail_on_reads == ["always"]:
            raise OSError(self.err, os.strerror(self.err))
        return self.inner.read(n)


def t_sha256_file_waits_out_drvfs_enomem_and_fails_closed():
    """Promise: sha256-file-waits-out-drvfs-enomem-and-fails-closed."""
    tmp = tempfile.mkdtemp(prefix="worker_sha256_enomem_")
    try:
        payload = bytes((i * 37) % 256 for i in range(40000))  # > 2 * 16 KiB chunks
        target = os.path.join(tmp, "big.dll")
        write_bytes(target, payload)
        want = hashlib.sha256(payload).hexdigest()

        # STAYS GREEN: fault-free multi-chunk file hashes cleanly with unbuffered <=16 KiB reads and zero sleeps.
        sleeps = []
        opened = []
        real_open = builtins.open

        def record_open(path, mode="r", buffering=-1, *args, **kwargs):
            if os.path.abspath(str(path)) == os.path.abspath(target):
                opened.append((mode, buffering))
                stream = FlakyStream(real_open(path, mode, buffering, *args, **kwargs), [])
                opened.append(stream)
                return stream
            return real_open(path, mode, buffering, *args, **kwargs)

        with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("builtins.open", side_effect=record_open):
            got = W.sha256_file(target)
        check(got == want and sleeps == [], "STAYS GREEN: fault-free multi-chunk hash matches with zero sleeps")
        check(bool(opened) and opened[0][1] == 0,
              "sha256_file opens unbuffered (buffering=0): got %s" % (opened[0] if opened else None,))
        check(len(opened) >= 2 and all(0 < sz <= (1 << 14) for sz in opened[1].chunk_sizes),
              "sha256_file reads in <=16 KiB chunks: got %s" % (opened[1].chunk_sizes if len(opened) >= 2 else None,))

        # Transient ENOMEM on open (2 failures then success).
        sleeps.clear()
        open_attempts = [0]

        def flaky_open_enomem(path, *args, **kwargs):
            if os.path.abspath(str(path)) == os.path.abspath(target):
                open_attempts[0] += 1
                if open_attempts[0] <= 2:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_open(path, *args, **kwargs)

        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("builtins.open", side_effect=flaky_open_enomem):
                got = W.sha256_file(target)
            check(got == want and open_attempts[0] == 3 and len(sleeps) == 2,
                  "transient ENOMEM on open retries and returns exact sha256: attempts=%d sleeps=%d" % (open_attempts[0], len(sleeps)))
        except OSError as e:
            check(False, "transient ENOMEM on open raised instead of retrying: %s" % e)

        # Transient ENOMEM on mid-file read (2nd and 3rd read calls fail after 1st chunk already read).
        sleeps.clear()

        def flaky_read_enomem(path, mode="r", buffering=-1, *args, **kwargs):
            raw = real_open(path, mode, buffering, *args, **kwargs)
            if os.path.abspath(str(path)) == os.path.abspath(target):
                return FlakyStream(raw, [2, 3])
            return raw

        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("builtins.open", side_effect=flaky_read_enomem):
                got = W.sha256_file(target)
            check(got == want and len(sleeps) == 2,
                  "transient ENOMEM mid-file retries without skipping/duplicating bytes: sleeps=%d" % len(sleeps))
        except OSError as e:
            check(False, "transient ENOMEM mid-file raised instead of retrying: %s" % e)

        # Persistent ENOMEM fails closed after ENOMEM_WAITS.
        sleeps.clear()

        def persistent_read_enomem(path, mode="r", buffering=-1, *args, **kwargs):
            raw = real_open(path, mode, buffering, *args, **kwargs)
            if os.path.abspath(str(path)) == os.path.abspath(target):
                return FlakyStream(raw, ["always"])
            return raw

        raised = None
        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("builtins.open", side_effect=persistent_read_enomem):
                W.sha256_file(target)
        except OSError as e:
            raised = e
        waits = getattr(W, "ENOMEM_WAITS", None)
        check(isinstance(raised, OSError) and raised.errno == errno.ENOMEM and waits is not None and sleeps == list(waits),
              "persistent ENOMEM fails closed after ENOMEM_WAITS: err=%r sleeps=%s waits=%s" % (raised, sleeps, waits))

        # Non-ENOMEM OSError propagates immediately with zero sleeps.
        sleeps.clear()
        eacces_calls = [0]

        def eacces_open(path, *args, **kwargs):
            if os.path.abspath(str(path)) == os.path.abspath(target):
                eacces_calls[0] += 1
                raise OSError(errno.EACCES, os.strerror(errno.EACCES), str(path))
            return real_open(path, *args, **kwargs)

        raised = None
        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("builtins.open", side_effect=eacces_open):
                W.sha256_file(target)
        except OSError as e:
            raised = e
        check(isinstance(raised, OSError) and raised.errno == errno.EACCES and eacces_calls[0] == 1 and sleeps == [],
              "non-ENOMEM OSError propagates immediately with zero sleeps: calls=%d sleeps=%s" % (eacces_calls[0], sleeps))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _make_attest_attempt(repo, mods_dir, userdata):
    a = object.__new__(W.Attempt)
    a.job = {
        "id": "J20261226T040000Z-abcdef",
        "item": None,
        "mod": "LeaningScrub",
        "profile": "targeted",
        "source_sha": "deadbeef",
        "selector": {"chains": ["edge_fixes"]},
        "deploy": ["MissingMod"],
    }
    a.res = {"deployed": {}}
    a.companion_state = {"state": "FRESH"}
    a.memo_mods = None
    a._memo = None
    a.say = lambda msg: None
    return a


def t_attest_walks_and_hashes_through_transient_enomem_without_truncation():
    """Promise: attest-walks-and-hashes-through-transient-enomem-without-truncation."""
    tmp = tempfile.mkdtemp(prefix="worker_attest_enomem_")
    old_runner = W.RUNNER
    old_env = {k: os.environ.get(k) for k in ("TESTQ_MODS_DIR", "RM_GAME_USERDATA")}
    try:
        repo = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(repo, "src", "RimMandrake", "LeaningScrub"), exist_ok=True)
        mods_dir = os.path.join(tmp, "Mods")
        userdata = os.path.join(tmp, "UserData")

        # Populate LeaningScrub mod tree (DLL, Defs XML, texture, hidden file) + ModsConfig.xml.
        mod_root = os.path.join(mods_dir, "LeaningScrub")
        dll_path = os.path.join(mod_root, "Assemblies", "LeaningScrub.dll")
        def_path = os.path.join(mod_root, "Defs", "Plants", "Venomvine.xml")
        tex_path = os.path.join(mod_root, "Textures", "Vine.png")
        dot_path = os.path.join(mod_root, ".hidden", "skip.xml")
        dotfile_path = os.path.join(mod_root, "Defs", "Plants", ".backup.xml")
        mc_path = os.path.join(userdata, "Config", "ModsConfig.xml")
        write_bytes(dll_path, b"MZ" + b"D" * 20000)
        write_bytes(def_path, b"<Defs><ThingDef><defName>RM_Vine</defName></ThingDef></Defs>\n")
        write_bytes(tex_path, b"\x89PNG\r\n\x1a\n" + b"P" * 128)
        write_bytes(dot_path, b"<Defs><ThingDef><defName>Hidden</defName></ThingDef></Defs>\n")
        write_bytes(dotfile_path, b"<Defs><ThingDef><defName>Backup</defName></ThingDef></Defs>\n")
        write_bytes(mc_path, b"<ModsConfigData><activeMods><li>ludeon.rimworld</li></activeMods></ModsConfigData>\n")

        W.RUNNER = repo
        os.environ["TESTQ_MODS_DIR"] = mods_dir
        os.environ["RM_GAME_USERDATA"] = userdata

        # Baseline fault-free attest (STAYS GREEN: missing mod -> 0 files, hidden files skipped).
        a0 = _make_attest_attempt(repo, mods_dir, userdata)
        ok0 = a0.attest()
        baseline = a0.res["deployed"]
        check(ok0 is True and baseline["mods"]["LeaningScrub"]["files"] == 3,
              "STAYS GREEN: baseline attest counts 3 non-hidden files (skips .hidden/ and .backup.xml): %s" % baseline["mods"].get("LeaningScrub"))
        check(baseline["mods"]["MissingMod"]["files"] == 0 and baseline["modsconfig_sha256_prerun"] == hashlib.sha256(open(mc_path, "rb").read()).hexdigest(),
              "STAYS GREEN: missing mod records 0 files and ModsConfig.xml hashed")

        # Transient ENOMEM on scandir (Defs subdir), stat (mod_root and ModsConfig.xml), and file open (DLL).
        real_scandir = os.scandir
        real_stat = os.stat
        real_open = builtins.open
        defs_dir = os.path.join(mod_root, "Defs")
        seen = {"scandir": 0, "stat_root": 0, "stat_mc": 0, "open_dll": 0}
        sleeps = []

        def flaky_scandir(path="."):
            if os.path.abspath(str(path)) == os.path.abspath(defs_dir):
                seen["scandir"] += 1
                if seen["scandir"] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_scandir(path)

        def flaky_stat(path, *args, **kwargs):
            p = os.path.abspath(str(path)) if isinstance(path, (str, bytes, os.PathLike)) else ""
            if p == os.path.abspath(mod_root):
                seen["stat_root"] += 1
                if seen["stat_root"] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            elif p == os.path.abspath(mc_path):
                seen["stat_mc"] += 1
                if seen["stat_mc"] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_stat(path, *args, **kwargs)

        def flaky_open(path, *args, **kwargs):
            if isinstance(path, (str, bytes, os.PathLike)) and os.path.abspath(str(path)) == os.path.abspath(dll_path):
                seen["open_dll"] += 1
                if seen["open_dll"] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_open(path, *args, **kwargs)

        a1 = _make_attest_attempt(repo, mods_dir, userdata)
        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), \
                    patch("os.scandir", side_effect=flaky_scandir), \
                    patch("os.stat", side_effect=flaky_stat), \
                    patch("builtins.open", side_effect=flaky_open):
                ok1 = a1.attest()
            check(ok1 is True and a1.res["deployed"] == baseline,
                  "transient ENOMEM in scandir/stat/open recovers to exact baseline attest: seen=%s" % seen)
            check(all(v >= 2 for v in seen.values()),
                  "every injected transient ENOMEM fault actually fired and was retried: %s" % seen)
        except OSError as e:
            check(False, "transient ENOMEM during attest raised instead of recovering: %s (seen=%s)" % (e, seen))

        # Persistent ENOMEM on subdirectory scandir MUST raise (never silently truncate tree like glob.glob!).
        sleeps.clear()

        def dead_scandir(path="."):
            if os.path.abspath(str(path)) == os.path.abspath(defs_dir):
                raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_scandir(path)

        a2 = _make_attest_attempt(repo, mods_dir, userdata)
        raised = None
        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("os.scandir", side_effect=dead_scandir):
                a2.attest()
        except OSError as e:
            raised = e
        check(isinstance(raised, OSError) and raised.errno == errno.ENOMEM,
              "persistent ENOMEM on subdir scandir fails closed (no silent truncation): raised=%r dep=%s" % (raised, a2.res.get("deployed")))

        # Persistent ENOMEM on ModsConfig.xml stat MUST raise (never silently record None like os.path.isfile!).
        sleeps.clear()

        def dead_mc_stat(path, *args, **kwargs):
            if isinstance(path, (str, bytes, os.PathLike)) and os.path.abspath(str(path)) == os.path.abspath(mc_path):
                raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_stat(path, *args, **kwargs)

        a3 = _make_attest_attempt(repo, mods_dir, userdata)
        raised = None
        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("os.stat", side_effect=dead_mc_stat):
                a3.attest()
        except OSError as e:
            raised = e
        check(isinstance(raised, OSError) and raised.errno == errno.ENOMEM,
              "persistent ENOMEM on ModsConfig.xml stat fails closed (never silent None): raised=%r" % (raised,))

        # Persistent ENOMEM on the mod root stat MUST raise (never record the mod with 0 files).
        def dead_root_stat(path, *args, **kwargs):
            if isinstance(path, (str, bytes, os.PathLike)) and os.path.abspath(str(path)) == os.path.abspath(mod_root):
                raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_stat(path, *args, **kwargs)

        a5 = _make_attest_attempt(repo, mods_dir, userdata)
        raised = None
        try:
            with patch.object(W.time, "sleep", side_effect=sleeps.append), patch("os.stat", side_effect=dead_root_stat):
                a5.attest()
        except OSError as e:
            raised = e
        check(isinstance(raised, OSError) and raised.errno == errno.ENOMEM,
              "persistent ENOMEM on mod root stat fails closed (never 0 files): raised=%r dep=%s" % (raised, a5.res.get("deployed")))

        # STAYS GREEN: absent ModsConfig.xml records None cleanly.
        os.remove(mc_path)
        a4 = _make_attest_attempt(repo, mods_dir, userdata)
        a4.attest()
        check(a4.res["deployed"]["modsconfig_sha256_prerun"] is None,
              "STAYS GREEN: absent ModsConfig.xml records None")
    finally:
        W.RUNNER = old_runner
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def t_deploy_memo_survives_transient_enomem_and_refuses_partial_sig():
    """Promise: deploy-memo-survives-transient-enomem-and-refuses-partial-sig."""
    tmp = tempfile.mkdtemp(prefix="deploy_memo_enomem_")
    try:
        mods_dir = os.path.join(tmp, "Mods")
        mod_a = os.path.join(mods_dir, "ModA")
        sub_b = os.path.join(mod_a, "Defs", "SubB")
        f1 = os.path.join(mod_a, "About", "About.xml")
        f2 = os.path.join(sub_b, "Thing.xml")
        write_bytes(f1, b"<ModMetaData/>")
        write_bytes(f2, b"<Defs/>")
        want_sig = reference_game_sig(mods_dir, ["ModA"])

        # STAYS GREEN: fault-free game_sig matches exact os.walk reference and missing mod returns None.
        check(M.game_sig(mods_dir, ["ModA"]) == want_sig, "STAYS GREEN: fault-free game_sig matches os.walk reference")
        check(M.game_sig(mods_dir, ["NoSuchMod"]) is None, "STAYS GREEN: missing mod folder returns None")

        # Transient ENOMEM on subdir scandir and file stat recovers to exact signature.
        real_scandir = os.scandir
        real_stat = os.stat
        seen = {"scandir": 0, "stat": 0}
        sleeps = []

        def flaky_scandir(path="."):
            if os.path.abspath(str(path)) == os.path.abspath(sub_b):
                seen["scandir"] += 1
                if seen["scandir"] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_scandir(path)

        def flaky_stat(path, *args, **kwargs):
            if isinstance(path, (str, bytes, os.PathLike)) and os.path.abspath(str(path)) == os.path.abspath(f2):
                seen["stat"] += 1
                if seen["stat"] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_stat(path, *args, **kwargs)

        with patch.object(M, "time", create=True) as mock_time, \
                patch("os.scandir", side_effect=flaky_scandir), \
                patch("os.stat", side_effect=flaky_stat):
            mock_time.sleep.side_effect = sleeps.append
            got_sig = M.game_sig(mods_dir, ["ModA"])
        check(got_sig == want_sig and seen["scandir"] >= 2 and seen["stat"] >= 2,
              "transient ENOMEM in game_sig scandir/stat recovers to exact sig: got=%s want=%s seen=%s" % (got_sig, want_sig, seen))

        # Persistent ENOMEM on subdir scandir returns None (never a truncated partial-tree sig!).
        def dead_scandir(path="."):
            if os.path.abspath(str(path)) == os.path.abspath(sub_b):
                raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_scandir(path)

        with patch.object(M, "time", create=True) as mock_time, patch("os.scandir", side_effect=dead_scandir):
            mock_time.sleep.side_effect = lambda _: None
            partial = M.game_sig(mods_dir, ["ModA"])
        check(partial is None, "persistent ENOMEM on subdir scandir returns None (refuses partial sig): got=%r" % (partial,))

        # Persistent ENOMEM on one file's stat returns None (never a sig that skips the file).
        def dead_file_stat(path, *args, **kwargs):
            if isinstance(path, (str, bytes, os.PathLike)) and os.path.abspath(str(path)) == os.path.abspath(f2):
                raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM), str(path))
            return real_stat(path, *args, **kwargs)

        with patch.object(M, "time", create=True) as mock_time, patch("os.stat", side_effect=dead_file_stat):
            mock_time.sleep.side_effect = lambda _: None
            partial = M.game_sig(mods_dir, ["ModA"])
        check(partial is None, "persistent ENOMEM on a file stat returns None (refuses partial sig): got=%r" % (partial,))

        # deploy_memo.save and deploy_memo.load retry transient ENOMEM, and save propagates persistent ENOMEM.
        mp = os.path.join(tmp, "deploy_memo.json")
        real_replace = os.replace
        real_open = builtins.open
        rep_calls = [0]

        def flaky_replace(src, dst):
            rep_calls[0] += 1
            if rep_calls[0] == 1:
                raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM))
            return real_replace(src, dst)

        try:
            with patch.object(M, "time", create=True) as mock_time, patch("os.replace", side_effect=flaky_replace):
                mock_time.sleep.side_effect = lambda _: None
                M.save(mp, {"mods": ["ModA"]}, want_sig, {"ModA": {"files": 2}}, "J1")
            check(rep_calls[0] == 2 and os.path.isfile(mp),
                  "deploy_memo.save retries transient ENOMEM on os.replace: calls=%d" % rep_calls[0])
        except OSError as e:
            check(False, "deploy_memo.save raised on transient ENOMEM: %s" % e)

        load_calls = [0]

        def flaky_load_open(path, *args, **kwargs):
            if os.path.abspath(str(path)) == os.path.abspath(mp):
                load_calls[0] += 1
                if load_calls[0] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM))
            return real_open(path, *args, **kwargs)

        with patch.object(M, "time", create=True) as mock_time, patch("builtins.open", side_effect=flaky_load_open):
            mock_time.sleep.side_effect = lambda _: None
            loaded = M.load(mp)
        check(loaded is not None and loaded.get("job") == "J1" and load_calls[0] == 2,
              "deploy_memo.load retries transient ENOMEM: calls=%d loaded=%s" % (load_calls[0], loaded))

        # Transient ENOMEM on write() of the file that save opens for writing.
        write_calls = [0]

        class FlakyWriter:
            def __init__(self, inner):
                self.inner = inner

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.inner.close()

            def write(self, data):
                write_calls[0] += 1
                if write_calls[0] == 1:
                    raise OSError(errno.ENOMEM, os.strerror(errno.ENOMEM))
                return self.inner.write(data)

        def flaky_write_open(path, mode="r", *args, **kwargs):
            fh = real_open(path, mode, *args, **kwargs)
            if "w" in mode and os.path.dirname(os.path.abspath(str(path))) == os.path.abspath(tmp):
                return FlakyWriter(fh)
            return fh

        try:
            with patch.object(M, "time", create=True) as mock_time, patch("builtins.open", side_effect=flaky_write_open):
                mock_time.sleep.side_effect = lambda _: None
                M.save(mp, {"mods": ["ModA"]}, want_sig, {"ModA": {"files": 2}}, "J3")
            written = M.load(mp)
            check(write_calls[0] == 2 and written == {"key": {"mods": ["ModA"]}, "sig": want_sig,
                                                      "mods": {"ModA": {"files": 2}}, "job": "J3"},
                  "deploy_memo.save retries transient ENOMEM on write(): calls=%d memo=%s" % (write_calls[0], written))
        except OSError as e:
            check(False, "deploy_memo.save raised on transient ENOMEM in write(): %s" % e)

        # Persistent ENOMEM on deploy_memo.save fails closed (raises OSError).
        raised = None
        try:
            with patch.object(M, "time", create=True) as mock_time, \
                    patch("os.replace", side_effect=OSError(errno.ENOMEM, os.strerror(errno.ENOMEM))):
                mock_time.sleep.side_effect = lambda _: None
                M.save(mp, {"mods": ["ModA"]}, want_sig, {"ModA": {"files": 2}}, "J2")
        except OSError as e:
            raised = e
        check(isinstance(raised, OSError) and raised.errno == errno.ENOMEM,
              "persistent ENOMEM on deploy_memo.save propagates: raised=%r" % (raised,))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    t_sha256_file_waits_out_drvfs_enomem_and_fails_closed()
    t_attest_walks_and_hashes_through_transient_enomem_without_truncation()
    t_deploy_memo_survives_transient_enomem_and_refuses_partial_sig()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
