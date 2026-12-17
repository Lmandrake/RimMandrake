"""validation.py -- modcheck suite for RimMandrake: Graffiti Framework
(mandrake.rm.graffiti). Trial plan: design/RimMandrake/northstar_trials/Graffiti_trial_plan.md.

Never deployed (deploy_custom_mods.py excludes `.py` wholesale). Run with:

    python.exe src/RimMandrake/Utils/modcheck/cli.py run Graffiti

Grounded in the mod's source: `RM_GraffitiMod.cs` for the SIX settings toggles
(`paintingEnabled`, `paintIntervalTicks`, `viewerReactionEnabled`, `breachBiasEnabled`,
`raidExitTaggingEnabled`, `autoCleanProtectionEnabled`); `JobDriver_PaintGraffiti.cs`
(goto, then one finished `Filth_Mark.MakeMark` per sitting of work paced by `paintIntervalTicks`, picking
through `GraffitiPool.PickForSpree`); `JoyGiver_PaintGraffiti.cs` /
`JobGiver_GraffitiPaintingSpree.cs` (the two places `paintingEnabled` is checked);
`Defs/ThinkTreeDefs_Graffiti.xml` (the `RM_GraffitiPaintingSpreeState` hook).

THE SPREE PAINTS THE WHOLE WEIGHTED POOL, NOT ONLY `RM_Graffiti_Vandal`. Every def
carrying a `ModExtension_Graffiti` whose form is Scrawl/Tag/ThrowUp/Glyph can be picked.
This suite therefore counts `MARK_DEFS` -- every mark def this mod ships, read from its own
`Defs/*.xml` at import -- never one defName. (A suite that counted only Vandal read a spree
of six Tags as "no mark": a false fail.)

Behaviour that is UNMEASURED until the first live run: lane geometry vs the 12-cell search
radius of `GraffitiJobUtility.TryFindWallMarkCell`; `_remove_pawns_in` (pawn_force_incapacitate vanish)
removing painters without touching marks; `rimworld/screenshot_cell_rect` result key `path`.
Not expressible with existing bridge tools (see the plan, section 6): per-variant pinning of a
`Graphic_Random` mark and its resolved texture name (gallery pages spawn several of each def
and rely on random variants instead), `GameGlowAt`, assembly MVID. Ideo assignment of the
painters is not driven here, so meme-gated glyphs appear only if the quicktest ideo holds the
meme.

Two settings are proved here by write+read-back only. `viewerReactionEnabled` gates
`ThoughtWorker_ViewedGraffitiMark`: Graffiti's own `RM_Graffiti_ViewedHostileMark` (every
raidExitEligible mark's `onViewHostileMaker`, GRAFFITI_V1_LIVE_PROOF_1) and SacredGraffiti's
`ThoughtDefs_SacredMarks.xml`; its behaviour is proved by `graffiti_v1_live_proof.py A5`.
`breachBiasEnabled` gates `BreachBiasHook` on `RM_Graffiti_WarningGlyph` (`breachLure`=true);
its behavioural A/B needs a breaching raid, not built here.
"""
import contextlib
import os
import re

from modcheck import Suite, ExpectationFailed
import scene_cast  # noqa: E402  Utils, on sys.path with modcheck: the fixed cast

# The mod's suite: the chains live in the five scene modules (scenes/dn_*.py, one per scenario of
# design/concepts/Graffiti/version/live_plan.md) and are gathered into this suite at the end of this file (_gather_scenes).
suite = Suite("Graffiti")
SUITE_TOGGLES = ("paintingEnabled", "paintIntervalTicks",
                 "viewerReactionEnabled", "breachBiasEnabled",
                 "raidExitTaggingEnabled", "autoCleanProtectionEnabled")
suite.toggles = list(SUITE_TOGGLES)

VANDAL_DEF = "RM_Graffiti_Vandal"
# The plain mark a scene ORDERS (RM_GraffitiSocialProof.Order): a Code tag with no subject, no meme, skill or hostility gate, and
# designatorEligible. Never the Vandal: it is not designatorEligible, so the brush refuses its order (JobDriver_PaintGraffiti.ChooseMark ->
# GraffitiPool.PainterMayPaint) and the painter paints something else elsewhere -- visit 1 on ArchBig, 2026-12-06: GrfMock's Vandal order at
# (122,125) left a Mockery at (124,125); six chains waited out 6000 ticks on it (mockery, temperament, reread_clock, mood_returns_to_zero,
# settings, the reload scenes).
PLAIN_ORDER_DEF = "RM_Graffiti_Tag_RollCall"
# The orderable mark that always comes out poor or worse: the one designatorEligible Scrawl (CraftCeiling Poor, RM_GraffitiKernel.CraftCeiling).
# An art-1 hand rolled normal or good on the tag 8 orders running (visit 1, 2026-12-06, sc_temperament).
UGLY_ORDER_DEF = "RM_Graffiti_RudeLittleMan"


def _remove_pawns_in(call, rect):
    """Vanish every living pawn in rect ('x,z,w,h'): no death, no corpse. jawa/destroy_batch never removes
    pawns and refuses categories=Pawn (DESTROY_BATCH_NEVER_KILLS_PAWNS_1). Returns how many were removed."""
    r = call("jawa/list_pawns", rect=rect, limit=500)
    n = 0
    for p in ((r or {}).get("pawns") or []) if isinstance(r, dict) else []:
        if p.get("dead") or not p.get("id"):
            continue
        call("jawa/pawn_force_incapacitate", pawn=p["id"], action="vanish")
        n += 1
    return n


_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.dirname(os.path.dirname(_HERE))


def _mark_defs(ddir=None):
    """[(defName, form)] for every ThingDef in a mod's Defs/ (default: this mod's) carrying a
    ModExtension_Graffiti. Parsed per `<ThingDef>` block, `form` read from inside it (never a fixed line number)."""
    out = []
    ddir = ddir or os.path.join(_HERE, "Defs")
    if not os.path.isdir(ddir):
        return out
    for fn in sorted(os.listdir(ddir)):
        if not fn.endswith(".xml"):
            continue
        txt = open(os.path.join(ddir, fn), encoding="utf-8").read()
        for blk in re.findall(r"<ThingDef\b.*?</ThingDef>", txt, re.S):
            if "ModExtension_Graffiti" not in blk:
                continue
            nm = re.search(r"<defName>([^<]+)</defName>", blk)
            fm = re.search(r"<form>([^<]+)</form>", blk)
            if nm:
                out.append((nm.group(1), fm.group(1) if fm else "?"))
    return out


_MARKS = _mark_defs()
MARK_DEFS = [d for d, _ in _MARKS] or [VANDAL_DEF]
FORM_OF = dict(_MARKS)
MARK_CSV = ",".join(MARK_DEFS)
SETTINGS = "RimMandrake.Graffiti.RM_GraffitiSettings"

# Foreign pool members (the full list): their mark defs join the spree's pool when loaded, and are reported in
# separate `compat_*` components (northstar_driver doc["compat"]), NEVER in Graffiti's bars or verdict
# (GRAFFITI_NORTHSTAR_GREEN_FULL_1). Read from each member's own repo Defs/, keyed by its packageId.
FOREIGN_MEMBERS = {
    "mandrake.rm.sacredgraffiti": os.path.join(_SRC, "RimMandrake", "SacredGraffiti", "Defs"),
    "mandrake.rsw.graffitiimperial": os.path.join(_SRC, "RimStarWars", "GraffitiImperial", "Defs"),
}
FOREIGN_DEFS = {pid: [d for d, _ in _mark_defs(dd)] for pid, dd in FOREIGN_MEMBERS.items()}

LANE_LEN, LANE_DX, LANE_DZ = 14, 30, 16     # lanes > 12-cell search radius apart
# every JUDGED shot is captured at play zoom, measured on the PNG (modcheck/play_zoom.py; plan 3.9). Live 2026-11-05:
# at the current zoom (rootSize 24 = 19.7 px/cell) the judge called 7 bars UNJUDGEABLE. spree_variety is not: its
# three lanes span 44 cells, wider than one screen at 64 px/cell, and it judged fine at the current zoom.
PLAY_PPC = 64


def _marks_in(t, rect, defs=MARK_CSV):
    """Marks (list of {def, x, z}) in `rect`. A failed/incomplete read is not "zero marks"."""
    r = t.bridge_call("jawa/list_things", defName=defs, rect=rect, limit=500)
    if t._guard():
        if not (r or {}).get("success", True) or (r or {}).get("isCompleteList") is False:
            raise ExpectationFailed("jawa/list_things unreadable or truncated: %r" % (r,))
    return [{"def": x.get("def") or x.get("defName"),
             "x": (x.get("position") or {}).get("x", x.get("x")),
             "z": (x.get("position") or {}).get("z", x.get("z"))}
            for x in ((r or {}).get("things") or [])]


def _running_ids(t):
    """Lower-cased packageIds of the RUNNING game (jawa/running_mods); None when it cannot be read."""
    r = t.bridge_call("jawa/running_mods", assembly="", details=False)
    ids = (r or {}).get("packageIds") if isinstance(r, dict) else None
    return {str(i).lower() for i in ids} if ids else None


def _compat_foreign(t, lanes):
    """One compat component per foreign pool member: which of its marks the spree painted, lane by lane, and
    whether each sits on a cell cardinal to its lane's wall. An absent member reads UNMEASURED 'not loaded'."""
    saved = (t.upstream_failed, t.upstream_reason)
    try:
        running = _running_ids(t) if t._guard() else set()
    except Exception:   # noqa: BLE001 - the probe's failure is reported by the compat rows only
        running = None
    for pid, defs in sorted(FOREIGN_DEFS.items()):
        short = pid.rsplit(".", 1)[-1]
        try:
            _compat_one(t, lanes, pid, short, defs, running)
        finally:     # a compat row's FAIL/UNMEASURED never marks the chain upstream-failed for the next row
            t.upstream_failed, t.upstream_reason = saved


def _compat_one(t, lanes, pid, short, defs, running):
    """One foreign member's compat row (see _compat_foreign)."""
    with t.component("compat_%s_marks" % short):
        if not t._guard():
            return
        if running is None:
            raise ExpectationFailed("UNMEASURED: jawa/running_mods unreadable")
        if pid not in running:
            raise ExpectationFailed("UNMEASURED: %s not on the running list (member absent)" % pid)
        if not defs:
            raise ExpectationFailed("%s is loaded but its repo Defs/ list no ModExtension_Graffiti mark" % pid)
        per = [_marks_in(t, ln["rect"], defs=",".join(defs)) for ln in lanes]
        off = [(i, m) for i, ms in enumerate(per) for m in ms
               if abs(m["z"] - lanes[i]["wall_z"]) != 1
               or not (lanes[i]["x0"] <= m["x"] < lanes[i]["x0"] + LANE_LEN)]
        hist = {}
        for ms in per:
            for m in ms:
                hist[m["def"]] = hist.get(m["def"], 0) + 1
        if off:
            raise ExpectationFailed("%s marks off the wall: %s (histogram %s)" % (short, off[:5], hist))
        t._current.detail = "%s: %d foreign mark(s), per lane %s, histogram %s" % (
            short, sum(len(m) for m in per), [len(m) for m in per], hist)


def START_MARK(t, sid):
    """The point after which a run acts only by orders, clock and reads: on the quiet range (range_scenes.py) the stage stops
    here and the read replays every bay write before it. scene_modcheck swaps this name for its range mark."""
    return None


def start_mark(t, sid):
    """What a scene module calls. A scene module imports its names from this file once, so it holds the first START_MARK
    function; this reads the name at call time, so scene_modcheck's swap reaches the scene (selftest_graffiti_range.py)."""
    return globals()["START_MARK"](t, sid)


