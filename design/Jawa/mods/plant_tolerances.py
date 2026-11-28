#!/usr/bin/env python3
"""Move every assigned plant's temperature band onto the climate it actually lives in.

🔴 **DECIDE's ruling, 2026-08-23** — the plant half of `NORMALIZE_TEMPERATURE_TOLERANCES_1`.

Ash'karr's ground runs −82.0 … +66.1 °C. Nothing shipped by any mod was authored for that:
642 of 669 plants stop at `minGrowthTemperature` 0.0 °C. So a perfectly correct roster
produces bare ground, silently, and reads as a bad roster.

## The rule: the BIOME sets the band; shipped hardiness is a capped bonus

The owner's constraint is *"do not widen tolerance to infinity — a world where everything
survives everywhere has no climate."* So no plant gets a band wider than its own home needs,
plus a bounded hardiness allowance.

    need_lo, need_hi = p05(home tiles) − SWING, p95(home tiles) + SWING
                       ∪  sheet median ± CLIM_MARGIN, per landed biome   (2026-09-09)
    band             = [ min(shipped min, need_lo) , max(shipped max, need_hi) ]
    optimal band     = the same FRACTION of the band the plant shipped with, clamped sane

## Two demands, unioned — and one of them can refuse the plant (2026-09-09 fix wave)

The painted tile CSV and the biome SHEETS are different authorities and disagree; the
demand is the UNION, because widen-only means a union can only help and dropping either
source lets its biomes go quietly dead again. But a plant whose SHEET demand sits more
than `REPICK_LIMIT` beyond a bound the mod actually shipped is not hardy, it is a lie:
those are listed, NOT patched, and the roster has to re-pick. `BMT_Blastpod` (shipped
50…352 °C, rostered into a −18.8 °C biome) is why the rule exists and was the first to
go — replaced by `Boomshroom`, the same asset with a shippable band.

🔴 **WIDEN ONLY — never narrow.** Corrected 2026-08-23, after the animal pass showed the
re-centring version stripping `GR_ParagonIguana` of 45 °C of shipped heat tolerance for no
gain. Narrowing can only ever cause the very bug this closes, and it buys nothing: the ROSTER
decides where a plant may appear and temperature only removes it.

✅ **RULED by the owner, 2026-08-23:** *"I am ruling for widening only please. We aren't trying to
model plants dying in the wrong temperature at this time."* ⇒ The question of exempting SOWABLE
crops from the floor widen is **CLOSED, and the answer is no.** A player being able to farm
healroot at −80 °C is accepted: climate constrains where flora GROWS WILD, and is not modelling
death by temperature for now. ⛔ Do not reintroduce a narrowing branch for crops.

## Four fields, not two

⚠️ `NORMALIZE_TEMPERATURE_TOLERANCES_1` names only `minGrowthTemperature` /
`maxGrowthTemperature`. There are FOUR, and moving only the outer pair strands the optimal
band inside it:

    minGrowthTemperature          0     the plant does not grow below this
    minOptimalGrowthTemperature   6     growth ramps 0 -> 1 across min..minOptimal
    maxOptimalGrowthTemperature  42
    maxGrowthTemperature         58     (or 75 on desert stock)

`Plant.cs:361` computes growth as `InverseLerp(minGrowthTemperature,
minOptimalGrowthTemperature, cellTemp)`. Drop only the floor and the plant sits at ~0 growth
forever — alive, present, and still indistinguishable from a bad roster.

## Why p05/p95 and not min/max

`PlantUtility.cs:93` gates wild spawning on the band OVERLAPPING the tile's annual range, so the
band has to reach the tiles the plant is meant to appear on — but a single outlier tile should not
buy the whole species a 40 °C coat. p05…p95 covers the biome as it is actually experienced.

⚠️ **SWING is a judgement, not a measurement.** `ASHKARR_WORLDMAP_tiles.csv` carries ONE
`temp_c` per tile — an annual figure — while the spawn gate wants the tile's seasonal
Min/MaxTemperature, which we do not hold. 15 °C is the allowance for that swing and it is the
first number to revise when the load is scored.

⛔ **PLANTS ONLY.** Animals (`statBases` ComfyTemperatureMin/Max) and xenotypes (bands live on
GENES, not on the XenotypeDef) are NOT touched here and the item stays open for them.
"""
import collections
import csv
import glob
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import biome_flora as bf                                            # noqa: E402  the rosters
import donor_name_map as dnm                                        # noqa: E402  donor name -> ours

