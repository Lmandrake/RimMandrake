"""dn_gallery_and_devout.py -- Graffiti 0.1.0 scenario dn_gallery_and_devout: the gallery and the devout: the art set, beauty and craft, the sigil, scrub protection and wall loss.

One scene module of the five in design/concepts/Graffiti/version/live_plan.md (bundle step 2, read_keys_plan.md). The shared
harness (staging helpers, the bridge reads, the constants) stays in ../validation.py; this module names the harness parts
it calls. Its module-level modcheck `suite` holds the chains that are this scenario's test-table entries; validation.py
gathers it into the mod's suite, so `modcheck run Graffiti --chains <entry>` runs it too.
"""
import os
import sys

_GRAFFITI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _GRAFFITI not in sys.path:
    sys.path.insert(0, _GRAFFITI)

from modcheck import Suite  # noqa: E402
from validation import (  # noqa: E402
    _hold_free_painters,
    _order_walk,
    ART_DEF,
    CRAFTS,
    ExpectationFailed,
    MOCKERY_DEF,
    PLAIN,
    PLAY_PPC,
    PROOF,
    SOCIAL_PROOF,
    STAGE,
    SUITE_TOGGLES,
    VANDAL_DEF,
    start_mark,
    v1_clause,
    _GAL_PAGES,
    _all_marks,
    _craft_at,
    _order_in_band,
    _graffiti_errors,
    _log_mark,
    _graffiti_thoughts,
    _held,
    _hold_at,
    _humans,
    _mark_line,
    _marks_in,
    _need_pressure,
    _no_cleaning,
    _order_mark,
    _place_run,
    _prep_site,
    _pressure_built,
    _probe_line,
    _recruit,
    _room,
    _room_beauty,
    _side_at,
    _site_start,
    _staged,
    _static,
    _verify_run,
    _wall_run,
    _wall_run_count,
    _walls_at,
    _word,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)

@suite.chain("gallery")
def gallery(t):
    """Fixtures are rebuilt per page: `clear_area` also destroys walls. Variant coverage is by
    repetition (_REPEAT copies per def), NOT exact -- exact pinning needs a companion tool (plan 6.12)."""
    x, z = t.anchor
    for pi, runs in enumerate(_GAL_PAGES):
        x0, z0 = x - 12, z - 10

        def build(runs=runs, x0=x0, z0=z0, controls=None, per_run=None):
            _prep_site(t, 50)
            placed = []
            for r, defs in enumerate(runs):
                wz = z0 + r * 6
                cells = _place_run(t, x0, wz, defs, controls)
                placed.append((wz, cells))
            t.bridge_call("jawa/map_commit")              # fixture write
            for wz, cells in placed:
                _verify_run(t, x0, wz, cells)
            return placed

        # independent: build() clears the area and stages this page's own runs from scratch
        with t.component("gallery_page_%d" % pi, independent=True,
                         shows=["mark_reads_at_play_zoom", "mark_reads_as_deliberate",
                                "mark_register_is_punk_urban", "mark_carries_no_earth_signage"]):
            build()
            if pi == 0:
                # The quiet range stages the first page; the shots and every rebuild after it are the read's (range_scenes.py).
                start_mark(t, "sc_gallery")
            t.screenshot(rect=(x0, z0 - 1, 22, 6 * len(runs)), ppc=PLAY_PPC)

        for ri, defs in enumerate(runs):
            # independent: build() clears the area and stages this run's own marks from scratch
            with t.component("closeup_page_%d_%d" % (pi, ri), shows=["never_real_world_english"], independent=True):
                placed = build(runs=[defs])
                t.screenshot(rect=(x0, z0 - 1, 22, 3), padding=0, ppc=PLAY_PPC)

            # independent: build() clears the area and stages this run and its dirt control from scratch
            with t.component("dirt_page_%d_%d" % (pi, ri), shows=["never_reads_as_dirt"], independent=True):
                build(runs=[defs], controls="Filth_Dirt")
                t.screenshot(rect=(x0, z0 - 1, 22, 3), padding=0, ppc=PLAY_PPC)


