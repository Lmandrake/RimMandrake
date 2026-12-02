#!/usr/bin/env python3
"""Selftest: the per-biome extra-art commission (EXTRA_ART_PER_BIOME_COMMISSION_1).

Offline. The artpipe registry is machine state: the filing is checked against the committed
registry_receipt.jsonl (the registry's own 'queued' lines), and where the live registry is reachable every
receipt line must stand on it verbatim; unreachable, that cross-check prints UNMEASURED and is skipped. Checks:
 1 sanity probe: the def reader sees >= 500 animal kinds, >= 100 canon entries and reads RSW_Kybuck as a pack herd with
   canon dimorphism; the walk table has >= 400 rows; the hand-read detector, emptied, finds >= 10 unread hits
 2 extra_art_commission.check(): commission.csv equals a fresh plan from today's defs and walk, no canon hit is unread,
   and every job of each biome in commission_state.json has its registry 'queued' line in the receipt
 3 current coverage: every walked herd creature (herdAnimal or canon herd, max group > 1, not canon solitary) with neither a
   female look nor an alternateGraphics variant has exactly one HERD look row, female only on an accepted canon
   dimorphism, a female pack row exactly when it is a female pack beast; every unfiled YOUNG row meets the guideline rule
 4 mutant probes: owed() commissions a female and pack set for an unwired kybuck herd, and gives no herd look to a
   solitary-canon, a group-of-one or an already-varied creature; check()
   goes red on a dropped table row, a state biome missing a job id, and a job id absent from the queue
 5 the eligibility gate counts a commissioned slot as drawn by its def (NONE while unmade, REFUSED_REGEN once a render
   of ours is bound or installed), and still refuses a path the table does not name

    python3 src/RimMandrake/Utils/art/selftest_extra_art_commission.py
"""
import copy
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extra_art_commission as E  # noqa: E402

fails = []


def expect(cond, msg):
    if not cond:
        fails.append(msg)


defs = E.Defs()
walk = list(csv.DictReader(open(E.GROUPS, newline="")))
table = E.read_table()
state = E.read_state()

# 1 sanity
expect(len(defs.kinds) >= 500, f"def reader sees only {len(defs.kinds)} PawnKindDefs")
expect(len(defs.canon) >= 100, f"canon library reads only {len(defs.canon)} entries")
expect(len(walk) >= 400, f"walk table has only {len(walk)} rows")
k = defs.creature("RSW_Kybuck")
expect(k is not None and k["pack"] and k["herd"] and k["dimorph"], f"RSW_Kybuck misread: {k and {x: k[x] for x in ('pack', 'herd', 'dimorph')}}")
saved = [dict(d) for d in (E.DIMORPH_ACCEPT, E.DIMORPH_REJECT, E.YOUNG_ACCEPT, E.YOUNG_REJECT)]
for d in (E.DIMORPH_ACCEPT, E.DIMORPH_REJECT, E.YOUNG_ACCEPT, E.YOUNG_REJECT):
    d.clear()
blind = E.unread_hits()
for d, s in zip((E.DIMORPH_ACCEPT, E.DIMORPH_REJECT, E.YOUNG_ACCEPT, E.YOUNG_REJECT), saved):
    d.update(s)
expect(len(blind) >= 10, f"unread-hit detector is blind: {len(blind)} hits with every list emptied")

# 2 the tool's own check, queue included
receipt = E.read_receipt()
ids = set(receipt)
root = E.live_root()
print(f"live artpipe registry: {'checked ' + str(root) if root else 'UNMEASURED (unreachable here); receipt only'}")
for j, line in receipt.items():
    e = json.loads(line)
    expect(e.get("by") == "fill_queue" and isinstance(e.get("ts"), (int, float)), f"receipt line for {j} is not a fill_queue registry record")
errs = E.unread_hits(defs) + E.check(E.plan(defs), table, state, ids) + E.receipt_errors(receipt, root)
for e in errs:
    fails.append(f"check: {e}")
expect(len(state.get("biomes", {})) >= 1, "no biome is commissioned yet (commission_state.json)")

# 3 coverage against the walk, re-derived independently of plan()
rows_by = {(r["race"], r["slot"]): r for r in table}
walked_herds = set()
herd_races = set()
for g in walk:
    c = defs.creature(g["kind"])
    if c is None or not c["adult_tex"]:
        continue
    canon = (g.get("canon_ruling") or "").strip()
    if (c["herd"] or canon == "herd") and canon != "solitary" and E.gmax(g["set_wildGroupSize"]) > 1:
        walked_herds.add(c["race"])
        if c["has_female"] or c["has_variant"]:
            continue
        herd_races.add(c["race"])
        looks = [s for s in ("female", "variant") if (c["race"], s) in rows_by]
        expect(len(looks) == 1, f"{c['race']} ({g['biome']}): herd creature with herd looks {looks}")
        if looks == ["female"]:
            expect(c["race"] in E.DIMORPH_ACCEPT, f"{c['race']}: female look without an accepted canon dimorphism")
            expect(((c["race"], "female_pack") in rows_by) == c["pack"], f"{c['race']}: female pack set wrong")
