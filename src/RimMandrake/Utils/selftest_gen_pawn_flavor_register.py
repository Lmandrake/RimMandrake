#!/usr/bin/env python3
"""Offline selftest for gen_pawn_flavor_register.py output directory creation and decisions guard.

Verifies:
  1 main() succeeds when OUT_DIR does not yet exist, creating OUT_DIR before write_prefill()
    and emitting both the prefill decisions JSON and the HTML sheet.
  2 main() refuses to overwrite an owner-saved decisions JSON carrying savedAt.

    python3 src/RimMandrake/Utils/selftest_gen_pawn_flavor_register.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_pawn_flavor_register as G  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else "  [%s]" % detail)))
    if not cond:
        FAILS.append(name)


def run_main_in(out_dir, argv=None):
    orig = (G.OUT_DIR, G.HTML_OUT, G.DEC_OUT, list(sys.argv))
    G.OUT_DIR = out_dir
    G.HTML_OUT = os.path.join(out_dir, "pawn_flavor_register.html")
    G.DEC_OUT = os.path.join(out_dir, "pawn_flavor_register.decisions.json")
    sys.argv = ["gen_pawn_flavor_register.py"] + list(argv or [])
    try:
        G.main()
    finally:
        G.OUT_DIR, G.HTML_OUT, G.DEC_OUT, sys.argv = orig


def main():
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = os.path.join(tmp, "nested", "review")
        err = None
        try:
            run_main_in(out_dir)
        except Exception as exc:  # noqa: BLE001
            err = exc
        dec_path = os.path.join(out_dir, "pawn_flavor_register.decisions.json")
        html_path = os.path.join(out_dir, "pawn_flavor_register.html")
        check("main() creates absent OUT_DIR before writing prefill", err is None, repr(err))
        check("prefill JSON written in newly created OUT_DIR", os.path.isfile(dec_path), dec_path)
        check("HTML sheet written in newly created OUT_DIR", os.path.isfile(html_path), html_path)

        if os.path.isfile(dec_path):
            with open(dec_path, "r", encoding="utf-8") as fh:
                prefill = json.load(fh)
            check("prefill JSON marks prefill=True with rows",
                  prefill.get("prefill") is True and bool(prefill.get("rows")), str(list(prefill)))

            owner_doc = {"savedAt": "2026-12-24T00:00:00Z", "rows": {"keep_me": {"d": "cut", "n": "owner"}}}
            with open(dec_path, "w", encoding="utf-8") as fh:
                json.dump(owner_doc, fh)
            run_main_in(out_dir)
            with open(dec_path, "r", encoding="utf-8") as fh:
                after = json.load(fh)
            check("main() refuses to overwrite decisions file carrying savedAt",
                  after == owner_doc, str(after))

    print("FAILED" if FAILS else "ok")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
