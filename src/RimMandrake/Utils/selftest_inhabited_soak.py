#!/usr/bin/env python3
"""Offline selftest for inhabited_soak.py (no live RimWorld required).

Verifies that inhabited_soak.py keeps its documented pass contract:
  - Passing requires non-empty identical report lines AND all three probes
    (Sibling, eye, Abrasive) present.
  - Empty baseline/report or missing probe never exits 0.
  - Failed execute_debug_action returns exit 2 (could not look) and --setup
    refuses to write a broken/unarmed baseline.
"""
import contextlib
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import inhabited_soak as S  # noqa: E402


GOOD_REPORT = (
    "[RimMandrake.Inhabited] ROSTER REPORT  tick=1000  day=0  place=TestPlace tile=42  held=3  alive=3  state=Idle\n"
    "  Pawn0  rel=[Sibling:Colonist]  hediffs=[]  traits=[]\n"
    "  Pawn1  rel=[]  hediffs=[MissingBodyPart(Left eye)]  traits=[Abrasive]\n"
    "  Pawn2  rel=[]  hediffs=[]  traits=[]"
)

MISSING_SIBLING_REPORT = (
    "[RimMandrake.Inhabited] ROSTER REPORT  tick=1000  day=0  place=TestPlace tile=42  held=3  alive=3  state=Idle\n"
    "  Pawn0  rel=[]  hediffs=[]  traits=[]\n"
    "  Pawn1  rel=[]  hediffs=[MissingBodyPart(Left eye)]  traits=[Abrasive]\n"
    "  Pawn2  rel=[]  hediffs=[]  traits=[]"
)

DROPPED_ABRASIVE_REPORT = (
    "[RimMandrake.Inhabited] ROSTER REPORT  tick=1000  day=0  place=TestPlace tile=42  held=3  alive=3  state=Idle\n"
    "  Pawn0  rel=[Sibling:Colonist]  hediffs=[]  traits=[]\n"
    "  Pawn1  rel=[]  hediffs=[MissingBodyPart(Left eye)]  traits=[]\n"
    "  Pawn2  rel=[]  hediffs=[]  traits=[]"
)


class FakeBridge:
    def __init__(self, responses):
        self._responses = responses

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def call(self, method, params):
        if method == "rimworld/get_game_info":
            return {"status": "game_loaded", "ticksGame": 1000}
        if method == "rimworld/list_debug_action_children":
            p = params.get("path")
            if p == "Actions":
                return {"success": True, "children": [{"label": "Inhabited", "path": "Actions/Inhabited"}]}
            if p == "Actions/Inhabited":
                return {
                    "success": True,
                    "children": [
                        {"label": "Create place at current tile", "path": "Actions/Inhabited/Create"},
                        {"label": "Stuff roster (3 pawns)", "path": "Actions/Inhabited/Stuff"},
                        {"label": "Report roster", "path": "Actions/Inhabited/Report"},
                    ],
                }
            return {"success": False, "message": "unknown path"}
        if method == "rimworld/execute_debug_action":
            return self._responses[params["path"]]
        raise AssertionError(f"unexpected bridge call: {method} {params}")


def run_cli(argv, responses):
    orig_resolve = S.resolve_endpoint
    orig_bridge = S.RimBridge
    orig_argv = sys.argv
    buf = io.StringIO()
    err = io.StringIO()
    S.resolve_endpoint = lambda: ("127.0.0.1", 0, "tok")
    S.RimBridge = lambda host, port, token: FakeBridge(responses)
    sys.argv = ["inhabited_soak.py"] + argv
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            try:
                rc = S.main()
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else 1
    finally:
        S.resolve_endpoint = orig_resolve
        S.RimBridge = orig_bridge
        sys.argv = orig_argv
    return rc, buf.getvalue(), err.getvalue()


