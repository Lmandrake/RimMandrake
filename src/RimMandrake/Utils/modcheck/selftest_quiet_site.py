"""Offline selftest for modcheck.quiet_site against rimdrive.fake.FakeWorld (+ the two companion/UI tools it adds).

Asserts what the WORLD looks like afterwards, with a negative control per check. Run: python3 selftest_quiet_site.py
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

import quiet_site as Q                                 # noqa: E402
from rimdrive.fake import FakeWorld, pawn_row, hediff  # noqa: E402

_results = []


def check(name, cond, detail=""):
    _results.append((name, bool(cond)))
    print("%s %s%s" % ("ok  " if cond else "FAIL", name, ("  -- " + detail) if (detail and not cond) else ""))


class ToxFake(object):
    """Mixin: weather_get/game_condition/set_gas/terrain tools for the toxic-source control."""

    def _t_jawa_weather_get(self, **_):
        return {"success": True, "conditions": list(self.conds)}

    def _t_jawa_game_condition(self, action=None, condition=None, **_):
        self.conds = [c for c in self.conds if c["def"] != condition]
        return {"success": True}

    def _t_jawa_set_gas(self, action=None, gasType=None, **_):
        self.gas_cleared.append(gasType)
        return {"success": True}

    def _t_jawa_get_terrain_batch(self, rects=None, **_):
        x, z, w, h = [int(v) for v in rects.split(",")]
        return {"success": True, "ops": ";".join("%s:%d,%d,1,1" % (self.terr.get((i, j), "Soil"), i, j)
                                                for i in range(x, x + w) for j in range(z, z + h))}

    def _t_jawa_set_terrain_batch(self, ops=None, **_):
        for tok in ops.split(";"):
            n, c = tok.split(":")
            i, j = [int(v) for v in c.split(",")[:2]]
            self.terr[(i, j)] = n
        return {"success": True}


class SiteFake(ToxFake, FakeWorld):
    """FakeWorld + jawa/quiet_site, a force-pause window stack and a clickable UI layout."""

    def __init__(self, **kw):
        FakeWorld.__init__(self, **kw)
        self.conds = []
        self.gas_cleared = []
        self.terr = {}
        self.structs = [{"id": "Hive1", "def": "Hive", "dormant": True}, {"id": "GlowPod1", "def": "GlowPod"},
                        {"id": "Mast1", "def": "RM_AerialMast"}]
        self.letters = [{"id": "VoidMonolith1", "def": "VoidMonolith", "label": "Fallen monolith", "sent": False}]
        self.wins = []
        self.wid0 = 30

    def _t_jawa_quiet_site(self, action="status", clearThreats=False, keepDefs=None, proximityLetters=False):
        keep = set((keepDefs or "").split(",")) - {""}
        removed = []
        if action == "apply" and clearThreats:
            removed = [t for t in self.structs if t["def"] not in keep]
            self.structs = [t for t in self.structs if t["def"] in keep]
        before = [dict(l) for l in self.letters]
        if action == "apply" and proximityLetters:
            for l in self.letters:
                l["sent"] = True
        threats = [dict(t, kept=t["def"] in keep) for t in self.structs]
        after = len([t for t in threats if not t["kept"]])
        return {"success": True, "threats": threats, "removed": removed, "errors": [], "threatsAfter": after,
                "kept": len(threats) - after,
                "letters": [{"def": b["def"], "label": b["label"], "sentBefore": b["sent"], "sentAfter": l["sent"]}
                            for b, l in zip(before, self.letters)],
                "lettersUnsentAfter": len([l for l in self.letters if not l["sent"]])}

    def _t_jawa_set_draft(self, pawnId=None, drafted=True, **_):
        if pawnId in self.pawns:
            self.pawns[pawnId]["drafted"] = drafted
        return {"success": pawnId in self.pawns, "drafted": drafted}

    def _t_jawa_window_list_close(self, action="list", typeName=None, closeAll=False, **_):
        if action == "close":
            hit = [w for w in self.wins if typeName.lower() in w.lower()]
            if not hit or (len(hit) > 1 and not closeAll):       # the tool refuses to guess between two windows
                return {"success": False, "message": "%d windows match %r" % (len(hit), typeName)}
            self.wins = [w for w in self.wins if w not in hit]
            return {"success": True, "closedCount": len(hit)}
        return {"success": True, "windows": [{"type": w, "forcePause": True, "ID": self.wid0 + i}
                                             for i, w in enumerate(self.wins)]}

    def _t_rimworld_get_ui_layout(self, **_):
        if not self.wins:
            return {"success": True, "surfaces": []}
        return {"success": True, "surfaces": [{"type": self.wins[0], "elements": [
            {"label": "Spawn faction", "targetId": "btn-spawn"}, {"label": "Do nothing", "targetId": "btn-skip"},
            # VEF's Ignore: the only answer the save keeps (NewFactionSpawningState); 'Do nothing' (Skip) keeps nothing,
            # so every later load of the save asks again (LeaningScrub keepers, Steve3 2026-12-14: 17 dialogs each)
            {"label": "Don't ask for this faction again", "targetId": "btn-nothing"}]}]}

    def _t_rimworld_click_ui_target(self, targetId=None, **_):
        if targetId == "btn-nothing" and self.wins and not getattr(self, "stuck", False):
            self.wins.pop(0)
            self.wid0 += 1                          # the next dialog is a NEW window (VEF: one at a time)
            return {"success": True}
        if targetId == "btn-nothing":
            return {"success": True}                # clicked, but the window ignores it
        return {"success": False, "message": "no such target"}


def world():
    w = SiteFake(pawns=[pawn_row("Col1"), pawn_row("Col2"),
                        pawn_row("Megapede1", kind="VFEI2_Megapede", faction="Insect", is_player=False, hostile=True,
                                 intelligence="Animal")])
    w.queue = [{"defName": "StrangerInBlackJoin", "fireTick": 180}, {"defName": "RM_TestOwnIncident", "fireTick": 500}]
    return w


def mutations(w):
    return [c for c in w.calls if c[0] in ("jawa/debug_settings",) and c[1].get("action") == "set"
            or c[0] in ("jawa/quiet_site",) and c[1].get("action") == "apply"]


def main():
    # 1. integration suite: nothing applied, said so
    w = world()
    qs = Q.QuietSite(w, suite="integration", row="int")
    queue_before = [dict(incident) for incident in w.queue]
    rc = qs.apply()
    check("integration preserves queued incidents", w.queue == queue_before, str(w.queue))
    check("integration applies no control", not mutations(w) and rc["controls"] == [], str(mutations(w)))
    try:
        Q.QuietSite(w, suite="integration", controls=["storyteller_off"])
        check("integration refuses controls", False)
    except ValueError:
        check("integration refuses controls", True)

    # 2. isolated: storyteller off, threats gone except keep_defs, letters sent, hostiles gone, every control declared
    w = world()
    qs = Q.QuietSite(w, suite="isolated", keep_defs=["RM_AerialMast"], row="iso")
    rc = qs.apply()
    check("storyteller read back off", w.debug["enableStoryteller"] is False)
    check("hive + glowpod removed, mod-under-test mast kept",
          [t["def"] for t in w.structs] == ["RM_AerialMast"], str(w.structs))
    check("monolith proximity letter marked sent", all(l["sent"] for l in w.letters))
    alive_hostile = [p for p in w.pawns.values() if p.get("hostile") and not p.get("dead")]
    check("megapede removed", not alive_hostile, str(alive_hostile))
    check("every control carries a hides column", all(c["hides"] for c in rc["controls"]) and len(rc["controls"]) == 9)
    check("queue cleared at apply incl. the stranger", not any(q["defName"] == "StrangerInBlackJoin" for q in w.queue))

    # 3. drain removes ONLY the declared queued incident, at every chunk
    w.queue = [{"defName": "StrangerInBlackJoin", "fireTick": 900}, {"defName": "RM_TestOwnIncident", "fireTick": 950}]
    acts = qs.drain(tick=720)
    check("drain removed StrangerInBlackJoin", [q["defName"] for q in w.queue] == ["RM_TestOwnIncident"], str(w.queue))
    check("drain recorded with its tick", any(a.get("control") == "queue_drain" and a["tick"] == 720 for a in acts))
    # negative control: a profile without queue_drain leaves it
    w2 = world()
    q2 = Q.QuietSite(w2, suite="isolated", controls=["random_events_off"])
    q2.apply()
    w2.queue = [{"defName": "StrangerInBlackJoin", "fireTick": 900}]
    q2.drain()
    check("negative: no queue_drain control leaves the stranger", len(w2.queue) == 1)

    # 4. modal broker: five VEF knocks answered 'Don't ask for this faction again'; an unknown force-pause window blocks
    w.wins = ["VEF.Factions.Dialog_NewFactionSpawning"] * 5
    qs.sleep = lambda t: None
    m = qs.modals()
    check("five faction dialogs answered", len(m["handled"]) == 5 and not w.wins, str(m))
    check("each faction dialog is answered with the one answer the save keeps",
          all(h["handler"] == "click Don't ask for this faction again" for h in m["handled"]), str(m))
    lag = world()
    lq = Q.QuietSite(lag, suite="isolated", controls=["modal_broker"])
    lq.sleep = lambda t: None
    lag.wins = ["VEF.Factions.Dialog_NewFactionSpawning"] * 5
    pending = []
    real_click = lag._t_rimworld_click_ui_target
    real_list = lag._t_jawa_window_list_close

    def lag_click(targetId=None, **_):
        pending.append([targetId, 0])
        return {"success": True}

    def lag_list(action="list", **_):
        for p in pending:                              # a click is processed only on the SECOND read after it
            p[1] += 1
        while pending and pending[0][1] >= 2:
            real_click(targetId=pending.pop(0)[0])
        return real_list(action)
    lag._t_rimworld_click_ui_target = lag_click
    lag._t_jawa_window_list_close = lag_list
    lm = lq.modals()
    check("lagging clicks: five dialogs need exactly five clicks", len(lm["handled"]) == 5 and not lag.wins
          and not lq.problems, "%d clicks, left %s, %s" % (len(lm["handled"]), lag.wins, lq.problems))
    ch = world()
    cq = Q.QuietSite(ch, suite="isolated", controls=["modal_broker"])
    cq.sleep = lambda t: None
    ch.wins = ["VEF.Factions.Dialog_NewFactionSpawning"] * 20      # shown one at a time: count never drops
    real_list2 = ch._t_jawa_window_list_close
    ch._t_jawa_window_list_close = lambda action="list", **_: dict(real_list2(action), windows=real_list2(action)["windows"][:1])
    cm = cq.modals()
    check("one-at-a-time chain of 20 answered with 20 clicks", len(cm["handled"]) == 20 and not ch.wins and not cq.problems,
          "%d clicks, %d left, %s" % (len(cm["handled"]), len(ch.wins), cq.problems))
    st = world()
    sq = Q.QuietSite(st, suite="isolated", controls=["modal_broker"])
    sq.sleep = lambda t: None
    st.wins = ["VEF.Factions.Dialog_NewFactionSpawning"]
    st.stuck = True
    sq.modals()
    clicks = [c for c in st.calls if c[0] == "rimworld/click_ui_target"]
    check("a window that ignores its handler escalates after ONE click",
          len(clicks) == 1 and sq.problems and "still open after its handler" in sq.problems[0],
          "%d clicks, %s" % (len(clicks), sq.problems))
    # The full list's first map (ArchSmall 2026-12-23) opens both "mod features" windows together; the calm refused NOT_CALM.
    for label, wins in (
        ("the two mod-features windows are closed, with no click",
         ["VEF.Dialog_ModFeatures", "VEF.Dialog_ModFeaturesDismissHelp"]),
        ("mod-features dismiss-help alone is closed, with no click",
         ["VEF.Dialog_ModFeaturesDismissHelp"]),
        ("mod-features windows in reversed stack order are closed, with no click",
         ["VEF.Dialog_ModFeaturesDismissHelp", "VEF.Dialog_ModFeatures"]),
    ):
        mf = world()
        mq = Q.QuietSite(mf, suite="isolated", controls=["modal_broker"])
        mq.sleep = lambda t: None
        mf.wins = list(wins)
        mm = mq.modals()
        check(label, not mf.wins and mm["handled"] and not mm["unknown"]
              and not mq.problems and not [c for c in mf.calls if c[0] == "rimworld/click_ui_target"],
              "%s %s" % (mm, mq.problems))
    w.wins = ["Dialog_SomethingUnknown"]
    qs.problems = []
    m = qs.modals()
    check("unknown force-pause window is captured, not closed",
          w.wins == ["Dialog_SomethingUnknown"] and m["unknown"] and qs.problems, str(m))
    # HARNESS_REPAIR_CAUSE_4C678AD7 (SteveDesktop 2026-12-07, RimBridgeServer 2.3.0 on RimWorld 1.7): get_ui_layout
    # returned success=False ('Timed out waiting 2000ms for a UI surface to draw.') and _click_label discarded it as
    # "no UI target labelled 'Do nothing'". Surface the bridge error directly.
    to = world()
    tq = Q.QuietSite(to, suite="isolated", controls=["modal_broker"])
    tq.sleep = lambda t: None
    to.wins = ["VEF.Factions.Dialog_NewFactionSpawning"]
    to._t_rimworld_get_ui_layout = lambda **_: {
        "success": False,
        "message": "Timed out waiting 2000ms for a UI surface to draw. Open a dialog, main tab, or selected gizmo grid and retry.",
    }
    tq.modals()
    check("failed get_ui_layout surfaces bridge error instead of missing button label",
          tq.problems and "get_ui_layout failed" in tq.problems[0] and "Timed out waiting 2000ms" in tq.problems[0]
          and "no UI target labelled" not in tq.problems[0], str(tq.problems))

    # 5. support guard: refused on a health row, records harm BEFORE repair on a liquids row
    try:
        Q.QuietSite(world(), suite="isolated", protect_support=True, topic="health")
        check("guard refused for topic health", False)
    except ValueError:
        check("guard refused for topic health", True)
    try:
        Q.QuietSite(world(), controls=["support_guard"], topic="health")
        check("explicit support_guard refused for topic health", False)
    except ValueError:
        check("explicit support_guard refused for topic health", True)
    w = world()
    qs = Q.QuietSite(w, suite="isolated", protect_support=True, topic="liquids", support_ids=["Col1"])
    qs.apply()
    w.pawns["Col1"]["health"]["hediffs"].append(hediff("Heatstroke", None))
    acts = qs.drain(tick=3000)
    g = [a for a in acts if a.get("control") == "support_guard"]
    check("guard recorded harm before repair", g and g[0]["harmBeforeRepair"] == [("Col1", "Heatstroke/None")], str(acts))
    check("guard repaired heatstroke",
          not any(h["def"] == "Heatstroke" for h in w.pawns["Col1"]["health"]["hediffs"]))
    w.pawns["Col2"]["health"]["hediffs"].append(hediff("Heatstroke", None))
    qs.drain()
    check("negative: non-support colonist not repaired",
          any(h["def"] == "Heatstroke" for h in w.pawns["Col2"]["health"]["hediffs"]))

    # 6. verify reads the game
    w = world()
    qs = Q.QuietSite(w, suite="isolated")
    qs.apply()
    v = qs.verify()
    check("verify: quiet after apply", v["quiet"] and v["threatStructures"] == 0, str(v))
    w.structs.append({"id": "Hive2", "def": "Hive", "dormant": True})
    v = qs.verify()
    check("negative: a new dormant hive breaks quiet", not v["quiet"] and v["dormantThreats"] == 1, str(v))
    qs.restore()
    check("restore puts the storyteller back", w.debug["enableStoryteller"] is True)

    # 7. arrivals after apply (TESTENV_MEGAPEDE_HARDEN_GATECRASHER): a Megapede + a new hive appearing mid-run are removed
    #    at the next drain AND recorded; a profile without the controls leaves them (negative control)
    w = world()
    qs = Q.QuietSite(w, suite="isolated")
    qs.apply()
    w._t_jawa_spawn_pawn(kindDef="VFEI2_Megapede", x=5, z=5, faction="hostile", count=1)
    w.structs.append({"id": "Hive9", "def": "Hive", "dormant": True})
    acts = qs.drain(tick=1200)
    arr = [a for a in acts if a.get("control") == "arrival_sweep"]
    check("arrival: hostile + hive removed at the next drain",
          not [p for p in w.pawns.values() if p.get("hostile") and not p.get("dead")] and not w.structs, str(w.structs))
    check("arrival: both recorded with tick and ticket hint",
          sorted(a["kind"] for a in arr) == ["hostile_pawns", "threat_structures"] and all(a["tick"] == 1200 for a in arr)
          and len(qs.receipt()["arrivals"]) == 2, str(arr))
    w3 = world()
    q3 = Q.QuietSite(w3, suite="isolated", controls=["random_events_off"])
    q3.apply()
    w3.structs.append({"id": "Hive9", "def": "Hive"})
    q3.drain()
    check("negative: no threat control, no sweep", len(w3.structs) == 4, str(w3.structs))

    # 8. SeasonalFlooding is drained like the stranger (TESTENV_FLOODS_HARDEN_SEASON_CRASHES_PARTY)
    w = world()
    qs = Q.QuietSite(w, suite="isolated", controls=["queue_drain"])
    qs.apply()
    w.queue = [{"defName": "SeasonalFlooding", "fireTick": 400}, {"defName": "RM_TestOwnIncident", "fireTick": 500}]
    qs.drain()
    check("seasonal flooding drained, own incident kept", [q["defName"] for q in w.queue] == ["RM_TestOwnIncident"], str(w.queue))

    # 9. nobody home (TESTENV_TRIALSITE_DIAGNOSE_NOBODY_HOME): a pawn-less fixture is NOT quiet; ensure_colonists fixes it
    w = SiteFake(pawns=[])
    w.structs = []
    qs = Q.QuietSite(w, suite="isolated", controls=["random_events_off"])
    v = qs.verify()
    check("verify: zero living colonists is not quiet", v["livingColonists"] == 0 and not v["quiet"], str(v))
    r = Q.ensure_colonists(w, count=3)
    v = qs.verify()
    check("ensure_colonists spawns 3 drafted colonists", r["spawned"] == 3 and not r["problems"] and v["livingColonists"] == 3
          and v["quiet"] and all(p.get("drafted") is True for p in w.pawns.values()), str(r))
    check("ensure_colonists is a no-op when enough are home", Q.ensure_colonists(w, count=3)["spawned"] == 0)

    # 10. toxic sources (TESTENV_TOXIC_DIAGNOSE_RIVER_SITE_SNIFFLES): conditions, gas, polluted cells near a colonist
    w = world()
    cx, cz = int(w.pawns["Col1"]["x"]), int(w.pawns["Col1"]["z"])
    w.conds = [{"def": "ToxicFallout", "label": "Toxic fallout"}, {"def": "WeatherController", "label": "Forced weather"},
               {"def": "WeatherController", "label": "Forced weather"}]
    w.terr = {(cx + 1, cz): "PollutedSoil", (cx, cz + 2): "PollutedSoil", (cx + 40, cz): "PollutedSoil"}
    qs = Q.QuietSite(w, suite="isolated", controls=["toxic_sources_cleared"])
    tx = qs.apply()["controls"][0]["readBack"]
    check("toxic: condition ended, forced-weather stack counted", [c["def"] for c in w.conds] == ["WeatherController"] * 2
          and tx["stackedWeatherControllers"] == 2 and tx["conditionsEnded"][0]["ok"], str(tx))
    check("toxic: ToxGas cleared", w.gas_cleared == ["ToxGas"] and tx["gasCleared"] == ["ToxGas"], str(tx))
    check("toxic: polluted cells near the colonist repainted and read back, far cell untouched",
          tx["pollutedRepainted"] == 2 and tx["pollutedLeft"] == 0 and w.terr[(cx + 1, cz)] == "Soil"
          and w.terr[(cx + 40, cz)] == "PollutedSoil", str(tx) + str(w.terr))
    w = world()
    qs = Q.QuietSite(w, suite="isolated", controls=["random_events_off"])
    qs.apply()
    check("negative: toxic control not requested -> no gas call", w.gas_cleared == [])

    # 11. settle(): an entity spawn after setup is swept and recorded with its origin; a quiet map settles
    w = world()
    qs = Q.QuietSite(w, suite="isolated", controls=["hostiles_removed", "random_events_off"])
    qs.apply()
    r = qs.settle(max_ticks=240, chunk=60)
    check("settle: quiet map settles in 3 chunks with no arrivals", r["settled"] and r["arrivals"] == 0 and r["ticks"] == 180, str(r))
    w.pawns["Toughspike1"] = pawn_row("Toughspike1", kind="Toughspike", faction="Entities", is_player=False, hostile=True,
                                      intelligence="ToolUser")
    r = qs.settle(max_ticks=600, chunk=60)
    arr = qs.receipt()["arrivals"]
    check("settle: late entity swept, recorded with faction, then settles", r["arrivals"] == 1 and r["settled"]
          and arr and arr[0]["arrived"][0][2] == "Entities" and "Toughspike1" not in w.pawns, str(r) + str(arr))

    bad = [n for n, ok in _results if not ok]
    print("%d/%d passed" % (len(_results) - len(bad), len(_results)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
