"""Ignition scene sc_breathing, bar breathing: real harmful smoke and harmful gas show eye and breathing distress and warn
before the player can no longer retreat; a player retreat order reaches breathable air and symptoms ease; sustained exposure
reaches collapse and death in both a smoke arm and a gas arm after a recorded warning; a mask improves the breathing window
while eye-only goggles change the eyes without the mask's breath benefit; a lungless pawn takes no dose; native BlindSmoke
adds no lung harm and an overlap does not double-charge; an uncommanded worker leaves the plume while a clear-air worker
keeps working; a new episode can warn after true recovery.

Staged: true calm (RM_IgnitionFixture_WindScript_Calm). Six open-air lanes walled with granite rock (inside x 1..29,
z0+1..z0+5, pitch 6), each with a breathable refuge at x 28. The rock is staged unowned (faction "none"): a player-owned
wall is a roof holder, vanilla marks the room it closes for roofing and free colonists roof it (live pass 3: lane 0 became one
sealed room near +2820 and its refuge read harm 8.6); the stage also takes the station out of the BuildRoof and NoRoof areas.
A lane that is roofed all the same reads INVALID through the staged rows below, not FAIL. L0 smoke: RM_IgnitionFixture_SmokeField (7 x 5) centred (8,3). L1 harmful gas:
RM_IgnitionFixture_GasHold_ToxGas at (8,9), gu on it. L2 weather smoke: RM_IgnitionFixture_WeatherBank at (8,15). L3 native
BlindSmoke only: RM_IgnitionFixture_GasHold_BlindSmoke under bu (20,20). L4 overlap: a SmokeField centred (8,27) and a GasHold
BlindSmoke under ou (6,26). L5 clear air. Colonists start 8 cells east of their exposure cell (clean), the mask wearer and the
goggles wearer put on a placed Apparel_VacsuitHelmet (the sealed mask the shipped game keeps: the SHIP Cherry Picker
list cuts Apparel_GasMask and Apparel_ClothMask, and Cherry Picker skips their Wear) / RM_SmokeGoggles (Wear), then
every compared pawn walks the same 8 cells in (Goto) and is held there (Wait); the two SmokeFields and the WeatherBank are
placed only after the holds (see DEFERRED): u unprotected (also the smoke lethality arm), m mask, g goggles, r the retreat arm, gu gas
(the gas lethality arm), wu weather, bu BlindSmoke, ou overlap, cu clear. A Mech_Militor l is placed in the field. Workers
w (field edge) and cw (clear lane, same cell) are never commanded. r's retreat order is issued the poll after its warning
(polled every 150 ticks); after it reads recovered (episodeOpen false) r's and w's collapse and w's avoidance are read, with
lane 0's refuge air, and r is walked back in and must warn again. Rows:
  staged_*             gear coverage; baseline lung and eye clean; the lungless flag; refuges clean (at +1500 and lane 0's
                       still clean when r's recovery is read); BlindSmoke present
                       in L3 and L4; the field stands at u and ou; the clear lane clean; r was warned and ordered out
  *_distress           smoke (dose, eye, stage), gas (dose, stage), weather smoke (dose) at +1500 in
  *_warns, warn_before_collapse_*   a warning letter for smoke and for gas; the lethal arms warned before collapse
  *_lethal             the map's breathing deaths by smoke and by gas reach 1
  retreat_*            r's dose falls and its stage eases in the refuge; r has not collapsed when it reads recovered
  new_episode_warns    after true recovery r warns again on re-entry (a later warning tick)
  mask_window / goggles_eyes / goggles_not_mask / lungless_no_dose / blind_no_lung / overlap_no_double
  worker_avoids / clear_worker_keeps / clean_air_clean
Left out (unlaid): the reload clause -- a continued warned episode survives save and reload without a second warning (the
scene library's reload act is forbidden to scenes; it needs a harness reload step); the health-tab look (the judge's).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_breathing.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_breathing.py --plant breathingAndEyesEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "breathing", "sc_breathing", "breathingAndEyesEnabled"
STATION = dict(size=(31, 37), margin=4)
VANILLA_VERIFIED = {"Granite", "Wall", "BlocksGranite", "Colonist", "Mech_Militor", "Apparel_VacsuitHelmet"}
REFUGE_X = 28
# pawn -> exposure cell (walkers start 8 cells east of it)
WALK = {"u": (6, 2), "m": (7, 2), "g": (8, 2), "r": (6, 4), "gu": (8, 9), "wu": (8, 14), "bu": (20, 20), "ou": (6, 26),
        "cu": (21, 32)}
# gu stands on its ToxGas hold, as bu and ou stand on theirs: one cell off it, gu read dose 0.025 and stage 0 at the
# comparison (live pass 1, 2026-12-03; repair 2026-12-03)
# A refuge is breathable when its head-height harm is under RM_BreathingRule.AvoidHarm (0.05): the air a pawn's own AI does
# not leave, where the lungs clear (live pass 1: refuge0 read 0.032, a thin haze down the calm lane; the row read == 0)
AVOID_HARM = 0.05
IGNITION_VISIBLE = 0.013   # IgnitionMath.VisibleThreshold: the least head smoke that a pawn breathes as smoke
# bu stands 12+ cells from the weather bank and the overlap field (b5: at (8,20) their loose puffs gave it a lung dose
# that BlindSmoke does not give; repair 2026-12-03). The clear lane's pawn stands 10+ cells from the overlap field:
# open-air puffs pass over lane walls (plan.md: loose puffs pass overhead), and at x 6 it read 0.05 (repair 2026-12-03).
HELD = ("u", "m", "g", "r", "gu", "wu", "bu", "ou", "cu")   # r is held until its warning: an idle r left the
                                                              # smoke on its own at stage 1 and never warned (b4)
MID = {0: 3, 1: 9, 2: 15}
# the lethality arms are read every 600 ticks: a pawn's comp reads "gone: dead" after its death, so the last read before
# it must already hold its warning and collapse ticks (repair 2026-12-03: at 2500 both arms died between reads)
# repair 2026-12-03, b8 (open granite lanes, 236a5708): r's dose was 0.135 at the 6000 limit and climbs about 0.0013 a
# second (the warning dose 0.20 near +9200); a lethality arm went from stage 3 (gu 0.80) to death inside one 600-tick
# step, so its collapse tick was never read: the arms are now read every 60 ticks
POLL, WARN_LIMIT, RECOVER_LIMIT, LETHAL_STEP, LETHAL_LIMIT = 150, 20000, 30000, 60, 60000
WALK_IN_TICKS = 300
# A held pawn is held the poll it arrives (repair 2026-12-04, live pass 3 dn_calm_air: u's walk-in Goto ended at 743 and
# its idle GotoWander began on the same tick; the Wait came at the fixed +300, about 190 ticks later, so u, m and g were
# held off their cells -- u's eye read m's exactly and u's cell read 0.0199 while u's dose stayed 0). A colonist crosses
# a cell in about 13 ticks (MoveSpeed 4.6 cells/s at 60 ticks/s), so a 10-tick poll sees it on its cell before it leaves.
# The 8-cell walk-in took 113 ticks live (pass 3, u), so WALK_IN_TICKS (2.7 times that) stays the walk-in limit; the
# 22-cell walks to and from lane 0's refuge get REFUGE_WALK_TICKS (22 x 13 = 286 ticks, about 3 times that).
HOLD_STEP, REFUGE_WALK_TICKS = 10, 900
TC = 1500   # the matched comparison: ticks after the walk-in order
# The smoke sources of the held lanes are placed after the holds (repair 2026-12-03, live pass 2 dn_calm_air): staged at
# the start, the walkers arrived in harm, read stage 1 between the end of the walk-in Goto and the Wait 300 ticks later, and
# the mod's own avoidance (a correct uncommanded move) jogged u, m, r, wu and ou off their cells (traces: avoid Gotos at
# 720-840); the Wait then held them in clean air, so the +1500 reads were u.dose 0, m.dose 0, ou.dose 0. A player-forced
# Wait refuses that avoidance (RM_BreathingRule.ShouldAvoid), so the pawns walk in through clean air and the harm comes to
# them. The ToxGas hold stays staged: gu stands on its cell.
DEFERRED = {"field": dict(thing="RM_IgnitionFixture_SmokeField", at=(8, 3)),
            "wbank": dict(thing="RM_IgnitionFixture_WeatherBank", at=(8, 15)),
            "field_o": dict(thing="RM_IgnitionFixture_SmokeField", at=(8, 27))}
RETREAT_SAMPLE_TICKS = 1200


def _stage():
    th = {"calm": dict(thing="RM_IgnitionFixture_WindScript_Calm", at=(29, 36)),
          "tox": dict(thing="RM_IgnitionFixture_GasHold_ToxGas", at=(8, 9)),
          # the BlindSmoke holds stand under bu and ou: native BlindSmoke stays on the hold's own cell (b4 probe: 0.95 on
          # the hold, 0 one cell east at bu; repair 2026-12-03)
          "blind": dict(thing="RM_IgnitionFixture_GasHold_BlindSmoke", at=WALK["bu"]),
          "blind_o": dict(thing="RM_IgnitionFixture_GasHold_BlindSmoke", at=WALK["ou"])}
    for x in range(0, 31):
        for z in range(0, 37):
            # the lanes are walled with granite rock, staged unowned: a player-owned wall is a roof holder (JawaBench
            # build_batch sets the faction it is given), vanilla can mark a lane for roofing, and a roofed lane holds one
            # sealed smoke store from the field to the refuge (b3: refuge0 read the field's 0.99; live pass 3: 8.6).
            # An open east end (b4-b6) let the uncommanded workers wander into the lanes.
            if x in (0, 30) or z % 6 == 0:
                th["w_%d_%d" % (x, z)] = dict(thing="Granite", at=(x, z), faction="none")
    cast = {p: dict(kind="Colonist", at=(c[0] + 8, c[1]), faction="player") for p, c in WALK.items()}
    cast["l"] = dict(kind="Mech_Militor", at=(9, 2), faction="player")
    cast["w"] = dict(kind="Colonist", at=(11, 5), faction="player")
    cast["cw"] = dict(kind="Colonist", at=(21, 35), faction="player")   # clear air, away from the overlap field
    return th, cast


ANCHORS = ["w_0_0", "w_30_0", "w_0_36", "w_30_36"]


def contract():
    return K.standard_contract("smoke and gas harm, warn, kill when held and ease in clean air", ANCHORS, ticks=60)


def _b(field):
    return S.comp(S.BREATH, field)


def _lethal(rd):
    """Keep the lethality arms' last readable warning and collapse ticks (a dead pawn's comp reads "gone": repair
    2026-12-03, gu died during r's retreat and its ticks were never read). -> {pawn: collapsed or gone}."""
    out = {}
    for p in ("u", "gu"):
        done = False
        for f in ("warnedTick", "collapseTick"):
            got = rd.read("tmp.%s.%s" % (p, f), p, _b(f))
            if got["state"] == "ok":
                rd.put("%s.%s" % (p, f), got)
                if f == "warnedTick":
                    # the first warning stands: a recovery resets warnedTick and a later warning overwrites it (visit 1,
                    # 2026-12-04: gu warned at 2220, collapsed at 7440, warned again at 9900)
                    first = rd.r.get("%s.firstWarnedTick" % p)
                    if first is None or (first.get("v") is not None and first["v"] < 0 <= got["v"]):
                        rd.put("%s.firstWarnedTick" % p, got)
                if f == "collapseTick" and got["v"] >= 0:
                    done = True
            elif "gone" in str(got.get("detail", "")):
                done = True
        out[p] = done
    # the gas arm's distress is read the first poll gu shows a symptom stage (repair 2026-12-04, live pass 3: held on its
    # ToxGas hold gu warned at 10260, a dose rate near 0.0013/s, so at the comparison +1200 its dose 0.010 to 0.026 was
    # under the 0.05 of stage 1 for a correct mod; pass 2 read 0.025 and stage 0). Until then the latest read stands.
    st = rd.r.get("gu.distress.stage") or {}
    if not (st.get("state") == "ok" and st.get("v") is not None and st["v"] >= 1):
        d, st = rd.read("tmp.gu.distress.dose", "gu", _b("dose")), rd.read("tmp.gu.distress.stage", "gu", _b("lastStage"))
        if d["state"] == st["state"] == "ok":
            rd.put("gu.distress.dose", d)
            rd.put("gu.distress.stage", st)
    return out


