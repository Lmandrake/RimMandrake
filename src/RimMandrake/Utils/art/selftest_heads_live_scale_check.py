#!/usr/bin/env python3
"""Offline selftest for heads_live_scale_check.py.

Proves:
  1. Valid lineup (Baseliner + 4 painted species matching head_envelope.json) exits 0.
  2. Unreachable bridge (RimBridgeError / OSError with a token on record) exits 2 (UNMEASURED), never crashes with exit 1.
  3. Non-humanlike pawns (wild animals/mechanoids with hasGenes=False / intelligence=Animal) and failed jawa/pawn_get
     replies near --at are skipped rather than misclassified as Baseliner.
  4. Missing token, missing subject, and unknown stat exit 2 (UNMEASURED).
  5. Wrong headType, wrong body-size offset, wrong head size, Baseliner sanity violation, and all-1.0 sanity probe exit 1.
"""
import contextlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import heads_live_scale_check as H  # noqa: E402

RENDER = json.load(open(os.path.join(HERE, "head_envelope.json"), encoding="utf-8"))["species_render"]
FAILS = []


def ok(name, cond, detail=""):
    print("%s  %s%s" % ("PASS" if cond else "FAIL", name, (" -- %s" % detail) if (not cond and detail) else ""))
    if not cond:
        FAILS.append(name)


def good_world():
    """Minimal list_pawns + pawn_get + stats matching head_envelope.json."""
    pawns = [
        {"id": "Human1", "x": 70, "z": 70, "dead": False, "hasGenes": True, "intelligence": "Humanlike",
         "xenotype": "Baseliner"},
    ]
    snaps = {
        "Human1": {"success": True, "pawns": [{"xenotype": "Baseliner", "headType": "Male_AverageNormal"}]},
    }
    stats = {
        ("Human1", "SM_HeadSize_Cosmetic"): 1.0,
        ("Human1", "SM_BodySizeOffset"): 0.0,
        ("Human1", "SM_Cosmetic_BodySizeOffset"): 0.0,
    }
    for i, sp in enumerate(H.SPECIES, start=2):
        pid = "Human%d" % i
        w = RENDER[sp]
        pawns.append({"id": pid, "x": 70 + i, "z": 70, "dead": False, "hasGenes": True,
                      "intelligence": "Humanlike", "xenotype": H.XENO[sp]})
        snaps[pid] = {"success": True, "pawns": [{"xenotype": H.XENO[sp], "headType": "RSW_%s_Head" % sp}]}
        stats[(pid, "SM_HeadSize_Cosmetic")] = w["head_size_multiplier"]
        stats[(pid, "SM_BodySizeOffset")] = w["size_offset"]
        stats[(pid, "SM_Cosmetic_BodySizeOffset")] = 0.0
    return pawns, snaps, stats


def run_with_fake(pawns, snaps, stats, *, token="tok", connect_err=None, argv=None):
    class FakeBridge:
        def __init__(self, host=None, port=None, token=None):
            pass

        def __enter__(self):
            if connect_err is not None:
                raise connect_err
            return self

        def __exit__(self, *exc):
            return False

        def call(self, tool, params=None, check=True):
            params = params or {}
            if tool == "jawa/list_pawns":
                return {"success": True, "pawns": pawns}
            if tool == "jawa/pawn_get":
                return snaps.get(params.get("pawn"), {"success": False, "message": "not found"})
            if tool == "jawa/static_call":
                pid, sname = params["args"].split("|")[:2]
                v = stats.get((pid, sname))
                if v is None:
                    return {"success": False, "message": "unknown stat " + sname}
                if isinstance(v, Exception):
                    raise v
                return {"success": True, "result": str(v)}
            return {"success": False, "message": "unexpected tool " + tool}

    orig_resolve = H.rc.resolve_endpoint
    orig_bridge = H.rc.RimBridge
    orig_argv = sys.argv
    buf = io.StringIO()
    try:
        H.rc.resolve_endpoint = lambda: ("127.0.0.1", 8765, token)
        H.rc.RimBridge = FakeBridge
        sys.argv = ["heads_live_scale_check.py"] + (argv if argv is not None else ["--no-stage"])
        with contextlib.redirect_stdout(buf):
            code = H.main()
        return code, buf.getvalue()
    except BaseException as exc:
        return "EXC:%s:%s" % (type(exc).__name__, exc), buf.getvalue()
    finally:
        H.rc.resolve_endpoint = orig_resolve
        H.rc.RimBridge = orig_bridge
        sys.argv = orig_argv


