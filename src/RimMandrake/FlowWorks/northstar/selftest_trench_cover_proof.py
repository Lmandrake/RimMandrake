"""Offline checks of trench_cover_proof.py (no bridge): the bar follows the target's body size, and every exit path of run()
hands the map back with a live colonist (TRENCH_COVER_PROVE_COLONY_SURVIVES_UNSEEN: modcheck's vanilla canary runs after the
drivers and voids the whole job on "no live colonist").

    python3 src/RimMandrake/FlowWorks/northstar/selftest_trench_cover_proof.py
"""
# selftest temp containment (BENCH, FLOWWORKS_SELFTESTS_FIX_TMPDIR_LEAKS): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_trench_cover_proof_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import trench_cover_proof as T  # noqa: E402

FAILS = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


check(abs(T.trench_bar(1.0) - 0.441) < 0.001, "adult human (size 1) square-on bar is the design's 0.441")
# live 20261023T044826: a teenager colonist (HumanlikeTeenager bodySizeFactor 0.8) read trench=0.493, one_back 0.164
check(abs(T.trench_bar(0.8) - 0.493) < 0.001, "a teenager (size 0.8) bar is 0.493, the live read the fixed bar called a FAIL")
check(abs(T.trench_bar(0.8) * 0.3333 - 0.164) < 0.001, "one_back for the same teenager is 0.164, as read live")
check(abs(T.trench_bar(0.2) - 0.75) < 1e-9, "a target shorter than the 1 m wall is fully screened: 0.75 cap")
check(T.trench_bar(None) is None and T.trench_bar("x") is None and T.trench_bar(0) is None, "an unread size is no bar")
kv = T.parse("TRENCH trench=0.493 vanilla=0.000 combined=0.493 hit=0.416 hitNoTrench=0.626 cage=False target=22,20 "
             "shooter=22,30 size=0.800")
check(kv.get("size") == "0.800" and T.near_verdict(kv, "trench", T.trench_bar(kv["size"]), 0.02) == "PASS",
      "the live teenager read PASSes against its own bar")
check(T.near_verdict(kv, "trench", T.trench_bar(1.0), 0.02) == "FAIL", "can-fail: the same read against the adult bar FAILs")
check(T.hit_falls_verdict({"hit": "0.350", "hitNoTrench": "0.626"}, 0.441) == "PASS"
      and T.hit_falls_verdict({"hit": "0.626", "hitNoTrench": "0.626"}, 0.441) == "FAIL"
      and T.hit_falls_verdict({"hit": "0.02", "hitNoTrench": "0.04"}, 0.441) == "UNMEASURED",
      "hit_falls_verdict: PASS on folded hit, FAIL on unchanged hit, UNMEASURED when open hit <= 0.05")
check(T.dug_to({"success": True, "depth": 2}, 2) and not T.dug_to({"success": True, "depth": 1}, 2)
      and not T.dug_to({"success": True}, 2),
      "dug_to requires success=True and depth >= target")
check(T.filled_to({"success": True, "waterSet": True, "waterDl": 10000}, 1)
      and not T.filled_to({"success": True, "waterSet": False, "waterDl": 10000}, 1),
      "filled_to rejects waterSet=False even when success=True")

# ============================================================================ the colony survives every exit of run()
class FakeB(object):
    """A bridge whose prepare_site wipes the colony standing in the plot (destroy_batch categories All), as a debug map's
    starting colonists can; `fail` names the step that refuses or raises."""

    def __init__(self, fail=None):
        self.fail = fail
        self.pawns = {"Human1": {"id": "Human1", "isPlayer": True, "intelligence": "Humanlike"},
                      "Human2": {"id": "Human2", "isPlayer": True, "intelligence": "Humanlike"}}
        self.n = 0
        self.settings = {"trenchCoverEnabled": "False", "trenchCoverStrength": "0.5", "trenchCoverCap": "0.5"}

    def ticks(self, n):
        pass

    def call(self, name, **kw):
        if name == "jawa/list_pawns":
            return {"pawns": list(self.pawns.values())}
        if name == "jawa/spawn_pawn":
            self.n += 1
            pid = "Spawn%d" % self.n
            self.pawns[pid] = {"id": pid, "isPlayer": kw.get("faction") == "player", "intelligence": "Humanlike"}
            return {"success": True, "pawns": [{"id": pid}]}
        if name == "jawa/mod_settings_field":
            if kw.get("action") == "get":
                return {"value": self.settings.get(kw["field"])}
            if self.fail == "raise_all" and self.settings["trenchCoverEnabled"] == "True":
                raise RuntimeError("bridge dropped while restoring settings")
            if self.fail == "settings":
                return {"success": False}
            if self.fail == "settings_error":
                return {"error": "bridge timeout"}
            self.settings[kw["field"]] = kw["value"]
            return {"success": True}
        if name == "jawa/flowworks_excavation_drive":
            if self.fail in ("raise", "raise_all"):
                raise RuntimeError("bridge dropped mid-dig")
            if self.fail == "dig":
                return {"success": True, "depth": 0}
            if self.fail == "wet" and kw.get("setBodyWaterM", -1) >= 0:
                return {"success": True, "depth": 2, "waterSet": False, "waterDl": 0}
            return {"success": True, "depth": 2, "waterSet": True, "waterDl": 10000}
        if name == "jawa/static_call":
            sid = str(kw.get("args") or "").split(";")[-1]
            t = {"Spawn2": 0.441, "Spawn3": 0.0, "Spawn4": 0.0, "Spawn5": 0.147}.get(sid, 0.441)
            if self.fail == "mod_fail" and sid == "Spawn2":
                t = 0.0
            h = 0.626 * (1.0 - t)
            return {"success": True, "result": "TRENCH trench=%.3f vanilla=0 combined=%.3f hit=%.3f hitNoTrench=0.626 size=1.0"
                    % (t, t, h)}
        return {"success": True}


