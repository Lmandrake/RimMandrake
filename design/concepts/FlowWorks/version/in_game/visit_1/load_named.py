"""load_named.py <save> [logpath]: load a named save from the main menu with test_site_saves.load_site (the calm sky, the
modal broker only: no pawn is vanished, so a look save keeps its prisoners and its cast), and write the receipt to logpath
(visit 14 helper, copied to visit 1 of 0.2.0). The save file is only read. exit 0 a Playing map came up with no problem, 2 not."""
import json
import os
import sys

U = os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 6, "src", "RimMandrake", "Utils")
sys.path.insert(0, U)
sys.path.insert(0, os.path.join(U, "modcheck"))
import validation_core as V  # noqa: E402
import test_site_saves as T  # noqa: E402

B = V.Bridge()
rec = T.load_site(B.call, "calm", name=sys.argv[1], check=False, map_controls=("modal_broker",))
text = "load %s problems=%s %s" % (sys.argv[1], rec.get("problems"), json.dumps(rec, default=str)[:600])
print(text)
if len(sys.argv) > 2:
    open(sys.argv[2], "w", encoding="utf-8").write(text + "\n")
sys.exit(0 if not rec.get("problems") else 2)
