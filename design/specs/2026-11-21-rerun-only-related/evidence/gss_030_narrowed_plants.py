"""Evidence for RIMMANDRAKE_NARROW_SLACK_CHECKS_TO_CSHARP_MEMBERS_TOOLTIP_RERUNS_ALL: eight planted changes related HEAD -> planted
for all 228 in-game checks of Gimme Some Slack, under the declarations at HEAD (env BASE_FROM=<sha>: under the
exercises.json of that commit instead; the work tree file must then be that one too). Output: gss_030_narrowed_plants.out.json
(before = whole files at 27f3fec56e, after = parts). Run from the repo root: python3 <this> [plant names]."""
import os, sys, json
root = os.getcwd()  # the repo root
sys.path.insert(0, "design/specs/2026-11-21-rerun-only-related/evidence")
_a = sys.argv[1:]; sys.argv = [sys.argv[0], root]
import gss_030_plant_reach as E
sys.argv[1:] = _a
RR = E.RR
S = E.S
import maturation as M
tt, _ = M.read_json(root, "GimmeSomeSlack", "version/test_table.json")
real = dict(M.ingame_tests(tt))
plants = {
 "tooltip": (S + "GimmeSomeSlackMod.cs", "keeps its corner entry either way.", "keeps its corner entry in either case."),
 "lamp_of": (S + "Core/SwitchLight.cs", "return closed ? SwitchLamp.Green : SwitchLamp.Red;", "return closed ? SwitchLamp.Red : SwitchLamp.Green;"),
 "unbend": (S + "Core/CordSlacken.cs", "if (ties != null) for (int i = 0; i < ties.Count; i++) ties[i] = tiesAsLaid[i];",
            "if (ties != null) for (int i = 0; i < ties.Count; i++) ties[i] = tiesAsLaid[ties.Count - 1 - i];"),
 "unkink_fallen": (S + "Aerial/FallenUnkink.cs", "if (lay.Pts.Count < 6 || lay.GroundFrom < 1) return;", "if (lay.Pts.Count < 7 || lay.GroundFrom < 1) return;"),
 "patch_powerswitch": (S + "Aerial/ConduitStylePicker.cs", "if (!ConduitVisuals.Applied) return;\n            string look = ConduitStylePicker.RawLook(__instance);",
                       "if (ConduitVisuals.Applied) return;\n            string look = ConduitStylePicker.RawLook(__instance);"),
 "settings_expose": (S + "GimmeSomeSlackMod.cs", 'Scribe_Values.Look(ref slack, "slack", 1f);', 'Scribe_Values.Look(ref slack, "slack", 2f);'),
 "session_reset_ctor": (S + "GssSessionReset.cs", "SwitchLightDraw.liveThisFrame.Clear();", "/* SwitchLightDraw.liveThisFrame.Clear(); */"),
 "probe_fallenpts": (S + "Aerial/AerialProbe.cs", '",\\"wires\\":[" + string.Join(",", o) + "]");', '",\\"wires\\":[" + string.Join(";", o) + "]");'),
}
only = _a or list(plants)
if os.environ.get("BASE_FROM"):           # relate on a commit (no ref) whose exercises.json is the one at BASE_FROM
    F = "design/concepts/GimmeSomeSlack/version/exercises.json"
    E.head = E.plant(F, E.git("show", "%s:%s" % (E.head, F)), E.git("show", "%s:%s" % (os.environ["BASE_FROM"], F)))
out = {}
for name in only:
    p, a, b = plants[name]
    sha = E.plant(p, a, b)
    r = E.relate(real, E.head, sha)
    t = sorted(k for k, v in r.items() if v[0] == "touched")
    out[name] = {"touched": len(t), "untouched": sum(1 for v in r.values() if v[0] == "untouched"), "of": len(r),
                 "sc_switch_light": r["sc_switch_light"], "touched_ids": t}
    print(name, out[name]["touched"], "/", len(r), "sc_switch_light:", r["sc_switch_light"][0], r["sc_switch_light"][1][:200], flush=True)
json.dump(out, open(os.environ.get("PLANTS_OUT", "plants.out.json"), "w"), indent=1)
