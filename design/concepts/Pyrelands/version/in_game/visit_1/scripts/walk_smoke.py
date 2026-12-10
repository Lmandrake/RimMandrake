"""Pyrelands 0.3.0 visit 1 (from 0.2.0's walk_smoke.py): the smoke station as its own save (the weather is map-wide): on the walk map just saved (no reload), force the
smoke weather, put one colonist in the open and one under a new 3x3 roof beside it at station 2's window, sign the station,
and save as NAME (never over an existing name). python.exe, ArchBig held."""
import json, os, sys
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7))
for p in ("Utils", "Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", *p.split("/")))
import reviewmap as RM  # noqa: E402
import look_changed_labels as LC  # noqa: E402
NAME = sys.argv[1]
ws = json.load(open(os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence/walk_save.json")))
x, z = ws["windows"][6]
B = RM.LiveBridge(); c = B.call
c("rimworld/set_time_speed", speed=0)
c("jawa/make_empty_room", rect="%d,%d,5,5" % (x + 10, z + 4), stuffDef="Steel", doorDef="Wall")
a = c("jawa/spawn_pawn", kindDef="Colonist", x=x + 4, z=z + 6, faction="player", count=1)
b = c("jawa/spawn_pawn", kindDef="Colonist", x=x + 12, z=z + 6, faction="player", count=1)
ids = [((r.get("pawns") or [{}])[0]).get("id") for r in (a, b)]
for pid in ids:
    c("jawa/set_draft", pawnId=pid, drafted=True)
w = c("jawa/weather_set", weather="RM_FE_Weather_Smoke", lockWeather=True)
CELLS = [{"key": "8", "name": "smoke", "inputs": ["src/RimMandrake/Pyrelands/Defs/WeatherDefs/Smoke.xml",
                                                  "src/RimMandrake/Ignition/Source/Game/Breathing.cs",
                                                  "src/RimMandrake/Ignition/Source/Game/Air.cs"]}]
lab = LC.label_cells("Pyrelands", CELLS)
if lab["why"]:
    sys.exit("NOT SAVED: look_changed_labels could not look: %s" % lab["why"])
signs = [RM.sign_book(x + 8, z + 13, "8", LC.sign_name("smoke", lab["labels"].get("8")), look="the sky under smoke; the left colonist stands in the open, the right one in a sealed room; the smoke and the lung condition are Ignition's (one lung condition, smoke inhalation)",
                      do="unpause for a few hours at speed 3 and open each colonist's health tab",
                      decide="does the sky read as smoke, does the open colonist carry one smoke inhalation entry and breathe worse than the roofed one?")]
ops = RM.place_signs(B, signs)
out = {"colonists": ids, "weather": w.get("success"), "signs": len(ops.get("placed") or [])}
out["save"] = RM.save_keeper(B, NAME, saves=RM.SAVES, signs=signs)
if out["save"].get("ok"):
    out["look_record"] = LC.record("Pyrelands", NAME, CELLS)
p = os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence/walk/station_8_smoke.png")
out["shot"] = c("jawa/artboard_capture", x=x, z=z, w=20, h=16, ppc=48, path=p).get("success")
json.dump(out, open(os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_1/evidence/walk_smoke.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
sys.exit(0 if out["save"].get("ok") else 1)