@suite.chain("beauty_pair")
def beauty_pair(t):
    """sc_beauty_pair (ugliness_visible; owner by card 2026-11-16, "Look and stat agree"): a vandal scrawl looks worse than a tally AND
    inspects as uglier when the same hand made both. The picture: the pair side by side, unlabelled, for the blind judge. The stat: one
    colonist's hand paints a scrawl and a tally at each of the seven crafts it can roll (RM_GraffitiStage.Pair, capped by form as
    Filth_Mark.MakeMark caps it); at every one the scrawl's inspect-line beauty (NetBeauty) is below the tally's, and the Beauty stat the
    info card shows is that same number. No beauty value is named here: the order is the bar."""
    x, z = t.anchor
    with t.component("site_ready_beauty_pair"):
        _prep_site(t, 40)
        _wall_run(t, x - 8, z, 17)
        t.bridge_call("jawa/map_commit")
        t.bridge_call("jawa/spawn_batch", ops="%s:%d,%d;RM_Graffiti_TallyMarks:%d,%d"
                      % (VANDAL_DEF, x - 4, z + 1, x + 4, z + 1))
        _staged(t, "mark pair or wall run", _wall_run_count(t, x - 8, z, 17) >= 17 and len(
            _marks_in(t, "%d,%d,9,1" % (x - 4, z + 1), defs="%s,RM_Graffiti_TallyMarks" % VANDAL_DEF)) >= 2)

    with t.component("beauty_pair", shows=["mark_ugliness_is_visible"]):
        t.screenshot(rect=(x - 8, z - 1, 17, 4), padding=0, ppc=PLAY_PPC)

    # independent: RM_GraffitiStage.Pair clears and walls its own strip and paints its own pair; reads nothing site_ready made
    with t.component("beauty_pair_same_hand_inspects_uglier", shows=["mark_ugliness_is_visible"], independent=True):
        text, _ = _static(t, STAGE, "Pair")
        if t._guard():
            head, _, body = text.partition("|")
            rows = body.split()
            if len(rows) != 7:
                raise ExpectationFailed("RM_GraffitiStage.Pair gave %d hands, want 7: %r" % (len(rows), text))
            bad = []
            for row in rows:
                q, _, pair = row.partition(":")
                marks = [p.split(":") for p in pair.split("/")]
                if len(marks) != 2 or any(len(m) != 3 for m in marks):
                    raise ExpectationFailed("RM_GraffitiStage.Pair row %r is not scrawl/tally craft:inspect:stat" % row)
                (sc, si, ss), (tc, ti, ts) = marks
                si, ss, ti, ts = float(si), float(ss), float(ti), float(ts)
                if abs(si - ss) > 0.01 or abs(ti - ts) > 0.01:
                    bad.append("%s hand: the Beauty stat (%s, %s) is not the inspect line (%s, %s)" % (CRAFTS[int(q)], ss, ts, si, ti))
                if not si < ti:
                    bad.append("%s hand: scrawl (%s craft) inspects %s, not uglier than the tally (%s craft) %s"
                               % (CRAFTS[int(q)], sc, si, tc, ti))
            t._current.detail = body.strip()
            if bad:
                raise ExpectationFailed("; ".join(bad))
            r = head.split()[1].split(",")
            t.screenshot(rect=(int(r[0]), int(r[1]), int(r[2]), int(r[3])), padding=0, ppc=PLAY_PPC)