class FakeV(object):
    def __init__(self, B):
        self.B = B

    def _wait_playing(self, B, leave_s=0):
        return True, None

    def site_calm(self, B):
        return {"ok": True}

    def prepare_site(self, B, rect, rows, rid):
        B.pawns.clear()                    # the colony stood in the plot
        return B.fail != "site"


def run_fake(fail, mod=T):
    B = FakeB(fail)
    with tempfile.TemporaryDirectory(prefix="trench_selftest_") as td:
        out = os.path.join(td, "r.json")
        a = argparse.Namespace(out=out, origin="120,120", fresh_map=True)
        try:
            with contextlib.redirect_stdout(io.StringIO()):     # the driver's row lines
                rc = mod.run(B, FakeV(B), a, out, stamp=lambda res, call: None)
        except RuntimeError as ex:
            rc = "raised: %s" % ex
        with open(out, encoding="utf-8") as f:
            res = json.load(f)
    return rc, len(T.live_colonists(B)), res, B


for fail in (None, "site", "settings", "settings_error", "dig", "wet", "mod_fail", "raise", "raise_all"):
    rc, live, res, B = run_fake(fail)
    if fail == "raise_all":       # the restore itself died: the guard still ran, and the failed restore is recorded
        check(live >= 1 and "error" in (res.get("settings_restored") or {}),
              "exit raise_all: a restore that raises still leaves %d live colonist(s) and records %s"
              % (live, res.get("settings_restored")))
        continue
    check(live >= 1 and (res.get("colony_left") or {}).get("live", 0) >= 1,
          "exit %-14s: the map is handed back with %d live colonist(s), recorded as colony_left %s (rc %s)"
          % (fail or "full", live, res.get("colony_left"), rc))
    check(B.settings["trenchCoverEnabled"] == "False", "exit %-14s: the owner's trenchCoverEnabled is restored" % (fail or "full"))
rc, live, res, B = run_fake(None)
mod_rows = [r for r in res["rows"] if r["class"] == "MOD"]
check(rc == 0 and len(mod_rows) == 6 and all(r["status"] == "PASS" for r in mod_rows),
      "the full fake run reaches all six MOD rows PASS and exits 0 (rc %s)" % rc)
check((res.get("colony_left") or {}).get("spawned") is None, "a colony that survived (target + shooters) gets no extra spawn")
rc_se, _, res_se, _ = run_fake("settings_error")
check(rc_se == 2 and any(r["id"] == "TRENCH_settings" and r["status"] == "UNMEASURED" for r in res_se["rows"]),
      "can-fail: a settings reply with no success=True is refused (TRENCH_settings UNMEASURED, rc %s)" % rc_se)
rc_w, _, res_w, _ = run_fake("wet")
wet_row = next((r for r in res_w["rows"] if r["id"] == "TRENCH_wet_same_as_dry"), {})
check(rc_w == 2 and wet_row.get("status") == "UNMEASURED" and wet_row.get("class") == "SITE",
      "can-fail: refused water fill yields TRENCH_wet_same_as_dry UNMEASURED/SITE and exits 2 (rc %s)" % rc_w)
rc_mf, _, res_mf, _ = run_fake("mod_fail")
check(rc_mf == 1 and any(r["id"] == "TRENCH_square_on_blocks_044" and r["status"] == "FAIL" for r in res_mf["rows"]),
      "can-fail: a MOD FAIL exits 1 (rc %s)" % rc_mf)

# can-fail: the pre-fix driver had no leave_a_colonist, so an early exit after prepare_site wiped the colony left none
real = T.leave_a_colonist
T.leave_a_colonist = lambda B, c: {"stub": "pre-fix"}
try:
    for fail in ("site", "settings", "dig", "raise"):
        rc, live, res, B = run_fake(fail)
        check(live == 0, "can-fail: without the guard, exit %s leaves %d live colonists (the canary's red)" % (fail, live))
finally:
    T.leave_a_colonist = real

print("PASS: 0 failure(s)" if not FAILS else "FAIL: %d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