def main():
    fails = []

    def check(name, cond, detail=""):
        if cond:
            print(f"  ok   {name}")
        else:
            print(f"  FAIL {name}  {detail}")
            fails.append(name)

    with tempfile.TemporaryDirectory() as td:
        # 1. --verify with empty baseline and empty live report must NOT pass
        b_empty = os.path.join(td, "empty.json")
        with open(b_empty, "w", encoding="utf-8") as fh:
            json.dump({"capturedUtc": "2026-12-02T00:00:00Z", "ticksGame": 1000, "steps": [], "report": []}, fh)
        rc, out, _ = run_cli(
            ["--verify", "--baseline", b_empty],
            {"Actions/Inhabited/Report": {"success": True, "effects": {"logs": []}}},
        )
        check("verify fails when baseline and live report are both empty", rc == 1, f"rc={rc} out={out!r}")

        # 2. --verify with identical non-empty reports missing Sibling probe must NOT pass
        b_nosib = os.path.join(td, "nosib.json")
        with open(b_nosib, "w", encoding="utf-8") as fh:
            json.dump(
                {"capturedUtc": "2026-12-02T00:00:00Z", "ticksGame": 1000, "steps": [], "report": [MISSING_SIBLING_REPORT]},
                fh,
            )
        rc, out, _ = run_cli(
            ["--verify", "--baseline", b_nosib],
            {"Actions/Inhabited/Report": {"success": True, "effects": {"logs": [{"message": MISSING_SIBLING_REPORT}]}}},
        )
        check("verify fails when a required probe (Sibling) is missing even if identical", rc == 1, f"rc={rc} out={out!r}")

        # 3. --verify when Report roster fails (success=False) returns 2 (could not look)
        b_good = os.path.join(td, "good_pre.json")
        with open(b_good, "w", encoding="utf-8") as fh:
            json.dump(
                {"capturedUtc": "2026-12-02T00:00:00Z", "ticksGame": 1000, "steps": [], "report": [GOOD_REPORT]},
                fh,
            )
        rc, out, _ = run_cli(
            ["--verify", "--baseline", b_good],
            {"Actions/Inhabited/Report": {"success": False, "message": "boom", "effects": {"logs": []}}},
        )
        check("verify returns 2 when Report roster fails", rc == 2, f"rc={rc} out={out!r}")

        # 4. --setup fails (exit 2) and writes NO baseline when a step returns success=False
        b_failstep = os.path.join(td, "failstep.json")
        rc, out, _ = run_cli(
            ["--setup", "--baseline", b_failstep],
            {
                "Actions/Inhabited/Create": {"success": True, "effects": {"logs": []}},
                "Actions/Inhabited/Stuff": {"success": False, "message": "failed", "effects": {"logs": []}},
                "Actions/Inhabited/Report": {"success": True, "effects": {"logs": [{"message": GOOD_REPORT}]}},
            },
        )
        check("setup returns 2 and writes no baseline when a step fails",
              rc == 2 and not os.path.exists(b_failstep), f"rc={rc} exists={os.path.exists(b_failstep)} out={out!r}")

        # 5. --setup fails (exit 2) and writes NO baseline when report is missing a required probe
        b_unarmed = os.path.join(td, "unarmed.json")
        rc, out, _ = run_cli(
            ["--setup", "--baseline", b_unarmed],
            {
                "Actions/Inhabited/Create": {"success": True, "effects": {"logs": []}},
                "Actions/Inhabited/Stuff": {"success": True, "effects": {"logs": []}},
                "Actions/Inhabited/Report": {"success": True, "effects": {"logs": [{"message": MISSING_SIBLING_REPORT}]}},
            },
        )
        check("setup returns 2 and writes no baseline when Sibling probe is unarmed",
              rc == 2 and not os.path.exists(b_unarmed), f"rc={rc} exists={os.path.exists(b_unarmed)} out={out!r}")

        # 6. Happy path: --setup then --verify with identical armed report passes (exit 0)
        b_ok = os.path.join(td, "ok.json")
        ok_resp = {
            "Actions/Inhabited/Create": {"success": True, "effects": {"logs": []}},
            "Actions/Inhabited/Stuff": {"success": True, "effects": {"logs": []}},
            "Actions/Inhabited/Report": {"success": True, "effects": {"logs": [{"message": GOOD_REPORT}]}},
        }
        rc_s, out_s, _ = run_cli(["--setup", "--baseline", b_ok], ok_resp)
        rc_v, out_v, _ = run_cli(["--verify", "--baseline", b_ok], ok_resp)
        check("happy path setup and verify exit 0",
              rc_s == 0 and os.path.exists(b_ok) and rc_v == 0, f"rc_s={rc_s} rc_v={rc_v}")

        # 7. --verify fails when a probe drops after reload
        rc_d, out_d, _ = run_cli(
            ["--verify", "--baseline", b_ok],
            {"Actions/Inhabited/Report": {"success": True, "effects": {"logs": [{"message": DROPPED_ABRASIVE_REPORT}]}}},
        )
        check("verify fails when Abrasive is dropped after reload", rc_d == 1, f"rc={rc_d} out={out_d!r}")

        # 8. Passing both --setup and --verify is rejected
        rc_both, _, _ = run_cli(["--setup", "--verify", "--baseline", b_ok], ok_resp)
        check("passing both --setup and --verify exits 2", rc_both == 2, f"rc={rc_both}")

    print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