@suite.chain("scene_art_skill")
def scene_art_skill(t):
    """sc_art_skill (art_skill, inv_beauty_and_craft): in two identical closed rooms painters of Artistic 2 and 16 each paint ART_DEF on the
    front face; room Beauty falls for the skill-2 hand and rises for the skill-16 one (a crafted mark's Beauty is MarkBeauty(form, craft),
    RM_GraffitiKernel.cs, through StatPart_GraffitiCraft); the skill-2 room's viewer holds RM_Graffiti_UglyMark (negative), the skill-16
    room's RM_Graffiti_FineArt (positive) (GraffitiSocial.cs:436). A third pair: a skilled feuding painter's mockery of a named colonist; its
    subject holds anger (RM_Graffiti_Humiliated, as in scene_mockery) and beauty (RM_Graffiti_FineArt) together. Control: the same def with
    craft at Normal (spawned with no maker: hasCraft false, Filth_Mark.cs:422) in a second identical pair gives equal Beauty and no
    skill-signed thought. The raider-pressure settings join the start once PRESSURE_ITEM lands. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
    x, z = t.anchor
    rooms = {"low": (x - 13, z - 3), "high": (x + 5, z - 3), "ctl_a": (x - 13, z - 14), "ctl_b": (x + 5, z - 14)}
    cells, base, marks = {}, {}, {}
    cast = {"low": ("GrfArt2", 2, "GrfSeeLow"), "high": ("GrfArt16", 16, "GrfSeeHigh")}
    mock_painter, mock_subject = "GrfMockArt", "GrfMockSubj"
    mock_at = (x, z + 9)
    craft_defs = ("RM_Graffiti_FineArt", "RM_Graffiti_UglyMark")
    with t.component("site_ready_art_skill"):
        _site_start(t)
        if _pressure_built():
            _need_pressure("the 3 raider-pressure settings at shipped defaults")
        _prep_site(t, 40)
        for key, (rx, rz) in sorted(rooms.items()):
            cells[key] = _room(t, rx, rz)
        _wall_run(t, x - 6, z + 10, 13)                   # the mockery's wall; its front face is row z + 9
        t.bridge_call("jawa/map_commit")
        base = {k: _room_beauty(t, c[0]) for k, c in cells.items()}
        if t._guard() and len({round(v, 2) for v in base.values()}) != 1:
            raise ExpectationFailed("SITE: the four empty rooms differ in Beauty before any mark: %s" % base)
        for key, (painter, art, viewer) in sorted(cast.items()):
            _recruit(t, painter, PLAIN, art)
            _recruit(t, viewer)
        for viewer in ("GrfSeeCtlA", "GrfSeeCtlB"):
            _recruit(t, viewer)
        # the control's viewers wait shut in their own rooms from now on: free, they read the skilled and clumsy marks as they were painted
        # and held both thoughts at the control (visit 1 on ArchBig, 2026-12-06); a mark is read only from its own room
        for key, viewer in (("ctl_a", "GrfSeeCtlA"), ("ctl_b", "GrfSeeCtlB")):
            _hold_at(t, viewer, *cells[key][0], ticks=0)
        _no_cleaning(t)
        rolled = {}
        for key, (painter, art, viewer) in sorted(cast.items()):
            ok = (lambda c: c <= 1) if key == "low" else (lambda c: c >= 3)
            mid, craft, line, rolled[key] = _order_in_band(t, painter, ART_DEF, "", cells[key][1][0], cells[key][1][1], ok)
            if t._guard():
                marks[key] = (mid, craft, line)
            t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
            _order_walk(t, painter, x + 18, z + 16)
        if t._guard():
            lo, hi = marks["low"][1], marks["high"][1]
            if lo > 1 or hi < 3:              # CraftStage (RM_GraffitiKernel.cs:1059): poor or worse is ugly, good or better is fine art
                raise ExpectationFailed("SITE: the crafts came out skill 2 %s, skill 16 %s (want poor or worse, good or better); re-stage: %s"
                                        % (CRAFTS[lo], CRAFTS[hi], [marks[k][2] for k in marks]))
            t._current.detail = "empty rooms %s; skill 2 %s, skill 16 %s (rolls %s)" % (base, CRAFTS[lo], CRAFTS[hi], rolled)

    with t.component("room_beauty_follows_skill", shows=["mark_ugliness_is_visible"]):
        if t._guard():
            after = {k: _room_beauty(t, cells[k][0]) for k in ("low", "high")}
            if not (after["low"] < base["low"] and after["high"] > base["high"]):
                raise ExpectationFailed("room Beauty (before -> after): skill 2 %.2f -> %.2f (want lower), skill 16 %.2f -> %.2f (want higher)"
                                        % (base["low"], after["low"], base["high"], after["high"]))
            t._current.detail = "skill 2 %.2f -> %.2f; skill 16 %.2f -> %.2f" % (base["low"], after["low"], base["high"], after["high"])
        for key in ("low", "high"):
            fx, fz = cells[key][1]
            t.screenshot(rect=(fx - 4, fz - 4, 9, 7), padding=0, ppc=PLAY_PPC)

    with t.component("viewers_take_the_skill_signed_thought"):
        for key in ("low", "high"):
            _hold_at(t, cast[key][2], *cells[key][0])
        t.wait_ticks(2500)
        if t._guard():
            ugly = _held(t, "GrfSeeLow", ("RM_Graffiti_UglyMark",))
            fine = _held(t, "GrfSeeHigh", ("RM_Graffiti_FineArt",))
            if not ugly or float(ugly[0].get("moodOffset") or 0) >= 0:
                raise ExpectationFailed("the skill-2 room's viewer holds no negative UglyMark: %s" % _graffiti_thoughts(t, "GrfSeeLow"))
            if not fine or float(fine[0].get("moodOffset") or 0) <= 0:
                raise ExpectationFailed("the skill-16 room's viewer holds no positive FineArt: %s" % _graffiti_thoughts(t, "GrfSeeHigh"))
            t._current.detail = "UglyMark %+.1f; FineArt %+.1f" % (float(ugly[0]["moodOffset"]), float(fine[0]["moodOffset"]))

    with t.component("skilled_mockery_hurts_and_pleases"):
        if t._guard():
            _recruit(t, mock_painter, PLAIN, 16)
            _recruit(t, mock_subject)
            _no_cleaning(t)
            _static(t, SOCIAL_PROOF, "Feud", "%s/%s" % (mock_painter, mock_subject))
            _hold_at(t, mock_subject, mock_at[0], mock_at[1] - 3, ticks=300)
            _order_mark(t, mock_painter, MOCKERY_DEF, mock_subject, *mock_at)
            craft, line = _craft_at(t, *mock_at)
            if craft < 3:
                raise ExpectationFailed("SITE: the skilled mockery came out %s (want good: Mockery is a Tag, ceiling good); re-stage: %s" % (CRAFTS[craft], line))
            t.bridge_call("jawa/set_draft", pawnId=mock_painter, drafted=True)
            _order_walk(t, mock_painter, x + 18, z + 16)
            t.wait_ticks(2000)
            have = {th.get("def"): th for th in _graffiti_thoughts(t, mock_subject)}
            if "RM_Graffiti_Humiliated" not in have or "RM_Graffiti_FineArt" not in have:
                raise ExpectationFailed("the mockery's subject holds %s; want RM_Graffiti_Humiliated and RM_Graffiti_FineArt together (%s)"
                                        % (sorted(have), line))
            t._current.detail = "%s; Humiliated %+.1f, FineArt %+.1f" % (line, float(have["RM_Graffiti_Humiliated"].get("moodOffset") or 0),
                                                                          float(have["RM_Graffiti_FineArt"].get("moodOffset") or 0))

    with t.component("control_normal_craft_equal_beauty_no_thought"):
        if t._guard():
            # Visit 2 on ArchBig, 2026-12-06: during the 2500-tick wait a free quicktest colonist (Papanov) joy-painted a Paste_Wanted inside
            # control room B, and the 'identical rooms' read Beauty -0.97 vs -0.89. Every free colonist is held (drafted: no joy or idle
            # paint); a drafted viewer still reads marks, so the no-thought clause keeps its meaning.
            _hold_free_painters(t)
            for key in ("ctl_a", "ctl_b"):
                fx, fz = cells[key][1]
                t.bridge_call("jawa/spawn_batch", ops="%s:%d,%d" % (ART_DEF, fx, fz))
            for key, viewer in (("ctl_a", "GrfSeeCtlA"), ("ctl_b", "GrfSeeCtlB")):
                _hold_at(t, viewer, *cells[key][0], ticks=0)
            t.wait_ticks(2500)
            lines = [_mark_line(t, cells[k][1]) for k in ("ctl_a", "ctl_b")]
            if not all(ln and " craft - " in ln for ln in lines):
                raise ExpectationFailed("SITE: the control marks are not at Normal with no maker's craft: %s" % lines)
            ba, bb = _room_beauty(t, cells["ctl_a"][0]), _room_beauty(t, cells["ctl_b"][0])
            if abs(ba - bb) > 0.01:
                raise ExpectationFailed("the same def at Normal craft in two identical rooms: Beauty %.2f vs %.2f" % (ba, bb))
            signed = _held(t, "GrfSeeCtlA", craft_defs) + _held(t, "GrfSeeCtlB", craft_defs)
            if signed:
                raise ExpectationFailed("a Normal-craft mark gave a skill-signed thought: %s" % signed)
            t._current.detail = "Beauty %.2f = %.2f; %s" % (ba, bb, lines)


@suite.chain("scene_wall_loss")
def scene_wall_loss(t):
    """sc_wall_loss (paint_dies_with_wall, inv_wall_loss): three marks painted on one wall run, each on the front face of its own wall cell;
    one wall is deconstructed by a colonist (a Deconstruct designation and its ordered job), another destroyed by damage (jawa/damage Bomb),
    and each mark is gone the tick its wall goes (WallLossPatch prefixes Building.DeSpawn: WallLossPatch.cs:14). Every read pairs the wall
    and its mark between two ticks, so a read with the wall gone and the mark standing, or the mark gone under a standing wall, fails.
    Control: the untouched neighbour's mark stays (rules out a sweep removing every mark). Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
    x, z = t.anchor
    painter = "GrfWallLoss"
    cells = {"deconstruct": (x - 4, z), "destroy": (x, z), "neighbour": (x + 4, z)}   # floor cells; each one's wall is the cell north
    wall = {k: (c[0], c[1] + 1) for k, c in cells.items()}
    ids = {}
    with t.component("site_ready_wall_loss"):
        _site_start(t)
        _prep_site(t, 30)
        _wall_run(t, x - 6, z + 1, 13)
        t.bridge_call("jawa/map_commit")                # FIXTURE write (walls/terrain), never marks
        _recruit(t, painter, PLAIN, 10)
        _no_cleaning(t)
        for k, c in sorted(cells.items()):
            mid, _m = _order_mark(t, painter, ART_DEF, "", *c)
            side, line = _side_at(t, c)
            if t._guard():
                if side != 0:
                    raise ExpectationFailed("SITE: the %s mark at %s records wallSide %r, not 0 (its wall north of it): %r" % (k, c, side, line))
                ids[k] = mid
        if t._guard():
            if _walls_at(t, list(wall.values())) != set(wall.values()):
                raise ExpectationFailed("SITE: not every wall cell stands before the loss: %s" % sorted(_walls_at(t, list(wall.values()))))
            t._current.detail = "marks %s" % ids
        t.screenshot(rect=(x - 7, z - 2, 15, 5), padding=0, ppc=PLAY_PPC)

    with t.component("deconstructed_wall_takes_its_mark"):
        if t._guard():
            w, c = wall["deconstruct"], cells["deconstruct"]
            t.bridge_call("jawa/designate_batch", action="add", designation="Deconstruct", rect="%d,%d,1,1" % w)
            for p in _humans(t):        # an undesignated Deconstruct order fails its reservation (Rites/validation.py:653); one hand takes it
                t.bridge_call("jawa/ordered_job", pawnId=p["id"], jobDef="Deconstruct", targetAX=w[0], targetAZ=w[1], waitTicks=0)
            waited, up = 0, True
            while waited < 6000 and t._guard():
                t.wait_ticks(60)
                waited += 60
                up = bool(_walls_at(t, [w]))
                standing = ids.get("deconstruct") in _all_marks(t, "%d,%d,1,1" % c)
                if not up and standing:
                    raise ExpectationFailed("the wall at %s was deconstructed by +%d ticks and its mark %s still stands at %s" % (w, waited, ids.get("deconstruct"), c))
                if up and not standing:
                    raise ExpectationFailed("the mark %s at %s went at +%d ticks while its wall %s still stands" % (ids.get("deconstruct"), c, waited, w))
                if not up:
                    break
            if up and t._guard():
                raise ExpectationFailed("SITE: the wall at %s still stands %d ticks after its Deconstruct designation and orders" % (w, waited))
            t._current.detail = "wall %s deconstructed by +%d ticks; its mark went with it" % (w, waited)

    with t.component("destroyed_wall_takes_its_mark"):
        if t._guard():
            w, c = wall["destroy"], cells["destroy"]
            r = t.bridge_call("jawa/damage", damageDef="Bomb", amount=5000, x=w[0], z=w[1], allowColonists=False)
            up = bool(_walls_at(t, [w]))                # no tick between the damage and these reads: the same tick
            standing = ids.get("destroy") in _all_marks(t, "%d,%d,1,1" % c)
            if up:
                raise ExpectationFailed("SITE: jawa/damage Bomb 5000 left the wall at %s standing: %s" % (w, str(r)[:300]))
            if standing:
                raise ExpectationFailed("the wall at %s was destroyed and its mark %s still stands at %s, the same tick" % (w, ids.get("destroy"), c))
            t._current.detail = "wall %s destroyed; its mark gone the same tick" % (w,)

    with t.component("control_untouched_neighbour_keeps_its_mark"):
        if t._guard():
            t.wait_ticks(2500)
            w, c = wall["neighbour"], cells["neighbour"]
            if not _walls_at(t, [w]):
                raise ExpectationFailed("SITE: the neighbour's wall at %s is gone too: the control rules nothing out" % (w,))
            if ids.get("neighbour") not in _all_marks(t, "%d,%d,1,1" % c):
                raise ExpectationFailed("the untouched neighbour's mark %s at %s is gone: marks went that no wall loss explains" % (ids.get("neighbour"), c))
            t._current.detail = "neighbour mark %s stands under its wall %s" % (ids.get("neighbour"), w)
        t.screenshot(rect=(x - 7, z - 2, 15, 5), padding=0, ppc=PLAY_PPC)


