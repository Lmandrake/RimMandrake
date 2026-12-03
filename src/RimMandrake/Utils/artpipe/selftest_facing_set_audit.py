#!/usr/bin/env python3
"""Offline selftest for artpipe/facing_set_audit.py.

Exercises --set resolution (absolute/relative dirs and glob prefixes, missing
arg) and the metric + viewpoint gates on synthetic RGBA PNGs with no LLM calls.
"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import facing_set_audit as F  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else f"  -- {detail}"))
    if not ok:
        FAILS.append(name)


def make_sprite(path, size=(64, 64), box=(16, 16, 48, 52), color=(140, 120, 100, 255),
                corner_alpha=0, extra_dot=None):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    px = im.load()
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        for x in range(x0, x1):
            px[x, y] = color
    if extra_dot is not None:
        px[extra_dot[0], extra_dot[1]] = extra_dot[2]
    if corner_alpha:
        px[0, 0] = (color[0], color[1], color[2], corner_alpha)
    im.save(path)


def run_main(argv):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = F.main(["facing_set_audit.py"] + list(argv))
        return rc, buf.getvalue(), None
    except Exception as exc:  # noqa: BLE001
        return -1, buf.getvalue(), exc


def make_clean_set(root, prefix="beast"):
    # Slightly distinct pixel per facing so sha256 differs while metrics stay well within thresholds.
    n = Path(root) / f"{prefix}_north.png"
    s = Path(root) / f"{prefix}_south.png"
    e = Path(root) / f"{prefix}_east.png"
    make_sprite(n, extra_dot=(20, 20, (141, 120, 100, 255)))
    make_sprite(s, extra_dot=(21, 20, (140, 121, 100, 255)))
    make_sprite(e, extra_dot=(22, 20, (140, 120, 101, 255)))
    return n, s, e


def test_set_resolution():
    with tempfile.TemporaryDirectory() as td:
        make_clean_set(td, "bantha")

        rc, out, exc = run_main(["--no-llm", "--set", td])
        check("--set <abs-dir> resolves facings and passes", rc == 0 and exc is None,
              "rc=%s exc=%r out=%s" % (rc, exc, out[-200:]))

        rc, out, exc = run_main(["--no-llm", "--set", os.path.join(td, "bantha")])
        check("--set <abs-prefix> resolves facings and passes", rc == 0 and exc is None,
              "rc=%s exc=%r out=%s" % (rc, exc, out[-200:]))

        cwd = os.getcwd()
        try:
            os.chdir(td)
            rc, out, exc = run_main(["--no-llm", "--set", "."])
            check("--set <rel-dir> resolves facings and passes", rc == 0 and exc is None,
                  "rc=%s exc=%r" % (rc, exc))
            rc, out, exc = run_main(["--no-llm", "--set", "bantha"])
            check("--set <rel-prefix> resolves facings and passes", rc == 0 and exc is None,
                  "rc=%s exc=%r" % (rc, exc))
        finally:
            os.chdir(cwd)

        chosen = Path(td) / "chosen"
        chosen.mkdir()
        north, _, _ = make_clean_set(td, "chosen_sibling")
        (chosen / "face_north.png").write_bytes(Path(north).read_bytes())
        rc, out, exc = run_main(["--no-llm", "--set", str(chosen)])
        check("--set directory refuses sets missing facings even when siblings share its prefix",
              rc == 2 and exc is None and "need at least two facings" in out, (rc, out, exc))

        rc, out, exc = run_main(["--no-llm", "--set"])
        check("--set without a value exits 2 cleanly (no IndexError)", rc == 2 and exc is None,
              "rc=%s exc=%r" % (rc, exc))


def test_metric_gates():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # Transposed canvas (64x80 vs 80x64) is allowed.
        n, s, e = td / "t_north.png", td / "t_south.png", td / "t_east.png"
        make_sprite(n, size=(64, 80), box=(16, 20, 48, 60), extra_dot=(20, 22, (141, 120, 100, 255)))
        make_sprite(s, size=(64, 80), box=(16, 20, 48, 60), extra_dot=(21, 22, (140, 121, 100, 255)))
        make_sprite(e, size=(80, 64), box=(20, 16, 60, 48), extra_dot=(22, 22, (140, 120, 101, 255)))
        rc, out, exc = run_main(["--no-llm", str(n), str(s), str(e)])
        check("transposed canvas sizes pass", rc == 0 and exc is None, out[-200:])

        # Non-transposed canvas mismatch flags.
        bad_c = td / "t_west.png"
        make_sprite(bad_c, size=(64, 64), box=(16, 16, 48, 48))
        rc, out, _ = run_main(["--no-llm", str(n), str(bad_c)])
        check("non-transposed canvas mismatch flags (exit 1)", rc == 1 and "canvas sizes differ" in out, out[-200:])

        # Byte-identical facings flag.
        a, b = td / "dup_north.png", td / "dup_south.png"
        make_sprite(a)
        make_sprite(b)
        rc, out, _ = run_main(["--no-llm", str(a), str(b)])
        check("byte-identical facings flag", rc == 1 and "BYTE-IDENTICAL" in out, out[-200:])

        # Corner not transparent flags.
        c1, c2 = td / "cor_north.png", td / "cor_south.png"
        make_sprite(c1, corner_alpha=255)
        make_sprite(c2, extra_dot=(20, 20, (141, 120, 100, 255)))
        rc, out, _ = run_main(["--no-llm", str(c1), str(c2)])
        check("opaque corner flags", rc == 1 and "corner not transparent" in out, out[-200:])

        # Palette distance > 40 flags.
        p1, p2 = td / "pal_north.png", td / "pal_south.png"
        make_sprite(p1, color=(20, 20, 20, 255))
        make_sprite(p2, color=(220, 220, 220, 255))
        rc, out, _ = run_main(["--no-llm", str(p1), str(p2)])
        check("palette distance > 40 flags", rc == 1 and "palette distance" in out, out[-200:])

        # Size spread > 15% flags.
        s1, s2 = td / "sz_north.png", td / "sz_south.png"
        make_sprite(s1, box=(16, 16, 48, 48))
        make_sprite(s2, box=(22, 22, 40, 40))
        rc, out, _ = run_main(["--no-llm", str(s1), str(s2)])
        check("size spread > 15% flags", rc == 1 and "size spread" in out, out[-200:])

        # Bottom-anchor drift > 12% flags.
        d1, d2 = td / "dr_north.png", td / "dr_south.png"
        make_sprite(d1, box=(16, 4, 48, 36))
        make_sprite(d2, box=(16, 28, 48, 60))
        rc, out, _ = run_main(["--no-llm", str(d1), str(d2)])
        check("bottom-anchor drift > 12% flags", rc == 1 and "bottom-anchor drift" in out, out[-200:])


def test_viewpoint_south():
    with tempfile.TemporaryDirectory() as td:
        n, s, e = make_clean_set(td, "dewback")

        def fake_run(stdout, rc=0):
            return subprocess.CompletedProcess([], rc, stdout, "")

        with patch.object(F.subprocess, "run", return_value=fake_run("OVERHEAD\n")):
            rc, out, _ = run_main([str(n), str(s), str(e)])
        check("viewpoint OVERHEAD is advisory only (exit 0)", rc == 0 and "ADVISORY" in out, out[-200:])

        with patch.object(F.subprocess, "run", return_value=fake_run("EYELEVEL.\n")):
            check("viewpoint_south tolerates trailing punctuation on EYELEVEL.",
                  F.viewpoint_south(str(s)) == "EYELEVEL", F.viewpoint_south(str(s)))

        with patch.object(F.subprocess, "run", return_value=fake_run("error: EYELEVEL", rc=1)):
            check("viewpoint_south returns UNMEASURED on non-zero claude exit",
                  F.viewpoint_south(str(s)) == "UNMEASURED", F.viewpoint_south(str(s)))

        with patch.object(F.subprocess, "run", return_value=fake_run("", rc=1)):
            rc, out, _ = run_main([str(n), str(s), str(e)])
        check("viewpoint UNMEASURED is a blocking FLAG (exit 1)",
              rc == 1 and "UNMEASURED" in out, out[-200:])


def main():
    test_set_resolution()
    test_metric_gates()
    test_viewpoint_south()
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