def _hold(s, rd, cells, limit):
    """Walk each pawn to its station cell and hold it there (Wait) on the poll it stands on that cell; a pawn off its
    cell whose Goto has ended (an idle wander took it on) is sent again. A pawn not there by `limit` ticks is held where
    it stands (the staged rows then read it off its cell). -> ticks played."""
    for p, c in cells.items():
        s.act.job(p, "Goto", cell=rd.at(c))
    left, played = dict(cells), 0
    while left and played < limit:
        K.play(s, HOLD_STEP)
        played += HOLD_STEP
        if played % LETHAL_STEP == 0:
            _lethal(rd)
        for p in sorted(left):
            got = rd.pos("diag.hold.%s" % p, p)
            if got.get("state") == K.OK and tuple(got["v"]) == tuple(left[p]):
                s.act.job(p, "Wait", cell=rd.at(left.pop(p)))
            elif rd.read("diag.hold.%s.job" % p, p, "jobs.curJob.def.defName").get("v") != "Goto":
                s.act.job(p, "Goto", cell=rd.at(left[p]))
    for p, c in sorted(left.items()):
        s.act.job(p, "Wait", cell=rd.at(c))
    return played


def _until(s, rd, key, alias, path, pred, step, limit):
    """Play `step` ticks at a time until the read satisfies pred or `limit` ticks pass; the last ok read is the reading.
    Each step also keeps the lethality arms' ticks (_lethal). A pawn that reads "gone" ends the wait (repair 2026-12-04,
    live pass 3: r died at 9060 and the wait ran on to its 30000 limit, so lane 0's refuge was read near 37000)."""
    last, waited = None, 0
    while waited < limit:
        K.play(s, step)
        waited += step
        _lethal(rd)
        got = rd.read(key, alias, path)
        if got["state"] == "ok":
            last = got
            if pred(got["v"]):
                break
        elif "gone" in str(got.get("detail", "")):
            break
    if last is not None:
        rd.put(key, last)
    return last