@suite.chain("sc_sigil")
def sc_sigil(t):
    """sc_sigil (ideo_sigil, inv_ideo_sigils): graffiti_v1_live_proof.py clause A3 through this session's bridge: the sigil reads ideo True,
    frame halo_0, tinted in the ideoligion's colour; the start holds no Graffiti red error. The meme gate (RM_GraffitiProof.MemeGate): a
    meme-gated glyph is out of the pool for a painter whose ideoligion lacks its meme and in it once the ideoligion holds the meme; the
    'without' read is the control, which rules out a glyph in every pool."""
    # The game's log outlives a map, and jawa/drain_log drains nothing: an earlier chain's deliberate H1 control errors read as this site's
    # (visit 1 on ArchBig, 2026-12-06). The red-error read is scoped from a sentinel written here, and read once the sigils stand.
    mark = None
    with t.component("site_ready_sigil_no_red_error"):
        mark = _log_mark(t)
        errors = _graffiti_errors(t, since=mark)
        if t._guard() and errors:
            raise ExpectationFailed("SITE: %d Graffiti red error(s) before the sigil: %s" % (len(errors), errors[:3]))

    with t.component("sigil_ideo_frame_tint"):
        if t._guard():
            v1_clause(t, "A3")
            errors = _graffiti_errors(t, since=mark)
            if errors:
                raise ExpectationFailed("placing the sigils logged %d Graffiti red error(s): %s" % (len(errors), errors[:3]))

    # independent: the MemeGate probe builds its own site and reads the pool gate; the sigil rows change no meme
    with t.component("meme_gate_decides_the_glyph", independent=True):
        line = _probe_line(t, PROOF, "MemeGate", "x", "MEMEGATE")
        if t._guard():
            if _word(line, "without") != "False" or _word(line, "with") != "True":
                raise ExpectationFailed("the meme-gated glyph's pool gate: %s (want without False, with True)" % line)
            t._current.detail = line


@suite.chain("sc_scrub_protection")
def sc_scrub_protection(t):
    """sc_scrub_protection (scrub_protection, inv_scrub_protection): graffiti_v1_live_proof.py clause A6 through this session's bridge: unforced own and devotional marks kept, the control cleaned, the designated marks scrubbed."""
    with t.component("scrub_protection_kept_and_ordered"):
        if t._guard():
            v1_clause(t, "A6")

