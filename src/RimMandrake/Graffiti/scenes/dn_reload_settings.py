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
    IDEO_REMOVE_ITEM,
    SETTINGS,
    SUITE_TOGGLES,
    SWITCHES,
    VANDAL_DEF,
    VARIANT_ITEM,
    _breach_pick,
    _cast,
    _classic,
    _flip,
    _graffiti_errors,
    _mark_rows,
    _near,
    _need_pressure,
    _no_cleaning,
    _order_mark,
    _ppoints,
    _prep_site,
    _pset,
    _raid_start,
    _reload,
    _settle_painter,
    _site_start,
    _wall_run,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)

@suite.chain("scene_settings_each_switch")
def scene_settings_each_switch(t):
    """sc_settings (stands_alone_settings, inv_settings, inv_standalone): marks painted with ideoligions off keep def, craft, wall side and
    subject across a save and reload; then each switch off stops only its own behaviour and, back on (the control), it returns.
    paintIntervalTicks is a number, not a switch: preflight holds it at its shipped value. breachBiasEnabled's behaviour is
    sc_breach_bias_raid's reader (_breach_pick); the raider-pressure switch is PRESSURE_ITEM's. Restore: the runner destroys the quicktest
    map; the classic flag is set back."""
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
        _order_mark(t, "GrfSetA", VANDAL_DEF, "GrfSetB", *cells[0])     # about a colonist: a subject to carry over
        _order_mark(t, "GrfSetB", VANDAL_DEF, "", *cells[1])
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
            raise ExpectationFailed("MISSING TOOL: no probe reads Filth_Mark.variant (scribed as rmMarkVariant, Filth_Mark.cs:304; "
                                    "RM_GraffitiSocialProof.Marks leaves it out), so 'variant equal before and after reload' is unread; "
                                    "filed as %s" % VARIANT_ITEM)

    with t.component("switch_breachBiasEnabled_off_stops_it", toggle="breachBiasEnabled"):
        _breach_pick(t, "breach bias's own behaviour (sc_breach_bias_raid)")

    with t.component("switch_raider_pressure_off_stops_it"):
        _need_pressure("the raider-pressure switch, its sooner-or-larger mode and push size")
        if t._guard():
            start = _pset(t, "")
            a, tg = _raid_start(t, "switch_raider_pressure_off")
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


@suite.chain("scene_ideo_removed_save_reload")
def scene_ideo_removed_save_reload(t):
    """H1_IDEO_RELOAD (inv_standalone, stands_alone_settings): a mark records its maker's ideoligion (rmMarkMakerIdeo, Filth_Mark.cs:297);
    after the colony's ideoligion is removed, a save reloads with 0 Graffiti reference errors (held walk defect #1). Control: the mark
    still stands after the reload with its def and maker, so the error count reads a world that holds the mark. Removing an ideoligion
    waits on IDEO_REMOVE_ITEM. Restore: the runner destroys the quicktest map."""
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
        _order_mark(t, "GrfIdeo", VANDAL_DEF, "", *cell)
        if t._guard():
            before.update(_mark_rows(t).get(cell) or {})
            if not before:
                raise ExpectationFailed("RM_GraffitiSocialProof.Marks lists no mark at %s after the order" % (cell,))
            t._current.detail = "%s" % before

    with t.component("colony_ideo_removed"):
        if t._guard():
            raise ExpectationFailed("MISSING TOOL: no bridge tool or probe removes an ideoligion from Find.IdeoManager (jawa/ideo_* create, "
                                    "assign and edit; only start flow calls RemoveUnusedStartingIdeos), so the held walk defect cannot be "
                                    "staged; filed as %s" % IDEO_REMOVE_ITEM)

    errors = []
    with t.component("save_reloads_zero_graffiti_reference_errors"):
        _graffiti_errors(t)                                  # drain what the staging logged: only the reload's lines count
        _reload(t)
        errors = _graffiti_errors(t) if t._guard() else []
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
