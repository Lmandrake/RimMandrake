"""Pre-flight / site preparation. Refuse to run on a dirty site.

Every check returns Check(name, status, evidence) with status PASS / FAIL /
UNMEASURED. "Could not ask" is UNMEASURED -- never FAIL, never PASS. A run proceeds
only when every REQUIRED check is PASS (UNMEASURED refuses unless allow_unmeasured).

Fixes (pause, god mode) are applied ONLY with fix=True and each is followed by an
independent state read -- pause_game / set_god_mode are on the silent-failure list
(skills/rimbridge/references/silent-failures.md; traps.md "Esc menu resumes the game").
Response shapes assumed here are mirrored in transport.MockGame; they are UNPROVEN
against the live bridge until the first live run, and a shape mismatch yields
UNMEASURED by construction (a key that is absent is "could not ask").
"""
import hashlib
import json
import os
import re
import sys
import time

from northstar_driver import PASS, FAIL, UNMEASURED

_UTILS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_UTILS)))

REQUIRED_TOOLS = ("rimbridge/get_bridge_status", "rimworld/get_game_info",
                  "rimworld/pause_game", "jawa/map_info")


class Check(object):
    def __init__(self, name, status, evidence, required=True):
        self.name, self.status, self.evidence, self.required = name, status, evidence, required

    def as_dict(self):
        return {"name": self.name, "status": self.status, "evidence": self.evidence,
                "required": self.required}


def _safe(fn, *a, **k):
    """Run a bridge read; return (value, None) or (None, error string)."""
    try:
        return fn(*a, **k), None
    except Exception as ex:      # transport/tool error == could not ask
        return None, "%s: %s" % (type(ex).__name__, ex)


def check_tools(s, extra=()):
    need = list(REQUIRED_TOOLS) + list(extra)
    missing = [t for t in need if t not in s.tools]
    if missing:
        return Check("tool_census", FAIL, "missing %s -- stale companion deploy; "
                     "python.exe src/RimMandrake/bridgetools/build.py --gm --apply" % missing)
    return Check("tool_census", PASS, "%d tools, all %d required present" % (len(s.tools), len(need)))


def check_loaded_not_zombie(s):
    info, err = _safe(s.call, "rimworld/get_game_info")
    if err:
        return Check("game_loaded", UNMEASURED, "get_game_info raised (%s) -- world screen or no game" % err)
    t1 = (info or {}).get("ticksGame")
    if t1 is None:
        return Check("game_loaded", FAIL, "get_game_info answered with no ticksGame -- loaded-looking "
                     "ZOMBIE state (aborted load); success flags prove nothing")
    mi, err = _safe(s.call, "jawa/map_info")
    if err or not isinstance(mi, dict):
        return Check("game_loaded", UNMEASURED, "jawa/map_info unreadable: %s" % (err or mi))
    if not mi.get("success") or not mi.get("sizeX") or not mi.get("sizeZ"):
        return Check("game_loaded", FAIL, "ticksGame=%s but jawa/map_info gave no map (%s)" % (t1, mi))
    return Check("game_loaded", PASS, "ticksGame=%s map=%sx%s" % (t1, mi["sizeX"], mi["sizeZ"]))


# Windows that sit on screen in a dev quicktest and block nothing: the tick-rate/dev overlays, and on the
# owner's full list Dubs Mint Minimap's tab (GameUI layer, forcePause false; it reopens itself the instant it is
# closed, MEASURED 2026-10-19 on the 535-mod list, so it can never be cleared and must not refuse a run).
_BENIGN_WINDOWS = {"Verse.ImmediateWindow", "LudeonTK.Dialog_DevPalette", "DubsMintMinimap.MainTabWindow_MiniMap"}


def check_no_modal(s):
    if "rimworld/get_ui_state" not in s.tools:
        return Check("no_modal", UNMEASURED, "no rimworld/get_ui_state on this bridge; "
                     "a stale modal cannot be ruled out -- close it by eye or build the tool")
    r, err = _safe(s.call, "rimworld/get_ui_state")
    if err or "windows" not in (r or {}):
        return Check("no_modal", UNMEASURED, "get_ui_state unreadable: %s %s" % (err, str(r)[:120]))
    w = [x.get("type") for x in r["windows"] if x.get("type") not in _BENIGN_WINDOWS]
    if r.get("floatMenuOpen"):
        w.append("float menu")
    return Check("no_modal", FAIL if w else PASS, "open blocking windows: %s" % (w or "none"))


def _ticks(s):
    return (s.call("rimworld/get_game_info") or {}).get("ticksGame")


