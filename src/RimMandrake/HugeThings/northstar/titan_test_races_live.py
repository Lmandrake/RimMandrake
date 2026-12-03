"""titan_test_races_live.py -- the five titan rows that needed a body-size 8/20 creature (TITANIC_BODYSIZE_TEST_RACE_1, criterion A2),
driven with the harness-only test races of src/RimMandrake/HugeThingsTestRaces on whatever Playing map is current.

  python3 src/RimMandrake/HugeThings/northstar/titan_test_races_live.py [--site X,Z] [--out FILE]

LIST: Huge Things (mandrake.rm.hugethings) + Huge Things Test Races (mandrake.rm.hugethingstestraces), all five DLC; nothing else.
The probes are the static hooks in Source/Titanic/Events/TitanValidationHooks.cs, called through jawa/static_call. The map is
DIRTIED (a T3 and a T2 are killed into corpses): use a throwaway quicktest map. Settings touched are snapshotted and restored.

Rows {id, criterion, status PASS|FAIL|UNMEASURED, cls MOD|SITE|HARNESS, detail}; JSON -> Transient/modcheck/ by default.
  R1 t2_t3_tiers                    TierReport: T2 race reads T2, T3 reads T3, the forced-out control None, Elephant T1;
                                    tiered races carry CompTitanicWake.
  R2 t3_corpse_becomes_a_harvest_site each kill cell cleared (jawa/destroy_batch, 9x9) first; KillTitanAt T3 -> one more
                                    RM_TitanicCorpseSite; KillTitanAt T2 -> none more. A failed clear is UNMEASURED SITE.
  R3 butcher_yield_curve_reduces_t1_t2_yield ButcherYieldReport on the body-size 12 pair (RM_TestTitanT2Heavy and its
                                    same-mass forced-out control): T2 meat = control meat x the kernel factor (expected
                                    sqrt(8/12) = 0.8165), within per-pawn rounding; the control is unreduced. A kernel factor
                                    of exactly 1 (a subject on its tier floor) is UNMEASURED HARNESS, never a MOD verdict.
  R4 t2_holes_thin_roofs_and_crushes_walls (compatibility ID): RoofWallProbe assigns Position (teleport), not a path/job.
                                    T2 holes RoofConstructed in both modes; default Walls/Slots preserves wood wall, legacy
                                    wake damages it. Forced-out control preserves roof/wall in both. L1 integration only.
  R5 thick_roof_route_excluded      ThickRoofCostProbe: a T2's step cost under RoofRockThick >= 2000 and above open ground;
                                    the control's two costs are equal.
Refuses to judge (UNMEASURED SITE) when the custom tier ladder (tierThresholdsCustom, startup-read) is on.
Exit 0 only when all five rows PASS; classification coverage is reported separately.
"""
import argparse
from live_results import aggregate
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))

ITEM = "TITANIC_BODYSIZE_TEST_RACE_1"
HOOKS = "RimMandrake.TitanicCreatures.TitanValidationHooks"
SETTINGS = "RimMandrake.HugeThings.RM_HugeThingsSettings"
T2, T3, CTL = "RM_TestTitanT2Adult", "RM_TestTitanT3Adult", "RM_TestTitanT2Control"
# The yield row's pair: SubLinearFactor = sqrt(T2 floor / bodySize) is 1 ON the floor (T2 above is bodySize 8 = the floor), so
# the curve is only visible on a T2 body above it (gen 7, live 2026-11-03: 6720 == 6720 at factor 1).
T2Y, CTLY = "RM_TestTitanT2Heavy", "RM_TestTitanT2HeavyControl"
YIELD_FACTOR = (8.0 / 12.0) ** 0.5   # the kernel factor the heavy T2 must report (yieldCurveMinFactor 0.15 does not clamp it)
FIELDS = {"giantAnimalsEnabled": True, "wakeEnabled": True, "wakeRoofHolingEnabled": True, "yieldCurveEnabled": True,
          "roofAvoidanceEnabled": True, "corpseSiteEnabled": True}