def _run_rect(t):
    """The run's sub-bay on the quiet range as [x, z, w, h] (scene_modcheck.RangeBridge.rect), None off the range."""
    rect = getattr(getattr(t, "session", None), "rect", None)
    return list(rect) if rect else None


def _rect_text(rect):
    return "%d,%d,%d,%d" % tuple(rect)


def _in_rect(rect, x, z):
    return rect[0] <= x < rect[0] + rect[2] and rect[1] <= z < rect[1] + rect[3]


def _prep_site(t, size):
    """Everything true before the first assertion (plan section 3), expressed with existing tools. On the quiet range
    the sub-bay is fresh and holds the run's own staged cast: the square is cleared of things only (t.clear_area also
    vanishes pawns, and in the read that would take the cast), and the range holds its own weather."""
    x, z = t.anchor
    h = size // 2
    if _run_rect(t) is None:
        t.clear_area(size=size)
    elif t._guard():
        t.bridge_call("jawa/destroy_batch", rects="%d,%d,%d,%d" % (x - h, z - h, size, size), categories="All")
    t.bridge_call("jawa/set_terrain_batch", ops="Concrete:%d,%d,%d,%d" % (x - h, z - h, size, size))
    t.bridge_call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % (x - h, z - h, size, size))
    if _run_rect(t) is None:
        t.bridge_call("jawa/weather_set", weather="Clear", lockWeather=True)
    t.bridge_call("jawa/log_autoopen_suppress")


def _wall_run(t, x0, z, length):
    ops = ";".join("Wall:%d,%d" % (x0 + i, z) for i in range(length))
    t.bridge_call("jawa/spawn_batch", ops=ops, stuff="Steel")


def _wall_run_count(t, x0, z, length):
    """How many walls stand on the row of `_wall_run(t, x0, z, length)`, read back from the map (0 on an empty answer)."""
    r = t.bridge_call("jawa/list_things", defName="Wall", rect="%d,%d,%d,1" % (x0, z, length), limit=length + 5) or {}
    return len(r.get("things") or [])


def _staged(t, what, ok):
    """A site_ready component reads back what it staged: an empty answer is UNMEASURED, never a PASS on nothing
    (scene_empty_game.py: each bridge call there answers a bare success and the map holds nothing)."""
    if t._guard() and not ok:
        raise ExpectationFailed("UNMEASURED: the site staged no %s (read back from the map)" % what)


def _all_colonists(t):
    """Every listed pawn, by id; on the quiet range only those in the run's sub-bay (a stage and its read list the same
    pawns in the same order, so the replayed writes made per pawn match)."""
    rect = _run_rect(t)
    r = t.bridge_call("jawa/list_pawns", limit=200, **({"rect": _rect_text(rect)} if rect else {}))
    return sorted((p for p in ((r or {}).get("pawns") or []) if p.get("id")), key=lambda p: str(p["id"]))


HOLD_REFRESH_TICKS = 5000      # under vanilla AutoUndrafter's UndraftDelay (10000): a drafted pawn waiting that long undrafts itself


def _keep_holds(t):
    """Keep every pawn the scene drafted drafted. Vanilla's AutoUndrafter undrafts a drafted pawn after 10000 ticks of waiting with no threat
    (AutoUndrafter.ShouldAutoUndraft), so every 'held' pawn of a long scene went free: held viewers walked off their spots, a walled viewer
    left its room and read marks all over the map, held colonists painted again (visit 1 on ArchBig, 2026-12-06; Cauldron met the same
    trap, its validation.py: 'auto-undrafted by vanilla AutoUndrafter after 10000 ticks'). This wraps the scene context's bridge_call (to
    note each jawa/set_draft) and wait_ticks (to wait in chunks and, before HOLD_REFRESH_TICKS of waiting pile up, give each idle held pawn
    a plain Wait job, _refresh_holds). Installed once per context by _site_start; _refresh_holds after a clock jump.""" 
    if getattr(t, "_grf_holds", None) is not None:
        return
    t._grf_holds, t._grf_since = {}, 0
    raw_call, raw_wait = t.bridge_call, t.wait_ticks

    def bridge_call(tool, **q):
        r = raw_call(tool, **q)
        if tool == "jawa/set_draft" and q.get("pawnId"):
            t._grf_holds[q["pawnId"]] = bool(q.get("drafted"))
        elif tool == "jawa/pawn_force_incapacitate" and q.get("pawn"):
            t._grf_holds.pop(q["pawn"], None)
        return r

    def wait_ticks(n, *a, **k):
        left, out = int(n or 0), None
        while left > 0 and t._guard():
            if t._grf_since + min(left, HOLD_REFRESH_TICKS) >= HOLD_REFRESH_TICKS:
                _refresh_holds(t)
            step = min(left, HOLD_REFRESH_TICKS)
            out = raw_wait(step, *a, **k)
            left -= step
            t._grf_since += step
        return out

    t._grf_raw_call = raw_call
    t.bridge_call, t.wait_ticks = bridge_call, wait_ticks


def _refresh_holds(t):
    """Give every pawn the scene holds drafted that stands idle on Wait_Combat an ordered plain Wait at its own cell (jawa/ordered_job,
    JobDefOf.Wait): AutoUndrafter restarts its clock on every check while a drafted pawn's job is anything but Wait_Combat, and the pawn
    keeps its spot. Never an undraft: an undraft runs the pawn's think tree at once, and a held subject took its confrontation in that
    instant (visit 1 on ArchBig, 2026-12-06: 'GrfGDr1 confronts GrfFightP', the drafted control). A held pawn on any other job is left
    alone (an order would end that job)."""
    raw = getattr(t, "_grf_raw_call", None)
    if raw is None:
        return
    held = [pid for pid, drafted in t._grf_holds.items() if drafted]
    if held:
        rect = _run_rect(t)
        pawns = {p.get("id"): p for p in ((raw("jawa/list_pawns", limit=500, **({"rect": _rect_text(rect)} if rect else {}))
                                           or {}).get("pawns") or [])}
        by_name = {p.get("name"): p for p in pawns.values()}
        who = _who(t)
        done = []
        for pid in held:
            p = pawns.get(pid) or by_name.get(pid)
            if p is None or p.get("dead"):
                continue
            job = (who.get(p.get("name")) or {}).get("job")
            # 'none' too: right after jawa/time_set_ticks a held pawn has no job at all, takes Wait_Combat on its first tick with the
            # jump as its waiting time, and goes free at once (visit 1 on ArchBig, 2026-12-06: the [holds] line read 'none' x3 after the jump)
            if job in ("Wait_Combat", "none", None):
                r = raw("jawa/ordered_job", pawnId=p["id"], jobDef="Wait", targetAX=p.get("x"), targetAZ=p.get("z"), waitTicks=0, timeoutSeconds=25)
                job = "Wait" if (r or {}).get("accepted") else "Wait_Combat (order refused)"
            done.append("%s:%s" % (p.get("name"), job))
        print("[holds] %d held: %s" % (len(done), ", ".join(done)), flush=True)    # the run's own record of each refresh
    t._grf_since = 0


def _hold_free_painters(t, keep=()):
    """Draft every spawned colonist (player, humanlike) not named in `keep` (names or thing ids): a drafted pawn takes no joy job and no
    idle job, so it paints nothing of its own (JoyGiver_PaintGraffiti, JobGiver_IdleTag). The scenes' controls read a wall that only the
    scene may mark; the quicktest's own colonists and an idle cast member joy-painted there (visit 1 on ArchBig, 2026-12-06: a third mark
    in spree_corridor's control corridor, a ThrowUp_B taunt read by visit_orders' control trader, mockery's painter's own sign, settings'
    autoclean control mark painted over). -> the ids drafted."""
    keep = set(keep or ())
    rect = _run_rect(t)       # on the quiet range only the run's own sub-bay: another bay's cast is another run's
    r = t.bridge_call("jawa/list_pawns", limit=500, **({"rect": _rect_text(rect)} if rect else {})) or {}
    ids = []
    for p in r.get("pawns") or []:
        if (p.get("isPlayer") and p.get("intelligence") == "Humanlike" and p.get("spawned") and not p.get("dead")
                and p.get("id") and p.get("name") not in keep and p.get("id") not in keep):
            t.bridge_call("jawa/set_draft", pawnId=p["id"], drafted=True)
            ids.append(p["id"])
    return ids


@contextlib.contextmanager
def _no_free_painting(t, keep=()):
    """_hold_free_painters for the length of the block; every pawn it drafted is undrafted after."""
    ids = _hold_free_painters(t, keep)
    try:
        yield ids
    finally:
        for pid in ids:
            t.bridge_call("jawa/set_draft", pawnId=pid, drafted=False)


def _settle_painter(t, pid):
    t.bridge_call("jawa/pawn_need", pawn=pid, action="need", need="Food", level=1.0)
    t.bridge_call("jawa/pawn_need", pawn=pid, action="need", need="Rest", level=1.0)
    t.bridge_call("jawa/set_pawn_skill", pawn=pid, skill="Artistic", level=8)
    t.bridge_call("jawa/set_draft", pawnId=pid, drafted=False)


SPREE_STATE = "RM_GraffitiPaintingSpreeState"


@contextlib.contextmanager
def _own_spree(painters, state=None):
    """clockgate.expected_disturbance for the row's OWN forced spree (GRAFFITI_NORTHSTAR_GREEN_FULL_1, pilot gen 11):
    the companion latches a colonist's new mental state as kind 'mental', severity 'threat', so without this the
    painter's own RM_GraffitiPaintingSpreeState stops safe_advance and the row reads UNMEASURED on every run. Matches
    only kind 'mental' on one of `painters` whose detail ends in the spree state: another pawn's break, any death or
    hostile still stops the clock (guard: selftest_graffiti_spree_surprise.py)."""
    import clockgate
    # Pass thing ids (Human123): a nickname has no thing number, matched nothing, and the scene's own forced state stopped the clock
    # (visit 1 on ArchBig, 2026-12-06: scene_spree_corridor's GrfRun, scene_temperament's cleaning break). `state`: another forced state.
    want = state or SPREE_STATE
    ids = set(n for n in (clockgate._thing_number(p) for p in painters if p) if n is not None)

    def pred(tr):
        return (isinstance(tr, dict) and tr.get("kind") == "mental"
                and clockgate._thing_number(tr.get("subjectId")) in ids
                and str(tr.get("detail") or "").endswith(want))
    with clockgate.expected_disturbance("painter's own forced %s" % want, pred):
        yield


def _no_cleaning(t):
    for p in _all_colonists(t):
        t.bridge_call("jawa/set_work_priority", pawnId=p["id"], workType="Cleaning", priority=0)


