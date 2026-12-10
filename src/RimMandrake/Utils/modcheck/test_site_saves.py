#!/usr/bin/env python3
"""modcheck.test_site_saves -- clean saved test maps (TESTSITE_SAVES_BUILD_ONE_CALM_MAP; owner by card 2026-10-15:
"Clean saved maps" -- one cleared, calm map per suite, saved once; every run loads it instead of generating a fresh map).

Why: live rounds 5-8 spent ~6 h and met ~9 test-environment hazards (heat, fogged mechs and shrine pawns, storm fires,
spiders/hives, stray drones, a river ending at the sea, ferry banks) and ~0 mod defects. Every one came with the fresh
map. A save is cleaned ONCE, read back, and then the same clean map comes back on every load.

    python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py list
    python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py build calm            # fresh quicktest -> clean -> save
    python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py build river           # + river_site.py, home map dropped
    python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py build pyrelands --fingerprint 417df172fdb5 --from-tag r6
    python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py load calm             # load + read-back check
    python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py check calm            # read-back on the current map
    python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py prove river --build-if-missing  # A1 header [+ A2 load unless --no-load], exit 0/1

The suites call load_site() themselves by default (proof_all.py, validation_v2.py, extension_proof.py --site river);
each keeps a --fresh-map flag for the old path. Pyrelands keeps its own fixture loader (northstar_site.py
--reload-only --tag calm), which this module's `build pyrelands` feeds.

Two clean profiles:
  calm    every map-gen danger AND every unowned artificial building (ruins), for suites whose subject is not the
          map's own content (GSS, FlowWorks).
  danger  only the dangers (ancient-danger containers with their contents, triggers, hostiles, hives, explosives), for
          a biome suite whose subject IS the map (Pyrelands reads its ruins and its wildlife census).
Both: every fog/proximity trigger + signal action disarmed, the whole map unfogged with the re-sweep
(testenv_guards.clear_map_fog), the map-only quiet profile, Clear weather, no fire, queue cleared.
The ancient-danger CONTAINERS go by Vanish (Building_Casket.Destroy(Vanish) -> innerContainer.ClearAndDestroyContents:
the sleepers in a casket are destroyed with it, never dropped) BEFORE the unfog (owner 2026-10-15: "The pawns that emerge
from an ancient danger (hidden site on the map) may not be there before you open it, not sure.").

`call` is anything shaped call(tool, **params) -> dict (a bridge client's .call, rimdrive Session.call, a fake).
"""
import json
import os
import re
import shutil
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_UTILS = os.path.dirname(_HERE)
for _p in (_HERE, _UTILS):
    if _p not in sys.path:
        sys.path.append(_p)

import testenv_guards as TG  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import save_uncompress  # noqa: E402
from rmpaths import rm_str  # noqa: E402


def default_work_dir():
    """Evidence + saves_backup_* dir: agent scratch, never the repo (a backup is the whole Saves folder).
    rm_str raises RmDataRootUnset when no storage root is configured; there is no repo fallback."""
    return rm_str("scratch", "test_site_saves")

REGISTRY = os.path.join(_HERE, "test_site_saves.json")

SITES = {
    # v2 (2026-10-18, FOUNDRY): v1 was saved on a 22-mod list; loaded on the 11-mod flowworks tier its missing creatures'
    # corpses (Corpse_RSW_*, Corpse_RM_*) left Verse.MapDrawer.WholeMapChanged throwing every frame, so step_game_ticks
    # advanced 0 ticks and no pawn moved (validation_v2's whole pawn block, day 3 + day 4). v2 was built on the 11-mod tier.
    # v3 (CHUNKS_FIX_SAVE_ERRORS_NOT_DEAD_NAMES): v2 with its compressed thing grid expanded by save_uncompress.py. A small
    # list's save did NOT load clean on a superset: on the full list v2 lost 1704 chunks and 34 uranium cells at 1738
    # warnings per load. save_site now expands every site saved.
    "calm": {"save": "RM_TestSite_calm_v3", "profile": "calm", "size": 250, "temp": (5.0, 30.0), "minColonists": 3,
             "suites": ["GimmeSomeSlack/northstar/proof_all.py --live", "FlowWorks/northstar/validation_v2.py --live"]},
    # v2 (RIVER_SITE_REBUILD_FOR_FOURTEEN_MODS): v1 was saved 2026-10-15 on the owner's 22-mod list (vfe.insectoid2,
    # sarg.alphaanimals, rsw.swbestiary ...); on the 14-mod fw_gss_sitting list its VFEInsectoids GameComponent could not
    # load and Map.FinalizeLoading NRE'd into a Root-level Update() storm. v2 is built on fw_gss_sitting (`tier`), and
    # `prove river` refuses any save whose header names a mod the running list lacks.
    # v3 (FIXTURES_FIX_REST_STILL_COMPRESSED): v2 with its compressed grid expanded, as calm_v3. Likewise cauldron_v3,
    # contagion_v3 and leaningscrub_v3.
    "river": {"save": "RM_TestSite_river_v3", "profile": "calm", "size": 250, "temp": (5.0, 30.0), "minColonists": 3,
              "minRiverEdges": 2, "tier": "fw_gss_sitting",
              "suites": ["FlowWorks/northstar/extension_proof.py --live --site river"]},
    # visit5 (RIMMANDRAKE_ROUTE_PYRE_TESTQ_OFF_STEVE_NO_SITE_THERE): the site Pyrelands in-game visit 5 built on tier
    # pyrelands; calm3's header named three retired donors and the site was never on SteveDesktop.
    # v030 (Pyrelands 0.3.0 visit 1, 2026-12-10, ArchBig): visit5 holds a drug-policy entry for RM_RimeNoduleEuphoric, which
    # TerminalBiomes 379b8cb7707 made inedible, so every pawn's drug check logged "RM_RimeNoduleEuphoric is not ingestible."
    # and failed the five registered-site scenes' no-error rows. Rebuilt from the 0.3.0 fixture v030v1big (tile 4326).
    "pyrelands": {"save": None, "profile": "danger", "size": 250, "temp": None, "minColonists": 3, "tag": "v030",
                  "suites": ["Pyrelands/northstar_site.py --reload-only --tag v030, then northstar_driver run"]},
    # BIOME_SPRINT_PROVE_SCRUB_SETS_PACE: a scratch-world RM_Cauldron patch, danger-cleaned (wildlife and vents stay).
    # Single source: src/RimMandrake/Cauldron/site_spec.py site_entry() (selftest_cauldron_site.py compares the two).
    # `builder` = the module whose build_site_save(session, work_dir) `build cauldron` runs.
    # v2 (2026-10-21): v1 was saved with VEF loaded and biomes_sprint then lacked it, so its load died in FinalizeLoading.
    "cauldron": {"save": "RM_TestSite_cauldron_v3", "profile": "danger", "size": 250, "temp": (0.0, 30.0),
                 "minColonists": 3, "biome": "RM_Cauldron", "builder": "Cauldron/prep_site.py",
                 "suites": ["northstar_driver/cli.py run --mod Cauldron --plan src/RimMandrake/Cauldron/northstar_plan.py"]},
    # Same recipe, shared in biome_site.py. Single sources: <Biome>/site_spec.py site_entry() (each biome's
    # selftest_<biome>_site.py compares). Contagion: no Burn at save/reload. LeaningScrub: the Lean heading points at the
    # sun before the save and must come back unchanged off it (LEANING_SCRUB_SITE_BUILD_LEANS_ONE_WAY).
    # v2 (2026-11-02): v1 carried the same retired donors as leaningscrub_v1 (sarg.alphabiomes, vfe.insectoid2).
    "contagion": {"save": "RM_TestSite_contagion_v3", "profile": "danger", "size": 250, "temp": (0.0, 38.0),
                  "minColonists": 3, "biome": "RM_Contagion", "builder": "Contagion/prep_site.py",
                  "suites": ["northstar_driver/cli.py run --mod Contagion --plan src/RimMandrake/Contagion/northstar_plan.py"
                             " (on-Contagion arm only; needs the arm split first)"]},
    # v2 (2026-10-21): v1 was saved with Alpha Biomes + VFE Insectoids 2 (retired donors); its load died in FinalizeLoading.
    "leaningscrub": {"save": "RM_TestSite_leaningscrub_v3", "profile": "danger", "size": 250, "temp": (0.0, 32.0),
                     "minColonists": 3, "biome": "RM_LeaningScrub", "builder": "LeaningScrub/prep_site.py",
                     "suites": ["northstar_driver/cli.py run --mod LeaningScrub --plan "
                                "src/RimMandrake/LeaningScrub/northstar_plan.py"]},
}

