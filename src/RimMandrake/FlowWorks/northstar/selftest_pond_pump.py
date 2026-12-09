"""Offline selftest of pond_pump.py's verdicts (WSL python3; no bridge). Each bar must be able to go red."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pond_pump as PP  # noqa: E402

cases = [
    (PP.draw_verdict(0, 80000, 30.0, 22.0)[0], "PASS", "8 levels: stock -8, tank +80000 dL (8 kL)"),
    (PP.draw_verdict(0, 80000, 30.0, 23.0)[0], "FAIL", "a unit created from nothing"),
    (PP.draw_verdict(0, 70000, 30.0, 22.0)[0], "FAIL", "a level lost on the way"),
    (PP.draw_verdict(0, 0, 30.0, 30.0)[0], "FAIL", "the pump moved nothing"),
    (PP.draw_verdict(None, 80000, 30.0, 22.0)[0], "UNMEASURED", "no tank read"),
    (PP.draw_verdict(0, 8, 30.0, 22.0)[0], "FAIL", "raw 1:1 (stock units == tank units) is not the bridged bar"),
    (PP.draw_verdict(0, 40, 30.0, 22.0)[0], "FAIL", "the old 5-per-level bridge is not the bar"),
    (PP.refill_verdict([{"stock": 23.0, "receded": 2}, {"stock": 25.1, "receded": 1}], 22.0, 2)[0], "PASS", "rise + re-wet"),
    (PP.refill_verdict([{"stock": 25.1, "receded": 2}], 22.0, 2)[0], "FAIL", "stock rose, nothing re-wet"),
    (PP.refill_verdict([{"stock": 22.0, "receded": 2}], 22.0, 2)[0], "FAIL", "no refill"),
    (PP.refill_verdict([{"stock": 25.0, "receded": 0}], 24.0, 0)[0], "UNMEASURED", "draw receded nothing"),
    (PP.refill_verdict([], 22.0, 2)[0], "UNMEASURED", "no reads"),
    (PP.engine_gate(False)[0], "UNMEASURED", "engine off -> refill row UNMEASURED"),
    (PP.engine_gate("false")[0], "UNMEASURED", "engine off as string"),
    (PP.engine_gate(None)[0], "UNMEASURED", "engine setting unread is not 'on'"),
    (PP.engine_gate(True)[0], None, "engine on -> refill runs"),
    # POND_PUMP_FIX_LAST_DROP_COUNTS phase C: (drain, stage)
    (PP.drain_verdict([{"units": 0, "stock": 2.35}, {"units": 23500, "stock": 0.0}], {"a": "Mud", "b": "RM_Lakebed"})[:2],
     ("PASS", "PASS"), "a 2.35-notch pond pumped to 0: tank +23,500 dL, squares staged"),
    (PP.drain_verdict([{"units": 0, "stock": 2.35}, {"units": 20000, "stock": 0.35}], {"a": "Mud"})[:2],
     ("FAIL", "UNMEASURED"), "the last 0.35 notch stranded (the old whole-notch rule)"),
    (PP.drain_verdict([{"units": 0, "stock": 2.35}, {"units": 20000, "stock": 0.35}], {"a": "Mud"}, tank_full=True)[:2],
     ("UNMEASURED", "UNMEASURED"), "a full tank stopped it, not the pump"),
    (PP.drain_verdict([{"units": 0, "stock": 2.35}, {"units": 23000, "stock": 0.0}], {"a": "Mud"})[0],
     "FAIL", "500 dL lost between the pond and the tank"),
    (PP.drain_verdict([{"units": 0, "stock": 2.35}, {"units": 23500, "stock": 0.0}], {"a": "WaterShallow", "b": "Mud"})[1],
     "FAIL", "a square still reads wet with 0 dL left"),
    (PP.drain_verdict([{"units": 0, "stock": 2.35}, {"units": 23500, "stock": 0.0}], {"a": None})[1],
     "UNMEASURED", "an unread terrain is not a pass"),
    (PP.drain_verdict([{"units": 0, "stock": 2.35}], {"a": "Mud"})[0], "UNMEASURED", "one read is no window"),
]
bad = [(got, want, why) for got, want, why in cases if got != want]
# driver probes: (1) empty build_batch reply must be UNMEASURED SITE (not fail-open),
# (2) failed flowworks_body_report in --drain must never be treated as stock=0.0 (bodyGone)
import contextlib, io, json, tempfile  # noqa: E402


class _FakeV:
    @staticmethod
    def _wait_playing(B, leave_s=0): return True, None
    @staticmethod
    def site_calm(B): return {"ok": True}
    @staticmethod
    def prepare_site(B, rect, rows, name): return True


class _FakeB:
    def __init__(self, fault):
        self.fault = fault
        self.t = 1000
        self.u = 0.0
        self.s = 2.0
    def ticks(self, n): self.t += n
    def hp(self, arg):
        if arg.startswith("tank:"):
            return {"success": True, "units": self.u}
        return {"success": True, "status": "ok"}
    def call(self, tool, **kw):
        if tool == "rimworld/get_game_info": return {"ticksGame": self.t}
        if tool == "jawa/flowworks_body_report":
            if kw.get("classify"):
                return {"success": True, "body": {"limitless": False, "cellCount": 6 if self.fault == "build_blank" else 3,
                                                  "stock": self.s, "capacity": 2.0, "recededCount": 0}}
            if self.fault == "body_fail" and self.t > 1250:
                return {}   # bridge failure mid-drain: MUST NOT turn into stock=0.0!
            return {"success": True, "body": {"stock": self.s, "recededCount": 0}}
        if tool == "jawa/build_batch":
            return {} if self.fault == "build_blank" else {"success": True, "built": 5, "failed": []}
        if tool == "jawa/mod_settings_field":
            return {"success": True, "value": "True"}
        if tool == "rimworld/get_cell_info":
            return {"cell": {"terrainDefName": "WaterShallow"}}
        return {"success": True}


with tempfile.TemporaryDirectory() as _td:
    try:
        out1 = os.path.join(_td, "sub", "r1.json")
        with contextlib.redirect_stdout(io.StringIO()):
            rc1 = PP.main([out1, "--cycles", "1"], bridge=_FakeB("build_blank"), validation=_FakeV, powered=lambda B, c: 0)
        r1 = json.load(open(out1, encoding="utf-8"))
        st1 = {r["id"]: r["status"] for r in r1["rows"]}.get("POND_PUMP_draw_conserves")
        if (rc1, st1) != (2, "UNMEASURED"):
            bad.append(((rc1, st1), (2, "UNMEASURED"), "empty build_batch reply -> UNMEASURED exit 2"))
        out2 = os.path.join(_td, "r2.json")
        with contextlib.redirect_stdout(io.StringIO()):
            rc2 = PP.main([out2, "--drain", "--cycles", "1", "--drain-cycles", "2"], bridge=_FakeB("body_fail"),
                          validation=_FakeV, powered=lambda B, c: 0)
        r2 = json.load(open(out2, encoding="utf-8"))
        st2 = {r["id"]: r["status"] for r in r2["rows"]}.get("POND_PUMP_drains_to_last_dl")
        if st2 != "UNMEASURED":
            bad.append((st2, "UNMEASURED", "failed body_report in --drain must stay UNMEASURED, not stock=0.0"))
    except TypeError as _ex:
        bad.append((str(_ex), "injectable main()", "driver probes need injectable main()"))

for got, want, why in bad:
    print("FAIL", why, "got", got, "want", want)
print("selftest_pond_pump: %d/%d" % (len(cases) + 2 - len(bad), len(cases) + 2))
sys.exit(1 if bad else 0)