def check_paused(s, fix=False, settle=0.15):
    def probe():
        a = _ticks(s)
        time.sleep(settle)
        b = _ticks(s)
        status = s.call("rimbridge/get_bridge_status")
        state = (status or {}).get("state") or {}
        paused = state.get("paused")
        if a is None or b is None or type(paused) is not bool:
            return Check("paused", UNMEASURED, "tick or pause state unreadable")
        return Check("paused", PASS if paused and a == b else FAIL, "paused=%s; ticksGame %s -> %s" % (paused, a, b))

    first, err = _safe(probe)
    if err:
        return Check("paused", UNMEASURED, "clock read failed: %s" % err)
    if first.status != FAIL or not fix:
        return first
    _, err = _safe(s.call, "rimworld/pause_game", pause=True)
    if err:
        return Check("paused", UNMEASURED, "pause_game raised: %s" % err)
    after, err = _safe(probe)
    return after if err is None else Check("paused", UNMEASURED, "clock read after pause failed: %s" % err)


def check_dev_god(s, need_dev=True, need_god=False, fix=False):
    info, err = _safe(s.call, "rimworld/get_game_info")
    if err:
        return Check("dev_god_mode", UNMEASURED, err)
    info = dict(info or {})
    if "devModeEnabled" not in info and "jawa/prefs" in s.tools:   # read-only call: no setters passed
        pr, perr = _safe(s.call, "jawa/prefs")
        if not perr and isinstance((pr or {}).get("after"), dict) and "devMode" in pr["after"]:
            info["devModeEnabled"] = pr["after"]["devMode"]
    out, statuses = [], []
    for label, key, need in (("dev", "devModeEnabled", need_dev), ("god", "godMode", need_god)):
        if not need:
            continue
        value = info.get(key)
        if value is False and label == "god" and fix and "rimworld/set_god_mode" in s.tools:
            _, err = _safe(s.call, "rimworld/set_god_mode", enabled=True)
            if not err:
                again, err = _safe(s.call, "rimworld/get_game_info")
                value = (again or {}).get(key)
            else:
                value = None
            if err:
                out.append("god mode could not be set or read back: %s" % err)
        statuses.append(PASS if value is True else FAIL if value is False else UNMEASURED)
        out.append("%s %s" % (label, "on" if value is True else "OFF" if value is False else "unreadable"))
    status = FAIL if FAIL in statuses else UNMEASURED if UNMEASURED in statuses else PASS
    return Check("dev_god_mode", status, ", ".join(out) or "not required")


def modlist_fingerprint(config_path=None):
    """(sha256 of ordered activeMods, [ids]). Parses XML -- never grep -c '<li>'
    (CLAUDE.md: that returns 48 where the real count is 631)."""
    import xml.etree.ElementTree as ET
    if config_path is None:
        sys.path.insert(0, _UTILS)
        from game_paths import MODS_CONFIG as config_path
    ids = [li.text.strip().lower() for li in ET.parse(config_path).find("activeMods")
           if li.text]
    return hashlib.sha256("\n".join(ids).encode()).hexdigest(), ids


def _package_id(value):
    return value.lower().removesuffix("_steam")


def check_modlist(expect_sha=None, expect_ids=(), config_path=None):
    """READ-ONLY. ModsConfig describes the NEXT load, not the running game
    (memory: modsconfig-describes-the-next-load) -- so a pass here is evidence about the
    list on disk only, and says so."""
    try:
        sha, ids = modlist_fingerprint(config_path)
    except Exception as ex:
        return Check("modlist", UNMEASURED, "ModsConfig unreadable (%s: %s)" % (type(ex).__name__, ex))
    have = {_package_id(i) for i in ids}
    missing = [i for i in expect_ids if _package_id(i) not in have]
    ev = "%d active, sha256 %s (disk = NEXT load, not proof of the running list)" % (len(ids), sha[:16])
    if missing:
        return Check("modlist", FAIL, "expected ids not active: %s; %s" % (missing, ev))
    if expect_sha and expect_sha != sha:
        return Check("modlist", FAIL, "fingerprint %s != expected %s; %s" % (sha[:16], expect_sha[:16], ev))
    return Check("modlist", PASS, ev)


FULL_LATEST = os.path.join(ROOT, "infrastructure", "state", "modlists", "ModsConfig.FULL.LATEST.xml")


