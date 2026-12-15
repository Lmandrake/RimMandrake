#!/usr/bin/env python3
"""selftest_rimbridge_call_limit.py - the bridge client's call limit obeys the standing ruling on limits, and a dead game is
found by a liveness reading, not by a short limit on a slow call (RIMMANDRAKE_FIX_BRIDGE_CLIENT_THIRTY_SECOND_LIMIT_CUTS_SLOW_CALLS).

The defect: RimBridge() held every call to 30 s. The longest measured bridge call is 60.001 s (time_budget.CLASSES
"bridge_call"), so a 50 s jawa/order_pawn was cut, left an UNKNOWN outcome, and lost a whole test sheet. The ruling: a
fixed limit is at least FACTOR (10) times the longest measured run. A short limit was also the only thing that found a dead
bridge quickly; now a read that gets no byte for LIVENESS_SLICE_S asks the process list whether the game still runs.
Real sockets (a socketpair), a scaled slice; nothing waits for 15 s.
"""
import ast
import atexit
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time

_TMP = tempfile.mkdtemp(prefix="st_selftest_rimbridge_call_limit_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["TMPDIR"] = tempfile.tempdir = _TMP
os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(_TMP, "bridge_calls.jsonl")
os.environ["RIMBRIDGE_SESSION_LOG"] = ""
os.environ["RIMBRIDGE_ALIVE_PROBE"] = "off"       # the message probe of a timed-out call; the cases set _peer_alive themselves
os.environ["RIMFLOW_DRIVER_LOCK"] = os.path.join(_TMP, "no_driver_lock.json")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rimbridge_client as C  # noqa: E402
import time_budget  # noqa: E402

FAILS = []


def check(ok, msg):
    print("%-5s %s" % ("ok" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def frame(obj):
    body = json.dumps(obj).encode()
    return b"Content-Length: %d\r\n\r\n" % len(body) + body


def read_request(sock):
    buf = b""
    while b"\r\n\r\n" not in buf:
        buf += sock.recv(4096)
    head, rest = buf.split(b"\r\n\r\n", 1)
    n = int([l for l in head.decode().split("\r\n") if l.lower().startswith("content-length")][0].split(":")[1])
    while len(rest) < n:
        rest += sock.recv(4096)
    return json.loads(rest[:n])


def pair(timeout, slice_s=None, alive=None):
    """-> (client on one end of a socketpair, the server's end). `alive` replaces the liveness reading."""
    a, b = socket.socketpair()
    c = C.RimBridge(token="t", timeout=timeout)
    c.sock = a
    if alive is not None:
        c._peer_alive = alive
    return c, b


def t_the_default_limit_is_ten_times_the_longest_measured_call():
    cls = time_budget.CLASSES["bridge_call"]
    b = C.RimBridge(token="t")
    check(b.timeout == time_budget.BRIDGE_CALL_S and b.timeout >= time_budget.FACTOR * cls["longest_s"]
          and cls["longest_s"] >= 60.0,
          "RimBridge() holds a call %s s: at least %d x the longest measured call (%s s)"
          % (b.timeout, time_budget.FACTOR, cls["longest_s"]))
    check(b.timeout > 50 + 5, "the default limit is past a 50 s order_pawn and its 5 s connect (%s)" % b.timeout)


def t_the_work_after_a_tools_own_wait_gets_a_call_limit():
    seen = {}

    def run(full, tool, params):
        # Only the request of `tool` itself is read: a load or a new game is followed by site_watch's quiet reading
        # (d3834a6cf6), whose own requests run at the client's plain limit and must not overwrite the reading.
        b = C.RimBridge(token="t", timeout=full)
        b._request = lambda method, p=None: ((p or {}).get("name") == tool and seen.__setitem__("t", b.timeout)) \
            or {"success": True}
        os.environ.pop(C.DEADLINE_ENV, None)
        b.call(tool, params, check=False)
        return seen["t"]
    # A 30 s client is a caller's own short limit, held under the 900 s default (time_budget.BRIDGE_CALL_S) on purpose:
    # it is the client whose limit would cut the tool's own wait, so only it shows the raise.
    t = run(30.0, "jawa/order_pawn", {"pawnId": "a", "x": 1, "z": 1, "timeoutSeconds": 250})
    check(t >= 250 + 30, "a 30 s client, order_pawn 250 s: the call covers its wait plus one more call limit (%s)" % t)
    t = run(30.0, "rimworld/start_debug_game_ready", {"timeoutMs": 280000, "readiness": "mapData"})
    check(t >= 280 + 30, "a tool outside the wait table that is given timeoutMs: covered the same way (%s)" % t)
    t = run(time_budget.BRIDGE_CALL_S, "jawa/order_pawn", {"pawnId": "a", "x": 1, "z": 1, "timeoutSeconds": 250})
    check(t == time_budget.BRIDGE_CALL_S, "the default limit already covers a 250 s wait and leaves its 650 s after: not raised (%s)" % t)


def t_a_slow_answer_is_not_cut():
    # the answer comes after 4 slices of silence (the game's liveness unknown): the call waits and gets it
    old = C.LIVENESS_SLICE_S
    C.LIVENESS_SLICE_S = 0.2
    try:
        probes = []
        c, srv = pair(60.0, alive=lambda: probes.append(1) or None)

        def serve():
            req = read_request(srv)
            time.sleep(1.0)
            srv.sendall(frame({"id": req["id"], "type": "response", "result": {"ok": 1}}))
        threading.Thread(target=serve, daemon=True).start()
        t0 = time.time()
        out = c._request("tools/call", {"name": "x"})
        check(out == {"ok": 1} and len(probes) >= 3, "a 1 s silent wait is read in slices (%d liveness readings) and answered: %s"
              % (len(probes), out))
    finally:
        C.LIVENESS_SLICE_S = old


def t_a_dead_game_is_found_in_a_slice_not_at_the_limit():
    old = C.LIVENESS_SLICE_S
    C.LIVENESS_SLICE_S = 0.2
    try:
        c, srv = pair(900.0, alive=lambda: False)
        threading.Thread(target=lambda: read_request(srv), daemon=True).start()
        t0 = time.time()
        err = None
        try:
            c._request("tools/call", {"name": "x"})
        except C.RimBridgeError as ex:
            err = ex
        took = time.time() - t0
        check(err is not None and "game process gone" in str(err) and took < 5 and c.sock is None
              and not str(err).startswith("timed out"),
              "game measured gone: the call ends in %.1f s of a 900 s limit, closed, naming the cause: %s" % (took, err))
    finally:
        C.LIVENESS_SLICE_S = old


def t_an_unknown_liveness_keeps_waiting_until_the_limit():
    old = C.LIVENESS_SLICE_S
    C.LIVENESS_SLICE_S = 0.1
    try:
        c, srv = pair(0.5, alive=lambda: None)
        threading.Thread(target=lambda: read_request(srv), daemon=True).start()
        t0 = time.time()
        err = None
        try:
            c._request("tools/call", {"name": "x"})
        except C.RimBridgeError as ex:
            err = ex
        check(err is not None and str(err).startswith("timed out") and 0.4 < time.time() - t0 < 5,
              "liveness UNKNOWN never ends a call early: only the call limit does (%s)" % err)
    finally:
        C.LIVENESS_SLICE_S = old


def t_the_peer_reading_names_the_game_of_its_port():
    seen = []
    import game_instance
    real = game_instance.running
    game_instance.running = lambda name=None: seen.append(name) or False
    os.environ.pop("RIMBRIDGE_ALIVE_PROBE", None)
    try:
        b = C.RimBridge(port=5175, token="t")
        r1 = b._peer_alive()
        r2 = C.RimBridge(host="10.1.2.3", port=5175, token="t")._peer_alive()
        r3 = C.RimBridge(port=9999, token="t")._peer_alive()
    finally:
        game_instance.running = real
        os.environ["RIMBRIDGE_ALIVE_PROBE"] = "off"
    check(r1 is False and seen == ["b"] and r2 is None and r3 is None,
          "port 5175 asks game b (%s -> %s); a remote host and a port of no game read UNKNOWN (%s, %s)" % (seen, r1, r2, r3))


# callers that keep a short limit on purpose: a probe whose answer IS the finding (a watchdog asking "does the bridge answer in
# 8 s?", a latency bench that measures the slow call). Everything else on the pipeline's paths takes the client's default.
SHORT_ON_PURPOSE = ("belt_watchdog.py", "bridge_latency_bench.py")


def short_bridge_callers(root):
    """-> ["path:line"] of every RimBridge( call under root's Utils and rimflow that passes a literal timeout under the floor."""
    floor = time_budget.FACTOR * time_budget.CLASSES["bridge_call"]["longest_s"]
    out = []
    for top in ("src/RimMandrake/Utils", "src/RimMandrake/rimflow"):
        for dp, _dn, fns in os.walk(os.path.join(root, top)):
            for fn in fns:
                if (not fn.endswith(".py") or fn.startswith(("selftest_", "prove_")) or fn.endswith("_mutants.py")
                        or fn in SHORT_ON_PURPOSE or fn == "rimbridge_client.py"):
                    continue
                path = os.path.join(dp, fn)
                with open(path, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read(), filename=path)
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call):
                        continue
                    func = node.func
                    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
                    if name != "RimBridge":
                        continue
                    for keyword in node.keywords:
                        value = keyword.value
                        if (keyword.arg == "timeout" and isinstance(value, ast.Constant)
                                and type(value.value) in (int, float) and value.value < floor):
                            out.append("%s:%d" % (os.path.relpath(path, root), node.lineno))
    return sorted(out)


def t_no_pipeline_caller_keeps_a_limit_under_the_floor():
    root = os.environ.get("RM_SCAN_ROOT") or os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    bad = short_bridge_callers(root)
    check(not bad, "no RimBridge( caller of Utils or rimflow passes a literal timeout under the %.0f s floor: %s"
          % (time_budget.FACTOR * time_budget.CLASSES["bridge_call"]["longest_s"], bad[:6]))
    with tempfile.TemporaryDirectory() as fixture:
        utils = os.path.join(fixture, "src", "RimMandrake", "Utils")
        os.makedirs(utils)
        with open(os.path.join(utils, "caller.py"), "w", encoding="utf-8") as fh:
            fh.write("client = C.RimBridge(\n    timeout=30,\n)\n"
                     "long = RimBridge(timeout=900)\n"
                     "default = RimBridge()\n")
        bad = short_bridge_callers(fixture)
        check(bad == ["src/RimMandrake/Utils/caller.py:1"],
              "the scan flags a multiline short limit and allows long and default limits: %s" % bad)


def main():
    for fn in (t_the_default_limit_is_ten_times_the_longest_measured_call, t_the_work_after_a_tools_own_wait_gets_a_call_limit,
               t_a_slow_answer_is_not_cut, t_a_dead_game_is_found_in_a_slice_not_at_the_limit,
               t_an_unknown_liveness_keeps_waiting_until_the_limit, t_the_peer_reading_names_the_game_of_its_port,
               t_no_pipeline_caller_keeps_a_limit_under_the_floor):
        fn()
    if FAILS:
        print("%d FAILED" % len(FAILS))
        return 1
    print("selftest_rimbridge_call_limit: all ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