def main():
    # 1. Good lineup -> PASS (0)
    p, sn, st = good_world()
    code, out = run_with_fake(p, sn, st)
    ok("valid lineup passes (exit 0)", code == 0 and "PASS" in out, "code=%r out=%r" % (code, out[-200:]))

    # 2. Unreachable bridge (stale token in Player.log) -> UNMEASURED (2), never uncaught exception
    code, out = run_with_fake(p, sn, st, connect_err=H.rc.RimBridgeError("cannot reach bridge"))
    ok("unreachable bridge returns exit 2 UNMEASURED", code == 2 and "UNMEASURED" in out, "code=%r out=%r" % (code, out))

    code, out = run_with_fake(p, sn, st, connect_err=OSError("connection refused"))
    ok("socket OSError returns exit 2 UNMEASURED", code == 2 and "UNMEASURED" in out, "code=%r out=%r" % (code, out))

    # 3. Wild animal near --at must NOT steal the Baseliner slot
    p, sn, st = good_world()
    animal = {"id": "Hare99", "x": 70, "z": 70, "dead": False, "hasGenes": False,
              "intelligence": "Animal", "xenotype": None}
    p.insert(0, animal)
    sn["Hare99"] = {"success": True, "pawns": [{"xenotype": None, "headType": None}]}
    st[("Hare99", "SM_HeadSize_Cosmetic")] = 1.0
    st[("Hare99", "SM_BodySizeOffset")] = 0.5
    st[("Hare99", "SM_Cosmetic_BodySizeOffset")] = 0.0
    code, out = run_with_fake(p, sn, st)
    ok("wild animal near --at is skipped, real Baseliner passes", code == 0 and "PASS" in out,
       "code=%r out=%r" % (code, out[-200:]))

    # 4. Failed jawa/pawn_get reply near --at must NOT be misread as Baseliner
    p, sn, st = good_world()
    ghost = {"id": "Ghost88", "x": 70, "z": 70, "dead": False, "hasGenes": True,
             "intelligence": "Humanlike", "xenotype": None}
    p.insert(0, ghost)
    sn["Ghost88"] = {"success": False, "message": "pawn despawned"}
    st[("Ghost88", "SM_HeadSize_Cosmetic")] = 1.0
    st[("Ghost88", "SM_BodySizeOffset")] = 0.4
    st[("Ghost88", "SM_Cosmetic_BodySizeOffset")] = 0.0
    code, out = run_with_fake(p, sn, st)
    ok("failed pawn_get reply is skipped, real Baseliner passes", code == 0 and "PASS" in out,
       "code=%r out=%r" % (code, out[-200:]))

    # 5. Missing token -> UNMEASURED (2)
    p, sn, st = good_world()
    code, out = run_with_fake(p, sn, st, token="")
    ok("missing token returns exit 2 UNMEASURED", code == 2 and "UNMEASURED" in out, "code=%r" % (code,))

    # 6. Missing subject -> UNMEASURED (2)
    p, sn, st = good_world()
    p = [x for x in p if x["id"] != "Human2"]
    code, out = run_with_fake(p, sn, st)
    ok("missing Lasat returns exit 2 UNMEASURED", code == 2 and "UNMEASURED" in out, "code=%r" % (code,))

    # 7. Unknown stat -> UNMEASURED (2)
    p, sn, st = good_world()
    del st[("Human2", "SM_HeadSize_Cosmetic")]
    code, out = run_with_fake(p, sn, st)
    ok("unknown stat returns exit 2 UNMEASURED", code == 2 and "UNMEASURED" in out, "code=%r" % (code,))

    # 8. Wrong headType -> FAIL (1)
    p, sn, st = good_world()
    sn["Human2"] = {"success": True, "pawns": [{"xenotype": H.XENO["Lasat"], "headType": "Male_AverageNormal"}]}
    code, out = run_with_fake(p, sn, st)
    ok("wrong headType fails (exit 1)", code == 1 and "FAIL" in out, "code=%r" % (code,))

    # 9. Wrong body-size offset -> FAIL (1)
    p, sn, st = good_world()
    st[("Human2", "SM_BodySizeOffset")] = 0.0
    code, out = run_with_fake(p, sn, st)
    ok("wrong body-size offset fails (exit 1)", code == 1 and "FAIL" in out, "code=%r" % (code,))

    # 10. Wrong head size multiplier -> FAIL (1)
    p, sn, st = good_world()
    st[("Human2", "SM_HeadSize_Cosmetic")] = 1.0
    code, out = run_with_fake(p, sn, st)
    ok("wrong head size multiplier fails (exit 1)", code == 1 and "FAIL" in out, "code=%r" % (code,))

    # 11. Baseliner with species head fails (exit 1)
    p, sn, st = good_world()
    sn["Human1"] = {"success": True, "pawns": [{"xenotype": "Baseliner", "headType": "RSW_Lasat_Head"}]}
    code, out = run_with_fake(p, sn, st)
    ok("Baseliner drawing species head fails (exit 1)", code == 1 and "FAIL" in out, "code=%r" % (code,))

    # 12. All species read head size 1.0 -> sanity probe fires (exit 1)
    p, sn, st = good_world()
    for i in range(2, 2 + len(H.SPECIES)):
        st[("Human%d" % i, "SM_HeadSize_Cosmetic")] = 1.0
    code, out = run_with_fake(p, sn, st)
    ok("all-1.0 sanity probe fires (exit 1)", code == 1 and "sanity probe" in out, "code=%r out=%r" % (code, out[-200:]))

    print("RESULT: %s (%d/%d passed)" % ("FAIL" if FAILS else "PASS", 13 - len(FAILS), 13))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