def _compare(s, rd):
    for p in ("u", "m", "g", "gu", "wu", "bu", "ou", "cu"):
        rd.read(p + ".dose", p, _b("dose"))
        rd.read(p + ".eye", p, _b("eyeIrritant"))
        rd.read(p + ".stage", p, _b("lastStage"))
        rd.pos(p + ".at", p)   # staged_held / staged_gas: the pawn stands on its exposure cell (repair 2026-12-04)
    rd.map_field("gu.cell_hazard", "hazardHead", WALK["gu"])
    rd.read("l.dose", "l", _b("dose"))
    rd.read("cu.warned", "cu", _b("warnedTick"))
    rd.map_field("diag.wu.cell_smoke", "smokeHead", WALK["wu"])   # staged_weather_held reads it (b8 and visit 3: wu's dose read 0)
    rd.map_field("diag.wu.cell_hazard", "hazardHead", WALK["wu"])
    rd.map_field("diag.wu.bank_smoke", "smokeHead", (8, 15))
    for k, c in (("u", WALK["u"]), ("ou", WALK["ou"]), ("cu", WALK["cu"])):
        rd.map_field(k + ".cell_smoke", "smokeHead", c)
    rd.map_field("cu.cell_hazard", "hazardHead", WALK["cu"])
    rd.map_field("bu.cell_blind", "gasBlindSmoke", WALK["bu"])
    rd.map_field("ou.cell_blind", "gasBlindSmoke", WALK["ou"])
    for lane, mz in MID.items():
        rd.map_field("refuge%d.hazard" % lane, "hazardHead", (REFUGE_X, mz))
    rd.shot("shot.compare", (0, 0, 31, 37), "breathing_compare")
    for p in ("m", "g", "bu", "ou", "cu"):   # the compared pawns that are no lethality arm leave
        s.act.job(p, "Goto", cell=rd.at((REFUGE_X, WALK[p][1])))


