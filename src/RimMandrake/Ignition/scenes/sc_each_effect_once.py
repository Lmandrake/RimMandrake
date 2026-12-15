"""Ignition scene sc_each_effect_once, bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player
sees each blast's smoke and soot once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light
a fire and one smoke column over a large fire."

Runs on the joint list (Ignition, Explosive Knockback, Baroque Biomes with Pyrelands). The live half of the bar's decision:
what two loaded mods do to one vanilla explosion (Explosion.StartExplosion: Explosive Knockback's show and Ignition's blast
aftermath both hear it; design/specs/2026-12-05-ignition-handoffs/doubled_effects.md measured both doubled on 2026-12-05).
The other four effects (one ash, one lung condition, one light order, one column) are decided by the offline census
T_HANDOFF_CENSUS_OFFLINE, the cheaper test: a producer whose code is gone from its mod cannot produce in any game.

Staged on soil with a concrete pad: a vanilla Bomb explosion (RM_IgnitionFixture_VanillaBomb: GenExplosion.DoExplosion,
radius 3.9, damage 6: under a vanilla brain's 10 hit points, so no one hit can kill the colonist before it is read;
damage 12 killed it in 1 of 10 runs on ArchSmall, 2026-12-15, and the soot follows the reach, never the damage) at B on
the pad, in the camera's view (RM_IgnitionFixture_CameraHere puts the camera on B, so an older smoke draw that requires
visibility can fire); a granite wall beside B; a colonist PW held (forced Wait) between B and the wall. Read 2 ticks
and 60 ticks after the blast:
  one_blast_smoke    Ignition's blast smoke stands at B (smokeMaterial Blast). The other provider's counter reads zero,
                     its type is absent, or its retired counter is backed by the source guard on the loaded release.
  one_wall_soot      the wall's paint is one of Ignition's soot colours, never Explosive Knockback's RM_FE_Charred
  one_floor_soot     the pad cell beside B wears Ignition's soot (sootLevel), and Explosive Knockback's charring is not on it
  one_pawn_soot      the colonist carries Ignition's RM_IgnitionSoot and not Explosive Knockback's RM_KnockbackSoot
The 0.2.0 duplicate-effect observations are the negative controls (doubled_effects.md). Explosive Knockback 0.3.0
keeps the show type for camera shake. If its smoke counter is gone, the reading retains the bridge diagnostic,
the specific loaded DLL identity, and the existing no-smoke/no-soot checks of its committed source.

    Staged in the bay of its scenario (dn_each_effect_once) on Ignition's quiet range by scenes/range_scenes.py; run it with
    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene <its scenario>
"""
from hashlib import sha256
from importlib import util
import os
from pathlib import Path
import re
import sys
from uuid import UUID

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "each_effect_once", "sc_each_effect_once", None
STATION = dict(size=(24, 16), margin=4)
NEEDS_MODS = ["ExplosiveKnockback"]   # src/RimMandrake/ExplosiveKnockback -> mandrake.rm.explosiveknockback (joint list)
VANILLA_VERIFIED = {"Wall", "BlocksGranite", "Colonist", "Soil", "Concrete", "Wait"}   # RimSage 1.7 / sc_blast, 2026-12-06
SHOW = "RimMandrake.ExplosiveKnockback.RM_KnockbackShow"
EK = Path(__file__).resolve().parents[2] / "ExplosiveKnockback"
EK_REPO_PATH = "src/RimMandrake/ExplosiveKnockback"
EK_ASSEMBLY = "RimMandrakeExplosiveKnockback"
HANDOFF_GUARD = EK / "selftest_explosiveknockback_blast_show.py"
EK_CHARRED = "RM_FE_Charred"                               # the one charred colour Explosive Knockback 0.2.0 paints
IGN_SOOT = ("RM_IgnitionSoot_Charred", "RM_IgnitionSoot_Smudged")
B = (8, 8)
PAD = (5, 5, 8, 7)
WALL = [(11, z) for z in range(5, 12)]
PW, FLOOR = (10, 8), (7, 9)
HEDIFF_SLOTS = 8   # the colonist's first hediffs read by index (a fresh colonist carries a few; soot is added last)


def contract():
    return K.standard_contract("one blast shows one smoke and one soot with Ignition beside Explosive Knockback",
                               ["wall[0]"])


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, things={"wall": dict(thing="Wall", stuff="BlocksGranite", at=WALL)},
            cast={"pw": dict(kind="Colonist", at=PW)},
            terrain={"soil": dict(rect=(0, 0, 24, 16), terrain="Soil"), "pad": dict(rect=PAD, terrain="Concrete")})