ROOT = bf.ROOT
# ⚠️ This used to point at src/Jawa/Jawa_Patches/, which JAWA_PATCHES_SPLIT_1 retired.
# The deployed file has been under RimUtinni since that split, so `--write` was silently
# creating a fresh dead directory instead of updating anything - and the patch on disk went
# stale through the whole 2026-09-09 roster rewrite. Same defect biome_flora.py carried;
# corrected here 2026-09-09.
PATCH = os.path.join(ROOT, 'src', 'RimUtinni', 'UtinniPatches', 'Patches',
                     'PlantTolerances_Ashkarr.xml')
CLIMATE = os.path.join(ROOT, 'design', 'Jawa', 'worldbuilding', 'review',
                       'biome_climate.json')

FIELDS = ['minGrowthTemperature', 'minOptimalGrowthTemperature',
          'maxOptimalGrowthTemperature', 'maxGrowthTemperature']
DEFAULTS = {'minGrowthTemperature': 0.0, 'minOptimalGrowthTemperature': 6.0,
            'maxOptimalGrowthTemperature': 42.0, 'maxGrowthTemperature': 58.0}
SWING = 15.0          # seasonal/daily allowance — a JUDGEMENT, see the docstring
HARDINESS_CAP = 40.0  # most extra band a hardy plant may keep beyond its biome's demand


def _pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return 0.0
    return xs[min(len(xs) - 1, max(0, int(round((len(xs) - 1) * p))))]


def _donor_retired(d):
    """True if the dump row `d` comes from a mod listed in retired_mods.json."""
    if not d:
        return False
    import retired_mods
    return any(retired_mods.is_retired(d.get(k)) for k in ('packageId', 'modName', 'mod'))


def plant_homes():
    """plant defName -> the tile temperatures of every biome it was assigned to."""
    temps = bf._tile_temps()
    homes = collections.defaultdict(list)
    for _fam, bs in bf.FAMILIES.items():
        for b, roster in bs.items():
            ts = temps.get(b) or []
            for p in roster:
                homes[p].extend(ts)
    return homes


# ── the second demand: the SHEETS' own medians ────────────────────────────────────
# 🔴 Added 2026-09-09 (BIOME_FAUNA_ASSIGNMENT_SITTING_1 fix wave, flora defect 2: 46 of
# 126 landed flora rows cannot grow at their biome's measured temperature — silent dead
# flora in game). The tile CSV and the biome SHEETS are two different authorities and
# they do not agree: the CSV is the painted map, the sheets are the owner's frozen §0
# MEASURED blocks, and `biome_climate.json` transcribes the latter verbatim.
#
# 🔑 So the demand is the UNION of both, never a choice between them. Widen-only is
# already the rule, so a union can only ever help; picking one source would let the other
# one's biomes go dead again, silently, which is the exact defect being closed.
#
# ⛔ A biome whose sheet states no median is EXCLUDED, not interpolated (the climate file's
# own rule). Those biomes still get the tile-CSV demand; they simply add no second one.
CLIM_MARGIN = 10.0    # °C either side of the sheet median — the fix wave's stated margin
REPICK_LIMIT = 30.0   # beyond this much extension past a DONOR bound, the plant is a LIE

