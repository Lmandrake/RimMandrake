#!/usr/bin/env python3
"""Selftest: the bulk copy of a deploy (design/specs/2026-12-31-deploy-bulk-copy/boundary.md).

A stand-in takes the place of Windows' tar.exe, on a Linux folder. It works, or it fails in one of the ways that a real
one can: it leaves files out and says so, leaves files out and says nothing, writes half a file, dies early, hangs. Every
promise of the page has a check of the same name, and a MUTANT that believes the exit code must be caught.

    python3 src/RimMandrake/Utils/selftest_deploy_bulk.py
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy_bulk as B                                         # noqa: E402
import deploy_custom_mods as D                                  # noqa: E402
import deploy_index as DI                                       # noqa: E402

STAND_IN = r'''#!%s
import os, sys, tarfile, time
fault = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fault")).read()
folder = sys.argv[sys.argv.index("-C") + 1]
rc = 0
if "-xf" in sys.argv:
    if fault == "hang":
        time.sleep(60)
    if fault == "die":
        sys.stdin.buffer.read(2000)
        sys.exit("tar.exe: disk full")
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as tar:
        for n, m in enumerate(tar):
            data, path = tar.extractfile(m).read(), os.path.join(folder, m.name)
            if n %% 10 == 3 and fault in ("says", "silent"):
                if fault == "says":
                    sys.stderr.write(m.name + ": Can't create\n")
                    rc = 1
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data[:len(data) // 2] if n %% 10 == 3 and fault == "half" else data)
            os.utime(path, (m.mtime, m.mtime))
else:
    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|", format=tarfile.PAX_FORMAT) as tar:
        for name in sys.stdin.read().splitlines():
            if fault == "omit" and name.endswith("9.png"):
                continue
            try:
                info, ns = tar.gettarinfo(os.path.join(folder, name), name), os.stat(os.path.join(folder, name)).st_mtime_ns
                info.pax_headers = {"mtime": "%%d.%%09d" %% divmod(ns, 10 ** 9)}      # exact, as tar.exe writes it
                with open(os.path.join(folder, name), "rb") as fh:
                    tar.addfile(info, fh)
            except OSError as e:
                sys.stderr.write("%%s\n" %% e)
                rc = 1
sys.exit(rc)
''' % sys.executable
ABOUT = "<ModMetaData><packageId>test.bulk</packageId></ModMetaData>\n"
COUNT = 240


def write(path, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(body if isinstance(body, bytes) else body.encode())


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


class Bench:
    """A mod of 240 pictures, a DLL and its stamp, in a throwaway repo; an empty game folder; the stand-in as tar.exe."""

    def __init__(self, fault="", limit=None):
        self.tmp = tempfile.mkdtemp(prefix="deploybulk-")
        j = lambda *p: os.path.join(self.tmp, *p)                 # noqa: E731
        self.repo, self.game = j("repo"), j("game")
        self.src, self.dst = j("repo", D.SRC_TIERS[0], "ModA"), j("game", "ModA")
        self.pics = [os.path.join("Textures", "d%d" % (i % 7), "p%03d.png" % i) for i in range(COUNT)]
        for i, r in enumerate(self.pics):
            write(os.path.join(self.src, r), (b"%d," % i) * (i + 1))
        write(os.path.join(self.src, "About", "About.xml"), ABOUT)
        write(os.path.join(self.src, "Assemblies", "A.dll"), b"dll")
        write(os.path.join(self.src, "Assemblies", "A.dll.srchash"), b"stamp")
        os.makedirs(self.game)
        write(j("tar", "tar.exe"), STAND_IN)
        os.chmod(j("tar", "tar.exe"), 0o755)
        write(j("tar", "fault"), fault)
        write(j("ModsConfig.xml"), "<ModsConfigData><activeMods><li>test.bulk</li></activeMods></ModsConfigData>")
        write(j("HOLD.txt"), "")
        self.kept = [(B, "TAR", B.TAR), (B, "windows_path", B.windows_path), (B, "LIMIT_S", B.LIMIT_S),
                     (B, "carry", B.carry), (D, "SRC_ROOT", D.SRC_ROOT), (D, "HOLD_FILE", D.HOLD_FILE),
                     (D, "_MODS", D._MODS), (D, "_CONFIG", D._CONFIG), (D.shutil, "copy2", D.shutil.copy2),
                     (sys, "argv", sys.argv)]
        B.TAR, B.windows_path, B.LIMIT_S = j("tar", "tar.exe"), lambda p: p, limit or B.LIMIT_S
        D.SRC_ROOT, D.HOLD_FILE, D._MODS, D._CONFIG = self.repo, j("HOLD.txt"), [self.game], [j("ModsConfig.xml")]
        self.single = []                                         # what went one by one
        real = D.shutil.copy2

        def copy2(s, d, *a, **k):
            self.single.append(os.path.relpath(d, self.dst))
            return real(s, d, *a, **k)
        D.shutil.copy2 = copy2

    def __enter__(self):
        D.forget_all()
        return self

    def __exit__(self, *a):
        for obj, name, value in self.kept:
            setattr(obj, name, value)
        D.forget_all()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *a):
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
                       + list(a), check=True, capture_output=True)

    def apply(self, *more):
        sys.argv = ["x", "--mod", "ModA", "--apply"] + list(more)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = D.main()
        return rc, out.getvalue()

    def copy(self, index=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            got = D.copy(self.src, self.dst, sorted(D.tree(self.src)), index)
        return got, out.getvalue()

    def equal(self):
        """The two trees hold the same files with the same bytes."""
        D.forget_all()
        rels = D.tree(self.src)
        return rels == D.tree(self.dst) and all(
            read(os.path.join(self.src, r)) == read(os.path.join(self.dst, r)) for r in rels)


def t_many_files_go_in_bulk_and_a_dll_goes_alone():
    with Bench() as b:
        rc, said = b.apply()
        dll = [os.path.join("Assemblies", "A.dll"), os.path.join("Assemblies", "A.dll.srchash")]
        return rc == 0 and b.equal() and b.single == dll and "bulk copy: 241 of 241 file(s)" in said \
            and "VERIFIED in sync" in said and "INCOMPLETE" not in said


def t_a_bulk_copy_that_fails_in_part_says_so_and_the_rest_goes_one_by_one():
    for fault in ("says", "silent", "half", "die"):
        with Bench(fault) as b:
            rc, said = b.apply()
            if rc or not b.equal() or "BULK COPY INCOMPLETE" not in said or len(b.single) < 20:
                print("   (%s: rc %s, %d one by one)\n%s" % (fault, rc, len(b.single), said[-600:]))
                return False
    return True


def t_a_partial_copy_never_reads_as_a_success():
    """The files that the bulk copy left out cannot be written one by one either: red exit, named, and nothing pruned."""
    with Bench("silent") as b:
        write(os.path.join(b.src, "Defs", "Old.xml"), "<Defs />")
        b.git("init", "-q", "-b", "main")
        b.git("add", ".")
        b.git("commit", "-qm", "one")
        b.git("rm", "-q", os.path.join(b.src, "Defs", "Old.xml"))
        b.git("commit", "-qm", "two")
        write(os.path.join(b.dst, "Defs", "Old.xml"), "<Defs />")        # repo-deleted: a good deploy prunes it

        def refused(s, d, *a, **k):
            raise OSError(28, "No space left on device", d)
        D.shutil.copy2 = refused
        rc, said = b.apply()
        return rc == 1 and "NOT written for this mod" in said and "STILL DIFFERS" in said \
            and "VERIFIED" not in said and os.path.exists(os.path.join(b.dst, "Defs", "Old.xml"))


def t_the_test_can_see_a_mutant_that_believes_the_exit_code():
    with Bench("silent") as b:
        def believing(src, dst, rels):
            sent = {}
            for part, _ in B._each(lambda s: B._send(src, dst, s), rels):
                sent.update(part)
            return {r: (sha, 1, 1) for r, sha in sent.items()}, []
        B.carry = believing
        (copied, _, failed), said = b.copy()
        return copied == len(D.tree(b.src)) and not failed and "INCOMPLETE" not in said and not b.equal()


def t_a_tar_that_never_ends_is_stopped_at_the_limit():
    with Bench("hang", limit=1) as b:
        rc, said = b.apply()
        return rc == 0 and b.equal() and "stopped at its limit of 1 s" in said


def t_a_tar_that_cannot_start_leaves_the_files_to_the_single_copy():
    with Bench() as b:
        os.chmod(B.TAR, 0o644)
        rc, said = b.apply()
        return rc == 0 and b.equal() and "BULK COPY INCOMPLETE" in said


def t_a_file_read_back_is_not_read_again():
    """The index knows each carried file from the read-back, with the size and time that a stat gives; a changed file is
    still found by the next compare."""
    with Bench() as b:
        idx = DI.Index(disabled=True)
        b.copy(idx)
        D.forget_all()
        new, changed, gone, same = D.compare(b.src, b.dst, index=idx)
        first = (new, changed, gone, len(same), idx.reads) == ([], [], [], COUNT + 3, 2)     # the DLL and its stamp
        p = os.path.join(b.dst, b.pics[5])
        write(p, read(p)[::-1])
        D.forget_all()
        return first and D.compare(b.src, b.dst, index=idx)[1] == [b.pics[5]]


def t_an_unknown_target_is_read_in_bulk():
    """No index entry for a full target: one bulk read answers the compare, a full read included."""
    for full in (False, True):
        with Bench() as b:
            b.copy()
            write(os.path.join(b.dst, b.pics[9]), read(os.path.join(b.src, b.pics[9])).replace(b"9", b"8"))
            write(os.path.join(b.dst, "game_only.txt"), "x")
            D.forget_all()
            idx = DI.Index(disabled=True, full_read=full)
            new, changed, gone, _ = D.compare(b.src, b.dst, index=idx)
            if (new, changed, gone, idx.reads) != ([], [b.pics[9]], ["game_only.txt"], 0):
                print("   (full_read %s: %s %s %s, %d single reads)" % (full, new, changed, gone, idx.reads))
                return False
    return True


def t_a_file_the_bulk_read_did_not_bring_is_read_by_itself():
    with Bench() as b:
        b.copy()
        omitted = [r for r in b.pics if r.endswith("9.png")]
        p = os.path.join(b.dst, omitted[0])
        write(p, read(p)[::-1])                                  # same size, other bytes
        write(os.path.join(os.path.dirname(B.TAR), "fault"), "omit")
        D.forget_all()
        idx = DI.Index(disabled=True)
        new, changed, gone, _ = D.compare(b.src, b.dst, index=idx)
        return (new, changed, gone, idx.reads) == ([], [omitted[0]], [], len(omitted))


def t_few_files_a_linux_folder_and_odd_names_go_one_by_one():
    real = B.windows_path
    many = ["Textures/p%03d.png" % i for i in range(100)]
    odd = ["-C", "@list", "Textures/é.png", "a\nb", "a[1].png", " lead.txt", "a:b"]
    with Bench():
        return B.fit("/x", many) == many and B.fit("/x", many[:B.MIN_FILES - 1]) == [] \
            and B.fit("/x", many + odd) == many and real("/home/x/Mods") is None \
            and real("/mnt/d/a b/Mods") == r"D:\a b\Mods"


def t_a_windows_time_is_read_exactly():
    class M:
        mtime, pax_headers = 1798748118.6169503, {"mtime": "1798748118.6169502"}

    class W:
        mtime, pax_headers = 1798744663, {}
    return B._mtime_ns(M) == 1798748118616950200 and B._mtime_ns(W) == 1798744663 * 10 ** 9


def t_the_listing_is_the_same_many_folders_at_a_time():
    with Bench() as b:
        many = dict(D.inventory(b.src)), dict(D._MT[b.src])
        B.windows_path = lambda p: None
        D.forget_all()
        return many == (D.inventory(b.src), D._MT[b.src]) and len(many[0]) == COUNT + 3


def main():
    tests = (
        t_many_files_go_in_bulk_and_a_dll_goes_alone,
        t_a_bulk_copy_that_fails_in_part_says_so_and_the_rest_goes_one_by_one,
        t_a_partial_copy_never_reads_as_a_success,
        t_the_test_can_see_a_mutant_that_believes_the_exit_code,
        t_a_tar_that_never_ends_is_stopped_at_the_limit,
        t_a_tar_that_cannot_start_leaves_the_files_to_the_single_copy,
        t_a_file_read_back_is_not_read_again,
        t_an_unknown_target_is_read_in_bulk,
        t_a_file_the_bulk_read_did_not_bring_is_read_by_itself,
        t_few_files_a_linux_folder_and_odd_names_go_one_by_one,
        t_a_windows_time_is_read_exactly,
        t_the_listing_is_the_same_many_folders_at_a_time,
    )
    bad = 0
    for fn in tests:
        try:
            ok = fn()
        except Exception:                                       # noqa: BLE001
            import traceback
            traceback.print_exc()
            ok = False
        print("%s %s" % ("PASS" if ok else "FAIL", fn.__name__))
        bad += not ok
    print("%d check(s), %d failed" % (len(tests), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