def read_trial(s, rd):
    s.act.job("pw", "Wait", cell=rd.at(PW))
    s.act.place("RM_IgnitionFixture_CameraHere", rd.at(B))
    K.play(s, 60)
    s.act.place("RM_IgnitionFixture_VanillaBomb", rd.at(B))
    K.play(s, 2)
    smoke = rd.read("t2.ek_smoke", "static:" + SHOW, "smokeInWindow")
    observe_ek_smoke(rd, smoke)
    rd.map_field("t2.material", "smokeMaterial", B)
    K.play(s, 58)
    rd.read("t60.wall_paint", "wall[3]", "paintColorDef.defName")
    rd.map_field("t60.floor_soot", "sootLevel", FLOOR)
    rd.read("t60.floor_color", "map", "terrainGrid.colorGrid[%d,%d]" % rd.at(FLOOR))
    for i in range(HEDIFF_SLOTS):
        k = "t60.pw.hediff%d" % i
        hediff = rd.read(k, "pw", "health.hediffSet.hediffs[%d].def.defName" % i)
        if re.fullmatch(r"error: step '\[%d\]': index %d of \d+" % (i, i), hediff["detail"]):
            _record_absent(rd, k, hediff)
    rd.shot("shot.t60", (0, 0, 24, 16), "each_effect_once_blast")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _load_handoff_guard():
    # Use a private module instance so collecting gone()'s rows has no effect
    # on the Explosive Knockback selftest or on the other trial readers.
    # The guard module imports fcntl at its top for its kernel half (a WSL build lock). The live scene runs under Windows
    # python.exe, which has no fcntl: the import raised ModuleNotFoundError and left one_blast_smoke unread (Ignition visit 1,
    # 2026-12-11). gone() reads files only and never locks, so a stand-in fcntl is lent for the load and taken back after.
    lent = None
    try:
        import fcntl  # noqa: F401
    except ImportError:
        import types
        lent = sys.modules["fcntl"] = types.ModuleType("fcntl")
    try:
        spec = util.spec_from_file_location("ignition_ek_handoff_guard", HANDOFF_GUARD)
        guard = util.module_from_spec(spec)
        spec.loader.exec_module(guard)
    finally:
        if lent is not None and sys.modules.get("fcntl") is lent:
            del sys.modules["fcntl"]
    return guard