# Ancient-danger containers and map-gen threats (r8 spawner probe, 4 maps: every released group sat in a shrine with
# AncientCryptosleepCasket + AncientHermeticCrate + Sarcophagus within 3 cells; hives/egg sacs/glow pods on r5-r8 maps).
DANGER_RE = re.compile(r"(Cryptosleep|Casket|HermeticCrate|Sarcophag|^Hive$|^BI_Hive|EggSac|GlowPod|"
                       r"Turret|MechDrop|MechCluster|Spawner|Warhead|Mortar|Shell_|Pulser|Monolith$)", re.I)
# Explosive and pulser ITEMS that a fire or a curious colonist sets off (r8: Shell_AntigrainWarhead in two shrines).
DANGER_ITEM_DEFS = ("Shell_AntigrainWarhead", "Shell_HighExplosive", "Shell_Incendiary", "Shell_EMP", "Shell_Firefoam",
                    "Shell_Smoke", "Shell_ChemFuel", "Shell_Toxic", "PsychicAnimalPulser", "ShardAnimalPulser",
                    "PsychicSoothePulser", "PsychicInsanityLance", "PsychicShockLance")
# Kept on purpose (L1 2026-10-15, 3 of 6 quicktest rolls): Anomaly's Fallen monolith (VoidMonolith) is placed on every
# new colony map, has hitPoints -1 (destroy_batch cannot remove it) and stays inert until a colonist is ordered to study
# or activate it. It matched `Monolith$` and failed every clean, so it is exempt from the danger and ruin passes.
INERT_FIXTURES = ("VoidMonolith",)
LIST_LIMIT = 5000
POLL_S = 1.0


def _ok(r):
    return isinstance(r, dict) and r.get("success") is not False


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def is_danger_def(d):
    return bool(d) and (bool(DANGER_RE.search(d)) or d in DANGER_ITEM_DEFS)


def _things(call, **kw):
    """-> (rows, error). A truncated listing is an error: it must never read as 'all gone'."""
    r = call("jawa/list_things", limit=LIST_LIMIT, **kw)
    if not _ok(r) or not isinstance(r.get("things"), list):
        return [], "list_things %s failed: %s" % (kw, str(r)[:200])
    if r.get("isCompleteList") is False or (r.get("countMatched") or 0) > len(r["things"]):
        return [], "list_things %s truncated (%s matched)" % (kw, r.get("countMatched"))
    return [t for t in r["things"] if t.get("x") is not None and t.get("z") is not None], None


def _unowned(t):
    return (t.get("factionName") or t.get("faction")) in (None, "", "None")


def _player(t):
    """list_things: `faction` is the FactionDef defName (PlayerColony/PlayerTribe...), `factionName` the colony's own
    name ("New Arrivals"), so only `faction` can say player."""
    return str(t.get("faction") or "").startswith("Player") or t.get("isPlayer") is True


def danger_things(call):
    """Map-gen danger things on the current map: buildings by DANGER_RE (never the player's), items by DANGER_ITEM_DEFS.
    -> (rows, error)."""
    b, e1 = _things(call, group="BuildingArtificial")
    i, e2 = _things(call, defName=",".join(DANGER_ITEM_DEFS))
    rows = [t for t in b if is_danger_def(t.get("def")) and not _player(t) and t.get("def") not in INERT_FIXTURES] + i
    return rows, e1 or e2


def ruin_things(call, natural=("SteamGeyser", "VHGE_GasGeyser") + INERT_FIXTURES):
    """Unowned artificial buildings (ruins, walls, columns, shrine decor), natural scenery excluded. -> (rows, error)."""
    b, err = _things(call, group="BuildingArtificial")
    return [t for t in b if _unowned(t) and t.get("def") not in natural], err


def _vanish_cells(call, rows, categories, passes, relist):
    total, left = 0, rows
    for _ in range(passes):
        if not left:
            break
        rects = ";".join("%d,%d,1,1" % (t["x"], t["z"]) for t in left)
        r = call("jawa/destroy_batch", rects=rects, categories=categories)
        if _ok(r):
            total += len(left)
        left, err = relist()
        if err:
            return left, total, err
    return left, total, None


