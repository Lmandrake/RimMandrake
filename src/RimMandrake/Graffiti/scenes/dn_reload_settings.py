"""dn_reload_settings.py -- Graffiti 0.1.0 scenario dn_reload_settings: reload and settings: each switch, the reload without the ideoligion, marks surviving a reload and the breach pick.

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
    ExpectationFailed,
    PLAIN,
    SETTINGS,
    SOCIAL_PROOF,
    SUITE_TOGGLES,
    SWITCHES,
    PLAIN_ORDER_DEF,
    _breach_pick,
    _cast,
    _classic,
    _flip,
    _graffiti_errors,
    _log_mark,
    _held_exit,
    _load,
    _mark_rows,
    _near,
    _need_pressure,
    _no_cleaning,
    _order_mark,
    _ppoints,
    _pread,
    _prefresh,
    _prep_site,
    _hold_free_painters,
    _probe_line,
    _pset,
    _recruit,
    _reload,
    _settle_painter,
    _site_start,
    _static,
    _wall_run,
    _word,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)

@suite.chain("scene_settings_each_switch")
def scene_settings_each_switch(t):
    """sc_settings (stands_alone_settings, inv_settings, inv_standalone): marks painted with ideoligions off keep def, craft, wall side and
    subject across a save and reload; then each switch off stops only its own behaviour and, back on (the control), it returns.
    paintIntervalTicks is a number, not a switch: preflight holds it at its shipped value. breachBiasEnabled's behaviour is
    read by _breach_pick (RM_GraffitiProof.BreachPick, no raid); the raider-pressure switch is PRESSURE_ITEM's. Restore: the runner reuses a Playing map
    (run each chain fresh: scenes/run_fresh_each.py); the classic flag is set back only when the chain ends cleanly."""
    x, z = t.anchor
    cells = [(x - 4, z - 1), (x + 4, z - 1)]
    before = {}
    with t.component("site_ready_settings"):
        _site_start(t)
        _prep_site(t, 40)
        _wall_run(t, x - 8, z, 17)
        t.bridge_call("jawa/map_commit")
        if not _classic(t, "on") and t._guard():
            raise ExpectationFailed("RM_GraffitiSocialProof.Classic('on') left the no-ideoligion flag off")
        for nick in ("GrfSetA", "GrfSetB"):
            _cast(t, "Recruit", "%s//10" % nick)
            _settle_painter(t, nick)
        _no_cleaning(t)

    with t.component("mark_painted_ideoligions_off"):
        _order_mark(t, "GrfSetA", PLAIN_ORDER_DEF, "GrfSetB", *cells[0])     # about a colonist: a subject to carry over
        _order_mark(t, "GrfSetB", PLAIN_ORDER_DEF, "", *cells[1])
        if t._guard():
            rows = _mark_rows(t)
            before.update({c: rows.get(c) for c in cells})
            if not all(before.values()):
                raise ExpectationFailed("ordered marks not all standing: %s" % before)
            if not _classic(t):
                raise ExpectationFailed("the no-ideoligion flag was off while the marks were painted")
            t._current.detail = "%s" % before

    with t.component("marks_equal_after_reload"):
        _reload(t)
        if t._guard():
            rows = _mark_rows(t)
            off = {c: (before[c], rows.get(c)) for c in cells if rows.get(c) != before[c]}
            if off:
                raise ExpectationFailed("mark fields (before, after) changed across the reload: %s" % off)
            t._current.detail = "def, craft, by, about and side equal at %s" % cells

    for field, measure in SWITCHES:
        with t.component("switch_%s_off_stops_it" % field, toggle=field):
            t.set_setting(SETTINGS, {field: False})
            n, line = measure(t)
            if t._guard():
                if n:
                    raise ExpectationFailed("%s off, its behaviour still ran (%d): %s" % (field, n, line))
                t._current.detail = line
        with t.component("control_%s_on_returns_it" % field, toggle=field):
            t.set_setting(SETTINGS, {field: True})
            n, line = measure(t)
            if t._guard():
                if n <= 0:
                    raise ExpectationFailed("%s back on, its behaviour did not return: %s" % (field, line))
                t._current.detail = line

    with t.component("marks_variant_equal_after_reload"):
        if t._guard():
            # the reload above read def, craft, by, about and side; variant (rmMarkVariant, Filth_Mark.cs:304) is in each row too, so
            # the first component's inequality already covers it. This row names it, so a Marks line without variant reads UNMEASURED.
            rows = _mark_rows(t)
            missing = [c for c in cells if rows.get(c) and rows[c].get("variant") is None]
            if missing or any(before[c].get("variant") is None for c in cells):
                raise ExpectationFailed("UNMEASURED: RM_GraffitiSocialProof.Marks gave no variant at %s" % (missing or cells))
            off = {c: (before[c]["variant"], rows[c]["variant"]) for c in cells if rows.get(c) and rows[c]["variant"] != before[c]["variant"]}
            if off:
                raise ExpectationFailed("variant (before, after) changed across the reload: %s" % off)
            t._current.detail = "variant equal: %s" % {c: before[c]["variant"] for c in cells}

    # independent: BreachPick builds its own site and glyph, sets breachBiasEnabled (no SWITCHES field) itself and puts it back
    with t.component("switch_breachBiasEnabled_off_stops_it", toggle="breachBiasEnabled", independent=True):
        if t._guard():
            # BreachPick reads the pick with the bias on and with it off in one call and puts the setting back; the switch's own effect
            # (BreachBiasHookMod returns at once when the setting is off) is the 'off' pick, and its control is the 'on' pick.
            bp = _breach_pick(t)
            if bp:
                if bp["offBeside"]:
                    raise ExpectationFailed("breachBiasEnabled off, the breach still picked beside the glyph: %s" % bp["line"])
                if not bp["onBeside"]:
                    raise ExpectationFailed("control: breachBiasEnabled on, the breach did not pick beside the glyph: %s" % bp["line"])
                t._current.detail = bp["line"]

    with t.component("switch_raider_pressure_off_stops_it"):
        _need_pressure("the raider-pressure switch, its sooner-or-larger mode and push size")
        if t._guard():
            start = _pset(t, "")
            a, tg, _ = _held_exit(t, "switch_raider_pressure_off", n=3)
            _pset(t, "false;;")
            off_out, off_van = _ppoints(t, a)
            _pset(t, "true;;")
            on_out, on_van = _ppoints(t, a)
            _pset(t, "%s;%s;%s" % (start.get("on", "true"), start.get("mode", "larger"), start.get("push", "")))
            push = float(start.get("push") or 0)
            if not _near(off_out, off_van) or (start.get("mode") == "Larger" and not _near(on_out, on_van * push)):
                raise ExpectationFailed("raider pressure: off %s (vanilla %s), back on %s (want x%s) with %d A marks"
                                        % (off_out, off_van, on_out, push, len(tg)))
            t._current.detail = "off %s = vanilla; on %s = x%s" % (off_out, on_out, push)


IDEO_CONTROL_SAVE = "RM_Graffiti_H1_guard_skipped"
IDEO_REAL_SAVE = "RM_Graffiti_H1_guard_on"


def _save(t, name):
    """rimworld/save_game under `name`, then the 3 s the write takes (as _reload)."""
    import time
    if t._guard():
        t.bridge_call("rimworld/save_game", saveName=name)
        time.sleep(3.0)


@suite.chain("scene_ideo_removed_save_reload")
def scene_ideo_removed_save_reload(t):
    """H1_IDEO_RELOAD (inv_standalone, stands_alone_settings): a mark records its maker's ideoligion (rmMarkMakerIdeo, Filth_Mark.cs:297);
    after the colony's ideoligion is removed (RM_GraffitiSocialProof.RemoveIdeo: its pawns and factions move to another ideoligion, then
    Find.IdeoManager.Remove), a save reloads with 0 Graffiti reference errors (held walk defect #1) and the mark stands with its def and
    maker. Control, in the same game with no change to the mod: the same world saved with the save guard skipped
    (RM_GraffitiSocialProof.IdeoGuard skip, a test probe) loads WITH a reference error, so the zero of the real save reads a world where
    the dead reference was there to drop. Restore: the runner reuses a Playing map (run each chain fresh: scenes/run_fresh_each.py); the guard is set back on."""
    x, z = t.anchor
    cell = (x, z - 1)
    before = {}
    with t.component("site_ready_ideo_reload"):
        _site_start(t)
        if _classic(t) and t._guard():
            raise ExpectationFailed("the no-ideoligion flag is on: the mark would record no ideoligion to lose")
        _prep_site(t, 40)
        _wall_run(t, x - 8, z, 17)
        t.bridge_call("jawa/map_commit")
        _cast(t, "Recruit", "GrfIdeo//10")
        _settle_painter(t, "GrfIdeo")
        _no_cleaning(t)
        _order_mark(t, "GrfIdeo", PLAIN_ORDER_DEF, "", *cell)
        if t._guard():
            before.update(_mark_rows(t).get(cell) or {})
            if not before:
                raise ExpectationFailed("RM_GraffitiSocialProof.Marks lists no mark at %s after the order" % (cell,))
            t._current.detail = "%s" % before

    with t.component("colony_ideo_removed"):
        line = _probe_line(t, SOCIAL_PROOF, "RemoveIdeo", "GrfIdeo", "IDEOLOST")
        if t._guard():
            if _word(line, "removed") != "True" or _word(line, "listed") != "False" or int(_word(line, "marksHolding") or 0) < 1:
                raise ExpectationFailed("the ideoligion was not removed under a standing mark: %s" % line)
            t._current.detail = line

    with t.component("control_guard_skipped_save_errors"):
        try:
            _static(t, SOCIAL_PROOF, "IdeoGuard", "skip")
            _save(t, IDEO_CONTROL_SAVE)
        finally:
            _static(t, SOCIAL_PROOF, "IdeoGuard", "on")
        _save(t, IDEO_REAL_SAVE)
        mark = _log_mark(t)                                  # only the load's lines count: drain_log reads the recent log, it drains nothing
        _load(t, IDEO_CONTROL_SAVE)
        if t._guard():
            errors = _graffiti_errors(t, since=mark)
            if not errors:
                raise ExpectationFailed("SITE: the save with the guard skipped loaded with no reference error, so a zero below "
                                        "would read nothing: the mark held no dead ideoligion")
            t._current.detail = "%d error(s), e.g. %s" % (len(errors), errors[0][:200])

    with t.component("save_reloads_zero_graffiti_reference_errors"):
        mark = _log_mark(t)
        _load(t, IDEO_REAL_SAVE)
        errors = _graffiti_errors(t, since=mark) if t._guard() else []
        if errors:
            raise ExpectationFailed("%d Graffiti reference error(s) on reload: %s" % (len(errors), errors[:5]))

    with t.component("control_mark_survives_reload"):
        if t._guard():
            after = _mark_rows(t).get(cell)
            if not after or after["def"] != before.get("def") or after["by"] != before.get("by"):
                raise ExpectationFailed("the mark at %s (before %s) reads %s after the reload" % (cell, before, after))
            t._current.detail = "%s" % after


@suite.chain("viewer_reaction_toggle_flips")
def viewer_reaction_toggle_flips(t):
    """Write + read-back only: no live content exercises it in Graffiti alone (module docstring)."""
    _flip(t, "viewer_reaction_setting_flips", "viewerReactionEnabled")


@suite.chain("raid_exit_tag_toggle_flips")
def raid_exit_tag_toggle_flips(t):
    """Closes the floor gap. Behavioural A/B (an exiting raider tags on/off) is a plan DIAGNOSTIC,
    not built here."""
    _flip(t, "raid_exit_tag_setting_flips", "raidExitTaggingEnabled")


@suite.chain("auto_clean_protection_toggle_flips")
def auto_clean_protection_toggle_flips(t):
    """Closes the floor gap (see raid_exit_tag_toggle_flips)."""
    _flip(t, "auto_clean_protection_setting_flips", "autoCleanProtectionEnabled")


MARKS_RELOAD_SAVE = "RM_GraffitiMarksReload"        # disposable scene saves (never a canonical world save)
MARKS_STRIPPED_SAVE = "RM_GraffitiMarksStripped"


@suite.chain("scene_marks_survive_reload")
def scene_marks_survive_reload(t):
    """sc_marks_survive_reload (walk_lived_in; split from sc_walk): a colony mark and an enemy faction's exit tags (a held exit, no raid)
    stand, and the raider pressure record holds that faction (written by the mod's own refresh); after a save and reload every mark's def,
    craft, maker, subject, variant and wall side are equal and the record still holds the faction with the same standing count. Control:
    the same save with every mark stripped (jawa/destroy_batch Filth on each mark's cell) and reloaded reads every mark missing and the
    record lifted, so the reload check fails a save without Graffiti's data. Restore: the runner reuses a Playing map (run each chain fresh: scenes/run_fresh_each.py); the scene saves
    are disposable files."""
    x, z = t.anchor
    rows, faction, rec = {}, None, {}
    with t.component("site_ready_marks_survive_reload"):
        _need_pressure("the pressure record across a reload")
        # the colony's own wall and mark first, the held exit last: _prep_site clears a 40-cell square, and run after the exit it took
        # the room's tagged walls and their marks with it (visit 1 on ArchBig, 2026-12-06: the record read standing 0 with 1 mark left)
        _site_start(t)
        _hold_free_painters(t)          # a free colonist's Tag_C beside the order's cell; the order then painted nothing (visit 1, 2026-12-06)
        _prep_site(t, 40)
        _wall_run(t, x - 8, z - 20, 17)
        t.bridge_call("jawa/map_commit")
        _recruit(t, "GrfKeep", PLAIN, 10)
        _no_cleaning(t)
        _order_mark(t, "GrfKeep", PLAIN_ORDER_DEF, "", x, z - 21)
        faction, tags, _ = _held_exit(t, "site_ready_marks_survive_reload", n=3, clean_site=False)   # GrfKeep's mark stays
        if t._guard():
            _prefresh(t)
            rec = _pread(t, faction)
            rows = _mark_rows(t)
            if rec.get("pressured") != "True" or len(rows) < 2:
                raise ExpectationFailed("SITE: the record %r, %d mark(s) standing: nothing to carry across a reload" % (rec, len(rows)))
            t._current.detail = "%d marks; %s %r" % (len(rows), faction, rec)

    with t.component("marks_and_record_equal_after_reload"):
        _reload(t, MARKS_RELOAD_SAVE)
        if t._guard():
            # Read the loaded entry first. Refresh would recreate a missing entry from the surviving tags.
            rec2 = _pread(t, faction)
            after = _mark_rows(t)
            changed = {c: (rows[c], after.get(c)) for c in rows if after.get(c) != rows[c]}
            if changed or len(after) != len(rows):
                raise ExpectationFailed("after the reload %d of %d marks; changed (before, after) %s" % (len(after), len(rows), changed))
            if rec2.get("pressured") != "True" or rec2.get("standing") != rec.get("standing"):
                raise ExpectationFailed("the pressure record across the reload: before %r, after %r" % (rec, rec2))
            # The letter counter starts at zero on load. A periodic refresh that rebuilt the entry
            # before the first read would already have announced the claim again.
            refreshed = _prefresh(t)
            if refreshed.get("letters") != "0":
                raise ExpectationFailed("pressure should resume without a new claim letter after reload: %r" % refreshed)
            t._current.detail = "%d marks equal; record %r" % (len(after), rec2)

    with t.component("control_stripped_save_fails_reload_check"):
        if t._guard():
            t.bridge_call("jawa/destroy_batch", rects=";".join("%d,%d,1,1" % c for c in rows), categories="Filth")
            t.bridge_call("rimworld/save_game", saveName=MARKS_STRIPPED_SAVE)
            _load(t, MARKS_STRIPPED_SAVE)
            after = _mark_rows(t)
            _prefresh(t)
            rec3 = _pread(t, faction)
            lost = sorted(set(rows) - set(after))
            if len(lost) != len(rows) or rec3.get("pressured") != "False":
                raise ExpectationFailed("the stripped save reloads %d of %d marks and record %r: the reload check would not fail it" % (len(after), len(rows), rec3))
            t._current.detail = "stripped: %d of %d marks missing, record %r" % (len(lost), len(rows), rec3)


BREACH_READS = 10         # the acceptance count of RIMMANDRAKE_WIDEN_GRAFFITI_BREACH_LURE_OFF_PATH_WALL_NEVER_PICKED: every read, not a share


@suite.chain("scene_breach_pick_read")
def scene_breach_pick_read(t):
    """sc_breach_pick_read (inv_breach_bias, stands_alone_settings; split from sc_breach_bias_raid): BreachingGrid.FindBuildingToBreach, which
    BreachBiasHookMod postfixes, is read toward the site's closed room with a warning glyph on its wall away from the straight path
    (RM_GraffitiProof.BreachPick): with the bias on it picks beside the glyph, with it off the plain pick. Control: the same wall with the
    glyph removed, bias on, gives the plain pick, which rules out the wall chosen for a reason other than the lure. No raid is sent.
    Restore: the runner reuses a Playing map (run each chain fresh: scenes/run_fresh_each.py); the probe puts the setting back."""
    with t.component("site_ready_breach_pick_read"):
        _site_start(t)

    # independent: each BreachPick call builds its own site, glyph and grids and sets the bias itself; nothing of site_ready is read
    with t.component("bias_on_picks_glyph_wall_off_plain", independent=True):
        # BREACH_READS reads on one map, each from a new grid (vanilla's path is random per grid): the bias-on pick lies beside the glyph
        # (the 3x3 where the hook looks) in every read; the bias-off pick from the same grid is the plain pick, never 'none', and lies
        # away from the glyph in at least one read (else the reads cannot tell the lure from the path).
        reads = []
        for _ in range(BREACH_READS):
            bp = _breach_pick(t)
            if not bp:
                break
            reads.append(bp)
        if t._guard() and reads:
            missed = [r["line"] for r in reads if not r["onBeside"]]
            if missed:
                raise ExpectationFailed("breach bias on, the pick is not beside the glyph in %d of %d reads: %s"
                                        % (len(missed), len(reads), missed[0]))
            if any(r["off"] == "none" for r in reads):
                raise ExpectationFailed("breach bias off, no pick at all: %s" % [r["line"] for r in reads if r["off"] == "none"][0])
            if all(r["offBeside"] for r in reads):
                raise ExpectationFailed("breach bias off picks beside the glyph in every read: the reads cannot tell the lure: %s"
                                        % reads[0]["line"])
            t._current.detail = "%d of %d reads beside the glyph with the bias on; e.g. %s" % (len(reads), len(reads), reads[0]["line"])

    # independent: BreachPick noglyph rebuilds its own site, clears the glyph cell and sets the bias itself
    with t.component("control_no_glyph_plain_pick", independent=True):
        nb = _breach_pick(t, "noglyph")
        if t._guard() and nb:
            if nb["on"] != nb["off"] or nb["on"] == "none":
                raise ExpectationFailed("no glyph on the wall, bias on moves the pick from the same grid's plain pick: %s" % nb["line"])
            t._current.detail = nb["line"]