def _lanes(t, n=6):
    """n lanes: 2 columns x 3 rows, each a straight wall run with a painter beside it."""
    x, z = t.anchor
    lanes = []
    for i in range(n):
        lx = x - LANE_DX // 2 - LANE_LEN // 2 + (i % 2) * LANE_DX
        lz = z - LANE_DZ + (i // 2) * LANE_DZ
        lanes.append({"x0": lx, "wall_z": lz, "rect": "%d,%d,%d,%d" % (lx - 1, lz - 3, LANE_LEN + 2, 7)})
    return lanes


# ----------------------------------------------------------- galleries (bars 3-6, 8, 9, 10)

_PAGE = 4          # defs per run-of-four slots
_REPEAT = 3        # copies per def per slot: Graphic_Random picks a variant per thing
_PAGES = [MARK_DEFS[i:i + _PAGE] for i in range(0, len(MARK_DEFS), _PAGE)]
_GAL_PAGES = [_PAGES[i:i + 4] for i in range(0, len(_PAGES), 4)]     # 4 runs per screen


def _place_run(t, x0, wall_z, defs, controls=None):
    """One wall run with `defs` placed on the floor row beside it; returns {def: [cells]} placed.
    Every placement is read back (spawn reports success and may place nothing)."""
    _wall_run(t, x0, wall_z, 20)
    ops, cells = [], {}
    for k, d in enumerate(defs):
        for j in range(_REPEAT):
            cx, cz = x0 + 1 + k * 5 + j, wall_z + 1
            ops.append("%s:%d,%d" % (d, cx, cz))
            cells.setdefault(d, []).append((cx, cz))
    for k in range(len(defs)):          # controls on the far side of the slot, same floor row
        if controls:
            ops.append("%s:%d,%d" % (controls, x0 + 1 + k * 5 + 4, wall_z + 1))
    t.bridge_call("jawa/spawn_batch", ops=";".join(ops))
    return cells


def _verify_run(t, x0, wall_z, cells):
    if not t._guard():
        return
    got = _marks_in(t, "%d,%d,22,3" % (x0, wall_z), defs=",".join(cells))
    have = {}
    for m in got:
        have[m["def"]] = have.get(m["def"], 0) + 1
    missing = [d for d in cells if not have.get(d)]
    if missing:
        raise ExpectationFailed("gallery placement dropped def(s) %s (read back %s)" % (missing, have))


# ------------------------------------------------------- raid marks: retaken, weathered, pressure (scenes.json)
# Staged through the mod's own A2 probe (RM_GraffitiProof.RaidStart / RaidExit, RM_GraffitiProof.cs:172,219): its site is in the
# Home area (RM_GraffitiProof.cs:44), so its exit tags are the enemy marks RM_Graffiti_EnemyClaim counts (GraffitiSocial.cs:227).

PROOF = "RimMandrake.Graffiti.RM_GraffitiProof"
STAGE = "RimMandrake.Graffiti.RM_GraffitiStage"
SOCIAL_PROOF = "RimMandrake.Graffiti.RM_GraffitiSocialProof"
ENEMY_CLAIM = "RM_Graffiti_EnemyClaim"
SCRUB_JOB = "RM_ScrubMark"                  # WorkGiver_ScrubGraffitiDesignated's job (WorkGiver_ScrubGraffitiDesignated.cs:42)
SITE_SETTINGS_ITEM = "RIMMANDRAKE_CHECK_GRAFFITI_SITE_SETTINGS_SIX_OF_EIGHT"
PRESSURE_ITEM = "RIMMANDRAKE_BUILD_GRAFFITI_RAIDER_PRESSURE_LETTER_NAMES_THE_WALL"
CRAFTS = ["awful", "poor", "normal", "good", "excellent", "masterwork", "legendary"]   # RM_GraffitiKernel.cs:992, QualityCategory labels


def _pressure_built():
    """True once the mod's source carries a raider-pressure setting (the scene's 3 settings, PRESSURE_ITEM). A source read, so an
    unlanded dependency fails by name before any game state is touched."""
    pat = re.compile(r"public\s+static\s+\w+\s+\w*[Pp]ressure\w*\s*=")
    src = os.path.join(_HERE, "Source")
    for d, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if x not in ("SelfTest", "obj", "bin")]
        for f in files:
            if f.endswith(".cs") and pat.search(open(os.path.join(d, f), encoding="utf-8-sig").read()):
                return True
    return False


def _need_pressure(what):
    if not _pressure_built():
        raise ExpectationFailed("UNLANDED: %s (no raider-pressure setting in Graffiti/Source): %s cannot be read" % (PRESSURE_ITEM, what))


# Raider pressure (RaiderPressure.cs, RIMMANDRAKE_BUILD_GRAFFITI_RAIDER_PRESSURE_BLIND_FOUND_ZERO_HITS): settings raiderPressureEnabled,
# raiderPressureMode (0 larger, 1 sooner), raiderPressurePush; the letter "Marked by <faction>"; the live reads are RM_GraffitiPressureProof.
PRESSURE_PROOF = "RimMandrake.Graffiti.RM_GraffitiPressureProof"
PRESSURE_POINTS = 1000          # a storyteller budget above every raid strategy's floor (IncidentWorker_Raid.AdjustedRaidPoints' Max)


def _kernel_const(name):
    """A numeric const of RM_GraffitiKernel.cs, read from the source (never typed here)."""
    src = open(os.path.join(_HERE, "Source", "Kernel", "RM_GraffitiKernel.cs"), encoding="utf-8-sig").read()
    m = re.search(r"\b%s\s*=\s*([0-9.]+)f?\b" % name, src)
    if not m:
        raise ExpectationFailed("RM_GraffitiKernel.cs has no const %s" % name)
    return float(m.group(1))


def _pset(t, spec):
    """RM_GraffitiPressureProof.Set 'on;mode;push' -> {'on': 'True', 'mode': 'Larger', 'push': '1.5'}."""
    text, _ = _static(t, PRESSURE_PROOF, "Set", spec)
    return _probe_fields(text) if t._guard() else {}


def _pread(t, faction):
    text, _ = _static(t, PRESSURE_PROOF, "Read", faction)
    return _probe_fields(text) if t._guard() else {}


def _prefresh(t):
    text, _ = _static(t, PRESSURE_PROOF, "Refresh")
    return _probe_fields(text) if t._guard() else {}


def _ppoints(t, faction):
    """(out, vanilla) raid points for `faction` at PRESSURE_POINTS through IncidentWorker_Raid.AdjustedRaidPoints, the mod's hook."""
    text, _ = _static(t, PRESSURE_PROOF, "Points", "%s;%d" % (faction, PRESSURE_POINTS))
    if not t._guard():
        return 1.0, 1.0
    f = _probe_fields(text)
    return float(f["out"]), float(f["vanilla"])


def _near(a, b):
    return abs(a - b) <= 0.01 * max(1.0, abs(b))


def _static(t, typ, method, args=""):
    """jawa/static_call on one of the mod's probes -> (result text, ticksGame); a refusal or REFUSED answer fails the component.
    Every probe takes one string (`X(string args)`), and the bridge reads an empty `args` as zero arguments and refuses the
    call (live pass 1, 2026-12-05: every site_ready read-back). A single space binds one argument; the bridge passes it
    as " ", and each probe that reads its argument trims it or compares it to a word (selftest_graffiti_static_args.py)."""
    r = t.bridge_call("jawa/static_call", type=typ, method=method, args=args if args else " ")
    if not t._guard():
        return "", None
    text = str((r or {}).get("result") or "")
    if not (r or {}).get("success") or text.startswith("REFUSED") or text.startswith("error="):
        raise ExpectationFailed("%s.%s(%r) answered %r" % (typ.rsplit(".", 1)[-1], method, args, r))
    rect = _run_rect(t)
    if rect and method in _MAP_WIDE:
        text = _MAP_WIDE[method](text, rect)
    return text, (r or {}).get("ticksGame")


_POS = re.compile(r"pos=\((-?\d+), 0, (-?\d+)\)")
_LEAD_CELL = re.compile(r"^\((-?\d+), 0, (-?\d+)\) ")


def _who_in(text, rect):
    """RM_GraffitiStage.Who, only the rows of pawns standing in rect (a row without a pos is kept: it is not placed)."""
    if not text.startswith("WHO "):
        return text
    keep = []
    for row in text[len("WHO "):].split(" || "):
        m = _POS.search(row)
        if m is None or _in_rect(rect, int(m.group(1)), int(m.group(2))):
            keep.append(row)
    return "WHO " + " || ".join(keep)


def _marks_line_in(text, rect):
    """RM_GraffitiSocialProof.Marks, only the lines of marks standing in rect (a line without a cell is kept)."""
    out = []
    for ln in text.splitlines():
        m = _LEAD_CELL.match(ln)
        if m is None or _in_rect(rect, int(m.group(1)), int(m.group(2))):
            out.append(ln)
    return "\n".join(out)


# The probes that answer for the whole map; on the quiet range their answer is cut to the run's sub-bay.
_MAP_WIDE = {"Who": _who_in, "Marks": _marks_line_in}


def _probe_fields(text):
    """'EXIT mid 0 | after 3 | faction Pirate Band' -> {'mid': '0', 'after': '3', 'faction': 'Pirate Band'} (the first word is the verb)."""
    out = {}
    for i, part in enumerate(text.split("|")):
        w = part.split()[1:] if i == 0 else part.split()
        if w:
            out[w[0]] = " ".join(w[1:])
    return out


def _probe_line(t, typ, method, args, head):
    """The line of a bundle probe that starts with `head` (RM_GraffitiProof_Bundle.cs, RM_GraffitiSocialProof_Bundle.cs); a call with no
    such line (an empty game, an older DLL) is UNMEASURED, never a reading."""
    text, _ = _static(t, typ, method, args)
    line = next((ln for ln in text.splitlines() if ln.startswith(head + " ")), None)
    if line is None and t._guard():
        raise ExpectationFailed("UNMEASURED: %s.%s(%r) gave no %s line: %r" % (typ.rsplit(".", 1)[-1], method, args, head, text[:300]))
    return line or ""


def _word(line, key):
    """The token after ` key ` in a probe line ('BREAK GrfNeat can True neat 2' -> can: 'True'), or None."""
    m = re.search(r"(?:^| )%s (\S+)" % re.escape(key), line or "")
    return m.group(1) if m else None


def _territory_stage(n):
    """RM_GraffitiKernel.TerritoryStage (RM_GraffitiKernel.cs:1257): -1 none, 0 for 1-2 marks, 1 for 3-5, 2 for 6+."""
    return -1 if n <= 0 else (0 if n <= 2 else (1 if n <= 5 else 2))


def _weather_days(form, craft, outdoors, idn):
    """RM_GraffitiKernel.WeatherDays (RM_GraffitiKernel.cs:1208), transcribed; T_WEATHER_OFFLINE pins the kernel it copies."""
    days = 22.0 if outdoors else 44.0
    days *= {"Paste": 0.5, "Stencil": 1.3, "Scrawl": 0.8}.get(form, 1.0)
    days *= [0.75, 0.85, 1.0, 1.1, 1.2, 1.35, 1.35][max(0, min(6, craft))]
    h = (idn * 2246822519 + 3266489917) & 0xFFFFFFFF
    return days * (0.75 + 0.5 * ((h >> 9) & 1023) / 1023.0)


def _whole_map(t):
    """The map as a rect; on the quiet range the run's sub-bay (the other bays hold other runs' marks)."""
    rect = _run_rect(t)
    if rect:
        return _rect_text(rect)
    mm = t.bridge_call("jawa/map_info") or {}
    return "0,0,%s,%s" % (mm.get("sizeX") or 250, mm.get("sizeZ") or 250)


def _all_marks(t, rect):
    """{thing id: {def, x, z}} for every mark of this mod standing in rect (a truncated read fails, never reads as fewer)."""
    r = t.bridge_call("jawa/list_things", defName=MARK_CSV, rect=rect, limit=2000)
    if not t._guard():
        return {}
    if not (r or {}).get("success", True) or (r or {}).get("isCompleteList") is False:
        raise ExpectationFailed("jawa/list_things unreadable or truncated: %r" % (r,))
    return {x.get("id"): {"def": x.get("def") or x.get("defName"), "x": (x.get("position") or {}).get("x", x.get("x")),
                          "z": (x.get("position") or {}).get("z", x.get("z"))} for x in ((r or {}).get("things") or []) if x.get("id")}