def _vanish_pawns(call, profile):
    """calm: every non-colonist (destroy_bulk nonColonists). danger: hostile pawns only, each by id (Destroy(Vanish), no
    death action, no corpse), so a biome site keeps the wildlife its census measures (L1 2026-10-15: the first
    Pyrelands build vanished all 14 non-colonists, the wild animals with the hostiles). -> (count, error)."""
    if profile == "calm":
        db = call("jawa/destroy_bulk", filter="nonColonists", dryRun=False) or {}
        return db.get("matchedCount"), (None if _ok(db) else "destroy_bulk nonColonists failed: %s" % str(db)[:200])
    r = call("jawa/list_pawns", faction="hostile", limit=500) or {}
    if not _ok(r) or not isinstance(r.get("pawns"), list):
        return None, "list_pawns hostile failed: %s" % str(r)[:200]
    n = 0
    for p in r["pawns"]:
        if p.get("dead"):
            continue
        v = call("jawa/pawn_force_incapacitate", pawn=p.get("id"), action="vanish") or {}
        n += 1 if (_ok(v) and v.get("destroyedAfter") is True) else 0
    return n, None


class call_session(object):
    """Adapter: a bare call(tool, **kw) as an object with .call (what testenv_guards / quiet_site take)."""

    def __init__(self, call):
        self.call = call


def clean_map(call, profile, quiet=True):
    """The one cleaning pass. Order matters: triggers first (nothing may fire), then the danger containers by Vanish
    (contents destroyed, never dropped), then every non-colonist pawn, then (calm) the ruins, then the WHOLE-map unfog
    with its re-sweep (no fogged pocket survives into the save, so no later wall removal can flood, letter or wake),
    then a second danger/trigger pass and the map-only quiet profile, then the sky. -> receipt dict; receipt['problems']
    is empty only when every step read back clean."""
    if profile not in ("calm", "danger"):
        raise ValueError("profile must be calm or danger")
    S = call_session(call)
    rec = {"profile": profile, "utc": _now(), "problems": []}
    rec["triggers"] = TG.disarm_fog_triggers(S)
    if rec["triggers"].get("verified") is not True:
        rec["problems"].append("fog triggers not disarmed: %s" % (rec["triggers"].get("error") or rec["triggers"].get("left")))
    d0, err = danger_things(call)
    rec["dangerFound"] = sorted({t.get("def") for t in d0})
    left, n, err2 = _vanish_cells(call, d0, "Building,Item", 4, lambda: danger_things(call))
    rec["dangerVanished"], rec["dangerLeft"] = n, [(t.get("def"), t.get("x"), t.get("z")) for t in left]
    if err or err2 or left:
        rec["problems"].append("danger things: %s" % (err or err2 or rec["dangerLeft"][:6]))
    rec["pawnsVanished"], err = _vanish_pawns(call, profile)
    if err:
        rec["problems"].append("pawns: %s" % err)
    if profile == "calm":
        r0, err = ruin_things(call)
        left, n, err2 = _vanish_cells(call, r0, "Building,Item", 5, lambda: ruin_things(call))
        rec["ruinsVanished"], rec["ruinsLeft"] = n, len(left)
        if err or err2 or left:
            rec["problems"].append("ruins: %s" % (err or err2 or "%d left" % len(left)))
    # L1 2026-10-15 (HARNESS): vanishing shrine walls/caskets above opens their fog pocket and releases the sleepers
    # (4 mechs listed hostile at the unfog guard, after the first sweep), so sweep non-colonists again before the unfog.
    rec["pawnsVanishedBeforeUnfog"], err = _vanish_pawns(call, profile)
    if err:
        rec["problems"].append("pawns before the unfog: %s" % err)
    rec["fog"] = TG.clear_map_fog(S)
    if rec["fog"].get("verified") is not True:
        rec["problems"].append("fog: %s" % rec["fog"].get("error"))
    # after the unfog: anything the fog hid is now listable; one more trigger + danger pass, then read back
    rec["triggersAfter"] = TG.disarm_fog_triggers(S)
    if rec["triggersAfter"].get("verified") is not True:
        rec["problems"].append("fog triggers after the unfog: %s" % (rec["triggersAfter"].get("error") or rec["triggersAfter"].get("left")))
    d1, err = danger_things(call)
    left, n, err2 = _vanish_cells(call, d1, "Building,Item", 3, lambda: danger_things(call))
    rec["dangerAfterUnfog"] = sorted({t.get("def") for t in d1})
    if err or err2 or left:
        rec["problems"].append("danger things after the unfog: %s" % (err or err2 or [(t.get("def")) for t in left][:6]))
    if quiet:
        import quiet_site as QS
        rec["quietMap"] = QS.site_profile_receipt(S, "test_site_saves_clean", controls=QS.MAP_ONLY + ("modal_broker",))
        if rec["quietMap"].get("error") or rec["quietMap"].get("problems"):
            rec["problems"].append("quiet map profile: %s" % (rec["quietMap"].get("error") or rec["quietMap"].get("problems")))
    mi = call("jawa/map_info") or {}
    rec["sky"] = TG.calm_sky(S, (int(mi.get("sizeX", 250)), int(mi.get("sizeZ", 250))))
    if rec["sky"].get("verified") is not True:
        rec["problems"].append("sky: %s" % rec["sky"].get("error"))
    call("jawa/incident_queue_clear")
    return rec


def _colonists(call):
    r = call("jawa/list_pawns", limit=500) or {}
    rows = r.get("pawns") or []
    return [p for p in rows if p.get("isPlayer") and p.get("intelligence", "Humanlike") == "Humanlike" and not p.get("dead")]


