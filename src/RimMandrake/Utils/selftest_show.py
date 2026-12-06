#!/usr/bin/env python3
"""Selftest for src/RimMandrake/Utils/show.sh.

show.sh opens through open_front.py (the window comes to the front). Here open_front.py
records its PowerShell call in the file named by OPEN_FRONT_FAKE (a test process never
opens a window), and a stubbed `wslpath` sits on PATH, so the script's path resolution,
percent-decoding, /select handling and non-existent-path refusal are verified without
launching Windows File Explorer.
"""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SHOW_SH = HERE / "show.sh"


def _make_exec(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _explorer_args(argv: list[str]) -> str | None:
    """-> the -ArgumentList of the Start-Process of explorer.exe in one recorded open_front call, or None."""
    sys.path.insert(0, str(HERE))
    import open_front
    sc = open_front.script_of(argv) or ""
    m = re.search(r"Start-Process -FilePath 'explorer\.exe' -ArgumentList '((?:[^']|'')*)'", sc)
    return m.group(1).replace("''", "'") if m else None


def _expected_windows_path(path: Path) -> str:
    """Mounted drive paths use their drive letter, other paths use the wslpath stub."""
    m = re.fullmatch(r"/mnt/([a-zA-Z])(/.*)?", str(path))
    if m:
        return m[1].upper() + ":" + (m[2] or "/").replace("/", "\\")
    return "Z:" + str(path).replace("/", "\\")


def _run_show(args: list[str], stub_dir: Path, include_wslpath: bool = True) -> tuple[int, str, str, list[str]]:
    log = stub_dir / "open_front.jsonl"
    if log.exists():
        log.unlink()
    wslpath_bin = stub_dir / "wslpath"
    if include_wslpath:
        _make_exec(
            wslpath_bin,
            '#!/usr/bin/env bash\n'
            'if [ "$1" = "-w" ]; then\n'
            '  printf "Z:%s\\n" "$(printf "%s" "$2" | tr "/" "\\\\")"\n'
            'elif [ "$1" = "-u" ]; then\n'
            '  p="$2"\n'
            '  d=$(printf "%s" "${p:0:1}" | tr "[:upper:]" "[:lower:]")\n'
            '  printf "/mnt/%s/%s\\n" "$d" "$(printf "%s" "${p:3}" | tr "\\\\" "/")"\n'
            'fi\n',
        )
    elif wslpath_bin.exists():
        wslpath_bin.unlink()

    env = os.environ.copy()
    env["PATH"] = f"{stub_dir}:{env.get('PATH', '')}"
    env["OPEN_FRONT_FAKE"] = str(log)
    proc = subprocess.run(
        ["bash", str(SHOW_SH), *args],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
    )
    calls = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    invocations = [_explorer_args(c) for c in calls]
    return proc.returncode, proc.stdout, proc.stderr, invocations


def main() -> int:
    ok = fail = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"  PASS  {name}")
        else:
            fail += 1
            print(f"  FAIL  {name}  ({detail})")

    with tempfile.TemporaryDirectory() as td:
        stub = Path(td)

        # 1. Repo-relative file resolves from the real REPO_ROOT and passes /select,<win>
        rc, out, err, calls = _run_show(["CLAUDE.md"], stub)
        want_win = _expected_windows_path(REPO / "CLAUDE.md")
        check(
            "repo-relative file resolves against real REPO_ROOT with /select",
            rc == 0 and calls == [f'/select,"{want_win}"'] and f"OPENED {want_win} in explorer; IN FRONT" in out,
            f"rc={rc} out={out!r} err={err!r} calls={calls!r}",
        )

        # 2. Repo-relative directory opens directly (no /select,)
        rc, out, err, calls = _run_show(["design/Jawa"], stub)
        want_dir = _expected_windows_path(REPO / "design/Jawa")
        check(
            "repo-relative directory opens without /select",
            rc == 0 and calls == [want_dir],
            f"rc={rc} out={out!r} err={err!r} calls={calls!r}",
        )

        # 3. Missing path is refused by name with exit 2 and never launches explorer.exe
        rc, out, err, calls = _run_show(["does_not_exist_xyz_999.md"], stub)
        check(
            "missing path exits 2 and does not open anything",
            rc == 2 and "no such path" in err and calls == [],
            f"rc={rc} err={err!r} calls={calls!r}",
        )

        # 4. file:/// URL with %20 decodes spaces and resolves
        spaced = stub / "two words.txt"
        spaced.write_text("hi\n", encoding="utf-8")
        url = "file://" + str(spaced).replace(" ", "%20")
        rc, out, err, calls = _run_show([url], stub)
        want_sp = _expected_windows_path(spaced)
        check(
            "file:/// URL with %20 decodes and selects the file",
            rc == 0 and calls == [f'/select,"{want_sp}"'],
            f"rc={rc} err={err!r} calls={calls!r}",
        )

        # 5. --help exits 0; empty args exits 2
        rc_h, _, _, calls_h = _run_show(["--help"], stub)
        rc_e, _, _, calls_e = _run_show([], stub)
        check(
            "--help exits 0 and empty args exits 2 without opening anything",
            rc_h == 0 and rc_e == 2 and calls_h == [] and calls_e == [],
            f"rc_h={rc_h} rc_e={rc_e}",
        )

        # 6. Manual to_win/to_wsl fallback works without wslpath even on bash 3.2
        lib_lines = []
        for line in SHOW_SH.read_text(encoding="utf-8").splitlines():
            if line.startswith('case "${1:-}"'):
                break
            lib_lines.append(line)
        lib_sh = stub / "show_lib.sh"
        lib_sh.write_text("\n".join(lib_lines) + "\n", encoding="utf-8")
        helper = (
            f'source "{lib_sh}"; '
            'w1=$(to_wsl "D:\\Luke\\dev\\foo.md"); '
            'w2=$(to_win "/mnt/d/Luke/dev/foo.md"); '
            'printf "%s|%s" "$w1" "$w2"'
        )
        p_fb = subprocess.run(
            ["bash", "-c", helper],
            env={"PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        check(
            "manual to_wsl/to_win fallback works without wslpath or bash 4+",
            p_fb.returncode == 0 and p_fb.stdout == "/mnt/d/Luke/dev/foo.md|D:\\Luke\\dev\\foo.md",
            f"rc={p_fb.returncode} out={p_fb.stdout!r} err={p_fb.stderr!r}",
        )

        # The shared opener's exit 1 or 3 must reach the caller as exit 1.
        opener = stub / "python3"
        for status in (1, 3):
            _make_exec(opener, f"#!/bin/sh\nexit {status}\n")
            rc, out, err, calls = _run_show(["CLAUDE.md"], stub)
            check(f"shared opener exit {status} makes show.sh exit 1", rc == 1,
                  f"rc={rc} out={out!r} err={err!r} calls={calls!r}")

    print(f"\n  {ok}/{ok + fail} passed")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
