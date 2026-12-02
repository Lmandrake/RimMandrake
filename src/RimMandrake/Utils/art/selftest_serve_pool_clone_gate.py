#!/usr/bin/env python3
"""selftest_serve_pool_clone_gate.py — serve_gated.py refuses a sheet in a helper's clone (pool or rm/scratch).

Page: design/specs/2026-11-28-serve-off-helper-clones/boundary.md; item
RIMMANDRAKE_SERVE_HELPER_SHEETS_OFF_POOL_CLONES_TWO_PINNED_TODAY. On 2026-11-22 two sheets served from pool clones pinned
those clones for as long as the owner could click (his picks write the tracked decisions.json there).
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import serve_gated as SV  # noqa: E402

SHEET = "Transient/review/a_sheet.html"
PAGE = '<html><head><title>x</title></head><body><p>x</p></body></html>'
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def quiet(fn, *a):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = fn(*a)
    return rc, err.getvalue()


@contextlib.contextmanager
def fake_pool():
    t = Path(tempfile.mkdtemp(prefix="st_pool_gate_"))
    old = os.environ.get("RM_POOL_ROOT")
    os.environ["RM_POOL_ROOT"] = str(t)
    try:
        (t / "Z.det").mkdir()
        yield t / "Z.det"
    finally:
        if old is None:
            os.environ.pop("RM_POOL_ROOT", None)
        else:
            os.environ["RM_POOL_ROOT"] = old
        shutil.rmtree(t, True)


def t_sheet_in_a_pool_clone_is_refused():
    for where in ("/home/mandrake/rm/runs/clones/X.det",):
        rc, _ = quiet(SV.pool_clone_gate, Path(where) / SHEET)
        check(f"a sheet in the pool clone {where} is refused", rc == 4, f"rc={rc}")


def t_sheet_in_a_scratch_clone_is_refused():
    rc, _ = quiet(SV.pool_clone_gate, Path("/home/mandrake/rm/scratch/BENCH/Y") / SHEET)
    check("a sheet in a helper clone under rm/scratch is refused", rc == 4, f"rc={rc}")


def t_sheet_in_a_seat_clone_passes():
    rc, err = quiet(SV.pool_clone_gate, Path("/home/mandrake/rm/bench") / SHEET)
    check("a sheet in the seat clone passes", rc == 0 and not err, f"rc={rc} {err!r}")


def t_pool_root_read_at_call_time():
    with fake_pool() as clone:
        rc, _ = quiet(SV.pool_clone_gate, clone / SHEET)
        check("the pool root is read at call time (RM_POOL_ROOT)", rc == 4, f"rc={rc}")
        old = Path.cwd()
        os.chdir(clone)
        try:
            rc, _ = quiet(SV.pool_clone_gate, Path(SHEET))
        finally:
            os.chdir(old)
        check("a relative --sheet inside a pool clone is refused", rc == 4, f"rc={rc}")


def t_refusal_names_the_seat_clone_route():
    rc, err = quiet(SV.pool_clone_gate, Path("/home/mandrake/rm/runs/clones/X.det") / SHEET)
    check("the refusal names publish, the seat clone and serve_gated there",
          rc == 4 and "./publish" in err and "/home/mandrake/rm/bench" in err and "serve_gated.py there" in err, repr(err))


def t_both_routes_refuse_before_any_other_gate():
    with fake_pool() as clone:
        art = clone / "x_sheet.html"
        art.write_text(PAGE)
        rc, err = quiet(SV.main, ["--no-open", "--sheet", str(art)])
        check("main() refuses an art sheet in a pool clone with the pool reason", rc == 4 and "helper's clone" in err,
              f"rc={rc} {err!r}")
        nonart = clone / "n_sheet.html"
        nonart.write_text(PAGE.replace("<head>", '<head><meta name="sheet-kind" content="non-art">'))
        rc, err = quiet(SV.main, ["--no-open", "--sheet", str(nonart), "--decisions", str(nonart) + ".json"])
        check("main() refuses a non-art sheet in a pool clone with the pool reason", rc == 4 and "helper's clone" in err,
              f"rc={rc} {err!r}")


def t_roots_unreadable_is_could_not_look():
    real = SV.helper_clone_roots

    def broken():
        raise RuntimeError("planted")
    SV.helper_clone_roots = broken
    try:
        rc, err = quiet(SV.pool_clone_gate, Path("/home/mandrake/rm/bench") / SHEET)
    finally:
        SV.helper_clone_roots = real
    check("unreadable roots answer 5 and name the cause, never serve", rc == 5 and "planted" in err, f"rc={rc} {err!r}")


def main():
    saved = {k: os.environ.pop(k, None) for k in ("RM_POOL_ROOT", "RM_SCRATCH_ROOT")}
    try:
        t_sheet_in_a_pool_clone_is_refused()
        t_sheet_in_a_scratch_clone_is_refused()
        t_sheet_in_a_seat_clone_passes()
        t_pool_root_read_at_call_time()
        t_refusal_names_the_seat_clone_route()
        t_both_routes_refuse_before_any_other_gate()
        t_roots_unreadable_is_could_not_look()
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    print("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