def check_map(call, site):
    """Read-back that the CURRENT map is still a clean `site` (after a build, and after every load). Touches nothing
    except a 1x1 unfog probe (the fog count has no read-only tool; on a clean map it changes nothing).
    -> {"verified": bool, "problems": [...], ...readings}."""
    spec = SITES[site]
    out = {"site": site, "utc": _now(), "problems": []}
    P = out["problems"]
    S = call_session(call)
    mi = call("jawa/map_info") or {}
    out["map"] = {k: mi.get(k) for k in ("tile", "mapId", "sizeX", "sizeZ", "mapBiome", "outdoorTempNow")}
    if spec.get("size") and (mi.get("sizeX"), mi.get("sizeZ")) != (spec["size"], spec["size"]):
        P.append("map is %sx%s, want %d" % (mi.get("sizeX"), mi.get("sizeZ"), spec["size"]))
    if spec.get("biome") and mi.get("mapBiome") != spec["biome"]:
        P.append("map biome %s, want %s" % (mi.get("mapBiome"), spec["biome"]))
    fg = call("jawa/set_fog", action="unfog", rect="0,0,1,1") or {}
    out["foggedCells"] = fg.get("foggedCellsNow")
    if fg.get("foggedCellsNow") != 0:
        P.append("fogged cells: %s" % fg.get("foggedCellsNow"))
    tr, err = TG._list_triggers(S)
    out["triggers"] = len(tr) if not err else None
    if err or tr:
        P.append("triggers: %s" % (err or [(t["def"], t["x"], t["z"]) for t in tr][:6]))
    dg, err = danger_things(call)
    out["danger"] = sorted({t.get("def") for t in dg}) if not err else None
    if err or dg:
        P.append("danger things: %s" % (err or out["danger"]))
    if spec["profile"] == "calm":
        rn, err = ruin_things(call)
        out["ruins"] = len(rn) if not err else None
        if err or rn:
            P.append("ruins: %s" % (err or "%d (%s)" % (len(rn), sorted({t.get('def') for t in rn})[:6])))
    ids, err = TG._hostile_pawns(S)
    out["hostiles"] = ids
    if err or ids:
        P.append("hostile pawns: %s" % (err or ids[:6]))
    qs = call("jawa/quiet_site", action="status") or {}
    thr = [t for t in qs.get("threats") or [] if not t.get("kept")]
    out["threatStructures"] = [(t.get("def"), t.get("id")) for t in thr] if _ok(qs) else None
    if not _ok(qs) or thr:
        P.append("threat structures: %s" % (out["threatStructures"] if _ok(qs) else str(qs)[:160]))
    fires, err = _things(call, defName="Fire")
    out["fires"] = len(fires) if not err else None
    if err or fires:
        P.append("fires: %s" % (err or len(fires)))
    w = call("jawa/weather_get") or {}
    wx = w.get("weather") or {}
    out["weather"] = {"current": wx.get("current"), "rainRate": wx.get("rainRate")}
    if (wx.get("rainRate") or 0) > 0.01:
        P.append("raining: %s" % out["weather"])
    band = spec.get("temp")
    t = mi.get("outdoorTempNow")
    if band and (not isinstance(t, (int, float)) or not band[0] <= t <= band[1]):
        P.append("outdoor %s C outside the safe band %s" % (t, band))
    cols = _colonists(call)
    out["colonists"] = [(p.get("id"), bool(p.get("downed"))) for p in cols]
    up = [p for p in cols if not p.get("downed")]
    if len(up) < spec.get("minColonists", 1):
        P.append("%d standing colonist(s), want %d" % (len(up), spec.get("minColonists", 1)))
    out["verified"] = not P
    return out


# ------------------------------------------------------------------ save / load
def saves_stat(saves_dir):
    out = {}
    for f in os.listdir(saves_dir):
        if f.endswith(".rws"):
            st = os.stat(os.path.join(saves_dir, f))
            out[f] = (st.st_size, int(st.st_mtime))
    return out


def backup_saves(saves_dir, backup_dir):
    """Project rule: back up the Saves folder before writing a save. -> number of files copied."""
    os.makedirs(backup_dir, exist_ok=True)
    n = 0
    for f in os.listdir(saves_dir):
        src = os.path.join(saves_dir, f)
        if os.path.isfile(src):
            dst = os.path.join(backup_dir, f)
            if os.path.exists(dst):
                os.chmod(dst, 0o666)
                os.remove(dst)
            shutil.copy2(src, dst)
            n += 1
    return n


def save_site(call, name, saves_dir, wait_s=180, sleep=time.sleep, expand=True):
    """save_game under `name`, then STAT: a new <name>.rws appeared and no existing file changed (save_game has
    written the CURRENT slot instead of saveName before). Never overwrites: a rebuilt site takes the next _vN.
    expand=False keeps the game's compressed grid: for a scene snapshot, reloaded in the same session on the same list
    (scene_snapshot.py), which is no fixture; the expand refuses and deletes a map that holds a modded compressible def."""
    before = saves_stat(saves_dir)
    if name + ".rws" in before:
        raise RuntimeError("%s.rws already exists -- a site save is never overwritten; build the next version" % name)
    call("rimworld/save_game", saveName=name)
    t0 = time.time()
    while name + ".rws" not in saves_stat(saves_dir):
        if time.time() - t0 > wait_s:
            raise RuntimeError("no %s.rws appeared in %s within %ds" % (name, saves_dir, wait_s))
        sleep(POLL_S)
    sleep(3.0)                                  # the writer finishes the file after it appears
    after = saves_stat(saves_dir)
    touched = [f for f in before if after.get(f) != before[f]]
    if touched:
        raise RuntimeError("save touched existing file(s) %s" % touched)
    # Every site this file builds saves here, so none leaves holding the list-bound compressed grid (save_uncompress.py).
    # A save that another tool wrote and a hand edit registered is not expanded: the pyrelands row (northstar_site.py,
    # visit5) held 2014 compressed cells on 2026-12-05 (FIXTURES_FIX_REST_STILL_COMPRESSED).
    path = os.path.join(saves_dir, name + ".rws")
    if not expand:
        return {"path": path, "bytes": os.path.getsize(path), "expanded": None}
    expanded = save_uncompress.expand_fresh(path)
    return {"path": path, "bytes": expanded["bytes"], "expanded": expanded}


def _state(call):
    try:
        return (call("rimworld/get_ui_state") or {}).get("programState")
    except Exception:                            # noqa: BLE001 - the bridge drops calls during a load
        return None


def _wait(pred, budget_s, sleep):
    t0 = time.time()
    while time.time() - t0 < budget_s:
        try:
            if pred():
                return round(time.time() - t0, 1)
        except Exception:                        # noqa: BLE001
            pass
        sleep(POLL_S)
    return None


def _to_main_menu(call, sleep, budget_s=180):
    """Reach a CONFIRMED main menu before a load_game. -> None, or the problem. An unread state is never taken for the
    menu: a load_game the game then rejects leaves the old map Playing, which would read back as a verified load."""
    if _state(call) != "Entry":
        try:
            call("rimworld/go_to_main_menu")
        except Exception:                        # noqa: BLE001 - polled below
            pass
    if _wait(lambda: _state(call) == "Entry", budget_s, sleep) is None:
        return "main menu not confirmed within %s s" % budget_s
    return None


