"""Planted fault for a DirectSun scene: runs <scene> with one settings row off (the mechanism its bar claims), prints
the verdicts, then puts the row back on. Usage: ds_planted.py <scene> <row>"""
import sys, json
sys.path.insert(0, "src/RimMandrake/CreatureBehaviors"); sys.path.insert(0, "src/RimMandrake/Utils")
import live_direct_sun_scenes as S
from modcheck import TestContext
from northstar_driver.session import FastSession
scene, row = sys.argv[1], sys.argv[2]
val, back = (sys.argv[3], sys.argv[4]) if len(sys.argv) > 4 else (False, True)
chains = dict(S.suite.chains)
with FastSession(strict=False, focus=False) as s:
    S.drop_maps(s)
    t = TestContext(s); S.bind(t)
    S.set_rows(t, **{row: val})
    try:
        chains[scene](t)
    finally:
        t2 = TestContext(s); S.bind(t2); S.set_rows(t2, **{row: back})
    for c in t.components:
        print("%s %s %s" % (c.verdict, scene + "/" + c.name, str(c.detail or "")[:200]), flush=True)
    print("PLANTED %s=%s restored %s" % (row, val, back))
