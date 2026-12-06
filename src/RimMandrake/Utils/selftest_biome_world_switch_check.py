"""Selftest: biome_world_switch_check.py (BIOME_WORLD_SWITCH_WAVE_1) sees donors and passes the canonical save.

Offline, read-only. Checks:
  - short_hash reproduces ShortHashGiver on names whose hash is known (the dump's own values);
  - the canonical start save (canon.yml planet.start_savegame) reads PASS (exit 0) exactly when every painted
    def is declared by a src BiomeDef, and FAIL (exit 1) naming each dead RM_/RUT_ name when one is not
    (state-independent: green before and after the repaint of RM_Wasteland / RM_NightsideIce);
  - the pre-switch draft save, judged as if canonical, reads FAIL (exit 1): the instrument sees donors.
"""
import contextlib
import io
import os
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import biome_world_switch_check as C  # noqa: E402

fails = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = C.main(argv)
    return code, buf.getvalue()


# formula_names, on the real collisions of the 2026-10-21 repaint (short hash 3765 and 56104): the one src
# BiomeDef of a group names the hash, since a retired name is in no game of ours; two src names name nothing.
src_fake = {"RM_RustCathedral": {"RustCathedral"}, "RM_FloodedCanyon": {"CrackedLands"}}
bf, _ = C.formula_names(["RM_RustCathedral", "RUT_Cauldron", "RM_FloodedCanyon", "RUT_TheForge"], src_fake, {}, {})
ok(bf.get(3765) == "RM_RustCathedral" and bf.get(56104) == "RM_FloodedCanyon",
   "a hash shared by one src BiomeDef and a retired name names the src def: %s" % bf)
bf, _ = C.formula_names(["RM_RustCathedral", "RUT_Cauldron"], dict(src_fake, RUT_Cauldron={"X"}), {}, {})
ok(3765 not in bf, "a hash two src BiomeDefs share names neither: %s" % bf)
bf, _ = C.formula_names(["RUT_Cauldron", "RM_RustCathedral"], {}, {}, {})
ok(3765 not in bf, "a hash two retired names share names neither: %s" % bf)
# the dump's own def at a hash beats a retired fallback (2026-12-05 on ArchBig's dump: RUT_Cauldron made 3765 a
# conflict, so the canonical save read UNMEASURED); a src fallback the dump lacks still makes a conflict
_, cf = C.formula_names(["RM_RustCathedral", "RUT_Cauldron"], src_fake, {3765: "RM_RustCathedral"},
                        {"RM_RustCathedral": 3765})
ok(3765 not in cf, "a retired name on a hash the dump gives a def is no conflict: %s" % sorted(cf))
_, cf = C.formula_names(["RM_RustCathedral"], src_fake, {3765: "SomeDumpDef"}, {"SomeDumpDef": 3765})
ok(3765 in cf, "a src name the dump lacks on a hash the dump gives another def is a conflict: %s" % sorted(cf))


# Probe errors must stop the check before it reads or judges the target save.
donor = "ExtremeDesert"
donor_hash = C.short_hash(donor)
with tempfile.TemporaryDirectory() as tmp:
    missing = os.path.join(tmp, "missing-probe.rws")
    target = C.canonical_save()
    with patch.object(C.worldmap, "load_hash_table", return_value=({donor_hash: donor}, {donor: donor_hash})):
        try:
            code, out = run(["--save", target, "--probe", missing])
        except FileNotFoundError:
            code, out = None, ""
        ok(code == 2 and "UNMEASURED" in out and missing in out,
           "missing probe returns UNMEASURED (exit %s)" % code)
        with patch.object(C, "decode", return_value=(["RM_Stillsand"], set(), [])) as decode:
            code, out = run(["--save", target, "--probe", target])
        ok(code == 2 and "UNMEASURED" in out and decode.call_count == 1,
           "donor-free probe returns UNMEASURED before decoding the target (exit %s)" % code)

try:
    fwd, rev = C.worldmap.load_hash_table("BiomeDef")
except OSError as e:
    print("UNMEASURED, not a pass or a fail: no offline def dump on this machine (%s)" % e)
    sys.exit(1 if fails else 2)
for name in ("ExtremeDesert", "Desert", "AridShrubland", "RM_Stillsand"):
    if name in rev:
        ok(C.short_hash(name) == rev[name], "short_hash(%s) == dump %s" % (name, rev[name]))
ok(sum(1 for h, n in fwd.items() if C.short_hash(n) == h) >= 0.9 * len(fwd), "formula agrees with >=90% of the dump")

src = C.src_biome_defs()
names, _, _ = C.decode(C.canonical_save(), fwd, *C.formula_names(C.candidate_names(src), src, fwd, rev))
dead = sorted({n for n in names if C.OWNED.match(n) and n not in src})
code, out = run([])
last = out.strip().splitlines()[-1] if out.strip() else ""
if dead:
    ok(code == 1 and all(n in out for n in dead), "canonical save FAILs on dead names %s (exit %s): %s" % (dead, code, last))
else:
    ok(code == 0, "canonical save PASS (exit %s): %s" % (code, last))
code, out = run(["--save", C.PROBE_SAVE, "--probe", ""])
ok(code == 1, "pre-switch draft save FAILs (exit %s)" % code)

print("ALL PASS" if not fails else "%d FAIL" % len(fails))
sys.exit(1 if fails else 0)