LOAD_BROKEN = ("Error in Map.FinalizeLoading", "Error while loading a map", "Error while loading game",
               "Could not resolve cross refs")


def _journal_seq(call):
    """The bridge journal's latest sequence number (0 when unreadable)."""
    try:
        lg = call("rimbridge/list_logs", limit=1, minimumLevel="trace") or {}
        return max([int(x.get("Sequence", 0)) for x in lg.get("logs") or []] or [0])
    except Exception:              # noqa: BLE001 - a missing baseline only widens the scan
        return 0


def _load_errors(call, after_seq):
    """The LOAD_BROKEN lines the journal holds after `after_seq` (errors only, so the 1,000-entry ring keeps them)."""
    try:
        lg = call("rimbridge/list_logs", afterSequence=after_seq, limit=1000, minimumLevel="error")
    except Exception as ex:        # noqa: BLE001
        return ["(journal unreadable: %s)" % type(ex).__name__]
    # readable = a logs list, as validation_core's LogTap reads it: an error answer or no answer is not an empty journal
    if not (isinstance(lg, dict) and lg.get("success") is not False and isinstance(lg.get("logs"), list)):
        return ["(journal unreadable: %s)" % str(lg)[:80]]
    hits = []
    for x in lg.get("logs") or []:
        m = str(x.get("Message", "")).split("\n")[0]
        if any(k in m for k in LOAD_BROKEN) and m[:80] not in hits:
            hits.append(m[:80])
    return hits


def load_site(call, site, budget_s=420, sleep=time.sleep, check=True, name=None, map_controls=None):
    """Load the site save from the MAIN MENU (loading over a live game NREs in the teardown: northstar_site.py), wait for
    Playing + a current map, make the site map current, re-apply the map-only quiet profile and the calm sky (a load
    resets the storyteller static and the weather lock), and READ BACK check_map. -> receipt; receipt['verified'].
    Occupied snapshots must explicitly pass map_controls=('modal_broker',): the default
    fixture cleanup deliberately vanishes hostile-faction pawns, including prisoners."""
    spec = SITES[site]
    name = name or spec.get("save")
    if not name:
        raise ValueError("site %s has no save of its own (Pyrelands loads through northstar_site.py --reload-only)" % site)
    rec = {"site": site, "save": name, "utc": _now(), "problems": []}
    t0 = time.time()
    menu = _to_main_menu(call, sleep, min(180, budget_s))
    if menu:
        rec["problems"].append(menu)
        rec["verified"] = False
        return rec
    seq0 = _journal_seq(call)
    try:
        # ignoreModCompatibility: a registered site save is a fixed fixture whose own mod list is not the tier's. The calm
        # site RM_TestSite_calm_v1 records 22 mods incl. Alpha Animals (sarg.alphaanimals), absent from the 21-mod
        # ratchet_pilot tier, so a plain load answered save.missing_mods and validation_v2 aborted at L0 after 420 s
        # (2026-10-16b). The site is verified by check_map read-back below, not by the save's mod header.
        call("rimworld/load_game", saveName=name, ignoreModCompatibility=True)
    except Exception as ex:                      # noqa: BLE001 - polled below, never resent
        rec["loadCallRaised"] = type(ex).__name__
    got = _wait(lambda: _state(call) == "Playing" and (call("jawa/map_info") or {}).get("tile") is not None, budget_s, sleep)
    rec["load_s"] = round(time.time() - t0, 1)
    if got is None:
        rec["problems"].append("no Playing map within %ds of load_game %s" % (budget_s, name))
        rec["verified"] = False
        return rec
    broken = _load_errors(call, seq0)
    if broken:
        # LIVE 2026-10-21: RM_TestSite_leaningscrub_v1 (saved with retired donors) threw in Map.FinalizeLoading, every
        # read-back below still came back clean, and the site read "verified" on a map that then could not reach the main
        # menu (Update() NRE every frame). A load that logged one of these is broken whatever check_map says.
        rec["problems"].append("the load logged %s" % broken)
    reg = read_registry().get(site) or {}
    if reg.get("tile") is not None:
        mid = reg.get("mapId")
        cur = call("jawa/map_info") or {}
        if cur.get("tile") != reg["tile"] and mid is not None:
            call("jawa/set_current_map", mapId=mid)
        cur = call("jawa/map_info") or {}
        if cur.get("tile") != reg["tile"]:
            rec["problems"].append("current map is tile %s, the save's site is %s" % (cur.get("tile"), reg["tile"]))
    S = call_session(call)
    import quiet_site as QS
    controls = QS.MAP_ONLY + ("modal_broker",) if map_controls is None else tuple(map_controls)
    rec["quietMap"] = QS.site_profile_receipt(S, "test_site_saves_load_%s" % site, controls=controls)
    mi = call("jawa/map_info") or {}
    rec["sky"] = TG.calm_sky(S, (int(mi.get("sizeX", 250)), int(mi.get("sizeZ", 250))))
    if rec["sky"].get("verified") is not True:
        rec["problems"].append("sky: %s" % rec["sky"].get("error"))
    call("jawa/incident_queue_clear")
    if check:
        rec["check"] = check_map(call, site)
        rec["problems"].extend(rec["check"]["problems"])
    rec["ready_s"] = round(time.time() - t0, 1)
    rec["verified"] = not rec["problems"]
    return rec


# ------------------------------------------------------------------ registry (what was built, where, at which HEAD)
def read_registry(path=REGISTRY):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_registry(site, entry, path=REGISTRY):
    reg = read_registry(path)
    reg[site] = entry
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(reg, f, indent=1, sort_keys=True)
        f.write("\n")


def _head():
    try:
        import subprocess
        return subprocess.check_output(["git", "rev-parse", "--short=10", "HEAD"], cwd=_UTILS, text=True).strip()
    except Exception:                            # noqa: BLE001
        # a git-archive export (the live runs' copy) has no .git: read the HEAD the exporter wrote beside it
        try:
            root = os.path.dirname(os.path.dirname(os.path.dirname(_UTILS)))
            return open(os.path.join(root, "EXPORT_HEAD"), encoding="utf-8").read().strip() or None
        except OSError:
            return None