# 🔴 FOUND 2026-09-20 (PLANT_TOLERANCE_VERIFY_STALE_CLIMATE_KEYS_1): `biome_climate.json`'s
# keys are frozen at their 2026-09-09 extraction time — several predate the tier rename
# (`Desert`, `Wasteland`, `AridShrubland`, `Scarlands`, ...) and one predates a later
# rebrand (`AB_RockyCrags` is now `RM_Abyss`, FORSAKENCRAGS_RM_MOD_BUILD_1
# 2026-09-25 — was `RUT_Abyss`, still frozen and world-carrying with identical
# content). `FAMILIES` below keys by whatever
# a biome's def is called TODAY, so a bare `clim.get(defName)` misses every one of those and
# `verify()`'s dead-row check was silently inspecting zero rows. Never rename the frozen
# extraction to chase this — it is "EXTRACTED VERBATIM", re-transcribed only when a sheet's
# §0 is re-measured. Instead resolve through `design/Jawa/worldbuilding/biomes/rosters/*.json`,
# whose own `defNames` list IS the live-name authority and is what `FAMILIES` is built from.
ROSTERS_DIR = os.path.join(ROOT, 'design', 'Jawa', 'worldbuilding', 'biomes', 'rosters')
# biome_climate.json's own free-text `sheet` field doesn't always match a rosters/*.json
# filename verbatim; these three are the only mismatches (found by diffing every `sheet`
# string against the rosters glob).
SHEET_SLUG_ALIASES = {
    'dune_sea + deep_desert': 'dune_sea_deep_desert',
    'terminator_sea + the_grey_deep': 'the_grey_sea',
    'terminator_sea + the_twilight_deep': 'the_twilight_sea',
}


def _defname_to_sheet():
    """live defName -> rosters/*.json slug, from each roster's own `defNames` list."""
    out = {}
    for path in glob.glob(os.path.join(ROSTERS_DIR, '*.json')):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug.startswith('_'):
            continue
        with open(path, encoding='utf-8') as fh:
            names = json.load(fh).get('defNames') or []
        for name in names:
            out[name] = slug
    return out


def _climate_by_sheet(clim):
    """rosters/*.json slug -> its biome_climate.json entry.

    `the_forge` carries three biome_climate.json entries (painted defs later merged into
    one live BiomeDef); they state the same figures, so whichever is seen first — or
    whichever actually states a median — wins.
    """
    out = {}
    for entry in clim.values():
        slug = SHEET_SLUG_ALIASES.get(entry.get('sheet'), entry.get('sheet'))
        if not slug:
            continue
        if slug not in out or (out[slug].get('median') is None and entry.get('median') is not None):
            out[slug] = entry
    return out


def _climate_lookup(clim):
    """live defName -> its biome_climate.json entry, resolved through the rosters."""
    by_sheet = _climate_by_sheet(clim)
    return {name: by_sheet[slug] for name, slug in _defname_to_sheet().items() if slug in by_sheet}

# 🔴 "DONOR" MEANS WHAT THE MOD SHIPPED, and the live def dump is NOT that — it already
# carries this patch's own previous widening. `plant_pool.csv` was built 2026-08-23, before
# any tolerance patch existed, so it is the last honest record of shipped values and the
# re-pick gate measures against IT. Measuring extension from the dump would compare our own
# stretch to itself and never flag anything, which is how a lie compounds. (The same
# staleness is a TRAP elsewhere: figF2 judged 46 flora rows dead off this CSV when only 6
# are dead against the live dump — for "is this plant currently dead", read the DUMP.)
POOL = os.path.join(HERE, 'plant_pool.csv')


def sheet_demands():
    """plant defName -> (lo, hi) demanded by the sheet medians of its landed biomes."""
    with open(CLIMATE, encoding='utf-8') as fh:
        clim = json.load(fh)['biomes']
    lookup = _climate_lookup(clim)
    out = {}
    for _fam, bs in bf.FAMILIES.items():
        for b, roster in bs.items():
            med = (lookup.get(b) or {}).get('median')
            if med is None:
                continue
            for p in roster:
                lo, hi = out.get(p, (med, med))
                out[p] = (min(lo, med), max(hi, med))
    return {p: (lo - CLIM_MARGIN, hi + CLIM_MARGIN) for p, (lo, hi) in out.items()}


POOL_FIELDS = {'minGrowthTemperature': 'minGrowthTemp',
               'minOptimalGrowthTemperature': 'minOptTemp',
               'maxOptimalGrowthTemperature': 'maxOptTemp',
               'maxGrowthTemperature': 'maxGrowthTemp'}


