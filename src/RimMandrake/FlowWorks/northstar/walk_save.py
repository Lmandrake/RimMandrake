"""Load the named save a FlowWorks live check reads its stations from (scene walk 2026-12-15).

PIT_LOOK_1114_LIVE reads the stations of SITTING_20261114_PIT_FIXES and WATER_ONE_SURFACE_LIVE those of
FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957, by fixed squares. Neither loaded its save: run on any other map, the
squares hold other ground and the rows measure nothing of the claim. Both saves record mods outside flowworks_list
(SITTING_20261114_PIT_FIXES: 7), so the load ignores the mod header; the check's own reads decide. A load of a save
whose factions the list lacks opens one VEF.Factions.Dialog_NewFactionSpawning per faction, stacked over the map (live
2026-12-15: they covered every capture); this closes them, a bounded number of times.

    load(call, name) -> {"save", "loaded", "load_s", "dialogsClosed", "problem"}

`call(tool, args_dict) -> dict` is the caller's bridge call.
"""
import time

FACTION_DIALOG = "VEF.Factions.Dialog_NewFactionSpawning"
MAX_DIALOGS = 40     # one per faction the save holds and the list lacks; the walk saves hold fewer than 10 (danger: a loop
                     # on a close that reports success and leaves the window open)


def load(call, name, max_dialogs=MAX_DIALOGS):
    rec = {"save": name, "loaded": False, "dialogsClosed": 0, "problem": None}
    t0 = time.time()
    r = call("rimworld/load_game_ready", {"saveName": name, "ignoreModCompatibility": True}) or {}
    rec["load_s"] = round(time.time() - t0, 1)
    if r.get("success") is not True:
        rec["problem"] = "load_game_ready %s: %s" % (name, str(r.get("message") or r)[:300])
        return rec
    rec["loaded"] = True
    for _ in range(max_dialogs):
        c = call("jawa/window_list_close", {"action": "close", "typeName": FACTION_DIALOG}) or {}
        # WindowListClose returns a specific failure when no matching window remains.
        if c.get("success") is False and c.get("message") == f"No open window's type name contains '{FACTION_DIALOG}'.":
            break
        count = c.get("closedCount")
        if c.get("success") is not True or type(count) is not int or count < 0:
            rec["problem"] = "window_list_close: %s" % str(c)[:300]
            break
        if count == 0:
            break
        rec["dialogsClosed"] += count
    else:
        rec["problem"] = "%s still open after %d closes" % (FACTION_DIALOG, max_dialogs)
    return rec