def registered_site(map_info, path=REGISTRY):
    """The registered site whose save made this map (tile, map id and biome all match), or None. `map_info` is a
    jawa/map_info answer; only an answer that read a tile can name a site."""
    if not map_info or map_info.get("tile") is None:
        return None
    for site, e in sorted(read_registry(path).items()):
        if e.get("save") and all(e.get(k) is not None and e.get(k) == map_info.get(m)
                                 for k, m in (("tile", "tile"), ("mapId", "mapId"), ("biome", "mapBiome"))):
            return site
    return None


def reload_registered(session, site, path=REGISTRY):
    """Load the registered save of `site` through that site's own loader (Pyrelands: northstar_site.reload_fixture, the
    others: load_site). -> the save's name; raises RuntimeError when the load is not verified."""
    entry = read_registry(path).get(site) or {}
    if not entry.get("save"):
        raise RuntimeError("no registered save for site %s" % site)
    if SITES[site].get("save"):
        rec = load_site(session.call, site, name=entry["save"])
        if not rec["verified"]:
            raise RuntimeError("load of %s not verified: %s" % (rec["save"], "; ".join(str(p) for p in rec["problems"])))
        return rec["save"]
    pdir = os.path.join(os.path.dirname(_UTILS), "Pyrelands")
    import importlib.util
    spec = importlib.util.spec_from_file_location("pyrelands_site_for_reload", os.path.join(pdir, "northstar_site.py"))
    ns = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ns)
    # ignore_mods: as Pyrelands/validation.py _load_registered_site; reload_fixture reads the tile and biome back
    ns.reload_fixture(session, entry["save"], entry["tile"], map_id=entry.get("mapId"), ignore_mods=True)
    return entry["save"]


# ------------------------------------------------------------------ builds
def fresh_quicktest(call, sleep=time.sleep, budget_s=420):
    call("rimworld/go_to_main_menu")
    _wait(lambda: _state(call) == "Entry", 180, sleep)
    r = call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000) or {}
    w = _wait(lambda: _state(call) == "Playing" and (call("jawa/map_info") or {}).get("success") is not False
              and (call("jawa/map_info") or {}).get("tile") is not None, budget_s, sleep)
    mi = call("jawa/map_info") or {}
    return {"start": r.get("success"), "wait_s": w, "tile": mi.get("tile"), "biome": mi.get("mapBiome"),
            "size": (mi.get("sizeX"), mi.get("sizeZ")), "outdoor": mi.get("outdoorTempNow")}


FROZEN_OR_HOT = ("IceSheet", "SeaIce", "Tundra", "ExtremeDesert", "Desert", "TemperateSwamp", "TropicalSwamp", "ColdBog")


def roll_ok(call, site):
    """Is the current fresh quicktest map an acceptable base for `site`? -> None or why not."""
    spec = SITES[site]
    mi = call("jawa/map_info") or {}
    if (mi.get("sizeX"), mi.get("sizeZ")) != (spec["size"], spec["size"]):
        return "size %sx%s" % (mi.get("sizeX"), mi.get("sizeZ"))
    if mi.get("mapBiome") in FROZEN_OR_HOT:
        return "biome %s" % mi.get("mapBiome")
    t = mi.get("outdoorTempNow")
    lo, hi = spec["temp"]
    if not isinstance(t, (int, float)) or not lo + 3 <= t <= hi - 3:      # margin: the band must hold through the day
        return "outdoor %s C" % t
    w = (call("jawa/weather_get") or {}).get("weather") or {}
    if (w.get("rainRate") or 0) > 0.01:
        return "raining"
    if site == "calm":
        e = call("jawa/flowworks_engine_state") or {}
        # P11 forms every natural body at map load (lake floors), so bodyCount > 0 on any map with a lake: pristine =
        # nothing dug (MEASURED 2026-10-18: 6 of 6 rolls refused on bodies 21..29 alone)
        if _ok(e) and (e.get("excavatedCellCount") or e.get("superdeepCellCount")):
            return "FlowWorks engine not pristine (excavated %s superdeep %s)" % (e.get("excavatedCellCount"), e.get("superdeepCellCount"))
    return None


def build(call, site, saves_dir, work_dir, max_rolls=6, sleep=time.sleep, name=None):
    """calm / river: fresh quicktest (re-rolled until roll_ok) -> [river: river_site.py, home map dropped] -> clean_map
    -> check_map -> back up Saves -> save -> registry. Raises on any unclean read-back (nothing is saved then)."""
    spec = SITES[site]
    name = name or spec["save"]
    if name + ".rws" in saves_stat(saves_dir):
        raise RuntimeError("%s.rws exists -- bump the version in SITES (a save is never overwritten)" % name)
    rec = {"site": site, "save": name, "rolls": [], "utc": _now(), "head": _head()}
    for _ in range(max_rolls):
        q = fresh_quicktest(call, sleep=sleep)
        why = roll_ok(call, site) if site == "calm" else None
        if why is None and site == "calm":
            # L1 2026-10-15 (SITE): a map whose clean cannot finish (an indestructible Fallen monolith, VoidMonolith,
            # hitPoints -1, survives destroy_batch) is a bad roll, not a failed build: roll again.
            rec["clean"] = clean_map(call, spec["profile"])
            if rec["clean"]["problems"]:
                why = "clean: %s" % rec["clean"]["problems"]
        q["rejected"] = why
        rec["rolls"].append(q)
        if why is None:
            break
    else:
        raise RuntimeError("no acceptable quicktest map in %d rolls: %s" % (max_rolls, rec["rolls"]))
    if site == "river":
        rec["river"] = make_river_site(call, rec["rolls"][-1].get("tile"))
        rec["clean"] = clean_map(call, spec["profile"])
    if rec["clean"]["problems"]:
        raise RuntimeError("clean_map not clean: %s" % rec["clean"]["problems"])
    rec["check"] = check_map(call, site)
    if not rec["check"]["verified"]:
        raise RuntimeError("check_map after the clean: %s" % rec["check"]["problems"])
    stamp = time.strftime("%Y%m%dT%H%M%S")
    rec["backup"] = {"dir": os.path.join(work_dir, "saves_backup_%s" % stamp)}
    rec["backup"]["files"] = backup_saves(saves_dir, rec["backup"]["dir"])
    rec["saved"] = save_site(call, name, saves_dir, sleep=sleep)
    mi = call("jawa/map_info") or {}
    write_registry(site, {"save": name, "tile": mi.get("tile"), "mapId": mi.get("mapId"), "biome": mi.get("mapBiome"),
                          "builtUtc": rec["utc"], "head": rec["head"], "profile": spec["profile"],
                          "outdoorAtSave": mi.get("outdoorTempNow"), "bytes": rec["saved"]["bytes"]})
    return rec