ROOF_ROW = "t2_holes_thin_roofs_and_crushes_walls"
ROOF_FIELDS = ("giantAnimalsEnabled", "wakeEnabled", "wakeRoofHolingEnabled", "titanClearingEnabled", "wallsSlotsEnabled")
THICK_ROOF_PENALTY = 2000.0          # Patch_ThickRoofAvoidance.ThickRoofPenalty
ROWS = ("t2_t3_tiers", "t3_corpse_becomes_a_harvest_site", "butcher_yield_curve_reduces_t1_t2_yield",
        "t2_holes_thin_roofs_and_crushes_walls", "thick_roof_route_excluded")


def kv(txt, key):
    m = re.search(r"\b%s=(\S+)" % re.escape(key), txt or "")
    return m.group(1) if m else None


def parse_tiers(txt):
    """TierReport text -> {kind: {tier, adultTier, bodySize, wakeComp}}."""
    out = {}
    for part in (txt or "").split(" | "):
        name = part.split(" ", 1)[0]
        out[name] = {k: kv(part, k) for k in ("tier", "adultTier", "bodySize", "wakeComp")}
    return out


CLEAR = 9      # a cleared square around each kill cell: the 4x4 corpse site's rect (OccupiedRect) with margin


def clear_rect(x, z, size=CLEAR):
    """jawa/destroy_batch's `rects` text (x,z,w,h) for a size x size square centred on (x, z)."""
    h = size // 2
    return "%d,%d,%d,%d" % (x - h, z - h, size, size)


def sites(txt):
    m = re.match(r"sites=(\d+)", txt or "")
    return int(m.group(1)) if m else None


class Run(object):
    def __init__(self, rb, out):
        self.rb, self.out, self.rows, self.log = rb, out, [], []
        self.required_rows = ROWS

    def call(self, tool, **kw):
        try:
            r = self.rb.call(tool, kw) or {}
        except Exception as ex:  # noqa: BLE001
            r = {"success": False, "error": "call raised: %s" % ex}
        self.log.append((tool, kw, str(r)[:400]))
        return r

    def hook(self, method, args=""):
        r = self.call("jawa/static_call", type=HOOKS, method=method, args=args)
        txt = str(r.get("result") if r.get("result") is not None else r.get("error") or r.get("message") or r)
        print("    %s(%s) -> %s" % (method, args, txt[:400]), flush=True)
        return r.get("success") is True and not txt.startswith("FAIL"), txt

    def get(self, f):
        r = self.call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=f)
        return r.get("value") if r.get("success") is True else None

    def put(self, f, v):
        # restore-check: ok -- main() snapshots FIELDS first and puts every one back in its finally
        return self.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=f, value=str(v)).get("success")

    def ticks(self, n):
        done = 0
        while done < n:
            k = min(1000, n - done)
            self.call("rimworld/step_game_ticks", ticks=k)
            done += k

    def row(self, rid, status, cls, detail):
        self.rows.append(dict(id=rid, item=ITEM, criterion="A2", status=status, cls=cls, detail=detail))
        print("  %-42s %-10s %-7s %s" % (rid, status, cls, detail[:300]), flush=True)
        self.save()

    def save(self):
        os.makedirs(os.path.dirname(self.out), exist_ok=True)
        with open(self.out, "w", encoding="utf-8") as f:
            json.dump(dict(script="titan_test_races_live.py", item=ITEM, when=time.strftime("%Y-%m-%dT%H:%M:%S"), rows=self.rows,
                           calls=self.log, summary=aggregate(self.rows, self.required_rows)), f, indent=1, default=str)


def classification_verdict(rows):
    return 0 if aggregate(rows, ROWS)["all_rows_classified"] else 1


def verdict(rows):
    return 0 if aggregate(rows, ROWS)["gameplay_pass"] else 1


