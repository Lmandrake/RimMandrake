#!/usr/bin/env python3
"""selftest_rimbridge_server_wait.py - a bridge tool that waits on its own wall budget (jawa/order_pawn's
timeoutSeconds, jawa/artboard_capture's timeoutMs, ...) is read for that budget, and the client's socket timeout for the
call covers it (HARNESS_REPAIR_CAUSE_DE655A6A). No socket: RimBridge._request is replaced per case.

The defect: Pyrelands' burn_line chain ordered colonists to shelter with jawa/order_pawn timeoutSeconds=50, and the
client cut the call at its own 30 s socket timeout (only jawa/safe_advance's timeoutMs stretched it). The cut call was
left with an UNKNOWN outcome; every later mutation was refused, and so was the pure read jawa/pawn_need action=list, which
raised out of the chain and lost the whole job's sheet (testq J20261210T214537Z-095b45, INVALID/HARNESS).

The table SERVER_WAITS is checked against the C# [Tool] source, so a new waiting tool or a changed default reddens here.
"""
import atexit
import os
import re
import shutil
import sys
import tempfile
import time

_TMP = tempfile.mkdtemp(prefix="st_selftest_rimbridge_server_wait_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["TMPDIR"] = tempfile.tempdir = _TMP
os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(_TMP, "bridge_calls.jsonl")
os.environ["RIMBRIDGE_SESSION_LOG"] = ""
os.environ["RIMFLOW_DRIVER_LOCK"] = os.path.join(_TMP, "no_driver_lock.json")   # a real holder must not redden this
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rimbridge_client as C  # noqa: E402

TOOLS_DIR = os.path.join(HERE, "..", "bridgetools", "JawaBench.BridgeTools")
WAITS = getattr(C, "SERVER_WAITS", {})
FAILS = []


def check(ok, msg):
    print("%-5s %s" % ("ok" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def probe(tool, params, full=30.0, connect=5.0, left_s=None):
    """-> (timeout seen during the call, params sent, timeout after) for one call."""
    if left_s is None:
        os.environ.pop(C.DEADLINE_ENV, None)
    else:
        os.environ[C.DEADLINE_ENV] = "%.3f" % (time.time() + left_s)
    b = C.RimBridge(token="t", timeout=full, connect_timeout=connect)
    seen = {}

    def req(method, p=None):
        seen["t"], seen["args"] = b.timeout, (p or {}).get("arguments")
        return {"success": True}
    b._request = req
    b.call(tool, params, check=False)
    for x in C.outstanding_indeterminate():
        C.reconcile_resolve(x["cid"], "not-applied", "selftest")
    os.environ.pop(C.DEADLINE_ENV, None)
    return seen.get("t"), seen.get("args"), b.timeout


def cs_waits():
    """-> {tool: (param, default)} for every C# [Tool] whose signature takes int timeoutSeconds or int timeoutMs."""
    out = {}
    for fn in sorted(os.listdir(TOOLS_DIR)):
        if not fn.endswith(".cs"):
            continue
        with open(os.path.join(TOOLS_DIR, fn), encoding="utf-8") as fh:
            src = fh.read()
        for m in re.finditer(r'\[Tool\(\s*"([^"]+)"', src):
            body = src[m.end():m.end() + 12000]
            sig_end = body.find("{\n")   # the method body starts after its signature
            sig = body[:sig_end if sig_end > 0 else len(body)]
            w = re.search(r"\bint (timeoutSeconds|timeoutMs)\s*=\s*(\d+)", sig)
            if w:
                out[m.group(1)] = (w.group(1), int(w.group(2)))
    return out


def t_the_call_covers_the_servers_own_wait():
    # the incident, replayed: the shelter order of Pyrelands' _r6_shelter
    t, args, after = probe("jawa/order_pawn", {"pawnId": "a,b,c", "x": 10, "z": 10, "waitTicks": 2500,
                                               "timeoutSeconds": 50, "stopOnArrival": True}, connect=10.0)
    check(t is not None and t >= 50 + 30 and after == 30.0,
          "order_pawn timeoutSeconds=50 on a 30 s client: the call's timeout covers 50 s + one 30 s call limit (%s), 30 s after (%s)"
          % (t, after))
    t, _, _ = probe("jawa/order_pawn", {"pawnId": "a", "x": 1, "z": 1})
    check(t is not None and t >= 30 + 30, "order_pawn with its default 30 s wait: timeout covers it (%s)" % t)
    t, _, _ = probe("jawa/order_pawn", {"pawnId": "a", "x": 1, "z": 1, "timeoutSeconds": 999})
    check(t == 300 + 30, "order_pawn: the 300 s server cap bounds the stretch (%s)" % t)
    t, _, _ = probe("jawa/pawn_flight", {"pawnId": "a"})
    check(t is not None and t >= 60 + 30, "pawn_flight's default 60 s wait is covered (%s)" % t)
    t, _, _ = probe("jawa/artboard_capture", {"timeoutMs": 500000})
    check(t is not None and 120 + 30 <= t < 200, "artboard_capture: the server's 120000 ms clamp bounds the stretch (%s)" % t)
    t, _, after = probe("jawa/run_scenes", {"timeoutMs": 500000})
    check(t is not None and t >= 500 + 30 and after == 30.0,
          "run_scenes: a 500 s wait gets another 30 s for the call (%s), 30 s after (%s)" % (t, after))


def t_a_short_server_wait_never_shrinks_the_call():
    t, _, _ = probe("jawa/spawn_pawn", {"kind": "Hare", "timeoutSeconds": 999})
    check(t == 30.0, "a tool with no server wait keeps the client timeout, whatever it is passed (%s)" % t)
    t, _, _ = probe("jawa/order_pawn", {"pawnId": "a", "x": 1, "z": 1, "timeoutSeconds": 5}, full=600.0)
    check(t == 600.0, "a short server wait never shrinks a longer client timeout (%s)" % t)


def t_the_deadline_clamps_the_server_wait_with_the_call():
    # under a kill deadline the server wait is clamped with the call, so the game gives up before the client does
    t, args, after = probe("jawa/order_pawn", {"pawnId": "a", "x": 1, "z": 1, "timeoutSeconds": 50}, left_s=60)
    sent = (args or {}).get("timeoutSeconds")
    check(t is not None and t <= 60 - 5 - C.DEADLINE_MARGIN_S + 1 and sent is not None and sent + 5 <= t + 1
          and after == 30.0,
          "60 s to the deadline: call clamped (%.1f s) and timeoutSeconds sent (%s) fits inside it" % (t or 0, sent))
    t, args, _ = probe("jawa/order_pawn", {"pawnId": "a", "x": 1, "z": 1}, left_s=48)
    sent = (args or {}).get("timeoutSeconds")
    check(t is not None and sent is not None and sent + 5 <= t + 1,
          "a defaulted wait is clamped too, by sending timeoutSeconds (%s) under the call's %.1f s" % (sent, t or 0))


def t_the_wait_table_matches_the_csharp_tools():
    cs = cs_waits()
    cs.pop("jawa/safe_advance", None)    # its start wait is stretched by its own rule (action=start, timeoutMs given)
    missing = sorted(k for k in cs if k not in WAITS)
    wrong = sorted(k for k in cs if k in WAITS and tuple(WAITS[k][:2]) != cs[k])
    extra = sorted(k for k in WAITS if k not in cs)
    check(len(cs) >= 9 and not missing and not wrong and not extra,
          "SERVER_WAITS matches the %d C# waiting tools: missing %s, wrong default %s, not in C# %s"
          % (len(cs), missing, [(k, WAITS[k][:2], cs[k]) for k in wrong], extra))


def t_a_pawn_need_list_is_a_read():
    # a pure read stays a read while an earlier call is UNKNOWN (the job lost its sheet on this refusal)
    b = C.RimBridge(token="t")
    check(b.looks_read_only("jawa/pawn_need", {"pawn": "p", "action": "list"})
          and b.looks_read_only("jawa/pawn_need", {"pawn": "p"})
          and not b.looks_read_only("jawa/pawn_need", {"pawn": "p", "action": "need", "need": "Food", "level": 1})
          and not b.looks_read_only("jawa/pawn_need", {"pawn": "p", "action": "thought", "thought": "AteFine"}),
          "jawa/pawn_need list (and its default action) reads; need and thought still mutate")
    # scene_telemetry.check_needs reads each staged pawn's break line after the scene's calls (JawaBenchNeedsTools: READ ONLY)
    check(b.looks_read_only("jawa/pawn_break_thresholds", {"pawn": "p"}), "jawa/pawn_break_thresholds reads")


def main():
    for fn in (t_the_call_covers_the_servers_own_wait, t_a_short_server_wait_never_shrinks_the_call,
               t_the_deadline_clamps_the_server_wait_with_the_call, t_the_wait_table_matches_the_csharp_tools,
               t_a_pawn_need_list_is_a_read):
        fn()
    if FAILS:
        print("%d FAILED" % len(FAILS))
        return 1
    print("selftest_rimbridge_server_wait: all ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