def stage_trial(s, rd):
    th, cast = _stage()
    K.stage(s, rd, station=STATION, things=th, cast=cast)


def read_trial(s, rd):
    K.play(s, 30)
    for p in ("u", "m", "g", "cu"):
        rd.read(p + ".base_dose", p, _b("dose"))
        rd.read(p + ".base_eye", p, _b("eyeIrritant"))
    s.act.place("Apparel_VacsuitHelmet", at=rd.at((WALK["m"][0] + 8, WALK["m"][1])), bind="mask")
    s.act.place("RM_SmokeGoggles", at=rd.at((WALK["g"][0] + 8, WALK["g"][1])), bind="goggles")
    s.act.job("m", "Wear", target="mask")
    s.act.job("g", "Wear", target="goggles")
    # the helmet's EquipDelay 4 s is 240 ticks, plus the delay of a worn headwrap that it replaces; 600 leaves twice that
    K.play(s, 600)
    # diagnostic, no row: whether the mask was put on (b4: m.bp read 0 at +300 while the goggles were on)
    rd.read("diag.m_job", "m", "jobs.curJob.def.defName")
    rd.pos("diag.mask_at", "mask")
    rd.read("diag.m_toxres", "m", "apparel.WornApparelCount")
    for p in ("u", "m", "g"):
        rd.read(p + ".bp", p, _b("breathProtection"))
        rd.read(p + ".ep", p, _b("eyeProtection"))
    rd.read("l.lungless", "l", _b("lungless"))
    played = _hold(s, rd, {p: WALK[p] for p in HELD}, WALK_IN_TICKS)
    if played < WALK_IN_TICKS:   # the sources still go down at +300, the clock of the earlier passes' readings
        K.play(s, WALK_IN_TICKS - played)
    for spec in DEFERRED.values():
        s.act.place(spec["thing"], at=rd.at(spec["at"]))
    # The comparison is fixed to the walk-in clock. Retreat starts at the first warning poll.
    elapsed = WALK_IN_TICKS
    warn_deadline = elapsed + WARN_LIMIT
    w1 = None
    while elapsed < warn_deadline:
        step = min(POLL, warn_deadline - elapsed)
        if elapsed < TC:
            step = min(step, TC - elapsed)
        K.play(s, step)
        elapsed += step
        _lethal(rd)
        if elapsed == TC:
            _compare(s, rd)
        got = rd.read("r.warned1", "r", _b("warnedTick"))
        if got["state"] == K.OK:
            w1 = got
            if got["v"] is not None and got["v"] >= 0:
                break
    if w1 is not None:
        rd.put("r.warned1", w1)
    rd.put("r.ordered", K.ok(w1 is not None and w1["v"] is not None and w1["v"] >= 0))
    refuge = (REFUGE_X, WALK["r"][1])
    s.act.job("r", "Goto", cell=rd.at(refuge))
    rd.read("r.order.dose", "r", _b("dose"))
    rd.read("r.order.stage", "r", _b("lastStage"))
    # An early warning can put the comparison inside the retreat interval.
    retreat_sample = elapsed + RETREAT_SAMPLE_TICKS
    if elapsed < TC:
        K.play(s, TC - elapsed)
        elapsed = TC
        _lethal(rd)
        _compare(s, rd)
    # r is held in the refuge the poll it arrives (repair 2026-12-04: an idle r is free to wander or work back into the
    # lane), and where it stands and the air there are read with its later dose (staged_retreat_held)
    elapsed += _hold(s, rd, {"r": refuge}, min(REFUGE_WALK_TICKS, retreat_sample - elapsed))
    if elapsed < retreat_sample:
        K.play(s, retreat_sample - elapsed)
        _lethal(rd)
    rd.read("r.later.dose", "r", _b("dose"))
    rd.read("r.later.stage", "r", _b("lastStage"))
    rd.pos("r.later.at", "r")
    rd.map_field("r.later.air", "hazardHead", refuge)
    # true recovery, then a new episode
    _until(s, rd, "r.recovered_open", "r", _b("episodeOpen"), lambda v: v is False, 600, RECOVER_LIMIT)
    # r's retreat and w's avoidance are read here, before r's re-entry and the lethality wait (repair 2026-12-03, live
    # pass 2: read at the end, both were "gone: dead" -- all of lane 0 filled to a lethal level near +7900 and killed
    # u, r, g and w on one tick). The refuge's air is read with them: a filled lane is no refuge, and the rows are then
    # staged out, not passed or failed.
    for p in ("r", "w"):
        rd.read(p + ".collapse", p, _b("collapseTick"))
    rd.read("w.avoid", "w", _b("lastAvoidTick"))
    rd.map_field("refuge0.held_hazard", "hazardHead", (REFUGE_X, MID[0]))
    # walk r back in and hold it the poll it arrives (b6: held only at +300, r waited wherever it stood then and never
    # warned again; repair 2026-12-03)
    _hold(s, rd, {"r": WALK["r"]}, REFUGE_WALK_TICKS)
    rd.pos("diag.r.back_at", "r")
    first = w1["v"] if w1 is not None else None
    _until(s, rd, "r.warned2", "r", _b("warnedTick"), lambda v: first is not None and v is not None and v > first, POLL,
           WARN_LIMIT)
    for f in ("dose", "lastStage", "episodeOpen"):   # diagnostic, no row: r at the end of its second exposure
        rd.read("diag.r2.%s" % f, "r", _b(f))
    rd.pos("diag.r2.at", "r")
    s.act.job("r", "Goto", cell=rd.at(refuge))
    # the lethality arms (u smoke, gu gas) stay held
    waited = 0
    while waited < LETHAL_LIMIT:
        K.play(s, LETHAL_STEP)
        waited += LETHAL_STEP
        arms = _lethal(rd)
        ds = rd.map_field("deaths.smoke", "breathDeathsSmoke")
        dg = rd.map_field("deaths.gas", "breathDeathsGas")
        # both deaths recorded AND both lethality arms collapsed (or died): the first smoke death may be another lane's
        # pawn (b4: wu died first and u had not yet collapsed)
        if ds["state"] == dg["state"] == "ok" and ds["v"] >= 1 and dg["v"] >= 1 and all(arms.values()):
            break
    for f in ("hazardHead", "smokeHead", "gasToxGas"):   # diagnostic, no row: the clear-air worker's air at the end
        rd.map_field("diag.cw.%s" % f, f, (21, 35))
    rd.read("cw.avoid", "cw", _b("lastAvoidTick"))
    for p in ("w", "r"):   # diagnostic, no row: the lethality wait can fill lane 0 (see r.collapse above)
        rd.read("diag.%s.end_collapse" % p, p, _b("collapseTick"))
    rd.read("l.end_dose", "l", _b("dose"))
    rd.pos("diag.r.end_at", "r")   # diagnostic, no row (b8: r collapsed at +16740 after its second retreat order)
    rd.read("diag.r.end_job", "r", "jobs.curJob.def.defName")
    rd.shot("shot.end", (0, 0, 31, 37), "breathing_end")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