def judge_tiers(rep):
    want = {T2: "T2", T3: "T3", CTL: "None", T2Y: "T2", CTLY: "None", "Elephant": "T1"}
    bad = [k for k, v in want.items() if rep.get(k, {}).get("tier") != v or rep.get(k, {}).get("adultTier") != v]
    bad += ["%s wakeComp" % k for k in (T2, T3, T2Y) if rep.get(k, {}).get("wakeComp") != "True"]
    return bad


def judge_yield(t2, ctl):
    """(status, detail) from two ButcherYieldReport lines. Each of n pawns rounds its meat once (GenMath.RoundRandom), so the
    T2 total sits within n of control x factor."""
    try:
        n = int(kv(t2, "n"))
        m2, mc, f = int(kv(t2, "meat")), int(kv(ctl, "meat")), float(kv(t2, "factor"))
        fc = float(kv(ctl, "factor"))
    except (TypeError, ValueError):
        return None, "unparsable: %s || %s" % (t2, ctl)
    d = "T2 meat=%d control meat=%d factor=%.4f (control factor %.4f) expected %.1f +- %d" % (m2, mc, f, fc, mc * f, n)
    if kv(ctl, "tier") != "None" or fc != 1.0:
        return "FAIL", "control is tiered or curved: " + d
    if mc <= 0:
        return None, "control butchered no meat: " + d
    if f == 1.0:
        # SubLinearFactor = sqrt(floor / bodySize): a subject ON its tier floor (the T2 test race is bodySize 8 = the T2 floor)
        # gets 1 by design, so equal meat proves nothing about the curve. Not a MOD FAIL: the row has no reducing subject
        # (gen 7, live 2026-11-03: T2 6720 == control 6720 at factor 1.0000 was filed as MOD FAIL and passed A2)
        return None, "no reducing subject: the kernel factor is 1 (a T1/T2 body above its tier floor is needed): " + d
    if abs(f - YIELD_FACTOR) > 1e-3:
        return "FAIL", "kernel factor is not sqrt(8/12) for a bodySize-12 T2: " + d
    ok = f < 1.0 and m2 < mc and abs(m2 - mc * f) <= n
    return ("PASS" if ok else "FAIL"), d


def judge_roof(t2, ctl, mode=None):
    """Judge measured Position-setter integration, never a walked path/clearing job.

    Mode is raw setting readbacks, not a caller's label. Unknown/missing/malformed
    measurements have no verdict. Wrong measured outcomes FAIL in either mode.
    """
    if not isinstance(mode, dict) or any(not isinstance(mode.get(f), str) or
            mode[f].lower() not in ("true", "false") for f in ROOF_FIELDS):
        return None, "unmeasured/malformed roof-wall mode: %r" % mode
    if any(mode[f].lower() != "true" for f in ROOF_FIELDS if f != "wallsSlotsEnabled"):
        return None, "roof/wake/clearing prerequisites disabled: %r" % mode
    active = all(mode[f].lower() == "true" for f in
                 ("giantAnimalsEnabled", "wakeEnabled", "titanClearingEnabled", "wallsSlotsEnabled"))

    def parse(txt):
        if not isinstance(txt, str):
            return None
        match = re.fullmatch(r"(\w+) tier=(\w+) roofAfter=(\w+) wallHpBefore=(\d+) "
                             r"wallHpAfter=(\d+) wallDestroyed=(True|False)", txt)
        if not match:
            return None
        name, tier, roof, before, after, destroyed = match.groups()
        before, after = int(before), int(after)
        gone = destroyed == "True"
        if before <= 0 or not 0 <= after <= before or gone != (after == 0):
            return None
        return name, tier, roof, before, after, gone

    t, c = parse(t2), parse(ctl)
    if t is None or c is None:
        return None, "invalid/non-positive/inconsistent probe data: %s || %s" % (t2, ctl)
    d = ("Position-setter teleport L1 (no path/job); WallsSlotsActive=%s; T2 roof=%s wall %d->%d "
         "destroyed=%s; forced-out control roof=%s wall %d->%d destroyed=%s" %
         (active, t[2], t[3], t[4], t[5], c[2], c[3], c[4], c[5]))
    identity = t[:2] == (T2, "T2") and c[:2] == (CTL, "None")
    wall_ok = (t[4] == t[3] and not t[5]) if active else t[4] < t[3]
    control_ok = c[2] == "RoofConstructed" and c[4] == c[3] and not c[5]
    return ("PASS" if identity and t[2] == "none" and wall_ok and control_ok else "FAIL"), d


