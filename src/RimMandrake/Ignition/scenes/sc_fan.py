"""Ignition scene sc_fan, bar fan: native BlindSmoke and ToxGas keep their identities and move through a powered fan's open
exhaust; facing changes the local drift; weather governs outside the fan's reach; power off and a sealed outlet are the
foils.

Staged: eleven walled corridors of equal geometry (3 cells wide, 14 long, granite), each with an RM_GasFan at its west end
and one finite native gas puff (RM_IgnitionFixture_GasPuff_<kind>, surface: 60 ticks of release, then nothing). An open
corridor has a one-cell outlet in its east wall onto an outside run; a sealed one has the wall whole. The powered block
(VanometricPowerCell + PowerConduit) holds BlindSmoke and ToxGas on/open and on/sealed, ToxGas with the fan reversed
(rot west), and RotStink and DeadlifeDust on/open (the other GasGrid carriers). The unpowered block, one row apart so no wall
carries its power, holds BlindSmoke and ToxGas off/open and off/sealed. Weather: RM_IgnitionFixture_WindScript_Steady
(bearing 0, along the corridors). Samples at +60 (release ended), +600 and +1800: the near cell (the puff), the far cell
(x 14), the outside cell (2 past the outlet) and the corridor's 42 interior cells (its mass). Rows:
  staged_*             every puff ended its release; matched initial mass on each pair (within a quarter: this scene's
                       choice, coarse enough for one GasGrid step); the powered fans push
  identity_<k>         on/open: the kind is outside the outlet and no other kind is there (native identity kept)
  through_exhaust_<k>  on/open puts more of the kind outside than off/open
  toward_exhaust_<k>   on/open has more at the far cell and past the outlet than off/open at +600
  clears_sooner_<k>    on/open's near cell is clear at +1800 (a tenth of its start or less: this scene's choice of usable
                       clear air) and below off/open's near cell then (power off reaches clear air later)
  exhaust_accounts_<k> on/open holds less mass than on/sealed at +600 while gas stands outside (the loss went out the exhaust)
  sealed_no_transfer_<k>  on/sealed: nothing at either exterior probe at +600 and +1800
  sealed_no_sink_<k>   on/sealed keeps at least nine tenths of off/sealed's mass at +1800 (the tenth is this scene's
                       allowance for sampling a redistributing cloud; a fan cannot make mass vanish)
  sealed_redistributes_<k>  on/sealed: the kind reaches the far cell
  native_decay_<k>     both sealed arms hold less at +1800 than at the larger of +60 and +600
  off_ambient_<k>      off/open: the kind still reaches the far cell (ambient movement)
  unpowered_no_push    no unpowered fan pushes
  forced_flow          the local vector's x mid-corridor is larger on/open than off/open
  facing_changes_drift the reversed fan's mid-corridor x is below off/open's and it puts less outside than on/open
  weather_outside      past the fins' end the local vector follows the weather bearing within one eighth
  carrier_<k>          RotStink and DeadlifeDust: on/open puts the kind outside with no other kind there
Left out: the native effect of each carrier on exit (a pawn's vanilla hediff is not a stored Ignition value and no vanilla
read path is verified here); the judge's look at the pictures.

    Staged in the bay of its scenario (dn_steady_works) on Ignition's quiet range by scenes/range_scenes.py; run it with
    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene <its scenario>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "fan", "sc_fan", "gasDriftAndFansEnabled"
STATION = dict(size=(24, 55), margin=4)
VANILLA_VERIFIED = {"Wall", "BlocksGranite", "VanometricPowerCell", "PowerConduit"}
KINDS = ("BlindSmoke", "ToxGas", "RotStink", "DeadlifeDust")
# name: (kind, block z base, index in block, powered, open outlet, fan rot)  rot 1 = east (toward the outlet), 3 = west
CORR = {
    "blind_on_open": ("BlindSmoke", 1, 0, True, True, 1), "blind_on_sealed": ("BlindSmoke", 1, 1, True, False, 1),
    "tox_on_open": ("ToxGas", 1, 2, True, True, 1), "tox_on_sealed": ("ToxGas", 1, 3, True, False, 1),
    "tox_rev_open": ("ToxGas", 1, 4, True, True, 3), "rot_on_open": ("RotStink", 1, 5, True, True, 1),
    "dust_on_open": ("DeadlifeDust", 1, 6, True, True, 1),
    "blind_off_open": ("BlindSmoke", 37, 0, False, True, 1), "blind_off_sealed": ("BlindSmoke", 37, 1, False, False, 1),
    "tox_off_open": ("ToxGas", 37, 2, False, True, 1), "tox_off_sealed": ("ToxGas", 37, 3, False, False, 1),
}
WEST, EAST, FIN_END = 1, 16, 21          # west wall x, east (outlet) wall x, outside fins end x
FAN_X, PUFF_X, FAR_X, OUT_X, MID_X = 3, 6, 14, 18, 9
TIMES = (("t0", 60), ("t1", 600), ("t1b", 900), ("t1c", 1200), ("t2", 1800))
# the carriers' outlet samples: RotStink reaches the outside cell right about +600 (Ignition visit 1, 2026-12-11: alone
# 0.078 at +600, in dn_steady_works 0 at +600 with 0.055 still at the far cell), so one sample at +600 read an arrival
# race. t1b and t1c read only the carriers' outlet kinds; every other row keeps its t0, t1, t2 reads.
CARRIER_SAMPLES = ("t1", "t1b", "t1c")
CARRIERS = ("rot_on_open", "dust_on_open")
SHORT = {"BlindSmoke": "blind", "ToxGas": "tox"}
EIGHTH = 22.5


def _z0(c):
    return CORR[c][1] + 4 * CORR[c][2]


def _mid(c):
    return _z0(c) + 2


def _interior(c):
    return [(x, z) for x in range(WEST + 1, EAST) for z in range(_z0(c) + 1, _z0(c) + 4)]


def _things():
    th, walls = {}, set()
    # the unpowered block starts at z 37 (repair 2026-12-03, b6 unpowered_no_push): at z 31 its first fan stood 6 cells
    # from the last powered corridor's conduit, and vanilla auto-connects a power user within 6 cells of a conduit
    for base, n in ((1, 7), (37, 4)):
        for i in range(n + 1):
            for x in range(WEST, FIN_END + 1):
                walls.add((x, base + 4 * i))
        for i in range(n):
            for z in range(base + 4 * i + 1, base + 4 * i + 4):
                walls.add((WEST, z))
                walls.add((EAST, z))
    for c, (kind, _, _, powered, open_, rot) in CORR.items():
        if open_:
            walls.discard((EAST, _mid(c)))
        th[c + "_fan"] = dict(thing="RM_GasFan", at=(FAN_X, _mid(c)), rot=rot)
        th[c + "_puff"] = dict(thing="RM_IgnitionFixture_GasPuff_" + kind, at=(PUFF_X, _mid(c)))
        if powered:
            # Center the two-cell generator between the divider walls. At mid - 1 the
            # saved generator overlapped a divider, and reload minified all seven.
            # The generator transmits power to the adjacent conduit beneath the fan.
            th[c + "_cell"] = dict(thing="VanometricPowerCell", at=(FAN_X - 1, _mid(c)))
            th[c + "_wire_fan"] = dict(thing="PowerConduit", at=(FAN_X, _mid(c)))
    for (x, z) in sorted(walls):
        th["w_%d_%d" % (x, z)] = dict(thing="Wall", at=(x, z), stuff="BlocksGranite")
    th["wind"] = dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(23, 30))
    return th


ANCHORS = ["w_1_1", "w_21_29", "w_1_37", "w_21_53"]


def contract():
    return K.standard_contract("a powered fan moves native BlindSmoke and ToxGas out of an open exhaust and not out of a "
                               "sealed one", ANCHORS, ticks=60)


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, things=_things())


def read_trial(s, rd):
    done = 0
    for t, at in TIMES:
        K.play(s, at - done)
        done = at
        if t in CARRIER_SAMPLES[1:]:
            for c in CARRIERS:
                for k in KINDS:
                    rd.map_field("%s.%s.outkind.%s" % (c, t, k), "gas" + k, (OUT_X, _mid(c)))
            continue
        for c, (kind, _, _, powered, open_, rot) in CORR.items():
            f, m = "gas" + kind, _mid(c)
            rd.map_field("%s.%s.near" % (c, t), f, (PUFF_X, m))
            rd.map_field("%s.%s.far" % (c, t), f, (FAR_X, m))
            rd.map_field("%s.%s.out" % (c, t), f, (OUT_X, m))
            if powered and not open_ and t != "t0":
                rd.map_field("%s.%s.out_near" % (c, t), f, (EAST + 1, m))
            rd.cells("%s.%s.mass" % (c, t), f, _interior(c))
            if t == "t0":
                rd.read("%s.released" % c, c + "_puff", S.comp("RM_CompAirFixture", "releasedTick"))
            if t == "t1":
                for k in KINDS:
                    rd.map_field("%s.t1.outkind.%s" % (c, k), "gas" + k, (OUT_X, m))
                rd.read("%s.pushing" % c, c + "_fan", S.comp(S.FAN, "pushing"))
                rd.map_field("%s.t1.flow_x" % c, "cellWindX", (MID_X, m))
        if t == "t1":
            rd.map_field("t1.weather_bearing", "windBearingDeg")
            rd.map_field("t1.outside_x", "cellWindX", (FIN_END + 1, 30))
            rd.map_field("t1.outside_z", "cellWindZ", (FIN_END + 1, 30))
        rd.shot("shot." + t, (0, 0, 24, 55), "fan_" + t)
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _sum(xs):
    return sum(xs)


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['off_ambient_blind', 'off_ambient_tox', 'clears_sooner_blind', 'clears_sooner_tox'])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_released", "every gas puff ended its finite release by +60 (the source adds nothing after)",
             lambda *t: all(x >= 0 for x in t), *["%s.released" % c for c in CORR])
    for a, b in (("blind_on_open", "blind_off_open"), ("blind_on_sealed", "blind_off_sealed"),
                 ("tox_on_open", "tox_off_open"), ("tox_on_sealed", "tox_off_sealed")):
        R.staged("staged_matched_" + a, "%s and %s start with matched mass (within a quarter)" % (a, b),
                 lambda x, y: _sum(x) > 0 and abs(_sum(x) - _sum(y)) <= 0.25 * _sum(x), a + ".t0.mass", b + ".t0.mass")
    R.staged("staged_powered", "every powered fan pushes at +600",
             lambda *p: all(x is True for x in p), *["%s.pushing" % c for c in CORR if CORR[c][3]])
    for k in ("BlindSmoke", "ToxGas"):
        p = SHORT[k]
        on, off, ons, offs = p + "_on_open", p + "_off_open", p + "_on_sealed", p + "_off_sealed"
        others = [x for x in KINDS if x != k]
        R.check("identity_" + p, "%s stands outside the powered open outlet and no other kind is there" % k,
                lambda mine, *o: mine > 0 and all(x == 0 for x in o),
                "%s.t1.outkind.%s" % (on, k), *["%s.t1.outkind.%s" % (on, x) for x in others])
        R.check("through_exhaust_" + p, "the powered open corridor puts more %s outside than the unpowered one" % k,
                lambda a, b: a > b, on + ".t1.out", off + ".t1.out")
        # the far cell AND past the outlet: at +600 a fast kind has already gone through, its far cell draining (BlindSmoke
        # far 0.055 + outside 0.255 against unpowered 0.122 + 0, Ignition range 2026-12-14/15), so the far cell alone read a race
        R.check("toward_exhaust_" + p, "powered airflow carries more %s to the exhaust end (far cell and past the outlet) "
                "than the unpowered corridor" % k,
                lambda a, ao, b, bo: a + ao > b + bo, on + ".t1.far", on + ".t1.out", off + ".t1.far", off + ".t1.out")
        R.check("clears_sooner_" + p, "the powered near cell is clear by +1800 (a tenth of its start) and clearer than the "
                "unpowered one (power off reaches clear air later)",
                lambda n2, n0, o2: n2 <= n0 / 10.0 and n2 < o2, on + ".t2.near", on + ".t0.near", off + ".t2.near")
        R.check("exhaust_accounts_" + p, "the powered open corridor holds less %s than its sealed twin while %s stands "
                "outside (the loss went out the exhaust)" % (k, k),
                lambda mo, ms, out: _sum(mo) < _sum(ms) and out > 0, on + ".t1.mass", ons + ".t1.mass", on + ".t1.out")
        R.check("sealed_no_transfer_" + p, "the sealed powered corridor has no %s outside at +600 or +1800" % k,
                lambda *samples: all(value == 0 for value in samples),
                ons + ".t1.out", ons + ".t1.out_near", ons + ".t2.out", ons + ".t2.out_near")
        R.check("sealed_no_sink_" + p, "the sealed powered corridor keeps at least nine tenths of the sealed unpowered "
                "corridor's %s mass at +1800 (no extra sink)" % k,
                lambda a, b: _sum(a) >= 0.9 * _sum(b), ons + ".t2.mass", offs + ".t2.mass")
        R.check("sealed_redistributes_" + p, "the trapped %s still reaches the sealed corridor's far cell" % k,
                lambda a: a > 0, ons + ".t1.far")
        # From the peak, never from +60 alone: how much of the puff has reached the gas grid by +60 varies by run (sums of
        # 1.33 and 3.83 on ArchSmall, 2026-12-15), so "less than at +60" read a race (selftest: ..._from_the_peak_...).
        R.check("native_decay_" + p, "both sealed %s corridors hold less at +1800 than at their larger of +60 and +600 "
                "(native decay goes on)" % k,
                lambda a2, a0, a1, b2, b0, b1: _sum(a2) < max(_sum(a0), _sum(a1)) and _sum(b2) < max(_sum(b0), _sum(b1)),
                ons + ".t2.mass", ons + ".t0.mass", ons + ".t1.mass",
                offs + ".t2.mass", offs + ".t0.mass", offs + ".t1.mass")
        R.check("off_ambient_" + p, "with the fan off, %s still reaches the far cell (ambient movement)" % k,
                lambda a: a > 0, off + ".t2.far")
    R.check("unpowered_no_push", "no unpowered fan pushes", lambda *p: all(x is False for x in p),
            *["%s.pushing" % c for c in CORR if not CORR[c][3]])
    R.check("forced_flow", "the local flow mid-corridor runs harder toward the outlet with the fan powered than off",
            lambda a, b: a > b, "tox_on_open.t1.flow_x", "tox_off_open.t1.flow_x")
    R.check("facing_changes_drift", "the reversed fan turns the mid-corridor drift back (x below the unpowered corridor's) "
            "and puts less ToxGas outside than the forward fan",
            lambda rx, ox, rout, fout: rx < ox and rout < fout,
            "tox_rev_open.t1.flow_x", "tox_off_open.t1.flow_x", "tox_rev_open.t1.out", "tox_on_open.t1.out")
    R.check("weather_outside", "outside the fans' reach the local vector follows the weather bearing (within one eighth)",
            lambda b, x, z: K.bearing(x, z) is not None and K.ang(K.bearing(x, z), b) <= EIGHTH,
            "t1.weather_bearing", "t1.outside_x", "t1.outside_z")
    for c in CARRIERS:
        k = CORR[c][0]
        keys = [("%s.%s.outkind.%s" % (c, t, k), ["%s.%s.outkind.%s" % (c, t, x) for x in KINDS if x != k])
                for t in CARRIER_SAMPLES]
        n = len(KINDS)
        # at one of the samples (+600, +900, +1200) the kind stands outside and no other kind stands there
        R.check("carrier_" + k, "%s moves out the powered open outlet as itself (no other kind there; +600, +900 or +1200)" % k,
                lambda *v: any(v[i] > 0 and all(x == 0 for x in v[i + 1:i + n]) for i in range(0, len(v), n)),
                *[key for mine, others in keys for key in [mine] + others])
    return [r for r in R.rows if r["id"] not in DROPPED]


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {"t1.weather_bearing": 0.0, "t1.outside_x": 1.0, "t1.outside_z": 0.02}
    n = len(_interior("blind_on_open"))
    for c, (kind, _, _, powered, open_, rot) in CORR.items():
        g["%s.released" % c] = 60
        g["%s.pushing" % c] = powered
        fwd = powered and rot == 1
        g["%s.t1.flow_x" % c] = 2.0 if fwd else (-1.0 if powered else 0.5)
        # mass: open+powered loses most; sealed keeps (decays a little); off decays and drifts slowly
        m0 = [1.0] * n
        m1 = [0.4 if (fwd and open_) else (0.85 if not open_ else 0.8)] * n
        m2 = [0.05 if (fwd and open_) else (0.7 if not open_ else 0.6)] * n
        for t, m in (("t0", m0), ("t1", m1), ("t2", m2)):
            g["%s.%s.mass" % (c, t)] = m
        g["%s.t0.near" % c] = 10.0
        g["%s.t1.near" % c] = 3.0 if fwd else 7.0
        g["%s.t2.near" % c] = 0.5 if fwd else 4.0
        for t in ("t0", "t1", "t2"):
            g["%s.%s.far" % (c, t)] = (3.0 if fwd else 1.0) if t != "t0" else 0.0
            g["%s.%s.out" % (c, t)] = (2.0 if (fwd and open_) else (0.3 if open_ and not powered else 0.0)) if t != "t0" \
                else 0.0
            if powered and not open_ and t != "t0":
                g["%s.%s.out_near" % (c, t)] = 0.0
        if rot == 3:
            g["%s.t1.out" % c] = 0.1
        for k in KINDS:
            g["%s.t1.outkind.%s" % (c, k)] = g["%s.t1.out" % c] if k == kind else 0.0
            if c in CARRIERS:
                for t in CARRIER_SAMPLES[1:]:
                    g["%s.%s.outkind.%s" % (c, t, k)] = g["%s.t1.out" % c] if k == kind else 0.0
    return g


GOOD = _good()
PLANTS = {
    # a smoke-only adapter: the fan moves BlindSmoke but ToxGas sits as if unpowered
    "smoke_only_adapter": {"tox_on_open.t1.out": 0.3, "tox_on_open.t1.outkind.ToxGas": 0.3, "tox_on_open.t1.far": 1.0,
                           "tox_on_open.t2.near": 4.0},
    # an unpowered fan that still drives air
    "unpowered_drives": {"tox_off_open.pushing": True, "tox_off_open.t1.flow_x": 2.0},
    # a sealed corridor that "ventilates" by deleting gas (an extra sink under power)
    "sealed_sink": {"blind_on_sealed.t2.mass": [0.2] * len(_interior("blind_on_sealed"))},
    # identity lost: ToxGas leaves the outlet re-labelled as BlindSmoke
    "identity_swapped": {"tox_on_open.t1.outkind.ToxGas": 0.0, "tox_on_open.t1.outkind.BlindSmoke": 2.0},
    # facing ignored: the reversed fan blows toward the outlet like the forward one
    "facing_ignored": {"tox_rev_open.t1.flow_x": 2.0, "tox_rev_open.t1.out": 2.0},
    # a carrier that never leaves: RotStink stands outside at none of the three samples
    "rot_never_leaves": {"rot_on_open.%s.outkind.RotStink" % t: 0.0 for t in CARRIER_SAMPLES},
    # a carrier relabelled at every sample: RotStink leaves the outlet as BlindSmoke
    "rot_relabelled": dict({"rot_on_open.%s.outkind.RotStink" % t: 0.0 for t in CARRIER_SAMPLES},
                           **{"rot_on_open.%s.outkind.BlindSmoke" % t: 0.1 for t in CARRIER_SAMPLES}),
    # gas leaks through a sealed end wall
    "sealed_leaks": {"tox_on_sealed.t1.out": 0.5},
}