SMOKE_COMPARED = ("u", "m", "g", "ou")   # the pawns of the matched smoke comparison


def _on(at, p, cell=None):
    """Whether a read station cell is pawn p's exposure cell (or the given cell)."""
    try:
        return tuple(int(v) for v in at) == tuple(cell if cell is not None else WALK[p])
    except (TypeError, ValueError):
        return False


def _gate(rows, staged, checks):
    """A check that FAILs while a staged row it rests on did not PASS reads INVALID: the scene failed to stage it, not the
    mod (as sc_plumes gates its sealed room on the door row). A PASS, an UNMEASURED check and a field the mod does not
    store ("behaviour missing", the mod's fault however staged) are left as they read."""
    by = dict((r["id"], r) for r in rows)
    out = [k for k in staged if by.get(k, {}).get("verdict") != "PASS"]
    for c in checks if out else ():
        row = by.get(c)
        if row is not None and row["verdict"] == "FAIL" and "behaviour missing" not in row["text"]:
            row["verdict"], row["text"] = "INVALID", row["text"] + " -- staged out: %s did not hold" % ", ".join(out)


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_gear", "the mask stops lung dose, the goggles stop eye irritant and no lung dose, u wears nothing",
             lambda mb, ge, gb, ub: mb > 0 and ge > 0 and gb == 0 and ub == 0, "m.bp", "g.ep", "g.bp", "u.bp")
    R.staged("staged_baseline", "u, m, g and cu start with clean lungs and eyes",
             lambda *v: all(x == 0 for x in v), *["%s.base_%s" % (p, f) for p in ("u", "m", "g", "cu") for f in ("dose", "eye")])
    R.staged("staged_lungless", "the militor reads lungless", lambda v: v is True, "l.lungless")
    R.staged("staged_refuges", "the refuges of the smoke, gas and weather lanes are breathable (harm under the avoid level)",
             lambda *h: all(x < AVOID_HARM for x in h), "refuge0.hazard", "refuge1.hazard", "refuge2.hazard")
    R.staged("staged_blind", "native BlindSmoke stands at bu and at ou", lambda a, b: a > 0 and b > 0, "bu.cell_blind",
             "ou.cell_blind")
    # harmful smoke: at or over the avoid level, the level under which the lungs clear (live pass 3: u's cell read 0.0199,
    # a correct mod cleared u's dose to 0, and the old > 0 passed it; repair 2026-12-04)
    R.staged("staged_field", "harmful smoke (at or over the avoid level) stands at u and at ou",
             lambda a, b: a >= AVOID_HARM and b >= AVOID_HARM, "u.cell_smoke", "ou.cell_smoke")
    R.staged("staged_held", "u, m, g and ou stand on their exposure cells at the comparison",
             lambda *at: all(_on(a, p) for a, p in zip(at, SMOKE_COMPARED)), *[p + ".at" for p in SMOKE_COMPARED])
    # visit 3 (2026-12-05, dn_calm_air on ArchBig): wu was read on its start cell (16, 15), 8 cells east of its weather
    # cell, at the comparison; the bank stood at its cell (0.32) and weather_distress read its dose 0 as a mod FAIL.
    # Like the other lanes, the weather lane is judged only with its pawn on its exposure cell in the bank's smoke.
    R.staged("staged_weather_held", "wu stands on its weather-smoke cell at the comparison, and that cell holds the bank's smoke",
             lambda at, c: _on(at, "wu") and c > IGNITION_VISIBLE, "wu.at", "diag.wu.cell_smoke")
    R.staged("staged_gas", "gu stands on its ToxGas hold at the comparison and the hold's air is harmful",
             lambda at, h: _on(at, "gu") and h >= AVOID_HARM, "gu.at", "gu.cell_hazard")
    R.staged("staged_retreat_held", "r stands in lane 0's refuge in breathable air when its later dose is read",
             lambda at, h: _on(at, None, (REFUGE_X, WALK["r"][1])) and h < AVOID_HARM, "r.later.at", "r.later.air")
    R.staged("staged_clear", "the clear lane reads no smoke and no hazard at cu", lambda a, b: a == 0 and b == 0,
             "cu.cell_smoke", "cu.cell_hazard")
    R.staged("staged_refuge_held", "lane 0's refuge is still breathable when r's recovery and w's avoidance are read",
             lambda h: h < AVOID_HARM, "refuge0.held_hazard")
    R.staged("staged_retreat_ordered", "r was warned and the retreat order was issued", lambda v: v is True, "r.ordered")
    R.check("smoke_distress", "harmful smoke: u has a lung dose, eye irritant and a symptom stage",
            lambda d, e, st: d > 0 and e > 0 and st >= 1, "u.dose", "u.eye", "u.stage")
    R.check("gas_distress", "harmful gas: gu has a lung dose and a symptom stage (read the first poll it shows one)",
            lambda d, st: d > 0 and st >= 1, "gu.distress.dose", "gu.distress.stage")
    R.check("weather_distress", "weather smoke: wu has a lung dose", lambda d: d > 0, "wu.dose")
    R.check("smoke_warns", "smoke warns: r and u each have a warning letter", lambda a, b: a >= 0 and b >= 0,
            "r.warned1", "u.warnedTick")
    R.check("gas_warns", "harmful gas warns too (not a smoke-only warning)", lambda a: a >= 0, "gu.warnedTick")
    for p, kind in (("u", "smoke"), ("gu", "gas")):
        R.check("warn_before_collapse_" + kind, "the %s lethality arm was warned before it collapsed" % kind,
                lambda w, c: 0 <= w < c, p + ".firstWarnedTick", p + ".collapseTick")
    R.check("smoke_lethal", "sustained smoke reaches a death the map records as smoke", lambda d: d >= 1, "deaths.smoke")
    R.check("gas_lethal", "sustained harmful gas reaches a death the map records as gas", lambda d: d >= 1, "deaths.gas")
    R.check("retreat_dose_falls", "in the refuge r's dose falls", lambda a, b: b < a, "r.order.dose", "r.later.dose")
    R.check("retreat_eases", "in the refuge r's symptom stage eases", lambda a, b: b < a, "r.order.stage", "r.later.stage")
    R.check("retreat_recovers", "r recovers (episode closed) and has not collapsed", lambda o, c: o is False and c == -1,
            "r.recovered_open", "r.collapse")
    R.check("new_episode_warns", "after true recovery, r's re-entry warns again (a later warning)",
            lambda a, b: b > a >= 0, "r.warned1", "r.warned2")
    R.check("mask_window", "the mask lowers the lung dose against matched exposure", lambda m, u: m < u, "m.dose", "u.dose")
    R.check("goggles_eyes", "the goggles lower the eye irritant against matched exposure", lambda g, u: g < u, "g.eye", "u.eye")
    R.check("goggles_not_mask", "the goggles do not match the mask's breath benefit", lambda g, m: g > m, "g.dose", "m.dose")
    R.check("lungless_no_dose", "the lungless militor takes no dose (at the comparison and at the end)",
            lambda a, b: a == 0 and b == 0, "l.dose", "l.end_dose")
    R.check("blind_no_lung", "native BlindSmoke alone adds no lung dose", lambda d: d == 0, "bu.dose")
    R.check("overlap_no_double", "BlindSmoke over the smoke field does not double-charge: ou's dose is positive and under "
            "1.5 x u's (halfway to double)", lambda o, u: 0 < o < 1.5 * u, "ou.dose", "u.dose")
    R.check("worker_avoids", "the uncommanded worker's own AI left the plume and it never collapsed",
            lambda a, c: a >= 0 and c == -1, "w.avoid", "w.collapse")
    _gate(R.rows, ("staged_field", "staged_held"),
          ("smoke_distress", "mask_window", "goggles_eyes", "goggles_not_mask", "overlap_no_double"))
    _gate(R.rows, ("staged_gas",), ("gas_distress",))
    _gate(R.rows, ("staged_weather_held",), ("weather_distress",))
    _gate(R.rows, ("staged_retreat_held",), ("retreat_dose_falls", "retreat_eases"))
    _gate(R.rows, ("staged_refuge_held",), ("retreat_recovers", "new_episode_warns", "worker_avoids"))
    R.check("clear_worker_keeps", "the clear-air worker had no smoke-induced job change", lambda a: a == -1, "cw.avoid")
    R.check("clean_air_clean", "clean air: cu has no dose, no eye irritant, stage 0 and no warning",
            lambda d, e, st, w: d == 0 and e == 0 and st == 0 and w == -1, "cu.dose", "cu.eye", "cu.stage", "cu.warned")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {"%s.base_%s" % (p, f): 0.0 for p in ("u", "m", "g", "cu") for f in ("dose", "eye")}
    g.update({"m.bp": 0.8, "g.ep": 0.8, "g.bp": 0.0, "u.bp": 0.0, "l.lungless": True,
              "refuge0.hazard": 0.0, "refuge0.held_hazard": 0.0, "refuge1.hazard": 0.0, "refuge2.hazard": 0.0, "bu.cell_blind": 0.6,
              "ou.cell_blind": 0.6, "u.cell_smoke": 0.7, "ou.cell_smoke": 0.7, "cu.cell_smoke": 0.0, "cu.cell_hazard": 0.0,
              "r.ordered": True, "u.dose": 0.6, "u.eye": 0.5, "u.stage": 2, "gu.dose": 0.5, "gu.stage": 2, "wu.dose": 0.3,
              "r.warned1": 900, "u.warnedTick": 900, "gu.warnedTick": 1100, "u.firstWarnedTick": 900, "gu.firstWarnedTick": 1100, "u.collapseTick": 9000, "gu.collapseTick": 12000,
              "deaths.smoke": 1, "deaths.gas": 1, "r.order.dose": 0.4, "r.later.dose": 0.2, "r.order.stage": 3,
              "r.later.stage": 1, "r.recovered_open": False, "r.collapse": -1, "r.warned2": 15000, "m.dose": 0.15,
              "g.eye": 0.1, "g.dose": 0.55, "l.dose": 0.0, "l.end_dose": 0.0, "bu.dose": 0.0, "ou.dose": 0.62,
              "w.avoid": 700, "w.collapse": -1, "cw.avoid": -1, "cu.dose": 0.0, "cu.eye": 0.0, "cu.stage": 0,
              "cu.warned": -1, "gu.cell_hazard": 0.13, "gu.distress.dose": 0.06, "gu.distress.stage": 1,
              "r.later.at": (REFUGE_X, WALK["r"][1]), "r.later.air": 0.0, "diag.wu.cell_smoke": 0.38})
    g.update({p + ".at": WALK[p] for p in ("u", "m", "g", "gu", "wu", "bu", "ou", "cu")})
    return g


