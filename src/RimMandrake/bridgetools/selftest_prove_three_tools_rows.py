#!/usr/bin/env python3
"""selftest_prove_three_tools_rows.py - two prove_three_tools rows that read FAIL on a working tool (Steve2, 2026-12-14).

Raid rows: they read UNMEASURED, not FAIL, while raid tests are paused.

Danger guarded: while raid tests are paused (rimflow/raid_pause.py), rimbridge_client refuses jawa/fire_incident RaidEnemy and
jawa/incident_schedule RaidEnemy with RaidPausedError before the call reaches the game. prove_three_tools' `call` turned that
refusal into {"success": False, "_error": ...}, so calm.injected_raid_is_held_and_logged,
calm.queued_raid_stays_in_the_queue and calm.allowed_raid_runs_and_is_named read FAIL (fired=None) on a calm that was never
tested (Steve2, 2026-12-14; 40 of 45 rows). The check: `call` marks a raid-pause refusal, and `raid_refused` names it, so
each raid row can say it could not look.

Unity row: on RimWorld 1.7's Unity, Debug.LogException calls Debug.LogError (the stack the tap kept on Steve2), so the
planted exception arrives as "unity Error" with isException true; tap.unity_exception_is_seen_once demanded the 1.6 source
"unity Exception" and read FAIL on a tap that saw it. The check: unity_seen_once passes either source with isException,
and fails a plain Unity error or a second count. Offline; exit 0 on pass.
"""
import ast
import os
import sys
import types

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prove_three_tools.py")
tree = ast.parse(open(PATH, encoding="utf-8").read())
need = ("call", "raid_refused", "unity_seen_once")
fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in need]
if len(fns) != len(need):
    print("FAIL: prove_three_tools has no %s" % [n for n in need if n not in {f.name for f in fns}])
    print("selftest_prove_three_tools_rows: FAIL")
    sys.exit(1)


class RimBridgeError(RuntimeError):
    pass


class RaidPausedError(RimBridgeError):
    pass


class RimBridgeTransportError(RimBridgeError, ConnectionError):
    pass


rb = types.SimpleNamespace(RaidPausedError=RaidPausedError, RimBridgeTransportError=RimBridgeTransportError)


class Stub:
    def call(self, tool, p, check=False):
        if tool == "jawa/fire_incident" and p.get("incidentDef") == "RaidEnemy":
            raise RaidPausedError("PAUSED: raid tests wait for the tools. Refused: jawa/fire_incident: the incident RaidEnemy.")
        if tool == "jawa/fire_incident":
            raise RimBridgeError("No IncidentDef named 'Nope'")
        return {"success": True, "fired": True}


ns = {"json": __import__("json"), "rb": rb, "S": [Stub()]}
exec(compile(ast.Module(body=fns, type_ignores=[]), PATH, "exec"), ns)
call, refused = ns["call"], ns["raid_refused"]
bad = []
for name, reply, want in [
        ("a raid refused by the pause", call("jawa/fire_incident", incidentDef="RaidEnemy", forced=True), True),
        ("another refusal is not the pause", call("jawa/fire_incident", incidentDef="Nope"), False),
        ("a raid that ran", call("jawa/incident_schedule", incidentDef="RaidEnemy"), False)]:
    got = bool(refused(reply))
    print("%s %s -> %s" % ("ok  " if got == want else "FAIL", name, got))
    if got != want:
        bad.append(name)
seen = ns["unity_seen_once"]
for name, reply, want in [
        ("1.7: LogException arrives as unity Error", {"state": "SEEN", "window": {"exceptions": 1, "firstException": {"source": "unity Error", "isException": True}}}, True),
        ("1.6: unity Exception", {"state": "SEEN", "window": {"exceptions": 1, "firstException": {"source": "unity Exception", "isException": True}}}, True),
        ("a plain Unity error is no exception", {"state": "SEEN", "window": {"exceptions": 1, "firstException": {"source": "unity Error", "isException": False}}}, False),
        ("counted twice", {"state": "SEEN", "window": {"exceptions": 2, "firstException": {"source": "unity Error", "isException": True}}}, False),
        ("seen through Log.Error, not the unity channel", {"state": "SEEN", "window": {"exceptions": 1, "firstException": {"source": "Log.Error", "isException": True}}}, False)]:
    got = seen(reply)
    print("%s %s -> %s" % ("ok  " if got == want else "FAIL", name, got))
    if got != want:
        bad.append(name)
class Paused(Stub):
    def call(self, tool, p, check=False):
        if tool in ("jawa/fire_incident", "jawa/incident_schedule") and p.get("incidentDef") == "RaidEnemy":
            raise RaidPausedError("PAUSED: " + tool)
        return {}


rows = {}
def record_row(name, ok, detail):
    rows[name] = "UNMEASURED" if ok is None else "PASS" if ok else "FAIL"
    return ok


ns.update(S=[Paused()], row=record_row, quicktest=lambda: True, playing=lambda: True,
          tick=lambda: 0, step=lambda n: None, unhook=lambda owner: None,
          SAVE="offline", time=types.SimpleNamespace(sleep=lambda _: None))
calm_fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("calm", "qs", "status", "things")]
exec(compile(ast.Module(body=calm_fns, type_ignores=[]), PATH, "exec"), ns)
ns["calm"]()
for name in ("calm.injected_raid_is_held_and_logged", "calm.queued_raid_stays_in_the_queue",
             "calm.allowed_raid_runs_and_is_named"):
    if rows.get(name) != "UNMEASURED":
        print("FAIL", name, rows.get(name))
        bad.append(name)

print("selftest_prove_three_tools_rows: %s" % ("FAIL" if bad else "PASS"))
sys.exit(1 if bad else 0)