def roofwall_row(R, cells, after_probe=None):
    """Reusable bounded R4: both actual modes, a T2 + forced-out control per mode.

    Snapshot raw settings before any write; read all mode fields before and after
    each call. Each arm needs both successful probes and a stable measured mode.
    Restoring settings is part of this row's pass condition.
    """
    prior = {f: R.get(f) for f in ROOF_FIELDS}
    arms, errors = [], []
    pinned = None
    status = "UNMEASURED"
    if any(not isinstance(v, str) or v.lower() not in ("true", "false") for v in prior.values()):
        R.row(ROOF_ROW, status, "HARNESS", "cannot snapshot raw roof settings: %r" % prior)
        return
    try:
        for slots in (True, False):
            expected = {f: str(slots if f == "wallsSlotsEnabled" else True) for f in ROOF_FIELDS}
            if any(not R.put(f, v) for f, v in expected.items()):
                raise RuntimeError("mode write refused")
            probes = []
            for kind in (T2, CTL):
                before = {f: R.get(f) for f in ROOF_FIELDS}
                ok, txt = False, None
                used_cell = None
                for x, z in ([pinned] if pinned is not None else cells):
                    used_cell = (x, z)
                    ok, txt = R.hook("RoofWallProbe", "%s|%d,%d" % (kind, x, z))
                    if ok:
                        pinned = used_cell
                    if ok or "not usable" not in txt:
                        break
                clean = after_probe(kind, used_cell) if after_probe is not None else True
                after = {f: R.get(f) for f in ROOF_FIELDS}
                stable = before == after and all(isinstance(before.get(f), str) and
                         before[f].lower() == expected[f].lower() for f in ROOF_FIELDS)
                probes.append(dict(kind=kind, cell=used_cell, ok=ok, raw=txt, before=before, after=after, stable=stable, clean=clean))
            if all(p["ok"] and p["stable"] and p["clean"] is True for p in probes):
                st, detail = judge_roof(probes[0]["raw"], probes[1]["raw"], probes[0]["before"])
            else:
                st, detail = None, "probe failed, residue remains, or actual settings missing/changed"
            arms.append(dict(mode="default Walls/Slots" if slots else "legacy wake", probes=probes,
                             status=st or "UNMEASURED", detail=detail))
        status = "FAIL" if any(a["status"] == "FAIL" for a in arms) else (
                 "PASS" if len(arms) == 2 and all(a["status"] == "PASS" for a in arms) else "UNMEASURED")
    except Exception as ex:
        errors.append(str(ex))
    finally:
        for f, v in prior.items():
            try:
                if not R.put(f, v) or R.get(f) != v:
                    errors.append("raw restore mismatch: " + f)
            except Exception as ex:
                errors.append("restore %s: %s" % (f, ex))
        if errors:
            status = "UNMEASURED"
        R.roofwall_evidence = dict(prior=prior, arms=arms, errors=errors, status=status)
        R.row(ROOF_ROW, status, "MOD" if status in ("PASS", "FAIL") else "HARNESS",
              "Position-setter L1 only; " + json.dumps(R.roofwall_evidence, sort_keys=True))


def judge_thick(t2, ctl):
    try:
        o2, k2 = float(kv(t2, "costOpen")), float(kv(t2, "costThick"))
        oc, kc = float(kv(ctl, "costOpen")), float(kv(ctl, "costThick"))
    except (TypeError, ValueError):
        return None, "unparsable: %s || %s" % (t2, ctl)
    ok = k2 >= THICK_ROOF_PENALTY and k2 > o2 and kc == oc
    return ("PASS" if ok else "FAIL"), "T2 open=%.1f thick=%.1f; control open=%.1f thick=%.1f" % (o2, k2, oc, kc)