# PROOF_TIERS_WIDEN_SMALL_LIST_FIRST_ALWAYS (owner 2026-11-02): "small mod lists should always be the way to test until
# a final verification pass on the whole huge mod list." A proof names the mods it needs (its mod + dependencies) and
# passes on ANY running game that holds them; comparing the running game to the full list is a separate, explicitly
# named final verification (rimflow level GREEN-FULL), which Relentless batches so one full-list load verifies many.
CORE_AND_DLC = ("ludeon.rimworld", "ludeon.rimworld.royalty", "ludeon.rimworld.ideology", "ludeon.rimworld.biotech",
                "ludeon.rimworld.anomaly", "ludeon.rimworld.odyssey")     # every DLC is assumed (standing ruling)
# a running list holding less than this share of the intended full list is another TIER, not a wrong full list: the
# final verification cannot measure it (UNMEASURED, exit 2), it never FAILs the item (lesson 20261102T194241Z)
FULL_TIER_SHARE = 0.5


def about_needs(about_xml):
    """A mod's About.xml -> [its packageId, then every modDependencies packageId], lower case, in order. Raises on an
    unreadable file or one with no packageId: a proof cannot say what it needs without it."""
    with open(about_xml, encoding="utf-8-sig") as f:
        text = f.read()
    m = re.search(r"<packageId>\s*([^<\s]+)\s*</packageId>", text, re.I)
    if not m:
        raise ValueError("%s has no packageId" % about_xml)
    out = [m.group(1).lower()]
    deps = re.search(r"<modDependencies>(.*?)</modDependencies>", text, re.S | re.I)
    for d in re.findall(r"<packageId>\s*([^<\s]+)\s*</packageId>", deps.group(1) if deps else "", re.I):
        if d.lower() not in out:
            out.append(d.lower())
    return out


def needed_ids(about_xmls=(), extra_ids=()):
    """The minimal set a proof needs loaded: Core + every DLC, each mod's packageId and its modDependencies, extra ids."""
    out = list(CORE_AND_DLC)
    for p in about_xmls:
        out += [i for i in about_needs(p) if i not in out]
    out += [i.lower() for i in extra_ids if i and i.lower() not in out]
    return out


def _running_ids(s, name):
    """-> (ids, None) from jawa/running_mods (the RUNNING load, never ModsConfig.xml), or (None, Check UNMEASURED)."""
    r, err = _safe(s.call, "jawa/running_mods", assembly="", details=False)
    if err:
        return None, Check(name, UNMEASURED, "jawa/running_mods raised (%s)" % err)
    raw = r.get("packageIds") if isinstance(r, dict) else None
    if not isinstance(r, dict) or not r.get("success", True) or not isinstance(raw, list) or not raw:
        return None, Check(name, UNMEASURED, "jawa/running_mods gave no packageIds (%r)" % (str(r)[:200],))
    if not all(isinstance(x, str) and x.strip() for x in raw):   # never drop a bad entry to reach equality
        return None, Check(name, UNMEASURED, "jawa/running_mods reply holds non-id entries: %r"
                           % [x for x in raw if not (isinstance(x, str) and x.strip())][:5])
    return [x.strip() for x in raw], None


def check_needed_mods(s, need):
    """TIER-AWARE (PROOF_TIERS_WIDEN_SMALL_LIST_FIRST_ALWAYS): PASS iff the RUNNING game holds every id in `need`,
    whatever else it holds or lacks: 23 mods or 316. A missing id is UNMEASURED with "not in the running load" (the
    words relentless_game.RESTAGE reads as: stage a list that holds it), never a FAIL of the mod."""
    ids, bad = _running_ids(s, "needed_mods")
    if bad:
        return bad
    have = {_package_id(i) for i in ids}
    lost = [i for i in need if _package_id(i) not in have]
    if lost:
        return Check("needed_mods", UNMEASURED, "not in the running load: %s (running %d mods; this proof needs %d)"
                     % (", ".join(lost[:8]), len(ids), len(need)))
    return Check("needed_mods", PASS, "running %d mods hold all %d this proof needs: %s"
                 % (len(ids), len(need), ", ".join(need)))


