"""selftest_bridge_evidence.py - every rimbridge_client call leaves evidence, and a lost mutating reply blocks the
next mutation until reconciled (BRIDGE_CALL_EVIDENCE_WIRE_LOST_REPLY_UNKNOWN). Written failing-first. No socket:
RimBridge._request is replaced per case.
"""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_bridge_evidence_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import json
import os
import sys
import tempfile

d = tempfile.mkdtemp()
os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(d, "bridge_calls.jsonl")
os.environ["RIMBRIDGE_SESSION_LOG"] = ""
os.environ["RIMFLOW_DRIVER_LOCK"] = os.path.join(d, "no_driver_lock.json")   # a real holder must not redden this
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rimbridge_client as C  # noqa: E402

LOG = os.environ["RIMBRIDGE_EVIDENCE_LOG"]


def rows():
    with open(LOG) as fh:
        return [json.loads(l) for l in fh if l.strip()]


# Pure reads whose Description begins "Read ..." rather than READ ONLY (bridge code review 2026-12-13,
# read-tools-refused-as-mutations): each was refused as a mutation on a driver crossing or an INDETERMINATE marker.
NAMED_READS = frozenset(("jawa/pawn_stats", "jawa/thing_stats", "jawa/room_get", "jawa/projectile_damage",
                         "jawa/manhunter_preview", "jawa/glow_at", "jawa/thing_ambient_temp", "deepfire/glow_at",
                         "deepfire/comp_coats"))


def companion_reads():
    """-> (tools whose C# Description begins READ ONLY by scene.py's rule, every companion tool name)."""
    import glob
    import re
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import scene
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bridgetools", "JawaBench.BridgeTools", "*.cs")
    pat = re.compile(r'\[Tool\(\s*"([^"]+)"\s*,\s*Description\s*=\s*((?:"(?:[^"\\]|\\.)*"\s*\+?\s*)+)', re.S)
    declared, names = set(), set()
    for f in glob.glob(src):
        with open(f, encoding="utf-8") as fh:
            for m in pat.finditer(fh.read()):
                desc = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2)))
                names.add(m.group(1))
                if scene._read_only({"name": m.group(1), "description": desc}):
                    declared.add(m.group(1))
    return declared, names


def case(name, cond, detail=""):
    print("%-4s %s %s" % ("ok" if cond else "FAIL", name, detail))
    return bool(cond)


def bridge(reply):
    b = C.RimBridge(token="t")

    def req(method, params=None):
        if isinstance(reply, Exception):
            raise reply
        return reply
    b._request = req
    return b