def make_river_site(call, home_tile):
    """Run FlowWorks' river_site.py in-process (it founds a mild river colony with moving water on >= 2 edges, read back,
    and drops every rejected candidate), then remove the quicktest HOME map so the save holds the river site only."""
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.dirname(_UTILS)))
    rs = os.path.join(root, "src", "RimMandrake", "FlowWorks", "northstar", "river_site.py")
    env = dict(os.environ, RM_ALLOW_CONCURRENT_BRIDGE="1")   # this module's own connection stays open and idle meanwhile
    p = subprocess.run([sys.executable, rs], cwd=root, capture_output=True, text=True, timeout=900, env=env)
    out = (p.stdout or "").replace("\r", "")
    rec = {"rc": p.returncode, "tail": out.strip().splitlines()[-4:]}
    if p.returncode != 0:
        raise RuntimeError("river_site.py rc %s: %s" % (p.returncode, rec["tail"]))
    mi = call("jawa/map_info") or {}
    rec["site"] = {"tile": mi.get("tile"), "mapId": mi.get("mapId"), "biome": mi.get("mapBiome")}
    if home_tile is not None and home_tile != mi.get("tile"):
        r = call("jawa/settlement_remove", mode="map", tile=home_tile, force=True) or {}
        rec["homeDropped"] = {"tile": home_tile, "ok": _ok(r)}
        call("jawa/set_current_map", mapId=mi.get("mapId"))
    return rec


# ------------------------------------------------------------------ prove: the save fits the running list, then loads clean
def save_header_ids(path):
    """The save's own mod header (<meta><modIds>, first 64 KiB) -> lowercased packageIds, or None if unreadable."""
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.read(65536)
    m = re.search(r"<modIds>(.*?)</modIds>", head, re.S)
    ids = [x.strip().lower() for x in re.findall(r"<li>(.*?)</li>", m.group(1))] if m else []
    return ids or None


def tier_ids(tier):
    """The exact packageId list modset_builder writes for `tier` (lowercased), or raise: a site's fixture tier must
    resolve, or 'fits the tier' cannot be judged."""
    import modset_builder as MB
    ids, missing, refusals = MB.resolve_tier(tier, MB.scan())
    if missing or refusals:
        raise RuntimeError("tier %s does not resolve: missing %s refusals %s" % (tier, missing, refusals))
    return [i.lower() for i in ids]


def header_problems(path, running, tier=None):
    """A site save against the RUNNING packageIds -> (problems, header ids). A header mod the running list lacks is the
    RIVER_SITE_REBUILD_FOR_FOURTEEN_MODS class (v1 carried vfe.insectoid2 onto a list without it: GameComponent load
    failed, FinalizeLoading NRE, Update() storm); a retired donor or a missing DLC is a dead fixture on any tier."""
    from retired_mods import is_retired
    from biome_site import missing_dlc
    if not os.path.isfile(path):
        return ["no save file %s" % path], []
    ids = save_header_ids(path)
    if not ids:
        return ["save header unreadable: no <modIds> in the first 64 KiB of %s" % path], []
    run = {str(i).strip().lower() for i in running or ()}
    if not run:
        return ["running mod list unreadable (empty): cannot compare the header"], ids
    P = []
    off = [i for i in ids if i not in run]
    if off:
        P.append("save header names mod(s) the running list lacks %s" % off)
    bad = [i for i in ids if is_retired(i)]
    if bad:
        P.append("save header holds retired donor(s) %s" % bad)
    lack = missing_dlc(ids)
    if lack:
        P.append("save header lacks DLC %s" % lack)
    if tier is not None:
        tl = set(tier)
        beyond = [i for i in ids if i not in tl]
        if beyond:
            P.append("save header names mod(s) beyond its fixture tier %s" % beyond)
    return P, ids


def prove(call, site, saves_dir, work_dir, build_if_missing=False, sleep=time.sleep, load=True):
    """LIVE. A1: the site save exists (built now on the running list if missing and asked) and its header fits the
    running list. A2: a load from the main menu reads verified. A failed load is left at the main menu, never running
    (a broken load sits in an Update() NRE storm). -> receipt with A1, A2 (problem lists) and verified."""
    from biome_site import running_retired
    spec = SITES[site]
    name = spec.get("save")
    if not name:
        raise ValueError("site %s has no save of its own" % site)
    rec = {"site": site, "save": name, "tier": spec.get("tier"), "utc": _now()}
    running, retired = running_retired(call)
    rec["running"] = running
    path = os.path.join(saves_dir, name + ".rws")
    tl = tier_ids(spec["tier"]) if spec.get("tier") else None
    if build_if_missing and not os.path.isfile(path):
        extra = [i for i in running if tl is not None and i not in tl]
        if retired:
            rec["A1"] = ["not built: the running list holds retired donor(s) %s" % retired]
        elif extra:
            # a save records the list it was made on; built on a superset it dies on the tier (v1's whole defect)
            rec["A1"] = ["not built: the running list has mod(s) beyond tier %s %s" % (spec["tier"], extra)]
        else:
            try:
                b = build(call, site, saves_dir, work_dir, sleep=sleep)
                rec["build"] = {k: b.get(k) for k in ("save", "head", "saved")}
            except RuntimeError as ex:
                rec["build"] = {"error": str(ex)[:600]}
    if "A1" not in rec:
        rec["A1"], rec["mods"] = header_problems(path, running, tl)
        if (rec.get("build") or {}).get("error"):
            rec["A1"].insert(0, "build failed: %s" % rec["build"]["error"])
    if rec["A1"]:
        rec["A2"] = ["not loaded: A1 failed"]
    elif not load:
        rec["A2"] = []
        rec["load"] = "skipped (--no-load: A1 only)"
    else:
        ld = load_site(call, site, sleep=sleep)
        rec["load"] = {k: ld.get(k) for k in ("load_s", "ready_s", "verified", "check")}
        rec["A2"] = list(ld.get("problems") or [])
        if rec["A2"]:
            rec["menu"] = to_main_menu(call, sleep=sleep)
    rec["verified"] = not rec["A1"] and not rec["A2"]
    rec["problems"] = rec["A1"] + rec["A2"]
    return rec