filed = E.filed_rows(table, state)
for (race, slot), r in rows_by.items():
    if (r["biome"], race, slot, r["job_id"]) in filed:
        continue  # filed coverage is checked against the filing digest and queue receipt in section 2
    if r["rule"] == "HERD":
        expect(race in herd_races, f"{race}: HERD row for a creature no walk row makes a herd")
    else:
        c = defs.creature(r["kind"])
        ok = c["young"] or ((c["pack"] or c["domestic"]) and (c["young_days"] or 0) >= E.YOUNG_MIN_DAYS
                            and c["size"] >= E.YOUNG_MIN_SIZE)
        expect(bool(ok) and not c["distinct_young"], f"{race}: YOUNG row breaks the guideline rule")
expect(len(walked_herds) >= 100, f"only {len(walked_herds)} herd creatures on the walk; walk misread?")

# 4 mutants
g0 = {"set_wildGroupSize": "3~6", "canon_ruling": ""}
# Use the unwired state to probe the initial commission even after the filed looks ship.
c0 = dict(k, has_female=False, has_variant=False)
kybuck_herd_slots = {slot for rule, _, slot, _ in E.owed(c0, g0) if rule == "HERD"}
expect(kybuck_herd_slots == {"female", "female_pack"}, "owed(): unwired kybuck herd must get female and female pack looks")
expect(not any(r == "HERD" for r, *_ in E.owed(c0, dict(g0, canon_ruling="solitary"))), "solitary canon got a herd look")
expect(not any(r == "HERD" for r, *_ in E.owed(c0, dict(g0, set_wildGroupSize="1"))), "group of one got a herd look")
expect(not any(r == "HERD" for r, *_ in E.owed(dict(c0, has_variant=True), g0)), "already-varied creature got a look")
expect(not any(r == "HERD" for r, *_ in E.owed(dict(c0, has_female=True), g0)), "already-wired female got a new herd look")
fresh = E.plan(defs)
expect(E.check(fresh, fresh[1:], {"biomes": {}}, None), "check() blind to a dropped table row")
if state.get("biomes"):
    b, rec = next(iter(state["biomes"].items()))
    bad = copy.deepcopy(state)
    bad["biomes"][b]["jobs"] = rec["jobs"][1:]
    expect(E.check(fresh, fresh, bad, ids), "check() blind to a state biome missing a job id")
    bad = copy.deepcopy(state)
    bad["biomes"][b]["rows_sha"] = "0" * 64
    expect(E.check(fresh, fresh, bad, ids), "check() blind to a biome whose rows changed since filing")
    expect(E.check(fresh, fresh, state, ids - {rec["jobs"][0]}), "check() blind to a job absent from the receipt")
    if root is not None:
        j0 = rec["jobs"][0]
        forged = dict(receipt, **{j0: receipt[j0].replace('"queued"', '"queued" ', 1)})
        expect(E.receipt_errors(forged, root), "receipt_errors() blind to a receipt line not on the live registry")

# 5 the gate
sys.path.insert(0, os.path.dirname(HERE))
import rmpaths  # noqa: E402

try:
    rmpaths.rm_data_root()
except rmpaths.RmDataRootUnset:                 # a checker with no data root: the gate's art store is an empty stand-in
    import tempfile
    os.environ[rmpaths.ENV_VAR] = tempfile.mkdtemp(prefix="xart_selftest_root_")
    print(f"no RimMandrake data root here; the gate runs on an empty stand-in {os.environ[rmpaths.ENV_VAR]}")
import regen_eligibility as RE  # noqa: E402

gate = RE.Gate()


def _dest(r):
    return f"src/{r['install_mod']}/Textures/{r['tex_path']}_east.png"


def _ours(r):
    """The slot already holds art of ours: installed in the repo, or a finished render bound to this def+path."""
    tp = RE.key(r["tex_path"])
    return (E.REPO / _dest(r)).is_file() or any(t in (tp, RE.key(r["tex_path"] + "_east"))
                                                for t, _ in gate.bound_subject.get(r["race"].lower(), ()))


faced = [r for r in table if r["facings"]]
r0 = next((r for r in faced if not _ours(r)), faced[0])   # probe the NONE branch while any slot is still unmade
dest = _dest(r0)
v = gate.classify({"id": "probe", "target_def": r0["race"], "install_to": dest})
want_v = "REFUSED_REGEN" if _ours(r0) else "NONE"     # NONE before its art is made, ours once rendered or installed
expect(v["verdict"] == want_v, f"gate misreads the commissioned slot {dest}: {v['verdict']} (want {want_v}) {v['reason'][:120]}")
v2 = gate.classify({"id": "probe2", "target_def": r0["race"], "install_to": dest.replace(r0["tex_path"], r0["tex_path"] + "Bogus")})
expect(v2["verdict"] not in RE.ELIGIBLE, f"gate accepts an uncommissioned path: {v2['verdict']}")

if fails:
    print(f"FAIL selftest_extra_art_commission: {len(fails)}")
    for f in fails[:40]:
        print("  -", f)
    sys.exit(1)
print(f"gate probe: {r0['race']} -> {v['verdict']}")
print(f"OK selftest_extra_art_commission: {len(table)} looks over {len({r['biome'] for r in table})} biomes, "
      f"{len(herd_races)} herd creatures covered, commissioned {sorted(state['biomes'])}")
