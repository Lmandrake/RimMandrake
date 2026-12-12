"""Stages the map live_tree_crowns.py runs on: a fresh flat TemperateForest map at mid sun (it uses the current map)."""
import sys
sys.path.insert(0, "src/RimMandrake/CreatureBehaviors"); sys.path.insert(0, "src/RimMandrake/Utils")
import live_direct_sun_angle as A
import live_direct_sun_scenes as S
from modcheck import TestContext
from northstar_driver.session import FastSession
with FastSession(strict=False, focus=False) as s:
    S.drop_maps(s); t = TestContext(s); S.bind(t)
    mi = S.map_at(s, S.E_MID, "TemperateForest"); A.hold_sky_clear(s, "crowns")
    print("crowns map tile", mi.get("tile"), "size", mi.get("sizeX"), "E", S.assert_fixed_sun(s)[0])