def to_main_menu(call, budget_s=180, sleep=time.sleep):
    """Leave a broken load: go to the main menu and report whether Entry was reached (it may not be, in an NRE storm)."""
    try:
        call("rimworld/go_to_main_menu")
    except Exception as ex:                      # noqa: BLE001 - polled below
        return {"reached": False, "raised": type(ex).__name__}
    return {"reached": _wait(lambda: _state(call) == "Entry", budget_s, sleep) is not None}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("verb", choices=("list", "build", "load", "check", "prove"))
    ap.add_argument("--build-if-missing", action="store_true", help="prove: build the site first if its save is absent")
    ap.add_argument("--no-load", action="store_true", help="prove: A1 only (save present, header fits), no load")
    ap.add_argument("site", nargs="?", choices=sorted(SITES))
    ap.add_argument("--work", default=None, help="evidence dir (default <agent storage>/rimmandrake/scratch/test_site_saves)")
    ap.add_argument("--out", default=None, help="receipt JSON")
    ap.add_argument("--fingerprint", help="build pyrelands: the Pyrelands def fingerprint of the source fixture")
    ap.add_argument("--from-tag", default=None, help="build pyrelands: the source fixture's tag (e.g. r6)")
    ap.add_argument("--tile", type=int, default=5, help="build pyrelands: the fixture's centre tile")
    a = ap.parse_args(argv)
    if a.verb == "list":
        reg = read_registry()
        for k, v in sorted(SITES.items()):
            print("%-10s %-24s profile=%-6s built=%s" % (k, v.get("save") or "(northstar_site tag %s)" % v.get("tag"),
                                                         v["profile"], json.dumps(reg.get(k)) if reg.get(k) else "-"))
        return 0
    if not a.site:
        ap.error("%s needs a site" % a.verb)
    work = a.work or default_work_dir()
    os.makedirs(work, exist_ok=True)
    from rimbridge_client import RimBridge, resolve_endpoint
    h, p, t = resolve_endpoint()
    with RimBridge(h, p, t, timeout=300.0) as rb:
        call = lambda tool, **kw: rb.call(tool, kw)   # noqa: E731
        if a.verb == "check":
            res = check_map(call, a.site)
        elif a.verb == "load":
            res = load_site(call, a.site)
        elif a.verb == "prove":
            from game_paths import SAVES
            res = prove(call, a.site, SAVES, work, build_if_missing=a.build_if_missing, load=not a.no_load)
        elif a.site == "pyrelands":
            res = build_pyrelands(call, a.fingerprint, a.from_tag, a.tile, work)
        elif SITES[a.site].get("builder"):
            res = build_with_builder(a.site, work)
        else:
            from game_paths import SAVES
            res = build(call, a.site, SAVES, work)
    out = a.out or os.path.join(work, "%s_%s_%s.json" % (a.verb, a.site, time.strftime("%Y%m%dT%H%M%S")))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, sort_keys=True, default=str)
    ok = res.get("verified", not res.get("problems"))
    print("%s %s: %s -> %s %s" % (a.verb, a.site, "CLEAN" if ok else "NOT CLEAN", out,
                                 "" if ok else (res.get("problems") or (res.get("check") or {}).get("problems"))))
    if a.verb == "prove":
        return 0 if ok else 1
    return 0 if ok else 3


def build_with_builder(site, work_dir):
    """A biome site with its own recipe module (SITES[site]["builder"], relative to src/RimMandrake/): its
    build_site_save(session, work_dir) founds, cleans, reads back, saves and registers the site."""
    import importlib.util
    root = os.path.dirname(os.path.dirname(os.path.dirname(_UTILS)))
    path = os.path.join(root, "src", "RimMandrake", SITES[site]["builder"])
    mdir = os.path.dirname(path)
    if mdir not in sys.path:
        sys.path.insert(0, mdir)
    spec = importlib.util.spec_from_file_location("site_builder_%s" % site, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from northstar_driver.session import FastSession
    s = FastSession(strict=False)
    with s:
        return mod.build_site_save(s, work_dir)


def build_pyrelands(call, fingerprint, from_tag, tile, work_dir):
    """Reload the existing Pyrelands fixture (northstar_site.py's own loader + settle), clean it with the DANGER profile
    (its ruins and wildlife are the suite's subject and stay), read back, save as the tag-`calm` fixture."""
    if not fingerprint:
        raise SystemExit("build pyrelands needs --fingerprint (the source fixture's)")
    root = os.path.dirname(os.path.dirname(os.path.dirname(_UTILS)))
    pdir = os.path.join(root, "src", "RimMandrake", "Pyrelands")
    if pdir not in sys.path:
        sys.path.insert(0, pdir)
    import northstar_site as NS
    from game_paths import SAVES
    from northstar_driver.session import FastSession
    src = NS.fixture_name(1, fingerprint, NS.TARGET_TEMP, from_tag)
    dst = NS.fixture_name(1, fingerprint, NS.TARGET_TEMP, SITES["pyrelands"]["tag"])
    rec = {"site": "pyrelands", "from": src, "save": dst, "utc": _now(), "head": _head()}
    s = FastSession(strict=False)
    with s:
        rec["reload"] = {k: v for k, v in NS.reload_fixture(s, src, tile).items() if k != "quietSite"}
        rec["clean"] = clean_map(s.call, "danger")
        if rec["clean"]["problems"]:
            raise RuntimeError("clean_map not clean: %s" % rec["clean"]["problems"])
        rec["check"] = check_map(s.call, "pyrelands")
        if not rec["check"]["verified"]:
            raise RuntimeError("check_map after the clean: %s" % rec["check"]["problems"])
        rec["backup"] = {"dir": os.path.join(work_dir, "saves_backup_%s" % time.strftime("%Y%m%dT%H%M%S"))}
        rec["backup"]["files"] = backup_saves(SAVES, rec["backup"]["dir"])
        rec["saved"] = save_site(s.call, dst, SAVES)
        mi = s.call("jawa/map_info") or {}
    write_registry("pyrelands", {"save": dst, "tile": mi.get("tile"), "mapId": mi.get("mapId"), "biome": mi.get("mapBiome"),
                                 "builtUtc": rec["utc"], "head": rec["head"], "profile": "danger", "from": src,
                                 "outdoorAtSave": mi.get("outdoorTempNow"), "bytes": rec["saved"]["bytes"],
                                 "load": "northstar_site.py --site 1 --fingerprint %s --tag %s --reload-only --tile %s"
                                         % (fingerprint, SITES["pyrelands"]["tag"], tile)})
    rec["verified"] = True
    return rec


if __name__ == "__main__":
    sys.exit(main())