def main():
    good = []
    b = bridge({"success": True, "n": 3})
    b.call("rimworld/get_game_info", check=False)
    r = rows()
    good.append(case("a read call writes start+end with tool, args hash, identity",
                     [x["ev"] for x in r] == ["start", "end"] and r[0]["tool"] == "rimworld/get_game_info" and
                     r[0].get("args_sha256") and r[0].get("pid") and r[1]["status"] == "ok", r))
    good.append(case("an ok end row carries outcome/transport/timeout (folded from obs_events)",
                     r[1].get("outcome") == "ok" and r[1].get("transport") == "ok" and r[1].get("timeout") is False,
                     r[1]))

    b = bridge(C.RimBridgeError("timed out after 30s waiting for the bridge"))
    try:
        b.call("rimworld/get_game_info", check=False)
    except C.RimBridgeError:
        pass
    good.append(case("a lost READ reply is recorded but blocks nothing", rows()[-1]["status"] == "lost" and
                     not C.outstanding_indeterminate(), rows()[-1]))
    good.append(case("a timed-out end row reads outcome=timeout, timeout=True",
                     rows()[-1].get("outcome") == "timeout" and rows()[-1].get("timeout") is True and
                     rows()[-1].get("transport") == "timeout", rows()[-1]))

    b = bridge(C.RimBridgeError("timed out after 30s waiting for the bridge"))
    try:
        b.call("jawa/spawn_pawn", {"kind": "Muffalo"}, check=False)
    except C.RimBridgeError:
        pass
    good.append(case("a lost MUTATING reply is INDETERMINATE", rows()[-1]["status"] == "INDETERMINATE" and
                     len(C.outstanding_indeterminate()) == 1, rows()[-1]))

    b = bridge({"success": True})
    try:
        b.call("jawa/spawn_pawn", {"kind": "Muffalo"}, check=False)
        refused = False
    except C.IndeterminateError as e:
        refused = "reconcile" in str(e)
    good.append(case("the retry (a dependent mutation) is refused until reconciled", refused))
    b.call("rimworld/get_game_info", check=False)
    good.append(case("read-only calls still run while a mutation is indeterminate", rows()[-1]["status"] == "ok"))

    b.call("jawa/companion_handshake", check=False)
    good.append(case("the companion handshake is a read: it runs while a mutation is indeterminate",
                     rows()[-1]["status"] == "ok" and rows()[-2]["tool"] == "jawa/companion_handshake"
                     and not b.looks_read_only("jawa/spawn_pawn"), rows()[-1]))

    reads = ("jawa/map_info", "jawa/thing_graphic", "jawa/thing_explain")
    good.append(case("the map/thing reads a live proof needs pass the read-only guard; a mutation does not",
                     all(b.looks_read_only(t) for t in reads) and not b.looks_read_only("jawa/destroy_batch"), reads))

    declared, named = companion_reads()
    missed = sorted(t for t in declared | NAMED_READS if not b.looks_read_only(t))
    stale = sorted(t for t in C.READ_ONLY_TOOLS if t not in named)
    good.append(case("every companion tool whose C# Description begins READ ONLY (scene.py's decider), and the named "
                     "reads with a plain 'Read ...' description, pass the read-only guard; every READ_ONLY_TOOLS name "
                     "is a companion tool", len(declared) > 10 and not missed and not stale,
                     "declared %d, missed %s, stale %s" % (len(declared), missed, stale)))

    for tool in sorted(NAMED_READS):
        before = len(rows())
        try:
            b.call(tool, check=False)
        except C.IndeterminateError as exc:
            good.append(case("%s runs while a mutation is indeterminate" % tool, False, exc))
            continue
        evidence = rows()[before:]
        good.append(case("%s runs while a mutation is indeterminate" % tool,
                         [row["ev"] for row in evidence] == ["start", "end"] and
                         evidence[0]["tool"] == tool and evidence[0]["cid"] == evidence[1]["cid"] and
                         evidence[1]["status"] == "ok", evidence))

    sc = {"type": "HarmonyLib.Harmony", "method": "HasAnyPatches", "args": "x"}
    good.append(case("a static_call is a mutation unless declared, and declared only for a reviewed pair",
                     not b.looks_read_only("jawa/static_call", sc) and C.read_only_static(sc) is None
                     and C.read_only_static({"type": "Verse.Find", "method": "set_x"}) is not None, sc))
    b.static_reads = True
    good.append(case("a declared reviewed static_call is a read: it runs while a mutation is indeterminate; an "
                     "unreviewed one stays a mutation", b.looks_read_only("jawa/static_call", sc)
                     and not b.looks_read_only("jawa/static_call", {"type": "Verse.Find", "method": "set_x"})))
    b.static_reads = False
    rc = C._main(["--token", "t", "--call", "jawa/static_call", "--read-only-static",
                  "--json", json.dumps({"type": "Verse.Find", "method": "set_x"})])
    good.append(case("CLI: --read-only-static on an unreviewed static_call is refused (exit 3) before any connection",
                     rc == 3, rc))

    cid = C.outstanding_indeterminate()[0]["cid"]
    C.reconcile_resolve(cid, "applied", "get_game_info shows the muffalo")
    good.append(case("reconcile clears it and records the verdict", not C.outstanding_indeterminate() and
                     rows()[-1]["ev"] == "reconciled" and rows()[-1]["as"] == "applied", rows()[-1]))
    b.call("jawa/spawn_pawn", {"kind": "Muffalo"}, check=False)
    good.append(case("mutations run again after reconcile", rows()[-1]["status"] == "ok"))

    # a process that dies mid-mutation leaves an in-flight marker -> indeterminate for the next process
    C._inflight_write({"cid": "dead1", "tool": "jawa/destroy_batch", "pid": 999999, "t": "x"})
    good.append(case("an orphaned in-flight mutation (dead process) counts as INDETERMINATE",
                     any(x["cid"] == "dead1" for x in C.outstanding_indeterminate())))
    C.reconcile_resolve("dead1", "not-applied", "selftest")

    # MODCHECK_DIAGNOSE_DRIVER_DIES_MID_SETFOG: a non-RimBridgeError escaping the socket read (a reset, a bad decode)
    # used to leave only "client interrupted" and no end row; the marker and the end row now name the exception.
    try:
        bridge(ConnectionResetError(10054, "forcibly closed")).call("jawa/set_fog", {"action": "unfog"}, check=False)
        escaped = None
    except ConnectionResetError as e:
        escaped = e
    pend = [x for x in C.outstanding_indeterminate() if x.get("tool") == "jawa/set_fog"]
    good.append(case("an escaping non-RimBridgeError still propagates unchanged", escaped is not None, escaped))
    good.append(case("its marker names the exception type", len(pend) == 1 and
                     "ConnectionResetError" in pend[0].get("error", ""), pend))
    good.append(case("it writes an INDETERMINATE end row naming the exception",
                     rows()[-1]["ev"] == "end" and rows()[-1]["status"] == "INDETERMINATE" and
                     "ConnectionResetError" in rows()[-1].get("error", ""), rows()[-1]))
    for x in pend:
        C.reconcile_resolve(x["cid"], "not-applied", "selftest")

    # MODCHECK_DRIVERS_HARDEN_OWN_TIMEOUT_MIDCALL: a process under a hard kill deadline (a modcheck driver) must not
    # START a mutating call that could still be in flight at the kill: that strands an UNKNOWN-outcome marker.
    import time as _t
    n0 = len(rows())
    os.environ["RIMBRIDGE_CALL_DEADLINE"] = "%.3f" % (_t.time() + 20)     # 20 s left < the 30 s call timeout
    try:
        bridge({"success": True}).call("jawa/spawn_pawn", {"kind": "Hare"}, check=False)
        refused = False
    except C.DeadlineError as e:
        refused = "RIMBRIDGE_CALL_DEADLINE" in str(e)
    except Exception:   # noqa: BLE001 - an old client has no DeadlineError: the mutation ran
        refused = False
    good.append(case("a mutation that could outlive the kill deadline is refused before it starts", refused))
    good.append(case("the refused mutation leaves no marker and no start row",
                     not C.outstanding_indeterminate() and len(rows()) == n0, rows()[n0:]))
    good.append(case("a DeadlineError is a RimBridgeError (drivers' broad handlers still catch it)",
                     issubclass(getattr(C, "DeadlineError", Exception), C.RimBridgeError)))
    bridge({"success": True}).call("rimworld/get_game_info", check=False)
    good.append(case("a read still runs inside the deadline window", rows()[-1]["status"] == "ok"))
    os.environ["RIMBRIDGE_CALL_DEADLINE"] = "%.3f" % (_t.time() + 600)
    bridge({"success": True}).call("jawa/spawn_pawn", {"kind": "Hare"}, check=False)
    good.append(case("a mutation with time to finish before the deadline runs", rows()[-1]["status"] == "ok"))
    # TESTQ_ROWS_MEASURE_THE_UNMEASURED_THIRD: a driver whose kill time is within one call timeout (sprinkler_live:
    # 600 s driver, 600 s calls) refused its FIRST mutation on every testq run. The call now runs with its timeout
    # clamped to the room left, and the full timeout comes back after.
    os.environ["RIMBRIDGE_CALL_DEADLINE"] = "%.3f" % (_t.time() + 577)
    seen = {}
    bc = C.RimBridge(token="t", timeout=600.0)

    def _req(method, params=None):
        seen["timeout"] = bc.timeout
        return {"success": True}
    bc._request = _req
    try:
        bc.call("jawa/mod_settings_field", {"typeName": "X", "action": "set", "field": "f", "value": "1"}, check=False)
        ran = rows()[-1]["status"] == "ok"
    except C.DeadlineError as e:
        ran = False
        seen["refused"] = str(e)
    good.append(case("577 s left of a 600 s call timeout: the mutation runs (clamped, not refused)", ran, seen))
    good.append(case("its timeout during the call is the room left (under 577 - 5 connect - margin)",
                     seen.get("timeout") is not None and 30 <= seen["timeout"] <= 577 - 5 - C.DEADLINE_MARGIN_S + 1,
                     seen))
    good.append(case("the full timeout is put back after the clamped call", bc.timeout == 600.0, bc.timeout))

    def _boom(method, params=None):
        raise C.RimBridgeError("bridge read timed out")
    bc._request = _boom
    try:
        bc.call("jawa/spawn_pawn", {"kind": "Hare"}, check=False)
    except C.RimBridgeError:
        pass
    good.append(case("the full timeout is put back after a clamped call that timed out", bc.timeout == 600.0, bc.timeout))
    for x in C.outstanding_indeterminate():
        C.reconcile_resolve(x["cid"], "not-applied", "selftest")
    # RIMBRIDGE_DEADLINE_FIX_NAN_FAILS_OPEN: a deadline that is SET but cannot be read is not "no deadline" -- the
    # process may still be killed at an unknown time, so a mutation fails closed ('nan' compared False and let it run).
    for bad in ("not-a-number", "nan", "", "-inf"):
        os.environ["RIMBRIDGE_CALL_DEADLINE"] = bad
        n0 = len(rows())
        try:
            bridge({"success": True}).call("jawa/spawn_pawn", {"kind": "Hare"}, check=False)
            refused = False
        except C.DeadlineError:
            refused = True
        good.append(case("an unreadable deadline %r refuses a mutation (fails closed)" % bad,
                         refused and len(rows()) == n0, rows()[n0:]))
    bridge({"success": True}).call("rimworld/get_game_info", check=False)
    good.append(case("an unreadable deadline does not block a read", rows()[-1]["status"] == "ok"))
    os.environ["RIMBRIDGE_CALL_DEADLINE"] = "inf"
    bridge({"success": True}).call("jawa/spawn_pawn", {"kind": "Hare"}, check=False)
    good.append(case("an infinite deadline lets a mutation run", rows()[-1]["status"] == "ok"))
    del os.environ["RIMBRIDGE_CALL_DEADLINE"]
    bridge({"success": True}).call("jawa/spawn_pawn", {"kind": "Hare"}, check=False)
    good.append(case("an unset deadline lets a mutation run", rows()[-1]["status"] == "ok"))

    # bounded: rotation
    C.EVIDENCE_MAX_BYTES = 2000
    for _ in range(30):
        b.call("rimworld/get_game_info", check=False)
    good.append(case("the evidence log is bounded (rotated)", os.path.getsize(LOG) <= 4000 and
                     os.path.exists(LOG + ".1"), os.path.getsize(LOG)))

    # an evidence write that fails refuses a MUTATING call (intent must be durable), not a read
    os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(d, "no_such_dir", "x", "calls.jsonl")
    C.EVIDENCE_LOG = os.environ["RIMBRIDGE_EVIDENCE_LOG"]
    open(os.path.join(d, "no_such_dir"), "w").close()      # a FILE where the dir should be: makedirs fails
    try:
        bridge({"success": True}).call("jawa/spawn_pawn", {"kind": "Hare"}, check=False)
        refused = False
    except C.RimBridgeError as e:
        refused = "evidence" in str(e)
    good.append(case("unrecordable intent refuses a mutation", refused))
    t0 = _t.monotonic()
    try:
        bridge({"success": True}).call("rimworld/get_game_info", check=False)
        ran = True
    except C.RimBridgeError:
        ran = False
    read_s = _t.monotonic() - t0
    good.append(case("unrecordable evidence does not block or stall a read", ran and read_s < 2.0, "%.2fs" % read_s))
    t0 = _t.monotonic()
    C._inflight_clear("no_such_cid")
    clear_s = _t.monotonic() - t0
    good.append(case("_inflight_clear does not retry-stall on NotADirectoryError", clear_s < 2.0, "%.2fs" % clear_s))

    print("%d/%d" % (sum(good), len(good)))
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())