def check_running_list(s, list_path=None):
    """FULL-LIST MODE (Graffiti plan 6.8): the RUNNING game's LoadedModManager.RunningModsListForReading
    (jawa/running_mods, packageIds in load order) against the intended list file (default FULL.LATEST).
    This is the only check that speaks for the loaded game; check_modlist reads the NEXT load.
    Exact ids AND relative order, through modmanifest.compare (MISSING/EXTRA/REORDERED/DUPLICATE_ID).
    A reply with no packageIds is UNMEASURED (could not ask), never a match."""
    list_path = list_path or FULL_LATEST
    if _UTILS not in sys.path:
        sys.path.insert(0, _UTILS)
    import modmanifest
    try:
        intended = modmanifest.read_modsconfig(list_path)
    except Exception as ex:
        return Check("running_list", UNMEASURED, "intended list unreadable (%s: %s)" % (type(ex).__name__, ex))
    ids, bad = _running_ids(s, "running_list")
    if bad:
        return bad
    c = modmanifest.compare(intended, ids)
    name = os.path.basename(list_path)
    ev = "running %d vs %s %d" % (len(ids), name, len(intended))
    have = {i.lower() for i in ids}
    held = sum(1 for i in intended if str(i).lower() in have)
    if intended and held < FULL_TIER_SHARE * len(intended):
        return Check("running_list", UNMEASURED, "not the full list: %s, %d of its ids running: another tier is up, so "
                     "this final verification cannot measure it (it waits for a full-list load)" % (ev, held))
    if not c["clean"]:
        return Check("running_list", FAIL, "%s: %s" % (ev, "; ".join(c["problems"])))
    sha = hashlib.sha256("\n".join(i.lower() for i in ids).encode()).hexdigest()
    return Check("running_list", PASS, "%s, identical ids and order (running sha256 %s)" % (ev, sha[:16]))


def _tree(root, skip_big=("Textures",)):
    out = {}
    def unreadable(error):
        raise error

    for dp, dn, fn in os.walk(root, onerror=unreadable):
        for f in fn:
            if f.endswith((".srchash", ".pdb")):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).replace("\\", "/")
            top = rel.split("/", 1)[0]
            try:
                if top in skip_big:
                    out[rel] = os.path.getsize(p)          # size only: textures are huge
                else:
                    with open(p, "rb") as fh:
                        out[rel] = hashlib.sha1(fh.read()).hexdigest()
            except OSError:
                out[rel] = None
    return out


_DEPLOY_SKIP_DIRS = {".git", ".vs", "Source", "__pycache__", "_artsrc", "art_candidates", "art_source", "bin", "obj"}
_DEPLOY_SKIP_EXTS = {".csproj", ".md", ".py", ".pyc", ".sln", ".user"}


def _explain_deploy_transforms(mod_dir, diff, deployed):
    """Drop the differences deploy_custom_mods.py makes ON PURPOSE (HARNESS, live walk 2026-10-17: SWBestiary's preflight
    read 100 'differ/missing' on a copy the deploy plan called in sync): files src/DEPLOY_HOLD.txt holds (the global hold
    file, not only a mod-local one), and XML whose MayRequire / FindMod guards name a packageId folded into Baroque
    Biomes, which the deploy rewrites in the game copy only (biomes_compose.stage_rewritten). A rewritten file counts as
    identical only when the rewrite reproduces the deployed bytes exactly."""
    import fnmatch
    src_root = os.path.dirname(os.path.dirname(os.path.abspath(mod_dir)))
    name = os.path.basename(os.path.normpath(mod_dir))
    pats = []
    try:
        with open(os.path.join(src_root, "DEPLOY_HOLD.txt"), encoding="utf-8", errors="replace") as fh:
            pats = [l.partition("#")[0].strip().replace("\\", "/") for l in fh]
        pats = [x for x in pats if x]
    except OSError:
        pass
    diff = [k for k in diff if not any(fnmatch.fnmatch("%s/%s" % (name, k), x) for x in pats)]
    xml = [k for k in diff if k.lower().endswith(".xml") and deployed.get(k)]
    if not xml:
        return diff
    try:
        utils = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if utils not in sys.path:
            sys.path.insert(0, utils)
        import biomes_compose as bc
        fmap, nmap = bc.folded_ids(src_root), bc.folded_names(src_root)
    except Exception:                                            # noqa: BLE001 - no rewrite known: keep the diff
        return diff
    same = set()
    for k in xml:
        try:
            with open(os.path.join(mod_dir, k), "rb") as fh:
                txt = fh.read().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "MayRequire" in txt:
            txt, _ = bc.rewrite_mayrequire(txt, fmap)
        if nmap and "<mods>" in txt.lower():
            txt, _ = bc.rewrite_findmod(txt, nmap)
        if hashlib.sha1(txt.encode("utf-8")).hexdigest() == deployed.get(k):
            same.add(k)
    return [k for k in diff if k not in same]