def _claim_holders(t):
    """{pawn id: EnemyClaim stage} for every pawn now holding RM_Graffiti_EnemyClaim (jawa/pawn_thoughts per listed pawn)."""
    held = {}
    for p in _all_colonists(t):
        r = t.bridge_call("jawa/pawn_thoughts", pawn=p["id"]) or {}
        for th in r.get("thoughts") or []:
            if th.get("def") == ENEMY_CLAIM:
                held[p["id"]] = th.get("stage")
    return held


def _claim_stage(t, settle=300):
    """The colony's one EnemyClaim stage (it is map-wide: every holder must agree), or None when nobody holds it."""
    t.wait_ticks(settle)                     # situational thoughts are recomputed on their own cadence, not on the scrub's tick
    held = _claim_holders(t)
    stages = sorted(set(held.values()), key=str)
    if len(stages) > 1:
        raise ExpectationFailed("EnemyClaim holders disagree on its stage (it counts the map's marks, one number): %s" % held)
    return stages[0] if stages else None


def _site_start(t, clean=True):
    """Every scene's shared start: Graffiti loaded (RM_GraffitiProof.Loaded), the site preflight clean (northstar_site.preflight), and
    socialEnabled at its shipped true. clean: every mark on the map taken off first, so a scene reads only the marks it made or let be made:
    the quicktest's colonists joy-paint from the map's first tick, and their marks were read by later scenes' viewers (visit 1 on ArchBig,
    2026-12-06: a control walker's UglyMark, a reread walker's opinions of people the scene never named)."""
    _keep_holds(t)
    if clean and t._guard():
        whole = _whole_map(t)
        t.bridge_call("jawa/destroy_batch", rects=whole, categories="Filth")
        left = _all_marks(t, whole)
        if left:
            raise ExpectationFailed("SITE: %d mark(s) still stand after the clean slate: %s" % (len(left), sorted(left)[:5]))
    import importlib.util          # Graffiti's own northstar_site.py, by path: a bare import can find Pyrelands' (modcheck/biome_site.py:66)
    spec = importlib.util.spec_from_file_location("graffiti_northstar_site", os.path.join(_HERE, "northstar_site.py"))
    northstar_site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(northstar_site)
    loaded, _ = _static(t, PROOF, "Loaded")
    if t._guard() and "graffiti True" not in loaded:
        raise ExpectationFailed("RM_GraffitiProof.Loaded: %r" % loaded)

    class _S(object):
        call = staticmethod(lambda tool, **q: t.bridge_call(tool, **q))
    # the preflight reads the chain's START (settings at shipped defaults): a later staging in the same chain (the pressure scene's sooner
    # stage) runs with the chain's own settings, and the preflight refused them (visit 1 on ArchBig, 2026-12-06)
    first = not getattr(t, "_grf_preflown", False)
    t._grf_preflown = True
    bad = northstar_site.preflight(_S()) if (t._guard() and first) else []
    if bad:
        raise ExpectationFailed("site preflight: %s" % "; ".join(bad))
    r = t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field="socialEnabled")
    if t._guard() and str((r or {}).get("value")).lower() != "true":
        raise ExpectationFailed("socialEnabled reads %r, not its shipped true (RM_GraffitiMod.cs:47); EnemyClaim is off without it "
                                "(the site's social pair is %s's to check)" % ((r or {}).get("value"), SITE_SETTINGS_ITEM))


HOME_MARGIN = 30          # cells of Home painted each way from the map centre, where the proof site and its walls stand