def body(R, cells):
    ok, txt = R.hook("TierReport", "%s,%s,%s,%s,%s,Elephant" % (T2, T3, CTL, T2Y, CTLY))
    rep = parse_tiers(txt) if ok else {}
    if not ok or any(k not in rep or rep[k].get("tier") is None for k in (T2, T3, CTL, T2Y, CTLY)):
        R.row("t2_t3_tiers", "UNMEASURED", "HARNESS", "test races not readable (is mandrake.rm.hugethingstestraces on the list?): "
              + txt[:200])
        return
    bad = judge_tiers(rep)
    R.row("t2_t3_tiers", "FAIL" if bad else "PASS", "MOD", ("wrong: %s; " % bad if bad else "") + txt[:300])

    # R4 / R5 first: they need clean open cells, and R2 leaves corpses and sites behind.
    def probe(method, kind):
        for (x, z) in cells:
            ok, t = R.hook(method, "%s|%d,%d" % (kind, x, z))
            if ok:
                return t
            if "not usable" not in t:
                return None
        return None

    roofwall_row(R, cells)

    tr2, trc = probe("ThickRoofCostProbe", T2), probe("ThickRoofCostProbe", CTL)
    st, d = judge_thick(tr2, trc) if tr2 and trc else (None, "no usable cell or probe failed: %s || %s" % (tr2, trc))
    R.row("thick_roof_route_excluded", st or "UNMEASURED", "MOD" if st else "SITE", d)

    ok2, y2 = R.hook("ButcherYieldReport", T2Y)
    okc, yc = R.hook("ButcherYieldReport", CTLY)
    st, d = judge_yield(y2, yc) if ok2 and okc else (None, "hook failed: %s || %s" % (y2, yc))
    R.row("butcher_yield_curve_reduces_t1_t2_yield", st or "UNMEASURED", "MOD" if st else "HARNESS", d)

    corpse_site_row(R, cells)


def corpse_site_row(R, cells):
    """R2, last: it leaves two corpses and a site behind."""
    (x, z), (x2, z2) = cells[0], cells[1]
    # SiteFits refuses a site whose 4x4 rect holds any edifice (rock, ruin, an earlier run's site): the kill cells are
    # cleared first, or a refused conversion on a used map reads as a MOD FAIL (gen11: 20261103T214715Z, a site already
    # stood at 140,140). A clear that does not report success leaves the row UNMEASURED SITE, never judged.
    cleared = [R.call("jawa/destroy_batch", rects=clear_rect(cx, cz), categories="All") for (cx, cz) in ((x, z), (x2, z2))]
    if not all(c.get("success") is True for c in cleared):
        R.row("t3_corpse_becomes_a_harvest_site", "UNMEASURED", "SITE", "kill cells not cleared: %s" % str(cleared)[:240])
        return
    ok, before = R.hook("SiteReport")
    n0 = sites(before) if ok else None
    ok3, k3 = R.hook("KillTitanAt", "%s|%d,%d" % (T3, x, z))
    R.ticks(300)
    _, mid = R.hook("SiteReport")
    ok2, k2 = R.hook("KillTitanAt", "%s|%d,%d" % (T2, x2, z2))
    R.ticks(300)
    _, after = R.hook("SiteReport")
    n1, n2 = sites(mid), sites(after)
    if n0 is None or n1 is None or n2 is None or not ok3 or not ok2:
        R.row("t3_corpse_becomes_a_harvest_site", "UNMEASURED", "HARNESS", "sites %r/%r/%r kills %s || %s" % (n0, n1, n2, k3, k2))
        return
    good = "tier=T3" in k3 and "tier=T2" in k2 and n1 == n0 + 1 and n2 == n1
    R.row("t3_corpse_becomes_a_harvest_site", "PASS" if good else "FAIL", "MOD",
          "sites before=%d after T3 kill=%d after T2 kill=%d; %s; %s" % (n0, n1, n2, k3[:120], k2[:120]))