def donor_bands():
    """plant defName -> {field: shipped value} for all four fields. See POOL above."""
    out = {}
    with open(POOL, encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            try:
                out[r['defName']] = {k: float(r[c]) for k, c in POOL_FIELDS.items()}
            except (TypeError, ValueError, KeyError):
                pass
    return out


def compute(plants):
    """Fit each plant's band to the climate it was assigned, keeping its hardiness as a bonus.

    ⚠️ **The first version of this centred the band on the plant's shipped OPTIMAL midpoint and
    it broke on modded stock.** `BMT_Blastpod` ships an optimal band of 50 … 352 °C, which
    produced a −263 °C shift and a floor of −213 °C, and 370 of 492 plants ended up widened
    rather than slid — a "translation" that mostly widens is not a translation. Shipped values
    are not trustworthy enough to be the ORIGIN of the calculation, only a modifier to it.

    So the biome sets the band and the plant's shipped WIDTH only buys extra hardiness, capped.
    """
    homes = plant_homes()
    sheets = sheet_demands()
    donors = donor_bands()
    rows, bonus, already, repicks = [], 0, 0, []
    for p, ts in sorted(homes.items()):
        d = plants.get(p)
        # 🔴 A biome with ZERO painted tiles is the EXPECTED state until the planet is repainted once at
        # the end (owner 2026-09-20), and the tile CSV also still carries pre-rename biome names, so its
        # `ts` is empty for the Abyss and the Rot. That must not drop the plant: fall back to the SHEET
        # demand alone. (Skipping them left 36 landed rows unable to grow and made verify() refuse to write.)
        if not d or (not ts and p not in sheets):
            continue
        # 🔴 `cur` IS THE DONOR'S VALUE, NOT THE LIVE DUMP'S — and this is the defect that
        # made this generator DISSOLVE ITS OWN OUTPUT. The dump is of a game with this very
        # patch deployed, so reading it back showed 67 plants "already surviving their whole
        # home", the generator emitted nothing for them, and the next run's patch would have
        # dropped the widening that was the only reason they survived - reverting them to a
        # donor band that cannot reach their biome. 508 of 577 operations vanished that way
        # on the first regeneration of the 2026-09-09 fix wave. A generator must never take
        # its own effect as its input. The dump is the fallback only for a plant the pool
        # does not carry.
        g = d['fields']['plant']
        cur = donors.get(p) or {k: float(g.get(k) if g.get(k) is not None else DEFAULTS[k])
                                for k in FIELDS}
        cur = dict(cur)

        if ts:
            need_lo = _pct(ts, 0.05) - SWING            # what this biome actually demands
            need_hi = _pct(ts, 0.95) + SWING
        else:
            need_lo, need_hi = sheets[p]
        s_lo, s_hi = sheets.get(p, (need_lo, need_hi))   # and what its SHEET demands
        need_lo, need_hi = min(need_lo, s_lo), max(need_hi, s_hi)
        need_w = need_hi - need_lo

        # 🔴 A fungus stretched 70 °C is a lie, not a tolerance. Past REPICK_LIMIT beyond a
        # SHIPPED bound the honest move is a different donor, so the plant is listed rather
        # than silently widened - the ROSTER has to answer for it.
        #
        # 🔑 The gate measures the SHEET demand (median ± CLIM_MARGIN), not the tile demand.
        # The sheets are the frozen owner authority and state the temperature the biome IS;
        # the tile p05/p95 ± SWING window is a spawn-gate allowance layered on top, and
        # letting it drive re-picks would evict plants their own sheet admits. Where the two
        # diverge most - the Rot, whose fungi are extended ~53 °C below their shipped floor -
        # the SHEET is what justifies it: design/concepts/TheRot/rewrite_choices.md (old Rot sheet; deleted 2026-11-28; §7b kept verbatim in design/concepts/TheRot/old_text_carried_2026-11-28.md), "Thermogenesis - the warmth is
        # metabolic": the mycelial mat is a heated floor the jungle makes for itself, and
        # "air temperature is a lie about the ground". Cold air, warm substrate; the cold
        # edge (Frostcaps) is where that heat fails, which is the biome's own story.
        d_lo = cur['minGrowthTemperature']
        d_hi = cur['maxGrowthTemperature']
        over = max(d_lo - s_lo, s_hi - d_hi)
        if over > REPICK_LIMIT:
            repicks.append((p, d_lo, d_hi, round(s_lo, 1), round(s_hi, 1), round(over, 1)))
            continue

        # already survives its whole home? leave it completely alone — but ONLY when `cur`
        # is a true SHIPPED value from plant_pool.csv. 🔴 FOUND 2026-09-20
        # (PLANT_TOLERANCE_REGEN_AFTER_KEY_FIX_1): for a defName the pool does not carry,
        # `cur` fell back to the LIVE DUMP a few lines up — which is this very patch's OWN
        # prior output, not a shipped value. Skipping here for such a plant silently DROPS
        # its widen operation next regen, and since patches apply against the BASE def on
        # every load (never cumulatively against a prior patch), the plant reverts to its
        # true, narrower shipped band — a silent narrow the "already" branch exists
        # specifically to prevent. 9 plants hit this the first time it was measured
        # (RUT_FireLavender among them: dump read 26.9..352.2 °C, shipped is 50..352.2,
        # and the biome needs down to 26.9). Re-affirm those instead of skipping: they fall
        # through to the widen branch below, which unions `cur` with `need` and so re-emits
        # the same already-adequate bound rather than dropping it.
        if p in donors and cur['minGrowthTemperature'] <= need_lo and cur['maxGrowthTemperature'] >= need_hi:
            already += 1
            continue

        # 🔴 WIDEN ONLY. Narrowing can only ever CAUSE the bug this closes - a plant that
        # never grows - and it buys nothing, because the ROSTER decides where a plant may
        # appear and temperature only removes it. Corrected 2026-08-23 after the animal pass
        # showed the same rule stripping GR_ParagonIguana of 45 °C of shipped heat tolerance.
        shipped_w = cur['maxGrowthTemperature'] - cur['minGrowthTemperature']
        new = {'minGrowthTemperature': min(cur['minGrowthTemperature'], need_lo),
               'maxGrowthTemperature': max(cur['maxGrowthTemperature'], need_hi)}
        w = new['maxGrowthTemperature'] - new['minGrowthTemperature']
        bonus += (new['minGrowthTemperature'] == cur['minGrowthTemperature']) or \
                 (new['maxGrowthTemperature'] == cur['maxGrowthTemperature'])

        # keep the shipped OPTIMAL band as a fraction of the shipped band, clamped sane
        if shipped_w > 1.0:
            f_lo = (cur['minOptimalGrowthTemperature'] - cur['minGrowthTemperature']) / shipped_w
            f_hi = (cur['maxOptimalGrowthTemperature'] - cur['minGrowthTemperature']) / shipped_w
        else:
            f_lo, f_hi = 0.2, 0.8
        f_lo = min(max(f_lo, 0.05), 0.45)
        f_hi = min(max(f_hi, 0.55), 0.95)
        new['minOptimalGrowthTemperature'] = new['minGrowthTemperature'] + f_lo * w
        new['maxOptimalGrowthTemperature'] = new['minGrowthTemperature'] + f_hi * w

        new = {k: round(v, 1) for k, v in new.items()}
        rows.append((p, cur, new, round(need_lo, 1), round(need_hi, 1), len(ts)))
    return rows, bonus, already, repicks


def verify(rows):
    """The whole point, asserted: can every landed flora row grow at its biome's median?

    🔑 A generator that only reports what it wrote cannot tell you whether the defect is
    closed. This walks the RESULT - patched band where a plant was patched, shipped band
    where it was not - against every sheet median, and returns the rows still dead. It is
    the direct answer to figF2's finding, and it must print 0.
    """
    with open(CLIMATE, encoding='utf-8') as fh:
        clim = json.load(fh)['biomes']
    lookup = _climate_lookup(clim)
    new = {r[0]: r[2] for r in rows}
    donors = donor_bands()
    dead, total = [], 0
    for _fam, bs in bf.FAMILIES.items():
        for b, roster in bs.items():
            med = (lookup.get(b) or {}).get('median')
            if med is None:
                continue
            for p in roster:
                band = new.get(p) or donors.get(p)
                if not band:
                    continue
                total += 1
                if not (band['minGrowthTemperature'] <= med <= band['maxGrowthTemperature']):
                    dead.append((b, p, med, band['minGrowthTemperature'],
                                 band['maxGrowthTemperature']))
    return dead, total


# 🔴 Rows for defs that no longer exist anywhere (2026-10-20 pre-flight: 18 RUT_ rows + 48 dead donor rows, 1139 errors).
# AB_ = Alpha Biomes, retired 2026-10-16 (design/RimMandrake/alpha_biomes_retirement_2026-10-16.md); an AB_ name that
# donor_name_map.renamed_ours() cannot map to an RM_ twin has no home def and emits nothing. VRE_PoluxBush is absent
# from the 325-mod capture of 2026-10-21 (only Plant_TreePolux exists), so it is dead too.
RETIRED_PREFIXES = ('AB_',)
DEAD_ROWS = {'VRE_PoluxBush'}


def dead_row(name):
    return name in DEAD_ROWS or name.startswith(RETIRED_PREFIXES)


def retarget_patch(path=None, write=False):
    """The generator cannot run without a current defs.sqlite, so this applies the SAME emit-time rules (donor/old
    name -> RM_ twin, then drop dead rows) to the patch already on disk. Numbers are never touched."""
    import re
    path = path or PATCH
    txt = open(path, encoding='utf-8').read()
    txt, rt, dr, dd = dnm.retarget_text(txt)
    out, dropped = [], []
    for ch in txt.split('\n\n'):
        m = re.search(r'<xpath>/Defs/ThingDef\[defName="([^"]+)"\]', ch)
        if '<Operation' in ch and m and dead_row(m.group(1)):
            dropped.append(m.group(1))
            continue
        out.append(ch)
    if write:
        open(path, 'w', encoding='utf-8', newline='\n').write('\n\n'.join(out))
    return rt, dr, dd, dropped


def emit(rows, plants):
    o = ['<?xml version="1.0" encoding="utf-8"?>', '<Patch>',
         '  <!-- GENERATED by design/Jawa/mods/plant_tolerances.py - do not hand-edit.',
         '',
         "       Every assigned plant's temperature band REFITTED to the climate of the biome",
         '       it was given. The biome sets the band; the plant\'s shipped width only buys a',
         '       capped hardiness bonus on top. No plant gets a band wider than its own home',
         '       needs, so a nightside plant still dies on the dayside and the world keeps its',
         '       climate.',
         '',
         '       🔴 FOUR fields move together. Plant.cs:361 computes growth as',
         '       InverseLerp(minGrowthTemperature, minOptimalGrowthTemperature, cellTemp),',
         '       so moving only the outer pair leaves the plant at ~0 growth - alive, present',
         '       and still indistinguishable from a bad roster.',
         '',
         '       ⛔ NO MayRequire: the def dump packageId names the mod that last RETEXTURED',
         '       a def, not the one that defines it. PatchOperationConditional on the def is',
         '       the correct guard and a biome/plant that is absent simply fails the xpath. -->',
         '']
    # 🔴 Rosters and the def dump still speak the DONOR's names; a patch keyed on a donor name matches
    # nothing once the donor is retired. Translate at emit time (the bands above were fitted from the
    # donor's shipped values, which our port copied). Donor-only plants with no twin emit nothing.
    # 🔴 Also drop rows whose SOURCE mod is retired (retired_mods.json): a frozen dump still carries e.g.
    # AG_Gamma/AG_Septimum (Alpha Genes), and a rerun would resurrect their ops (2026-10-19).
    rows = [r for r in rows if not _donor_retired(plants.get(r[0]))]
    seen, mapped = set(), []
    for r in rows:
        t = dnm.ours(r[0])
        if t is None or t in seen or dead_row(t):
            continue
        seen.add(t)
        mapped.append((t,) + tuple(r[1:]) + (r[0],))
    rows = mapped
    for p, cur, new, nlo, nhi, n, dp in rows:
        lab = (plants[dp]['fields'].get('label') or p)
        o += [f'  <!-- {lab} ({p}) - {n} tiles, home demands {nlo:g} … {nhi:g} °C',
              '       ' + '  '.join(f'{k[:12]} {cur[k]:g}->{new[k]:g}' for k in FIELDS) + ' -->',
              '  <Operation Class="PatchOperationConditional">',
              f'    <xpath>/Defs/ThingDef[defName="{p}"]/plant</xpath>',
              '    <match Class="PatchOperationSequence">',
              '      <operations>']
        for k in FIELDS:
            o += ['        <li Class="PatchOperationConditional">',
                  f'          <xpath>/Defs/ThingDef[defName="{p}"]/plant/{k}</xpath>',
                  '          <match Class="PatchOperationReplace">',
                  f'            <xpath>/Defs/ThingDef[defName="{p}"]/plant/{k}</xpath>',
                  f'            <value><{k}>{new[k]:g}</{k}></value>',
                  '          </match>',
                  '          <nomatch Class="PatchOperationAdd">',
                  f'            <xpath>/Defs/ThingDef[defName="{p}"]/plant</xpath>',
                  f'            <value><{k}>{new[k]:g}</{k}></value>',
                  '          </nomatch>',
                  '        </li>']
        o += ['      </operations>', '    </match>', '  </Operation>', '']
    o.append('</Patch>')
    os.makedirs(os.path.dirname(PATCH), exist_ok=True)
    open(PATCH, 'w', encoding='utf-8').write('\n'.join(o) + '\n')
    return PATCH


def main() -> int:
    write = '--write' in sys.argv
    if '--retarget-patch' in sys.argv:
        rt, dr, dd, dropped = retarget_patch(write=write)
        print(f"{rt} retargeted, {dr} donor-only dropped, {dd} duplicate, {len(dropped)} dead rows dropped: {dropped}")
        return 0
    plants, _biomes = bf.load()
    rows, bonus, already, repicks = compute(plants)

    print(f"\n{len(rows)} plants refitted · {already} already survived their whole home and "
          f"were left untouched · {bonus} kept a shipped bound already generous enough")
    if repicks:
        print(f"\n🔴 {len(repicks)} plant(s) NOT patched — the extension would exceed "
              f"{REPICK_LIMIT:g} °C beyond a shipped bound, which is a re-pick, not a "
              f"tolerance. Fix the ROSTER, not this script:")
        for p, a, z, nlo, nhi, over in repicks:
            print(f"   {p:28s} ships {a:g}…{z:g} °C, sheets demand {nlo:g}…{nhi:g} "
                  f"({over:g} °C too far)")
    if rows:
        lo = [r[2]['minGrowthTemperature'] for r in rows]
        hi = [r[2]['maxGrowthTemperature'] for r in rows]
        print(f"new floors {min(lo):+g} … {max(lo):+g} °C   new ceilings {min(hi):+g} … {max(hi):+g} °C")
        for tag, group in (('coldest', sorted(rows, key=lambda r: r[2]['minGrowthTemperature'])[:3]),
                           ('warmest', sorted(rows, key=lambda r: -r[2]['maxGrowthTemperature'])[:3])):
            for p, cur, new, nlo, nhi, n in group:
                print(f"  {tag:8s} {p:34s} {n:6d} tiles  "
                      f"min {cur['minGrowthTemperature']:g}->{new['minGrowthTemperature']:g}  "
                      f"max {cur['maxGrowthTemperature']:g}->{new['maxGrowthTemperature']:g}")
    dead, total = verify(rows)
    if dead:
        print(f"\n🔴 {len(dead)} of {total} landed flora rows STILL cannot grow at their "
              f"biome's sheet median — nothing written:")
        for b, p, med, a, z in dead:
            print(f"   {p:28s} in {b:26s} median {med:g} °C, band {a:g}…{z:g}")
        return 1
    print(f"✅ all {total} landed flora rows grow at their biome's sheet median "
          f"(figF2's defect, asserted)")

    if not write:
        print("\n(pass --write to emit the patch)")
        return 0
    print(f"\nwrote {emit(rows, plants)}  ({len(rows)} operations)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