def _home_around_site(t):
    """Paint the Home area over the map centre's square, HOME_MARGIN cells each way: the proof site (RM_GraffitiProof's 20x12 room at the
    map centre) paints Home only on its own rectangle and the band south of it, so an exit tag on the outer face of a side wall stood
    outside Home and the mod rightly did not count it (EnemyMarks counts marks inside Home: visit 1 on ArchBig, 2026-12-06, the claim and
    the pressure read 0 with a raid mark standing, three chains). A real colony's walls stand in Home: vanilla paints Home around what the
    player builds (AutoHomeAreaMaker), which the probe's spawned walls never call."""
    r = t.bridge_call("jawa/map_info") or {}
    sx, sz = int(r.get("sizeX") or 250), int(r.get("sizeZ") or 250)
    x0, z0 = max(0, sx // 2 - HOME_MARGIN), max(0, sz // 2 - HOME_MARGIN)
    w = t.bridge_call("jawa/paint_area", area="home", ops="%d,%d,%d,%d" % (x0, z0, 2 * HOME_MARGIN, 2 * HOME_MARGIN), value=True) or {}
    if t._guard() and not w.get("success", False):
        raise ExpectationFailed("SITE: jawa/paint_area home refused: %r" % (w,))


def _held_exit(t, comp, n=3, twin=False, clean_site=True):
    """The no-raid start of the after-the-raid scenes: _site_start, then RM_GraffitiProof.HeldExit: n hostile pawns of one enemy faction
    held outside the site's closed room are given their lord's leaving toil at once (no raid is sent, nobody fights), so the mod's exit
    tagger tags as a raid's leaving would. -> (faction name, {id: mark} of the exit tags, {"lines": {verb: probe line}} plus the twin's
    fields: line, x, z). With twin, the first pawn also paints its tag's def under the room's roof at the same tick."""
    _site_start(t, clean=clean_site)
    rect = _whole_map(t)
    _home_around_site(t)
    before = _all_marks(t, rect)
    text, _ = _static(t, PROOF, "HeldExit", "%d%s" % (n, "/twin" if twin else ""))
    if not t._guard():
        return None, {}, {}
    lines = {ln.split(" ", 1)[0]: ln for ln in text.splitlines() if ln.strip()}
    if "HELD" not in lines or "EXIT" not in lines:
        raise ExpectationFailed("UNMEASURED: %s: HeldExit gave no HELD and EXIT lines: %r" % (comp, text[:300]))
    tags = {k: v for k, v in _all_marks(t, rect).items() if k not in before}
    f = _probe_fields(lines["EXIT"])
    tw = {"lines": lines}
    if twin:
        tl = lines.get("TWIN", "TWIN REFUSED no line")
        if "REFUSED" in tl:
            raise ExpectationFailed("%s: the roofed twin was not painted: %s" % (comp, tl))
        m = re.search(r"at \((-?\d+), 0, (-?\d+)\)", tl)
        tw.update({"line": tl, "x": int(m.group(1)), "z": int(m.group(2))} if m else {"line": tl})
        tags = {k: v for k, v in tags.items() if (v.get("x"), v.get("z")) != (tw.get("x"), tw.get("z"))}
    if str(f.get("after")) != str(len(tags)) or not tags:
        raise ExpectationFailed("%s: the held pawns' leaving left %d new mark(s), probe says %r" % (comp, len(tags), lines["EXIT"]))
    t._current.detail = "%s; %s; %d exit tag(s)" % (lines["HELD"], lines["EXIT"], len(tags))
    return _probe_fields(lines["HELD"]).get("faction"), tags, tw


def _scrub_one(t, mid, m, seen_jobs, budget=6000, step=500):
    """Designate one mark with the player's Scrub drag (RM_GraffitiStage.Scrub, through Designator_ScrubGraffiti) and run the clock until it
    is gone. Records each colonist job seen meanwhile in seen_jobs. -> ticks it took; a mark still standing at the budget fails."""
    _static(t, STAGE, "Scrub", "%d,%d,1,1" % (m["x"], m["z"]))
    rect = "%d,%d,1,1" % (m["x"], m["z"])
    waited = 0
    while waited < budget and t._guard():
        t.wait_ticks(step)
        waited += step
        # each free colonist's running job off RM_GraffitiStage.Who: jawa/pawn_get reports no job at all, so its text never held the
        # scrub job and the scene read 'no colonist was seen' while the marks went (visit 1 on ArchBig, 2026-12-06, three runs)
        for nick, row in _who(t).items():
            if row.get("job") == SCRUB_JOB:
                seen_jobs.add(nick)
        if mid not in _all_marks(t, rect):
            return waited
    raise ExpectationFailed("mark %s (%s at %d,%d) still stands %d ticks after its Scrub designation" % (mid, m["def"], m["x"], m["z"], budget))


def _age_by(t, days, why):
    """Advance TicksGame by `days` (jawa/time_set_ticks, a declared time exception), then run the scene's 2500 ticks so the weathering pass
    (GraffitiSocial's fade >= 1 Destroy) sees the new age."""
    _, now = _static(t, PROOF, "Loaded")
    if not t._guard():
        return
    if now is None:
        raise ExpectationFailed("static_call returned no ticksGame: cannot age the marks")
    r = t.bridge_call("jawa/time_set_ticks", ticks=int(now) + int(days * 60000), timeException=True, why=why)
    if not (r or {}).get("success", False):
        raise ExpectationFailed("jawa/time_set_ticks refused: %r" % (r,))
    _refresh_holds(t)                        # the jump is days of 'waiting' to AutoUndrafter: every held pawn would go free at once
    t.wait_ticks(2500)


def _craft_at(t, x, z):
    """The craft of the mark at (x, z) from RM_GraffitiSocialProof.Marks ('craft <label>'; '-' is RM_GraffitiKernel.Normal, Filth_Mark.cs:196)."""
    text, _ = _static(t, SOCIAL_PROOF, "Marks")
    for line in text.splitlines():
        if line.startswith("(%d, 0, %d) " % (x, z)):
            mm = re.search(r"\bcraft (\S+)", line)
            lab = mm.group(1) if mm else "-"
            return (CRAFTS.index(lab) if lab in CRAFTS else 2), line
    raise ExpectationFailed("RM_GraffitiSocialProof.Marks lists no mark at (%d, %d)" % (x, z))


# ------------------------------------------------- own fun, rereads, temperament (scenes.json: sc_own_fun, sc_rereads, sc_temperament)
# Cast through the mod's own social hands (RM_GraffitiSocialProof.cs): Recruit/Cast "Nick/Trait:degree/art" (:47, :68), Befriend (:31),
# Order "painter/def/about/x,z" (:192), Temper (:127), Marks (:177), Ledger "trace" (:269: every read and reread GraffitiSocial.Reads traces,
# GraffitiSocial.cs:452, with its tick); RM_GraffitiStage.Who (RM_GraffitiStage.cs:653) for each colonist's joy and job.

PAINT_JOB = "RM_PaintGraffitiJob"            # what JoyGiver_PaintGraffiti (JoyGiverDefs_Graffiti.xml:8) and JobGiver_IdleTag.cs:20 both give
MOCKERY_DEF = "RM_Graffiti_Mockery"          # ThingDefs_GraffitiSocial.xml:7, meaning Mockery
MAKER_THOUGHT = "RM_Graffiti_LeftMyMark"     # the painter's own thought for a mark about nobody (GraffitiSocial.cs:779)
CLEAN_BREAK = "RM_GraffitiCompulsiveCleaningBreak"          # MentalStateDefs_Graffiti.xml:46
CLEAN_STATE = "RM_GraffitiCompulsiveCleaningState"
READ_AGAIN_TICKS = 60000                     # RM_GraffitiKernel.ReadAgainTicks (RM_GraffitiKernel.cs:767)
SIGHT_RADIUS_SQ = 49                         # RM_GraffitiKernel.SightRadiusSq (RM_GraffitiKernel.cs:764)
BREAK_GATE_ITEM = "RIMMANDRAKE_PROBE_GRAFFITI_CLEAN_BREAK_GATE_FORCE_SKIPS_IT"


def _thought_stages():
    """{ThoughtDef: [baseMoodEffect per stage]} for this mod's ThoughtDefs, read from Defs/ at import (never a number typed here)."""
    import xml.etree.ElementTree as ET
    out = {}
    ddir = os.path.join(_HERE, "Defs")
    for fn in sorted(os.listdir(ddir)) if os.path.isdir(ddir) else []:
        if fn.startswith("ThoughtDefs") and fn.endswith(".xml"):
            for d in ET.parse(os.path.join(ddir, fn)).getroot():
                st = d.find("stages")
                if d.findtext("defName") and st is not None:
                    out[d.findtext("defName")] = [float(s.findtext("baseMoodEffect") or 0) for s in st]
    return out


THOUGHT_STAGES = _thought_stages()


def _cast(t, method, spec):
    """RM_GraffitiSocialProof.Recruit or .Cast -> (nick, [trait specs]) read off the probe's own answer, never off `spec`."""
    text, _ = _static(t, SOCIAL_PROOF, method, spec)
    if not t._guard():
        return spec.split("/")[0], []
    m = re.match(r"(\S+) \[([^\]]*)\]", text)
    if not m:
        raise ExpectationFailed("%s(%r) answered %r" % (method, spec, text))
    return m.group(1), [x for x in m.group(2).split(",") if x]


def _temper(t, nick):
    """RM_GraffitiSocialProof.Temper -> {numb, bad, good, fine, ugly, neat, urge, joy, ...} as the table reads this colonist."""
    text, _ = _static(t, SOCIAL_PROOF, "Temper", nick)
    w = text.split()[1:]
    return dict(zip(w[0::2], w[1::2]))


def _who(t):
    """RM_GraffitiStage.Who -> {nick: {joy, job, give, can, ...}}."""
    text, _ = _static(t, STAGE, "Who")
    out = {}
    for row in text[len("WHO "):].split(" || ") if text.startswith("WHO ") else []:
        parts = row.split()
        if parts:
            out[parts[0]] = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
    return out


def _joy(who, nick):
    try:
        return float(who[nick]["joy"])
    except (KeyError, ValueError):
        raise ExpectationFailed("RM_GraffitiStage.Who has no joy for %s: %r" % (nick, who.get(nick)))


def _id_of(t, nick):
    """The thing id of the spawned pawn named `nick` (jawa/list_pawns). The newest such pawn when several share the name."""
    r = t.bridge_call("jawa/list_pawns", limit=500) or {}
    if not t._guard():
        return nick
    ids = [p["id"] for p in (r.get("pawns") or []) if p.get("name") == nick and p.get("id") and not p.get("dead")]
    if not ids:
        raise ExpectationFailed("SITE: no spawned pawn named %s" % nick)
    return max(ids, key=lambda i: int(re.sub(r"\D", "", i) or 0))


def _order_walk(t, nick, x, z):
    """Walk a colonist to (x, z). jawa/order_pawn takes a thing id, never a name (JawaBenchTerrainTools.ResolvePawns), and answers a name
    with success false: visit 1 on ArchBig, 2026-12-06, every held viewer of every scene stood where it was recruited (GrfMocked at
    (130,117), 9 cells off its spot, read nothing). A refused order is a site that was not staged."""
    r = t.bridge_call("jawa/order_pawn", pawnId=_id_of(t, nick), x=x, z=z, waitTicks=0)
    # waitTicks=0: the reply's own success means "arrived", never true before a tick; the order taken is pawns[].orderAccepted
    if t._guard() and not any(p.get("orderAccepted") for p in ((r or {}).get("pawns") or [])):
        raise ExpectationFailed("SITE: %s was not ordered to (%d,%d): %r" % (nick, x, z, str(r)[:300]))


def _pos_of(t, nick):
    r = t.bridge_call("jawa/list_pawns", limit=500) or {}
    for p in r.get("pawns") or []:
        if p.get("name") == nick and not p.get("dead"):
            return p.get("x"), p.get("z")
    return None, None


def _hold_at(t, nick, x, z, ticks=900):
    """Draft this colonist and walk it to (x, z), where a drafted pawn waits: a viewer that must not wander off its spot. Read back: the
    pawn stands within one cell of the spot after the wait (one more wait of `ticks` for a long walk), else the site was not staged."""
    t.bridge_call("jawa/set_draft", pawnId=nick, drafted=True)
    _order_walk(t, nick, x, z)
    t.wait_ticks(ticks)
    if ticks <= 0:
        return                          # a caller that holds several and waits once: _held_read reads them back when it asks
    _held_read(t, [(nick, x, z)], ticks)


def _held_read(t, held, ticks=600):
    """Read back that each held pawn [(nick, x, z)] stands within one cell of its spot. A pawn short of its spot is ordered again and given
    `ticks` more (at least 300), up to three times; still short, the site was not staged (visit 1, 2026-12-06: GrfSpite 11 cells short after 600)."""
    for again in (True, True, True, False):
        off = []
        for nick, x, z in held:
            px, pz = _pos_of(t, nick)
            # within 2 cells: a spot an earlier try's pawn still holds puts the next one beside it (visit 1, 2026-12-06: answer_wall's 12th
            # subject); every held viewer reads within the sight radius (7) of its mark
            if t._guard() and not (px is not None and abs(px - x) <= 2 and abs(pz - z) <= 2):
                off.append((nick, x, z, px, pz))
        if not off or not t._guard():
            return
        if again:
            for nick, x, z, _, _ in off:
                t.bridge_call("jawa/set_draft", pawnId=nick, drafted=True)
                _order_walk(t, nick, x, z)
            t.wait_ticks(max(ticks, 300))
    raise ExpectationFailed("SITE: held pawns not on their spots after an order again: %s" % ["%s for (%d,%d) at (%s,%s)" % o for o in off])


def _walls(t, cells, door=None):
    ops = ["Wall:%d,%d" % c for c in cells if c != door] + (["Door:%d,%d" % door] if door else [])
    t.bridge_call("jawa/spawn_batch", ops=";".join(ops), stuff="Steel")


def _box(x0, z0, x1, z1):
    """The perimeter cells of the rectangle (x0, z0)..(x1, z1), inclusive."""
    return sorted({(x, z) for x in range(x0, x1 + 1) for z in (z0, z1)} | {(x, z) for z in range(z0, z1 + 1) for x in (x0, x1)})


def _order_mark(t, painter, defn, about, x, z, budget=6000, step=500):
    """The player orders `painter` to paint `defn` about `about` at floor cell (x, z) (RM_GraffitiSocialProof.Order); the clock runs until
    a new mark of the requested def stands there. -> (thing id, mark)."""
    rect = "%d,%d,1,1" % (x, z)
    before = _all_marks(t, rect)
    ordered, _ = _static(t, SOCIAL_PROOF, "Order", "%s/%s/%s/%d,%d" % (painter, defn, about, x, z))
    waited = 0
    while waited < budget and t._guard():
        t.wait_ticks(step)
        waited += step
        got = [(mid, mark) for mid, mark in _all_marks(t, rect).items()
               if mid not in before and mark["def"] == defn]
        if got:
            return min(got, key=lambda pair: pair[0])
    if not t._guard():
        return None, None
    near = _all_marks(t, "%d,%d,7,7" % (x - 3, z - 3))
    raise ExpectationFailed("%s ordered to paint %s about %r at (%d,%d): no mark there after %d ticks (Order said %r; "
                            "marks within 3 cells %s)" % (painter, defn, about, x, z, budget, ordered,
                                                         sorted("%s@%s,%s" % (m["def"], m["x"], m["z"]) for m in near.values())))


def _order_in_band(t, painter, defn, about, x, z, ok, tries=8):
    """_order_mark, then the mark's craft (_craft_at); while `ok(craft)` is false the mark is taken off and ordered again at the same cell,
    up to `tries` orders. The craft is the mod's own roll (QualityUtility.GenerateQualityCreatedByPawn, Filth_Mark.cs:435): a skill-2 hand
    paints a normal mark often enough that one roll is no site (visit 1, 2026-12-06: art_skill's skill-2 mark came out normal). The rolls are
    returned for the row's detail. -> (thing id, craft, Marks line, [craft labels rolled])."""
    rolls = []
    for _ in range(tries):
        mid, _m = _order_mark(t, painter, defn, about, x, z)
        if not t._guard():
            return None, None, None, rolls
        craft, line = _craft_at(t, x, z)
        rolls.append(CRAFTS[craft])
        if ok(craft):
            return mid, craft, line, rolls
        t.bridge_call("jawa/destroy_batch", rects="%d,%d,1,1" % (x, z), categories="Filth")
    raise ExpectationFailed("SITE: %d orders of %s by %s at (%d,%d) rolled %s, none in the band the site needs" % (tries, defn, painter, x, z, rolls))


def _marks_by(t, nick):
    """Lines of RM_GraffitiSocialProof.Marks whose maker is `nick`."""
    text, _ = _static(t, SOCIAL_PROOF, "Marks")
    return [ln for ln in text.splitlines() if (" by %s about " % nick) in ln]


def _graffiti_thoughts(t, nick):
    """[{def, moodOffset, stage}] of this mod's MOOD thoughts on `nick` (jawa/pawn_thoughts)."""
    r = t.bridge_call("jawa/pawn_thoughts", pawn=nick) or {}
    if t._guard() and not r.get("success", False):
        raise ExpectationFailed("jawa/pawn_thoughts %s unreadable: %r" % (nick, r))
    return [x for x in r.get("thoughts") or [] if str(x.get("def", "")).startswith("RM_Graffiti_")]


_READ_RE = re.compile(r"^\s*\.\s+(\d+) (\S+) (reads|rereads) (\S+)@\((-?\d+), -?\d+, (-?\d+)\)")
_OPINION_RE = re.compile(r"^  opinion of (\S+) ([+-][\d.]+) (.*) \(age (\d+)\)$")


def _ledger(t):
    """RM_GraffitiSocialProof.Ledger("trace"), which also empties the trace ring (60 lines, GraffitiSocial.cs:1070): read it at least as
    often as 60 reads could happen. -> (reads [(tick, nick, kind, def, x, z)], {nick: [ledger lines under that colonist]})."""
    text, _ = _static(t, SOCIAL_PROOF, "Ledger", "trace")
    reads, per, cur = [], {}, None
    for ln in text.splitlines():
        m = _READ_RE.match(ln)
        if m:
            reads.append((int(m.group(1)), m.group(2), m.group(3), m.group(4), int(m.group(5)), int(m.group(6))))
        elif ln and not ln.startswith(" ") and " [" in ln:
            cur = ln.split(" ", 1)[0]
            per[cur] = []
        elif cur and (ln.startswith("  mood ") or ln.startswith("  opinion of ")):
            per[cur].append(ln)
        elif not ln.startswith("  "):
            cur = None
    return reads, per


# ------------------------------------- settings, breach bias, ideoligion reload (scenes.json sc_settings, sc_breach_bias_raid; H1_IDEO_RELOAD)

RELOAD_SAVE = "RM_GraffitiSceneReload"           # a disposable save (never a canonical world save)
_MARK_LINE = re.compile(r"^\((-?\d+), 0, (-?\d+)\) (\S+) craft (\S+) beauty \S+ by (.+?) about (.+?)(?: DEFACED| WEATHER\d+| FIT[\d.]+| LASTWORD)* variant (-?\d+) side (-?\d+) room ")


def _mark_rows(t):
    """{(x, z): {def, craft, by, about, variant, side}} for every mark standing, off RM_GraffitiSocialProof.Marks (RM_GraffitiSocialProof.cs:177)."""
    text, _ = _static(t, SOCIAL_PROOF, "Marks")
    out = {}
    for ln in text.splitlines():
        m = _MARK_LINE.match(ln)
        if m:
            out[(int(m.group(1)), int(m.group(2)))] = dict(zip(("def", "craft", "by", "about", "variant", "side"), m.groups()[2:]))
        elif ln.strip() and t._guard():
            raise ExpectationFailed("RM_GraffitiSocialProof.Marks line this scene cannot parse: %r" % ln)
    return out


def _classic(t, arg=""):
    """RM_GraffitiSocialProof.Classic (RM_GraffitiSocialProof.cs:238): 'on' is the save's no-ideoligion flag, as GraffitiJobUtility.IdeoOf
    reads it. -> True/False as the game reads it after the call."""
    text, _ = _static(t, SOCIAL_PROOF, "Classic", arg)
    if t._guard() and text not in ("CLASSIC True", "CLASSIC False"):
        raise ExpectationFailed("RM_GraffitiSocialProof.Classic(%r) answered %r" % (arg, text))
    return text == "CLASSIC True"


def _reload(t, name=RELOAD_SAVE):
    """Save the running game under `name` and load it back (rimworld/save_game, rimworld/load_game_ready: Scarlands/validation.py:1056).
    A map that does not come back fails the component."""
    import time
    if not t._guard():
        return
    t.bridge_call("rimworld/save_game", saveName=name)
    time.sleep(3.0)
    t.bridge_call("rimworld/load_game_ready", saveName=name)
    # jawa/map_info answers sizeX/sizeZ, never "size": the old read waited out its clock on a loaded map (visit 1 on ArchBig, 2026-12-06).
    # 300 s is a hang guard (a load of the 12-mod list takes seconds), never a speed bar.
    for _ in range(300):
        try:
            mi = t.bridge_call("jawa/map_info")
        except Exception:
            mi = None
        if isinstance(mi, dict) and mi.get("success") is not False and mi.get("sizeX"):
            return
        time.sleep(1.0)
    raise ExpectationFailed("save %r did not load back to a map within 300 s" % name)


def _log_mark(t):
    """Write one unique warning into the game log (Verse.Log.Warning) and return its text: the start line of a _graffiti_errors(t, since=...)
    reading. jawa/drain_log is NOT a drain: it returns the game's recent messages, newest last, every call (JawaBenchTerrainTools.DrainLog),
    so a call made to "drain" first cleared nothing and the control load's two lines were read again as the real load's (visit 1 on ArchBig,
    2026-12-06, H1_IDEO_RELOAD: the guard-on save held rmMarkMakerIdeo null, the guard-skipped save Ideo_8)."""
    import uuid
    text = "RM_GRAFFITI_LOG_MARK " + uuid.uuid4().hex[:12]
    t.bridge_call("jawa/static_call", type="Verse.Log", method="Warning", args=text)
    return text


def _graffiti_errors(t, since=None):
    """Error lines naming this mod's marks or a dead reference in the game log (jawa/drain_log errorsOnly, newest last). With `since` (a
    _log_mark text), only the lines after that mark; a mark not found among the messages leaves every line in (a load may clear the log)."""
    r = t.bridge_call("jawa/drain_log", limit=500, errorsOnly=True) or {}
    if t._guard() and (r.get("success") is False or not isinstance(r.get("messages"), list)):
        # drain_log answers `messages` (a list, maybe empty) on every success: no list is no reading, not a clean log
        raise ExpectationFailed("UNMEASURED: jawa/drain_log gave no message list: %r" % (r,))
    msgs = [str(m.get("text", "")) for m in r.get("messages") or []]
    if since:
        at = [i for i, m in enumerate(msgs) if since in m]
        if at:
            msgs = msgs[at[-1] + 1:]
    return [m for m in msgs if "rmMark" in m or "Graffiti" in m or "Filth_Mark" in m or "Could not resolve reference" in m]


def _breach_pick(t, args="x"):
    """RM_GraffitiProof.BreachPick: the building BreachingGrid.FindBuildingToBreach picks (BreachBiasHookMod postfixes it) with the bias
    on and off, toward the site's closed room, a warning glyph on the room's wall away from the straight path. No raid is sent.
    args "noglyph" reads the same wall with no glyph on it. Both picks come from one BreachingGrid (vanilla's pick is random between
    grids), so on == off is a fair reading. -> {"on", "off", "glyphWall"} as "(x, 0, z)" strings, "onBeside"/"offBeside" as bools (the
    pick lies in the 3x3 around the glyph's cell, where the hook looks), or {} on an empty answer (UNMEASURED raised)."""
    line = _probe_line(t, PROOF, "BreachPick", args, "BREACH")
    m = re.match(r"BREACH on (\(.*?\)|none) off (\(.*?\)|none) glyphWall (\(.*?\)) glyphMark (\(.*?\)|none)"
                 r" onBeside (True|False) offBeside (True|False)", line)
    if not m:
        if t._guard():
            raise ExpectationFailed("UNMEASURED: BreachPick line unreadable: %r" % line)
        return {}
    return {"on": m.group(1), "off": m.group(2), "glyphWall": m.group(3), "glyphMark": m.group(4),
            "onBeside": m.group(5) == "True", "offBeside": m.group(6) == "True", "line": line}


def _spree_marks(t):
    """paintingEnabled's behaviour: RM_GraffitiProof's A1 spree (SpreeStart, 3000 ticks, SpreeRead: RM_GraffitiProof.cs:145,156)."""
    started, _ = _static(t, PROOF, "SpreeStart")
    pid = _probe_fields(started).get("pawn")
    with _own_spree([pid]):
        t.wait_ticks(3000)
    text, _ = _static(t, PROOF, "SpreeRead")
    return int(_probe_fields(text).get("marks") or 0), "%s; %s" % (started, text)


def _viewer_thought(t):
    """viewerReactionEnabled's behaviour: RM_GraffitiProof.HostileThought (RM_GraffitiProof.cs:294), its worker active 1 or 0."""
    text, _ = _static(t, PROOF, "HostileThought")
    return int(_probe_fields(text).get("worker") == "True"), text


def _exit_tags(t):
    """raidExitTaggingEnabled's behaviour: one held exit (RM_GraffitiProof.HeldExit: three enemy pawns held outside the room are given
    their lord's leaving toil at once; no raid is sent), its pawns' marks."""
    text, _ = _static(t, PROOF, "HeldExit", "3")
    exit_line = next((ln for ln in text.splitlines() if ln.startswith("EXIT ")), "")
    if not exit_line and t._guard():
        raise ExpectationFailed("UNMEASURED: HeldExit gave no EXIT line: %r" % text[:300])
    return int(_probe_fields(exit_line).get("after") or 0), text.replace("\n", "; ")


def _protected(t):
    """autoCleanProtectionEnabled's behaviour: CleanSetup, the 600-tick wait, CleanRead (RM_GraffitiProof.cs:319,340): 1 when the
    colony's own mark is NOT offered to unforced cleaning (RM_GraffitiKernel.ProtectsFromAutoClean)."""
    _static(t, PROOF, "CleanSetup")
    with _no_free_painting(t):          # the wait's free painting went over the control mark (visit 1, the settings chain)
        t.wait_ticks(600)
    text, _ = _static(t, PROOF, "CleanRead")
    return int(_probe_fields(text).get("unforcedOwn") == "False"), text


def _claim_after_raid(t):
    """socialEnabled's behaviour: a raid exit's tags give the colony RM_Graffiti_EnemyClaim (GraffitiSocial.cs:198)."""
    n, line = _exit_tags(t)
    stage = _claim_stage(t)
    return int(stage is not None), "EnemyClaim stage %r after %s" % (stage, line)


def _said_after_raid(t):
    """socialMessagesEnabled's behaviour: the 'left their mark' letter a raid exit sends (GraffitiSocial.cs:795), counted by
    RM_GraffitiSocialProof.Said. Waits out RaidMessageDue's 5000-tick spacing (GraffitiSocial.cs:299) first."""
    t.wait_ticks(5100)
    before, _ = _static(t, SOCIAL_PROOF, "Said", "1")
    n, line = _exit_tags(t)
    after, _ = _static(t, SOCIAL_PROOF, "Said", "1")
    count = lambda s: int((s.split() + ["0", "0"])[1]) if s.startswith("SAID ") else 0
    return count(after) - count(before), "messages %d -> %d after %s" % (count(before), count(after), line)


# each switch's own behaviour, as (setting, measure); ordered so the raid letter's spacing is never spent before its own pair
SWITCHES = [("socialMessagesEnabled", _said_after_raid), ("paintingEnabled", _spree_marks), ("viewerReactionEnabled", _viewer_thought),
            ("raidExitTaggingEnabled", _exit_tags), ("autoCleanProtectionEnabled", _protected), ("socialEnabled", _claim_after_raid)]


# ------------------------------------------------- the social layer (scenes.json: sc_mockery, sc_answer_wall, sc_tribute_memorial, sc_fights,
# sc_visitors). Same hands as above (RM_GraffitiSocialProof.cs): Feud (:20), Befriend (:31), Lovers (:109), Kill (:168), Fight (:139, which also
# reads a's opinion of b), PlayLog (:119), Ledger (:269, whose "grudge <pawn> <answer> against <painter>" lines are each open answer and whose
# trace carries every read, answer, confrontation and visitor charge, GraffitiSocial.cs:452/:466/:930/:1013/:644).

TRIBUTE_DEF = "RM_Graffiti_Tribute"                  # ThingDefs_GraffitiSocial.xml:37, meaning Tribute
MEMORIAL_DEF = "RM_Graffiti_Memorial"                # ThingDefs_GraffitiSocial.xml:68, meaning Memorial
INSULT_DEF = "RM_Graffiti_FactionInsult"             # ThingDefs_GraffitiSocial.xml:99, meaning Insult
SPREE_BREAK = "RM_GraffitiPaintingSpreeBreak"        # the break mental_break_spree forces
CONFRONT_JOB = "RM_ConfrontPainter"                  # JobGiver_AnswerMark's confrontation (JobDrivers_AnswerMark.cs:51)
ENEMY_OPINION, FRIEND_OPINION, HATED_OPINION = -15, 20, -30   # RM_GraffitiKernel.cs:777
INSULT_GOODWILL, VISIT_LOSS_CAP = -12, 12            # RM_GraffitiKernel.GoodwillOf (:1263) and VisitLossCap (:1238)
PLAIN = "Industriousness:1"                          # a trait with no temperament row of its own that bears on answers (TemperamentDefs_Graffiti.xml)
HOT = "Brawler,Abrasive"                             # temper 1.5 x 1.5 (TemperamentDefs_Graffiti.xml:29-30); IsHot is temper x vanilla >= 1.5 (:922)
_TRACE_READ = re.compile(r"^\d+ (\S+) reads (\w+)@\((-?\d+), 0, (-?\d+)\) by (\S+) about (\S+) -> (\w+)")
_GRUDGE = re.compile(r"^grudge (\S+) (\w+) against ?(\S*)\s*$", re.M)


def _story(t, acc):
    """RM_GraffitiSocialProof.Ledger("trace"), appended to `acc` (the ring empties on each read). -> (new trace lines, {nick: ledger mood and
    opinion lines}, {nick: (answer, against)} of the grudges open now)."""
    text, _ = _static(t, SOCIAL_PROOF, "Ledger", "trace")
    new = [ln[4:].strip() for ln in text.splitlines() if ln.startswith("  . ")]
    acc.extend(new)
    per, cur = {}, None
    for ln in text.splitlines():
        if ln and not ln.startswith(" ") and " [" in ln:
            cur = ln.split(" ", 1)[0]
            per[cur] = []
        elif cur and (ln.startswith("  mood ") or ln.startswith("  opinion of ")):
            per[cur].append(ln)
        elif not ln.startswith("  "):
            cur = None
    return new, per, {m.group(1): (m.group(2), m.group(3)) for m in _GRUDGE.finditer(text)}


def _reads(acc, nick, cell=None):
    """[(def, (x, z), maker, about, reaction)] of `nick`'s first reads in the trace, at `cell` if given."""
    out = []
    for ln in acc:
        m = _TRACE_READ.match(ln)
        if m and m.group(1) == nick and (cell is None or (int(m.group(3)), int(m.group(4))) == tuple(cell)):
            out.append((m.group(2), (int(m.group(3)), int(m.group(4))), m.group(5), m.group(6), m.group(7)))
    return out


def _fed(t, *nicks):
    for nick in nicks:
        t.bridge_call("jawa/pawn_need", pawn=nick, action="need", need="Food", level=1.0)
        t.bridge_call("jawa/pawn_need", pawn=nick, action="need", need="Rest", level=1.0)


def _recruit(t, nick, traits=PLAIN, art=""):
    """A new colonist cast for the scene (RM_GraffitiSocialProof.Recruit), fed and rested; the traits are read back, never assumed."""
    got, have = _cast(t, "Recruit", "%s/%s/%s" % (nick, traits, art))
    want = [x for x in traits.split(",") if x]
    if t._guard() and sorted(have) != sorted(want):
        raise ExpectationFailed("SITE: %s cast with %s holds %s" % (nick, want, have))
    _fed(t, nick)
    return got


def _opinion(t, a, b):
    """a's opinion of b, as RM_GraffitiSocialProof.Fight reads it ('(opinion N)')."""
    text, _ = _static(t, SOCIAL_PROOF, "Fight", "%s/%s" % (a, b))
    m = re.search(r"\(opinion (-?\d+)\)", text)
    if t._guard() and not m:
        raise ExpectationFailed("RM_GraffitiSocialProof.Fight(%s/%s) gave no opinion: %r" % (a, b, text))
    return int(m.group(1)) if m else 0


def _hot(t, nick):
    hot = _temper(t, nick).get("hot")
    if t._guard() and hot != "True":
        raise ExpectationFailed("SITE: %s cast %s reads hot %r (GraffitiTemperament.IsHot): the confront band is closed to it" % (nick, HOT, hot))


def _mark_line(t, cell):
    text, _ = _static(t, SOCIAL_PROOF, "Marks")
    return next((ln for ln in text.splitlines() if ln.startswith("(%d, 0, %d) " % tuple(cell))), None)


def _stage_pick(t, acc, want, painter, traits, art, cells, tag, friend=None, budget=3000):
    """sc_answer_wall's staging: 'one answer is the pawn's pick (asserted: the answer chosen)'. A fresh subject per try, held drafted (a drafted
    pawn reads but never answers, JobDrivers_AnswerMark.cs:20) 3 cells off its own cell, mocked there by `painter`; its grudge is read off the
    ledger. The first subject whose pick is `want` is returned still drafted; every other one is vanished so it never acts.
    -> (nick, mark id, mark, [(nick, pick)] of the tries)."""
    tries = []
    for i, (cx, cz) in enumerate(cells):
        if not t._guard():
            break
        nick = "%s%d" % (tag, i)
        _recruit(t, nick, traits, art)
        _static(t, SOCIAL_PROOF, "Feud", "%s/%s" % (painter, nick))
        if friend:
            _static(t, SOCIAL_PROOF, "Befriend", "%s/%s" % (friend, nick))
        _hold_at(t, nick, cx, cz - 3, ticks=300)
        # the painter is let go only for the order and held after it: its own joy painting went over a staged mockery, and a grudge about
        # a mark that is gone is dropped (GraffitiSocial.GrudgeOf; visit 1 on ArchBig, 2026-12-06: fight_giver's free subject got nothing)
        t.bridge_call("jawa/set_draft", pawnId=painter, drafted=False)
        try:
            mid, m = _order_mark(t, painter, MOCKERY_DEF, nick, cx, cz)
        finally:
            t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
        pick, waited = None, 0
        while waited < budget and t._guard():
            t.wait_ticks(250)
            waited += 250
            _, _, gr = _story(t, acc)
            if nick in gr or _reads(acc, nick, (cx, cz)):
                pick = gr.get(nick)
                break
        tries.append((nick, pick[0] if pick else None))
        if pick and pick[0] == want and pick[1] == painter:
            return nick, mid, m, tries
        t.bridge_call("jawa/pawn_force_incapacitate", pawn=nick, action="vanish")
    if t._guard():
        raise ExpectationFailed("SITE: no subject picked %s against %s in %d tries (nick, pick): %s" % (want, painter, len(tries), tries))
    return None, None, None, tries


def _factions(t):
    """{name: row} of jawa/list_factions (defName, name, isPlayer, hostile, goodwill, hidden)."""
    r = t.bridge_call("jawa/list_factions") or {}
    return {f.get("name"): f for f in (r.get("factions") or []) if f.get("name")}


# ------------------------------- wall close-up, spree variety, art skill (scenes.json: sc_wall_closeup, sc_spree_variety, sc_art_skill)

ART_DEF = "RM_Graffiti_Stencil_Gear"   # Stencil, no minArtistic, designatorEligible, no faction or meme gate (Defs/ThingDefs_Graffiti.xml):
# CraftCeiling Legendary. Not the Crown: its requiresHostileToFactionDef Empire shuts the painter gate on a fresh quicktest world, so
# every order of it waited out its 6000 ticks (live pass 2 on Steve1, 2026-12-05: wall_closeup, art_skill, wall_loss, temperament).
_SIDE_LINE = re.compile(r" side (-?\d+) room ")


def _side_at(t, cell):
    """The recorded wallSide of the mark at `cell` off RM_GraffitiSocialProof.Marks (' side N room ', RM_GraffitiSocialProof.cs:186); None if no mark."""
    line = _mark_line(t, cell)
    m = _SIDE_LINE.search(line or "")
    return (int(m.group(1)) if m else None), line


def _trace_lines(t):
    """New lines of RM_GraffitiSocialProof.Ledger('trace') (the ring empties on each read, GraffitiSocial.cs:1067)."""
    acc = []
    _story(t, acc)
    return acc


def _spree_lanes(t):
    """sc_spree_wall's six lanes: walls, a painter each on a forced RM_GraffitiPaintingSpreeBreak, 3000 ticks, painters vanished.
    -> (lanes, [marks per lane], [spree started per painter]). The same staging as spree_wall, without its components."""
    lanes, painters, started = _lanes(t), [], []
    _prep_site(t, 70)
    for ln in lanes:
        _wall_run(t, ln["x0"], ln["wall_z"], LANE_LEN)
    t.bridge_call("jawa/map_commit")
    for ln in lanes:
        r = t.bridge_call("jawa/spawn_pawn", kindDef="Colonist", x=ln["x0"] + LANE_LEN // 2, z=ln["wall_z"] + 2, faction="player", count=1)
        pid = (((r or {}).get("pawns") or [{}])[0]).get("id")
        painters.append(pid)
        if pid and t._guard():
            # the fixed cast, as spree_wall: a random backstory, trait or age can disable Art (offline stage check rule cast_random)
            try:
                scene_cast.fix(lambda tool, **a: t.bridge_call(tool, **a), pid)
            except scene_cast.CastFault as exc:
                raise ExpectationFailed("SITE: painter %s did not take the fixed cast: %s" % (pid, exc))
    _no_cleaning(t)
    for pid in painters:
        if pid:
            _settle_painter(t, pid)
            r = t.bridge_call("jawa/pawn_force_mental_break", pawn=pid, breakDef=SPREE_BREAK)
            started.append(bool((r or {}).get("started")))
    with _own_spree(painters):
        t.wait_ticks(3000)
    for ln in lanes:
        _remove_pawns_in(t.bridge_call, ln["rect"])
    per = [_marks_in(t, ln["rect"]) for ln in lanes] if t._guard() else []
    return lanes, per, started


def _room(t, x0, z0, w=9, h=7):
    """A closed, roofed w x h room (walls on its edge, a door mid-south). -> (interior centre, front-face cell under the north wall)."""
    _walls(t, _box(x0, z0, x0 + w - 1, z0 + h - 1), door=(x0 + w // 2, z0))
    t.bridge_call("jawa/set_roof_batch", ops="%d,%d,%d,%d" % (x0, z0, w, h), roofDef="RoofConstructed")
    return (x0 + w // 2, z0 + h // 2), (x0 + w // 2, z0 + h - 2)


def _room_beauty(t, cell):
    """Room Beauty at `cell` (jawa/room_get rooms[0].stats.Beauty, JawaBenchStatTools.cs:215); an outdoor or unread room fails."""
    r = t.bridge_call("jawa/room_get", x=cell[0], z=cell[1]) or {}
    if not t._guard():
        return 0.0
    rooms = r.get("rooms") or []
    val = ((rooms[0].get("stats") or {}).get("Beauty")) if rooms else None
    if not isinstance(val, (int, float)):
        raise ExpectationFailed("jawa/room_get at %s gave no indoor room Beauty: %s" % (cell, str(r)[:300]))
    return float(val)


def _held(t, nick, defs):
    return [x for x in _graffiti_thoughts(t, nick) if x.get("def") in defs] if t._guard() else []


# ------------------------------------- wall loss, lived-in soak, walk (scenes.json: sc_wall_loss, sc_lived_in_soak, sc_walk)

LIVED_IN_SAVE = "RM_GraffitiLivedIn"         # the soak's mid-way keeper, which sc_walk loads (a scene save, never a canonical world save)
SOAK_START_SAVE = "RM_GraffitiSoakStart"      # the soak's restore point, saved before its first tick
WALK_RUNTIME_SAVES = ("RM_GraffitiWalkReload", "RM_GraffitiWalkOrders", "RM_GraffitiWalkStripped")   # deleted at the walk's end
TALLY_DEF = "RM_Graffiti_TallyMarks"
DAY, WEEK = 60000, 7 * 60000
SOAK_WEEKS, SOAK_SAMPLE, SOAK_FORCE_EVERY, SOAK_CONTROL_DAYS = 3, 15000, 2500, 3   # a sample each 6 in-game hours; forced paint hourly
SOAK_MOOD_BAND = 3.0          # tree.json stories_not_tax oracle: "summed mark thoughts per colonist ... about plus or minus 3 on average"
# "few per week" (tree.json stories_not_tax) has no number of his. The agent's reading, 2026-11-15: two a day at most. Its red is "a message
# every few hours" (6+ a day); the lived-in walk of RIMMANDRAKE_WALK_GRAFFITI_LIVED_IN_WALL_WEEKS_NOT_MINUTES measured 1.0-1.4 a day.
SOAK_FEW_MESSAGES = 14
COLONY_W, COLONY_H = 44, 30                   # RM_GraffitiStage.W, H (RM_GraffitiStage.cs:16); origin is the map centre less half (:72)


def _humans(t):
    """List rows of the player's living, spawned humans (jawa/list_pawns id, name = the nick the probes print)."""
    r = t.bridge_call("jawa/list_pawns", limit=500) or {}
    return [p for p in r.get("pawns") or [] if p.get("isPlayer") and p.get("def") == "Human" and p.get("id")
            and not p.get("dead") and p.get("spawned", True)]


def _walls_at(t, cells):
    """The cells among `cells` where a Wall stands now (jawa/list_things defName=Wall); an unreadable read fails, never reads as gone."""
    xs, zs = [c[0] for c in cells], [c[1] for c in cells]
    r = t.bridge_call("jawa/list_things", defName="Wall", limit=500,
                      rect="%d,%d,%d,%d" % (min(xs), min(zs), max(xs) - min(xs) + 1, max(zs) - min(zs) + 1))
    if not t._guard():
        return set(cells)
    if not (r or {}).get("success", True) or (r or {}).get("isCompleteList") is False:
        raise ExpectationFailed("jawa/list_things Wall unreadable or truncated: %r" % (r,))
    have = {((x.get("position") or {}).get("x", x.get("x")), (x.get("position") or {}).get("z", x.get("z"))) for x in (r or {}).get("things") or []}
    return {c for c in cells if c in have}


def _load(t, name):
    """Load the save `name` (rimworld/load_game_ready, as _reload); a map that does not come back fails the component."""
    import time
    if not t._guard():
        return
    t.bridge_call("rimworld/load_game_ready", saveName=name)
    for _ in range(60):
        mi = t.bridge_call("jawa/map_info")
        if isinstance(mi, dict) and mi.get("success") is not False and mi.get("sizeX"):   # jawa/map_info answers sizeX/sizeZ; it has no "size" key
            return
        time.sleep(1.0)
    raise ExpectationFailed("save %r did not load to a map within 60 s" % name)


def _said(t):
    """GraffitiSocial.messagesSent, every message the walls sent since the game started (RM_GraffitiSocialProof.Said, GraffitiSocial.cs:593)."""
    text, _ = _static(t, SOCIAL_PROOF, "Said", "1")
    if t._guard() and not text.startswith("SAID "):
        raise ExpectationFailed("RM_GraffitiSocialProof.Said answered %r" % text)
    return int((text.split() + ["0", "0"])[1]) if text.startswith("SAID ") else 0


def _mood_sum(t):
    """(mean over the colonists of each one's summed RM_Graffiti_ mood offsets, {nick: sum}) now (jawa/pawn_thoughts per colonist)."""
    sums = {}
    for p in _humans(t):
        sums[p.get("name") or p["id"]] = round(sum(float(x.get("moodOffset") or 0) for x in _graffiti_thoughts(t, p["id"])), 2)
    return (sum(sums.values()) / len(sums) if sums else 0.0), sums


@contextlib.contextmanager
def _graffiti_minds(ids):
    """clockgate.expected_disturbance for the mod's OWN mental states on these colonists (a spree, a compulsive clean): a soak of an ordinary
    colony meets them by design. Anything else (another break, a death, a raid, a modal) still stops the clock and the row reads it."""
    import clockgate
    nums = set(n for n in (clockgate._thing_number(p) for p in ids if p) if n is not None)

    def pred(tr):
        return (isinstance(tr, dict) and tr.get("kind") == "mental" and clockgate._thing_number(tr.get("subjectId")) in nums
                and str(tr.get("detail") or "").endswith((SPREE_STATE, CLEAN_STATE)))
    with clockgate.expected_disturbance("the colony's own Graffiti mental states", pred):
        yield


def _soak(t, ticks, force_every=None, keep_at=None):
    """Run `ticks` (suite.wait_ticks' verified chunks are the top speed: no game-speed call), a mood sample each SOAK_SAMPLE ticks and the message count each week; with `force_every`, one colonist is
    put on the forced spree (RM_GraffitiStage.Spree "1") that often; at `keep_at` ticks the game is saved as LIVED_IN_SAVE.
    -> ([(tick offset, mean mood sum, {nick: sum})], [messages per week (or part week)], spree calls started)"""
    samples, weeks, forced = [], [], 0
    ids = [p["id"] for p in _humans(t)]
    said0 = _said(t)
    step = force_every or SOAK_SAMPLE
    done, kept = 0, keep_at is None
    with _graffiti_minds(ids):
        while done < ticks and t._guard():
            if force_every:
                text, _ = _static(t, STAGE, "Spree", "1")
                forced += 1 if text.startswith("SPREE started 1") else 0
            t.wait_ticks(step)
            done += step
            if done % SOAK_SAMPLE == 0 or done >= ticks:
                mean, sums = _mood_sum(t)
                samples.append((done, round(mean, 2), sums))
            if done % WEEK == 0 or done >= ticks:
                said = _said(t)
                weeks.append(said - said0)
                said0 = said
            if not kept and done >= keep_at:
                t.bridge_call("rimworld/save_game", saveName=LIVED_IN_SAVE)
                kept = True
    return samples, weeks, forced


def _mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def _colony_rects(t):
    """RM_GraffitiStage.Colony's corridor and its two steel wall rows (RM_GraffitiStage.cs:72,82,86), from the map size it centres on.
    -> (corridor 'x,z,w,h', [corridor floor cells under the north steel wall (row 16), whose south face is the front face a mark needs])
    Row 13 lies above the south steel wall (row 12): that wall shows the corridor only its hidden back face, and the brush rightly refuses
    it (JobDriver_PaintGraffiti.ChooseMark: "found no wall to paint ... (side 2, no face in view)", visit 1 share run on ArchSmall).
    The north wall's doors (x 14, 31) and their neighbours are skipped, so each cell has a whole face run beside it."""
    mi = t.bridge_call("jawa/map_info") or {}
    ox, oz = int(mi.get("sizeX") or 250) // 2 - COLONY_W // 2, int(mi.get("sizeZ") or 250) // 2 - COLONY_H // 2
    return "%d,%d,36,3" % (ox + 4, oz + 13), [(ox + dx, oz + 15) for dx in (6, 10, 18, 22, 26, 34)]


def _visit(t, trader, acc):
    """A trader caravan of `trader` arrives (jawa/storyteller_fire TraderCaravanArrival, as scene_visitors) and walks the corridor ten
    times. -> (its charge lines off the trace, its goodwill change over the visit)."""
    names = (trader["name"], trader.get("defName"))
    t.expect("pawn", lambda p: p.get("faction") in names)
    g0 = (_factions(t).get(trader["name"]) or {}).get("goodwill")
    r = t.bridge_call("jawa/storyteller_fire", incidentDef="TraderCaravanArrival", faction=trader.get("defName"), dryRun=False) or {}
    if t._guard() and not r.get("fired"):
        raise ExpectationFailed("SITE: TraderCaravanArrival for %s did not fire: %s" % (trader.get("defName"), str(r)[:300]))
    caravan, waited = [], 0
    while waited < 6000 and t._guard() and not caravan:
        t.wait_ticks(500)
        waited += 500
        rr = t.bridge_call("jawa/list_pawns", limit=500) or {}
        caravan = [p["id"] for p in rr.get("pawns") or [] if p.get("faction") in names and not p.get("dead") and p.get("id")]
    if t._guard() and not caravan:
        raise ExpectationFailed("SITE: no pawn of %s on the map %d ticks after the caravan fired" % (trader["name"], waited))
    rect, _cells = _colony_rects(t)
    cx, cz, cw, _ch = (int(v) for v in rect.split(","))
    for leg in range(10):
        if not t._guard():
            break
        t.bridge_call("jawa/order_pawn", pawnId=",".join(caravan), x=cx + (cw - 2 if leg % 2 else 1), z=cz + 1, waitTicks=0)
        t.wait_ticks(1500)
        _story(t, acc)
    charged = [l for l in acc if (" of %s reads " % trader["name"]) in l and re.search(_CHARGE_LINE, l) and "none of theirs" not in l]
    g1 = (_factions(t).get(trader["name"]) or {}).get("goodwill")
    return charged, (g1 - g0 if g0 is not None and g1 is not None else None)


# A visitor's charge line (GraffitiSocial.VisitorReads): ": goodwill <charged>", and since visit 1 (2026-12-06) " (moved <applied>)": the game
# scales a charge before it lands (Faction.CalculateAdjustedGoodwillChange; -12 landed as -14 and -15 on two traders).
_CHARGE_LINE = r": goodwill -?\d+(?: \(moved -?\d+\))?$"


def _charge_of(line):
    """The wall's charge on a visitor's charge line."""
    return int(re.search(r": goodwill (-?\d+)", line).group(1))


def _moved_of(line):
    """What the faction's goodwill moved on a charge line: its '(moved N)', or the charge itself on a line from before visit 1."""
    m = re.search(r"\(moved (-?\d+)\)$", line)
    return int(m.group(1)) if m else _charge_of(line)


def _order_run(t, trader, first):
    """One order of the walk: 'raid' then the trader's visit, or 'trader' then the raid (RM_GraffitiProof A2 RaidStart/RaidExit).
    -> (charge lines of the visit, goodwill change, the raid's exit line)"""
    acc = []
    _story(t, acc)
    del acc[:]                                       # the ring emptied: only this order's lines below
    raid = ""
    if first == "raid":
        _n, raid = _exit_tags(t)
    charged, delta = _visit(t, trader, acc)
    if first == "trader":
        _n, raid = _exit_tags(t)
    return charged, delta, raid


V1_VERDICT = {0: "PASS", 1: "FAIL", 2: "UNMEASURED"}


def v1_clause(t, clause):
    """Run one clause of graffiti_v1_live_proof.py (A3 to A7: the probe answers of RM_GraffitiProof) through this
    session's bridge: its exit 0 is the row's pass, 1 a failure of the mod, 2 UNMEASURED (no answer, REFUSED, no line)."""
    import graffiti_v1_live_proof as P

    class _Bridge(object):
        """The clause's clock steps are this session's clock (t.wait_ticks): on the quiet range a bare
        rimworld/step_game_ticks is refused while the scene session runs jawa/run_until, so the clock never moved and A6
        and A7 read their orders undone (rehearsal r1, ArchBig 2026-12-16: 'pending 3 (want 0)'). Off the range wait_ticks
        steps the same call, read against the real clock."""
        def call(self, name, args):
            if name == "rimworld/step_game_ticks":
                return t.wait_ticks(int((args or {}).get("ticks") or 0))
            return t.bridge_call(name, **(args or {}))

    code, why = P.run(clause, _Bridge(), None)
    if code == 2:
        raise ExpectationFailed("UNMEASURED: %s %s" % (clause, why))
    if code != 0:
        raise ExpectationFailed("%s: %s" % (clause, why))
    t._current.detail = "%s %s: %s" % (clause, V1_VERDICT[code], why)


SCENE_MODULES = ("dn_spree_corridor", "dn_gallery_and_devout", "dn_social_wall", "dn_after_the_raid", "dn_reload_settings")


def _gather_scenes():
    """Gather each scene module's chains into this suite. A scene module imports its harness parts from `validation`;
    when this file was loaded under another name (the modcheck runner's `modcheck_validation_Graffiti`), it is put in
    sys.modules as `validation` first, so the scene modules read the same objects."""
    import importlib.util
    import sys
    import types
    me = sys.modules.get(__name__)
    if me is None or me.__dict__ is not globals():
        me = types.ModuleType("validation")
        me.__dict__.update(globals())
    held = sys.modules.get("validation")
    if held is None or os.path.abspath(getattr(held, "__file__", "") or "") != os.path.abspath(__file__):
        sys.modules["validation"] = me
    for name in SCENE_MODULES:
        key = "graffiti_scene_" + name
        m = sys.modules.get(key)
        if m is None:
            spec = importlib.util.spec_from_file_location(key, os.path.join(_HERE, "scenes", name + ".py"))
            m = importlib.util.module_from_spec(spec)
            sys.modules[key] = m
            spec.loader.exec_module(m)
        for cname, fn in m.suite.chains:
            suite.chains.append((cname, fn))
        suite.offline_chains |= m.suite.offline_chains
        suite.chain_caps.update(m.suite.chain_caps)
        suite.chain_inputs.update(m.suite.chain_inputs)


_gather_scenes()