NO_VERDICT = 2      # exit code: the proof never reached the game (not PASS 0, not FAIL 1); the live round reruns/restages


def open_bridge():
    """-> a connected RimBridge, or None after printing why. An unreachable bridge (WSL python3, no game, no log) is a
    harness fact that says nothing about the mod, so the caller exits NO_VERDICT, never FAIL: two A2 'FAIL's
    (2026-11-02T20:21Z, 2026-11-03T06:01Z) were this traceback exiting 1."""
    from rimbridge_client import RimBridge, RimBridgeError, discover_from_log
    try:
        host, port, token = discover_from_log()
        rb = RimBridge(host, port, token, timeout=180.0)
        rb.connect()
        return rb
    except (RimBridgeError, OSError) as e:
        print("UNMEASURED: the bridge could not be reached, no verdict (exit %d): %s" % (NO_VERDICT, str(e)[:400]), flush=True)
        return None


def map_centre(mi):
    """Map centre (cx, cz) from jawa/map_info (top-level sizeX/sizeZ, or legacy size/mapSize dict); defaults to (125, 125)."""
    mi = mi if isinstance(mi, dict) else {}
    sx, sz = mi.get("sizeX"), mi.get("sizeZ")
    if sx is None or sz is None:
        size = mi.get("size") or mi.get("mapSize") or {}
        if isinstance(size, dict):
            sx, sz = size.get("x"), size.get("z")
    try:
        cx, cz = int(sx) // 2, int(sz) // 2
        if cx > 0 and cz > 0:
            return cx, cz
    except (TypeError, ValueError):
        pass
    return 125, 125


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="", help="first probe cell X,Z (default: map centre, then offsets)")
    ap.add_argument("--out", default=os.path.join(REPO, "Transient", "modcheck",
                                                  "titan_test_races_%s.json" % time.strftime("%Y%m%dT%H%M%S")))
    a = ap.parse_args()
    rb = open_bridge()
    if rb is None:
        return NO_VERDICT
    with rb:
        R = Run(rb, a.out)
        snap = dict((f, R.get(f)) for f in FIELDS)
        if any(v is None for v in snap.values()):
            R.row("settings_snapshot", "UNMEASURED", "HARNESS", "could not read %r" % snap)
            print("rows -> %s" % a.out)
            return 1
        cx, cz = map_centre(R.call("jawa/map_info"))
        if a.site:
            cx, cz = [int(v) for v in a.site.split(",")]
        cells = [(cx + dx, cz + dz) for dx, dz in ((0, 0), (12, 0), (-12, 0), (0, 12), (0, -12), (12, 12), (-12, -12), (20, 20))]
        try:
            unset = [f for f, v in FIELDS.items() if not R.put(f, v) or str(R.get(f)).lower() != str(v).lower()]
            custom = R.get("tierThresholdsCustom")
            if str(custom).lower() != "false":
                # a startup-read setting: the expected tiers are the default 4/8/20 ladder, so a custom one cannot be judged here
                R.row("settings_ladder", "UNMEASURED", "SITE", "tierThresholdsCustom=%r: the ladder is not the default 4/8/20" % custom)
            elif unset:
                R.row("settings_set", "UNMEASURED", "HARNESS", "could not set %r: no row can be judged" % unset)
            else:
                body(R, cells)
        finally:
            lost = [f for f, v in snap.items() if not R.put(f, v) or str(R.get(f)).lower() != str(v).lower()]
            if lost:
                print("RESTORE FAILED for %r (wanted %r)" % (lost, dict((f, snap[f]) for f in lost)), flush=True)
            R.save()
    print("rows -> %s" % a.out)
    v = verdict(R.rows)
    print("ALL ROWS CLASSIFIED: %s" % (classification_verdict(R.rows) == 0))
    print("GAMEPLAY VERDICT: %s (%d rows)" % ("PASS" if v == 0 else "FAIL", len(R.rows)))
    return v


if __name__ == "__main__":
    sys.exit(main())
