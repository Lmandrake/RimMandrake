"""Graffiti's site preconditions for the northstar driver (trial plan section 3.13).
`preflight(s) -> [str]`: every failed precondition, empty = clean. Dev tooling, never deployed.
Built only from northstar_driver.site primitives (existing bridge tools). Preconditions that need a
tool that does not exist yet are listed in northstar_driver.site.NEEDED_TOOLS, not faked here."""
from northstar_driver import site

SETTINGS = "RimMandrake.Graffiti.RM_GraffitiSettings"
DEFAULTS = {"paintingEnabled": True, "paintIntervalTicks": 250, "viewerReactionEnabled": True,
            "breachBiasEnabled": True, "raidExitTaggingEnabled": True, "autoCleanProtectionEnabled": True,
            # the social layer and its messages (RM_GraffitiMod.cs): off unseen, a scene of viewers and answers reads nothing
            "socialEnabled": True, "socialMessagesEnabled": True,
            # raider pressure (RaiderPressure.cs): on, mode 0 = larger, push = RM_GraffitiKernel.PushDefault
            "raiderPressureEnabled": True, "raiderPressureMode": 0, "raiderPressurePush": 1.5,
            # 0.3.x: factions remember insults, blood lures, luminous marks, a second look per mark
            "factionMemoryEnabled": True, "raiderLuresEnabled": True, "luminousEnabled": True, "secondLooksEnabled": True}
SITE = (60, 60, 80, 80)     # carved at the map centre by the suite; checked for filth here


def preflight(s):
    bad = []
    try:
        mm = s.call("jawa/map_info") or {}
        if min(mm.get("sizeX") or 0, mm.get("sizeZ") or 0) < 150:
            bad.append("map_size: both axes must be >= 150, got %sx%s" % (mm.get("sizeX"), mm.get("sizeZ")))
    except Exception as ex:
        bad.append("map_size: %s" % ex)
    try:
        site.dlc_status(s)
    except Exception as ex:
        bad.append("dlc_status: %s" % ex)
    try:
        wrong = site.read_settings(s, SETTINGS, DEFAULTS)
        if wrong:
            bad.append("settings_defaults: not at shipped defaults: %s" % wrong)
    except Exception as ex:
        bad.append("settings_defaults: %s" % ex)
    try:
        site.weather_lock(s, "Clear")
    except Exception as ex:
        bad.append("weather: %s" % ex)
    return bad