def _handoff_proof(session):
    if getattr(session, "_release", None) is not True:
        raise ValueError("the scene did not measure a RELEASE build")
    build = getattr(session, "build", None) or {}
    identity = build.get("dlls", {}).get(EK_ASSEMBLY) or {}
    if identity.get("file_holds_loaded") is not True or not identity.get("mvid"):
        raise ValueError(f"the loaded {EK_ASSEMBLY} DLL identity is unreadable: {identity}")
    if UUID(identity["mvid"]).int == 0:
        raise ValueError(f"the loaded {EK_ASSEMBLY} DLL has an empty MVID")
    code, commit = session.W.git("rev-parse", "HEAD")
    if code or not commit.strip():
        raise ValueError(f"could not identify the source commit: {commit}")
    code, status = session.W.git("status", "--porcelain", "--untracked-files=all", "--", EK_REPO_PATH)
    if code or status.strip():
        raise ValueError(f"Explosive Knockback guard inputs differ from HEAD or are unreadable: {status.strip()}")
    dll = EK / "Assemblies" / (EK_ASSEMBLY + ".dll")
    stamp = dll.with_suffix(".dll.srchash")
    project, recorded_dll, *sources = stamp.read_text(encoding="utf-8").splitlines()
    digest = sha256(dll.read_bytes()).hexdigest()
    if recorded_dll != "# dll: " + digest or identity.get("sha256") != digest:
        raise ValueError(f"loaded {EK_ASSEMBLY} DLL SHA-256 does not match its committed DLL and source stamp")
    project_file = EK.parents[1] / project.removeprefix("# project: ")
    if project_file.parent != EK / "Source" or not project_file.is_file() or not sources:
        raise ValueError(f"unexpected Explosive Knockback build stamp header: {project}")
    for entry in sources:
        expected, name = entry.split(" ", 1)
        if sha256((project_file.parent / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"loaded {EK_ASSEMBLY} source stamp differs from {name}")

    checks = {}
    guard = _load_handoff_guard()

    def record(ok, ident, claim, observed, limit, cases):
        checks[ident] = {"pass": ok, "claim": claim, "observed": observed, "limit": limit, "cases": cases}

    guard.line = record
    guard.gone()
    proof = {"commit": commit.strip(), "assembly": identity, "build_kind": "RELEASE",
             "source_stamp_sha256": sha256(stamp.read_bytes()).hexdigest(),
             "guard": f"{EK_REPO_PATH}/{HANDOFF_GUARD.name}",
             "guard_sha256": sha256(HANDOFF_GUARD.read_bytes()).hexdigest(), "checks": checks}
    return proof


def observe_ek_smoke(rd, smoke):
    key = "t2.ek_smoke"
    if smoke["detail"] == f"error: no type '{SHOW}' is loaded":
        _record_absent(rd, key, smoke)
        return
    missing = f"error: step 'smokeInWindow': no field 'smokeInWindow' on {SHOW};"
    if smoke["state"] == K.OK or not smoke["detail"].startswith(missing):
        return

    rd.put("diag." + key, smoke)
    try:
        # Dense readers have a MemberSession. Build identity belongs to its real session.
        session = getattr(rd.s, "real", rd.s)
        proof = _handoff_proof(session)
        rd.put("diag." + key + "_proof", K.ok(proof))
        checks = proof["checks"]
        required = {"G_CODE_GONE", "G_PLANTED_VANILLA_SMOKE", "G_DEFS_GONE", "G_ART_GONE"}
        failures = [f"{name}: {row['observed']}" for name, row in checks.items() if not row["pass"]]
        if failures or not required <= checks.keys():
            raise ValueError(f"Explosive Knockback handoff guard incomplete or failed: {failures}; "
                             f"missing checks {sorted(required - checks.keys())}")
    except Exception as exc:
        rd.put(key, K.unread(f"{smoke['detail']} | {type(exc).__name__}: {exc}"))
    else:
        rd.put(key, K.ok(None))


def _record_absent(rd, key, got):
    """Record confirmed absence and keep the bridge detail alongside it."""
    rd.put("diag." + key, got)
    rd.put(key, K.ok(None))


def _hediffs(*vals):
    return [v for v in vals if isinstance(v, str)]


def decide(readings):
    R = K.Rows(readings)
    hed = ["t60.pw.hediff%d" % i for i in range(HEDIFF_SLOTS)]
    R.check("one_blast_smoke", "Explosive Knockback drew no smoke for the blast while Ignition's blast smoke stands at it",
            lambda ek, m: (ek in (None, 0)) and m == S.SMOKE_MATERIAL["Blast"], "t2.ek_smoke", "t2.material")
    R.check("one_wall_soot", "the wall wears Ignition's soot colour, never Explosive Knockback's charred paint",
            lambda p: p in IGN_SOOT, "t60.wall_paint")
    R.check("one_floor_soot", "the pad beside the blast wears Ignition's soot and not Explosive Knockback's charring",
            lambda lv, col: lv >= 1 and (col is None or EK_CHARRED not in str(col)), "t60.floor_soot", "t60.floor_color")
    R.check("one_pawn_soot", "the colonist carries Ignition's soot and not Explosive Knockback's",
            lambda *h: "RM_IgnitionSoot" in _hediffs(*h) and "RM_KnockbackSoot" not in _hediffs(*h), *hed)
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
GOOD = {"t2.ek_smoke": 0, "t2.material": 3, "t60.wall_paint": "RM_IgnitionSoot_Charred", "t60.floor_soot": 2,
        "t60.floor_color": "RM_IgnitionSoot_Charred", "t60.pw.hediff0": "RM_IgnitionSoot"}
for _i in range(1, HEDIFF_SLOTS):
    GOOD["t60.pw.hediff%d" % _i] = None
PLANTS = {
    # today (doubled_effects.md, 2026-12-05): Explosive Knockback's puffs beside Ignition's smoke
    "ek_smoke_doubled": {"t2.ek_smoke": 6},
    # Explosive Knockback's charred paint on the wall
    "ek_wall_paint": {"t60.wall_paint": EK_CHARRED},
    # Explosive Knockback's charring over the floor (Ignition's soot overwritten)
    "ek_floor_charred": {"t60.floor_soot": 0, "t60.floor_color": EK_CHARRED},
    # both soots on the colonist
    "pawn_soot_doubled": {"t60.pw.hediff1": "RM_KnockbackSoot"},
    # no Ignition soot at all (Ignition stood down instead of Explosive Knockback)
    "no_ignition_soot": {"t60.pw.hediff0": "RM_KnockbackSoot", "t60.wall_paint": EK_CHARRED},
}
