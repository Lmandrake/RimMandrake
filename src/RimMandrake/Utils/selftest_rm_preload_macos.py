#!/usr/bin/env python3
"""selftest_rm_preload_macos.py — non-Linux build_shim guard and macOS-safe rm_preload.c macros.

Verifies:
1. known_results.build_shim() returns None on non-Linux (e.g. macOS/darwin) without invoking gcc or
   printing compiler errors to stderr.
2. src/RimMandrake/Utils/suite_trace/rm_preload.c compiles cleanly when Linux-only macros
   (O_TMPFILE, CLOCK_REALTIME_COARSE, SYS_getcwd) are undeclared.
3. On Linux, known_results.build_shim() still compiles rm_preload.c and LD_PRELOAD still logs
   process startup and writes (stays green).
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import known_results as K  # noqa: E402

FAILS = []


def eq(got, want, what):
    ok = got == want
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f"  - got {got!r}, want {want!r}"))
    if not ok:
        FAILS.append(what)


def t_build_shim_skips_non_linux(root: Path):
    calls = []
    err = io.StringIO()

    def fake_run(*a, **kw):
        calls.append(a)
        return subprocess.CompletedProcess(a[0] if a else [], 1, "", "mocked gcc failure")

    with mock.patch.object(K.sys, "platform", "darwin"), \
            mock.patch.object(K.subprocess, "run", side_effect=fake_run), \
            contextlib.redirect_stderr(err):
        got = K.build_shim(root / "darwin_state")

    eq(got, None, "build_shim on darwin returns None")
    eq(calls, [], "build_shim on darwin does not invoke gcc")
    eq(err.getvalue(), "", "build_shim on darwin prints no compile error to stderr")


def t_rm_preload_compiles_without_linux_macros(root: Path):
    if not shutil.which("gcc"):
        print("skip gcc not found on PATH for macro-undef compile check")
        return
    probe = root / "probe_no_linux_macros.c"
    out_o = root / "probe_no_linux_macros.o"
    probe.write_text(
        "#define _GNU_SOURCE\n"
        "#include <fcntl.h>\n"
        "#include <sys/syscall.h>\n"
        "#include <time.h>\n"
        "#undef O_TMPFILE\n"
        "#undef CLOCK_REALTIME_COARSE\n"
        "#undef SYS_getcwd\n"
        "#undef _GNU_SOURCE\n"
        f'#include "{K.SHIM_SRC}"\n'
    )
    r = subprocess.run(
        ["gcc", "-O1", "-w", "-c", "-fPIC", "-o", str(out_o), str(probe)],
        capture_output=True, text=True, timeout=60,
    )
    eq((r.returncode, r.stderr.strip()), (0, ""),
       "rm_preload.c compiles without Linux-only O_TMPFILE, CLOCK_REALTIME_COARSE, or SYS_getcwd")


def t_macro_check_compiles_only_for_macos_linker(root: Path):
    """Macro-undef compile check must pass -c (not -shared/-ldl) so macOS ld does not fail on _environ."""
    sub = root / "macos_linker_check"
    sub.mkdir()
    seen = []

    def fake_darwin_gcc(cmd, *a, **kw):
        seen.append(list(cmd))
        if "-c" not in cmd or "-shared" in cmd:
            return subprocess.CompletedProcess(
                cmd, 1, "", 'Undefined symbols for architecture arm64:\n  "_environ", referenced from:\n      _start'
            )
        return subprocess.CompletedProcess(cmd, 0, "", "")

    with mock.patch.object(shutil, "which", return_value="/usr/bin/gcc"), \
            mock.patch.object(subprocess, "run", side_effect=fake_darwin_gcc):
        t_rm_preload_compiles_without_linux_macros(sub)

    eq(len(seen), 1, "macro-undef check invokes gcc once under darwin mock")
    cmd = seen[0] if seen else []
    eq("-c" in cmd and "-shared" not in cmd and "-ldl" not in cmd, True,
       "macro-undef check compiles with -c instead of linking -shared/-ldl (macOS _environ safety)")


def t_build_shim_stays_green_on_linux(root: Path):
    if sys.platform != "linux":
        return
    so = K.build_shim(root / "linux_state")
    eq(so is not None and so.is_file(), True, "build_shim on linux compiles rm_preload.c into a .so")
    if so is None:
        return
    tr = root / "trace"
    tr.mkdir()
    target = root / "written.txt"
    env = dict(os.environ, LD_PRELOAD=str(so), RM_SELFTEST_TRACE=str(tr))
    subprocess.run(
        [sys.executable, "-S", "-c", f"open({str(target)!r}, 'w').write('ok')"],
        env=env, check=True, timeout=60,
    )
    lines = {ln for n in tr.glob("*.native") for ln in n.read_text().splitlines()}
    eq(any(ln.startswith("@ ") for ln in lines), True, "linux shim logs process startup (@)")
    eq(f"W {target}" in lines, True, "linux shim logs file write (W)")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="selftest_rm_preload_macos_") as tmp:
        root = Path(tmp)
        t_build_shim_skips_non_linux(root)
        t_rm_preload_compiles_without_linux_macros(root)
        t_macro_check_compiles_only_for_macos_linker(root)
        t_build_shim_stays_green_on_linux(root)
    print(f"{'FAIL' if FAILS else 'ok'}: selftest_rm_preload_macos - {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