def check_deployed(mod_dir, deployed_dir):
    """Deployed copy == repo copy. Writing a file is not deploying it (CLAUDE.md)."""
    if not os.path.isdir(mod_dir):
        return Check("deployed_matches_repo", UNMEASURED, "repo mod dir absent: %s" % mod_dir)
    if not os.path.isdir(deployed_dir):
        return Check("deployed_matches_repo", FAIL, "not deployed: %s" % deployed_dir)
    held = os.path.join(mod_dir, "DEPLOY_HOLD.txt")
    try:
        a, b = _tree(mod_dir), _tree(deployed_dir)
    except OSError as ex:
        return Check("deployed_matches_repo", UNMEASURED, "cannot read deploy tree: %s" % ex)
    # deploy_custom_mods.py never ships these (its `skip :` line), so their absence is not drift.
    a = {k: v for k, v in a.items()
         if not (set(k.replace("\\", "/").split("/")[:-1]) & _DEPLOY_SKIP_DIRS)
         and os.path.splitext(k)[1].lower() not in _DEPLOY_SKIP_EXTS}
    if os.path.isfile(held):
        hold = {l.strip() for l in open(held, encoding="utf-8", errors="replace") if l.strip()}
        a = {k: v for k, v in a.items() if k not in hold}
    extras = sorted(k for k in b.keys() - a.keys() if k.lower().endswith((".xml", ".dll")))
    diff = sorted(k for k in a if k != "DEPLOY_HOLD.txt" and (k not in b or a[k] != b[k]))
    diff = _explain_deploy_transforms(mod_dir, diff, b) + extras
    if diff:
        return Check("deployed_matches_repo", FAIL, "%d file(s) differ/missing, e.g. %s" % (len(diff), diff[:5]))
    if any(a[k] is None or b.get(k) is None for k in a if k != "DEPLOY_HOLD.txt"):
        return Check("deployed_matches_repo", UNMEASURED, "one or more files could not be read")
    return Check("deployed_matches_repo", PASS, "%d files identical (textures by size)" % len(a))


def check_area_clear(s, rect, allow_defs=()):
    """rect 'x,z,w,h'. Uses jawa/list_things when present, else samples cells."""
    if "jawa/list_things" not in s.tools:
        return Check("area_clear", UNMEASURED, "jawa/list_things absent")
    r, err = _safe(s.call, "jawa/list_things", rect=rect)
    if err or not isinstance(r, dict) or r.get("success") is not True or not isinstance(r.get("things"), list):
        return Check("area_clear", UNMEASURED, "list_things unreadable: %s %s" % (err, str(r)[:120]))
    p, err2 = _safe(s.call, "jawa/list_pawns", rect=rect)
    if err2 or not isinstance(p, dict) or p.get("success") is not True or not isinstance(p.get("pawns"), list):
        return Check("area_clear", UNMEASURED, "list_pawns unreadable: %s" % err2)
    defs = [t.get("def") for t in r["things"] if isinstance(t, dict)]
    stray = [name for name in defs if isinstance(name, str) and name not in allow_defs]
    if stray or p["pawns"]:
        return Check("area_clear", FAIL, "%d thing(s) %s, %d pawn(s) inside %s" % (
            len(stray), sorted(set(stray))[:6], len(p["pawns"]), rect))
    if r.get("isCompleteList") is not True or len(defs) != len(r["things"]) or not all(isinstance(name, str) for name in defs):
        return Check("area_clear", UNMEASURED, "list_things returned an incomplete or unreadable census")
    return Check("area_clear", PASS, "rect %s clear of pawns and unallowed things" % rect)


def run_preflight(s, mod_dirs=(), expect_ids=(), expect_sha=None, need_dev=True, need_god=False,
                  rect=None, fix=False, config_path=None, deployed_root=None, extra_tools=(), running_list=None):
    """mod_dirs: [(repo_dir, deployed_dir)] pairs. Returns (checks, ok_to_run_strict).
    running_list: a ModsConfig-shaped file the RUNNING list must equal (full-list mode); None skips."""
    cs = [check_tools(s, extra_tools), check_loaded_not_zombie(s)]
    zombie = cs[-1].status != PASS
    cs.append(check_no_modal(s))
    if not zombie:
        cs.append(check_paused(s, fix=fix))
        cs.append(check_dev_god(s, need_dev, need_god, fix))
        if rect:
            cs.append(check_area_clear(s, rect))
    cs.append(check_modlist(expect_sha, expect_ids, config_path))
    if running_list:
        cs.append(check_running_list(s, running_list))
    for repo, dep in mod_dirs:
        c = check_deployed(repo, dep)
        c.name += ":" + os.path.basename(repo.rstrip("/\\"))
        cs.append(c)
    return cs


def verdict(checks, allow_unmeasured=False):
    bad = [c for c in checks if c.required and c.status == FAIL]
    unk = [c for c in checks if c.required and c.status == UNMEASURED]
    ok = not bad and (allow_unmeasured or not unk)
    return ok, bad, unk
