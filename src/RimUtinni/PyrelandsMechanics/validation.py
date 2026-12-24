"""validation.py -- first north-star script for RimUtinni: PyrelandsMechanics (mandrake.rut.pyrelandsmechanics).

PYRELANDS_MECHANICS_FIRST_SCRIPT_1 (PYRELANDS_MECHANICS_1). Run:

    python.exe src/RimMandrake/Utils/modcheck/cli.py run PyrelandsMechanics

INTENDED FUNCTION (About.xml): the campaign third of the Pyrelands igniter kit, the part that names the Deep Desert Tribes: the flame-harvest incident, and the fire rite whose group harvests flame under RUT_RiteHarvest.

WHAT IT PROVES (live, through existing bridge tools):
  * RUT_FlameHarvest answers a dry run
  * every Mod Settings bool flips and reads back through jawa/mod_settings_field (class and field names resolve)
  * FruitDriveGuard's imperative Harmony prefix on Verse.Pawn.PreApplyDamage lists mandrake.rut.pyrelandsmechanics as a prefix owner (jawa/harmony_patches)
  * every shipped IncidentDef answers a fire_incident dry run (the worker resolves and CanFireNow does not throw)
  * every shipped def is loaded and its scalar fields read back equal to the XML (modcheck.shipped_defs)
  * RUT_TribesProbe live probes (State, Pods, Cairns, Bearers, Camp, ClearGrudge, ForceRite, ForceVisit) resolve and return structured replies without error

NOT PROVEN HERE (first pokes for the next live pass):
  * RUT_FlameHarvest needing flameHarvestMinFires fires; full multi-hour rite/visit season walk on a live Pyrelands map

STATIC (offline): `python3 validation.py` runs modcheck.mod_static over the mod -- every Defs/Patches XML parses, no
inert top-level `<Operation MayRequire>`, every Source/*.cs is in the csproj, a ModSettings class exists and every
Scribed setting has a control.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
from modcheck import mod_static  # noqa: E402

HARMONY_ID = "mandrake.rut.pyrelandsmechanics"
TRIBES_PROBE = "RimMandrake.Utinni.PyrelandsMechanics.RUT_TribesProbe"


def static_checks():
    return mod_static.static_findings(HERE)


def _check_probe_reply(r, method, required_tokens):
    from modcheck import ExpectationFailed
    if not isinstance(r, dict) or r.get("success") is not True:
        raise ExpectationFailed("%s call failed: %r" % (method, r))
    text = str(r.get("result") or "")
    if not text or text.startswith("error="):
        raise ExpectationFailed("%s returned error or empty reply: %r" % (method, text))
    for tok in required_tokens:
        if tok not in text:
            raise ExpectationFailed("%s reply missing %r: %r" % (method, tok, text))
    return text


def _build_suite():
    from modcheck import Suite, ExpectationFailed, shipped_defs  # noqa: F401
    suite = Suite("PyrelandsMechanics")
    suite.toggles = sorted(mod_static.bool_settings(HERE))

    mod_static.add_settings_chain(suite, __file__)
    mod_static.add_harmony_chain(suite, __file__)
    mod_static.add_incident_chain(suite, __file__)
    shipped_defs.add_chain(suite, __file__, sanity=('RUT_FlameHarvest',), min_count=3)

    @suite.chain("fruit_drive_guard_harmony")
    def fruit_drive_guard_harmony(t):
        """FruitDriveGuard patches Verse.Pawn.PreApplyDamage imperatively (no [HarmonyPatch] attribute), so
        mod_static.add_harmony_chain skips it; verify its prefix owner explicitly."""
        with t.component("patched_Pawn_PreApplyDamage", beyond_toggle=True):
            r = t.bridge_call("jawa/harmony_patches", typeName="Pawn", methodName="PreApplyDamage")
            if t._guard():
                prefixes = (r or {}).get("prefixes") if isinstance(r, dict) else None
                if (not isinstance(r, dict) or r.get("success") is not True
                        or not prefixes or HARMONY_ID not in repr(prefixes)):
                    raise ExpectationFailed(
                        "Pawn.PreApplyDamage does not list %s as a prefix owner: %r" % (HARMONY_ID, r))

    @suite.chain("tribes_probes_answer")
    def tribes_probes_answer(t):
        """Verify live RUT_TribesProbe readbacks and party dispatch hooks respond cleanly."""
        for method, tokens in (
            ("State", ("cast=", "sacred=", "grudge=", "driveSoftened=")),
            ("Pods", ("pods=", "loose=", "burnedCells=")),
            ("Cairns", ("n=", "next=", "now=")),
            ("Bearers", ("n=",)),
            ("Camp", ("enabled=",)),
        ):
            with t.component("probe_%s" % method.lower(), beyond_toggle=True):
                r = t.bridge_call("jawa/static_call", type=TRIBES_PROBE, method=method, args=" ")
                if t._guard():
                    _check_probe_reply(r, method, tokens)

        with t.component("probe_clear_grudge", beyond_toggle=True):
            r = t.bridge_call("jawa/static_call", type=TRIBES_PROBE, method="ClearGrudge", args=" ")
            if t._guard():
                _check_probe_reply(r, "ClearGrudge", ("grudge=False",))

        with t.component("probe_force_rite_or_refusal", beyond_toggle=True):
            r = t.bridge_call("jawa/static_call", type=TRIBES_PROBE, method="ForceRite", args="50,50")
            if t._guard():
                _check_probe_reply(r, "ForceRite", ("sent=",))

        with t.component("probe_force_visit_or_refusal", beyond_toggle=True):
            r = t.bridge_call("jawa/static_call", type=TRIBES_PROBE, method="ForceVisit", args="50,50")
            if t._guard():
                _check_probe_reply(r, "ForceVisit", ("sent=",))

    @suite.chain("unproven_bars")
    def unproven_bars(t):
        """The bar the first live pass could not prove, recorded as UNMEASURED rows (never PASS) so a run's
        sheet names them (PYRELANDS_MECHANICS_FIRST_SCRIPT_1 A3). Each reason is why no existing bridge tool reaches it."""
        for name, why in (
            ("flameharvest_needs_flameHarvestMinFires",
             "no tool lists burning fires per map for a threshold sweep; the dry run proves CanFireNow does not throw but not "
             "that it refuses below flameHarvestMinFires; needs a fixture that lights N and N+1 fires and a CanFireNow read-back"),
        ):
            t.upstream_failed = True
            t.upstream_reason = "UNMEASURED: " + why
            with t.component(name):
                pass
            t.upstream_failed = False
            t.upstream_reason = ""
    return suite


try:
    suite = _build_suite()
except ImportError:
    suite = None

if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL (%d)" % len(problems)))
    for p in problems:
        print("  - " + p)
    sys.exit(1 if problems else 0)