GOOD = _good()
PLANTS = {
    # weather smoke gives no lung dose to a pawn standing in the bank (wu on its cell)
    "weather_no_dose": {"wu.dose": 0.0},
    # a smoke-only warning: harmful gas never warns
    "smoke_only_warning": {"gu.warnedTick": -1},
    # a late warning: the letter comes after collapse
    "late_warning": {"u.warnedTick": 9500, "u.firstWarnedTick": 9500},
    # generic mask-like immunity from eye-only goggles
    "goggles_seal_lungs": {"g.dose": 0.15},
    # a lungless pawn charged a breathing dose
    "lungless_dosed": {"l.dose": 0.3, "l.end_dose": 0.5},
    # native harmless BlindSmoke charged as lung harm
    "blind_harms": {"bu.dose": 0.2},
    # overlapping carriers double-charge the same exposure
    "overlap_doubles": {"ou.dose": 1.2},
    # forced AI choice: the clear-air worker is pushed off its job too
    "clear_worker_forced": {"cw.avoid": 400},
    # no recovery in clean air (dose keeps climbing in the refuge)
    "no_recovery": {"r.later.dose": 0.5, "r.later.stage": 3},
    # the held pawns left the bank before the comparison (live pass 2: u, m and ou read dose 0 off their cells)
    "held_pawn_left_bank": {"u.dose": 0.0, "u.eye": 0.008, "u.stage": 0, "m.dose": 0.0, "ou.dose": 0.0},
    # r collapses in the refuge (live pass 2: r's dose rose 0.23 -> 0.46 after the retreat)
    "retreat_collapsed": {"r.collapse": 9000},
    # the uncommanded worker stays in the plume until it collapses
    "worker_collapsed": {"w.avoid": -1, "w.collapse": 8800},
    # harmful gas gives a dose but never a symptom stage (gu held on its hold, read the first poll it should show one)
    "gas_no_stage": {"gu.distress.stage": 0},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
