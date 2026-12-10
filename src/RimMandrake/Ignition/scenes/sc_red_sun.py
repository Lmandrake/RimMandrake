"""Ignition scene sc_red_sun, bar red_sun: "A player sees the sky and light on water warm toward red as smoke thickens and
clear as the pall disperses."

Staged (by daylight: the staged rows read Direct Sun, so a night start is INVALID): fixed geometry -- a sunlit shallow-water
patch (the lit highlight) and a matched water patch under RM_IgnitionFixture_ShadeCanopy (the shaded reference); a real
pall from RM_IgnitionFixture_PallScript (a broad pall aloft, 61 x 61 cells of the Overhead layer: none to +900, low to
+2400, high to +4800, none after) on the light path; the sky follows the pall's cover of the map's sky
(RM_SkyKernel.PallCover; SkyTests sky/a_fire_bank_leaves_the_sky_readable_a_broad_pall_reddens_it reads this pall offline:
thick 0.64 to 0.73 over three winds); and the control's nominal smoky-weather trigger RM_IgnitionFixture_SmokyWeatherHeld,
held for the WHOLE session
(so the clear sample and the dispersed sample both have the trigger on and no pall). Four samples: clear (+600), mid
(+2100), thick (+4500) and dispersed (+9000).
Rows (each a clause of the scene's expect or control):
  staged_daylight     Direct Sun reads on the lit water at every sample and none on the shaded water
  staged_pall         the actual smoke at the source grows clear < mid < thick and falls after (dispersed < thick)
  density_follows     the optical density on the light path grows with the actual smoke and falls with it
  sky_warms           the sky's redness grows clear < mid < thick
  sky_tracks_density  across the four samples the redness orders exactly as the optical density does
  sky_clears          the dispersed sky returns within one tenth of the thick sample's rise above clear
  trigger_alone_clear with the weather trigger held and no pall (the clear sample) the sky's redness is below one tenth
                      of the thick sample's (a scene choice: an order of magnitude below the effect)
  water_warms         the lit water's tint above the shaded reference grows clear < mid < thick
  water_tracks        the lit water's tint orders exactly as the optical density does
  water_returns       the lit water's tint above the reference returns within one tenth of its rise above clear
  water_not_uniform   at the thick sample the lit water is warmer than the shaded reference (no uniform recolour)
Not a row: "solar output and plant growth unchanged" -- both follow the sky glow, which the time of day moves between
samples, so a live comparison has no fixed reference; left to the offline kernel suites (red sun writes a tint, never glow).
Left to the fresh judge's look (shots): the amber-then-red sky and the water highlight.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_red_sun.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_red_sun.py --plant redSunEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "red_sun", "sc_red_sun", "redSunEnabled"
STATION = dict(size=(30, 20), margin=4)
# vanilla defs this scene stages, each read in the game's own Data/*/Defs XML on 2026-12-02 (RimSage was not available):
# WaterShallow (TerrainDef, Core), Wall and BlocksGranite (the anchor stub)
VANILLA_VERIFIED = {"WaterShallow", "Wall", "BlocksGranite"}
LIT, SHADED, PALL = (21, 6), (6, 6), (14, 14)
PALL_RING = [(PALL[0] + dx, PALL[1] + dz) for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
PHASES = (("clear", 600), ("mid", 2100), ("thick", 4500), ("dispersed", 9000))
ORDER = [p for p, _ in PHASES]


def contract():
    return K.standard_contract("the sky and lit water warm toward red as the pall thickens and clear as it disperses",
                               ["stub"])


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, terrain={
        "lit_water": dict(rect=(18, 3, 7, 7), terrain="WaterShallow"),
        "shaded_water": dict(rect=(3, 3, 7, 7), terrain="WaterShallow"),
    }, things={
        "canopy": dict(thing="RM_IgnitionFixture_ShadeCanopy", at=SHADED),
        "pall": dict(thing="RM_IgnitionFixture_PallScript", at=PALL),
        "trigger": dict(thing="RM_IgnitionFixture_SmokyWeatherHeld", at=(1, 1)),
        "stub": dict(thing="Wall", stuff="BlocksGranite", at=(1, 18)),
    })


def read_trial(s, rd):
    done = 0
    for phase, at in PHASES:
        K.play(s, at - done)
        done = at
        rd.map_field(phase + ".density", "palDensity")
        rd.map_field(phase + ".redness", "skyRedness")
        rd.map_field(phase + ".lit", "waterTint", LIT)
        rd.map_field(phase + ".shaded", "waterTint", SHADED)
        rd.map_field(phase + ".sun_lit", "directSun", LIT)
        rd.map_field(phase + ".sun_shaded", "directSun", SHADED)
        rd.cells(phase + ".smoke", "smokeOverhead", PALL_RING)   # the pall is aloft (the Overhead layer)
        rd.shot("shot." + phase, (0, 0, 30, 20), "red_sun_" + phase)
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _same_order(a, b):
    """Every pair that differs in `a` differs the same way in `b` (b orders as a does)."""
    n = len(a)
    return all((b[i] < b[j]) == (a[i] < a[j]) for i in range(n) for j in range(n) if a[i] != a[j])


def _returns_to_clear(clear, thick, dispersed):
    return abs(dispersed - clear) <= 0.1 * (thick - clear)


def decide(readings):
    R = K.Rows(readings)
    k = lambda f: ["%s.%s" % (p, f) for p in ORDER]
    R.staged("staged_daylight", "Direct Sun reads on the lit water at every sample and none on the shaded water",
             lambda *v: all(x > 0 for x in v[:4]) and all(x == 0 for x in v[4:]), *(k("sun_lit") + k("sun_shaded")))
    R.staged("staged_pall", "the actual smoke grows clear < mid < thick and falls after",
             lambda c, m, t, d: sum(c) < sum(m) < sum(t) and sum(d) < sum(t), *k("smoke"))
    R.check("density_follows", "the optical density on the light path orders as the actual smoke does",
            lambda *v: _same_order([sum(x) for x in v[:4]], v[4:]), *(k("smoke") + k("density")))
    R.check("sky_warms", "the sky's redness grows clear < mid < thick", lambda c, m, t: c < m < t,
            "clear.redness", "mid.redness", "thick.redness")
    R.check("sky_tracks_density", "across the four samples the redness orders as the optical density does",
            lambda *v: _same_order(v[:4], v[4:]), *(k("density") + k("redness")))
    R.check("sky_clears", "the dispersed sky returns within one tenth of its rise above clear", _returns_to_clear,
            "clear.redness", "thick.redness", "dispersed.redness")
    R.check("trigger_alone_clear", "with the weather trigger held and no pall the redness is below one tenth of the thick",
            lambda c, t: c < t / 10.0, "clear.redness", "thick.redness")
    rel = lambda p: ["%s.lit" % p, "%s.shaded" % p]
    R.check("water_warms", "the lit water's tint above the shaded reference grows clear < mid < thick",
            lambda cl, cs, ml, ms, tl, ts: cl - cs < ml - ms < tl - ts, *(rel("clear") + rel("mid") + rel("thick")))
    R.check("water_tracks", "the lit water's tint orders as the optical density does",
            lambda *v: _same_order(v[:4], v[4:]), *(k("density") + k("lit")))
    R.check("water_returns", "the lit water's tint above the reference returns within one tenth of its rise above clear",
            lambda cl, cs, tl, ts, dl, ds: _returns_to_clear(cl - cs, tl - ts, dl - ds),
            *(rel("clear") + rel("thick") + rel("dispersed")))
    R.check("water_not_uniform", "at the thick sample the lit water is warmer than the shaded reference",
            lambda l, s: l > s, "thick.lit", "thick.shaded")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {}
    for p, (dens, red, lit, sh, smoke) in zip(ORDER, ((0.0, 0.0, 0.0, 0.0, 0.0), (0.3, 0.25, 0.2, 0.02, 0.2),
                                                       (0.8, 0.7, 0.6, 0.05, 0.6), (0.05, 0.04, 0.03, 0.0, 0.03))):
        g.update({p + ".density": dens, p + ".redness": red, p + ".lit": lit, p + ".shaded": sh, p + ".sun_lit": 0.9,
                  p + ".sun_shaded": 0.0, p + ".smoke": [smoke] * len(PALL_RING)})
    return g


GOOD = _good()
PLANTS = {
    # a fixed weather timer: the held trigger reddens the sky with no pall, and the sky keeps reddening as it disperses
    "weather_timer": {"clear.redness": 0.5, "dispersed.redness": 0.9},
    # a uniform recolour: the shaded reference warms exactly as the lit water does
    "uniform_recolour": {p + ".shaded": GOOD[p + ".lit"] for p in ORDER},
    # the water never responds: only the sky is tinted
    "no_water": {p + ".lit": 0.0 for p in ORDER},
    # no recovery: the sky stays at its thick redness after the pall disperses
    "no_recovery": {"dispersed.redness": 0.7},
    # Ordering holds but almost all of the thick tint remains, independently for sky and water.
    "sky_stays_red": {"mid.redness": 0.695, "dispersed.redness": 0.69},
    "water_stays_tinted": {"mid.lit": 0.595, "mid.shaded": 0.05, "dispersed.lit": 0.54},
    # contrast on a clock, not on density: the redness climbs through every sample
    "redness_on_clock": {"clear.redness": 0.1, "mid.redness": 0.3, "thick.redness": 0.5, "dispersed.redness": 0.7},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
