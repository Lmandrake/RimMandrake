"""Share run probe (ArchBig, 2026-11-29): run the northstar driver unchanged, with validation.py's _venom_wait wrapped so
that, inside the venom_wait_out row only, each poll writes the game tick, every RM_Flamefang's cell, job and hostility,
and every player pawn's cell, job and downed state to VENOM_WATCH_LOG. No file of the mod or of its checks is edited.
usage: python.exe venom_watch.py <northstar_driver cli args...>"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 7))
UT = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for p in (UT, os.path.join(UT, "modcheck")):
    sys.path.insert(0, p)
LOG = os.environ.get("VENOM_WATCH_LOG") or os.path.join(HERE, "..", "evidence", "venom_watch.jsonl")
import runner  # noqa: E402
_orig = runner.load_validation


def _patched(mod_dir):
    suite = _orig(mod_dir)
    g = None
    for _n, fn in suite.chains:
        f = fn
        while f is not None:
            g = getattr(f, "__globals__", None)
            if g and "_venom_wait" in g:
                break
            f = getattr(f, "__wrapped__", None)
        if g and "_venom_wait" in g:
            break
    if not g or "_venom_wait" not in g:
        print("[venom-watch] could not find _venom_wait; running unpatched")
        return suite
    inner = g["_venom_wait"]
    GEN = g["_GEN"]

    def watched(t, n, stop_on=None):
        out = inner(t, n, stop_on=stop_on)
        if GEN.get("row") == "venom_wait_out" and g["_live"](t):
            info = t.bridge_call("rimworld/get_game_info") or {}
            ss = dict((q.get("id"), q.get("job")) for q in ((t.bridge_call("jawa/site_state") or {}).get("pawns") or []))
            lp = (t.bridge_call("jawa/list_pawns", limit=500) or {}).get("pawns") or []
            rec = {"n": n, "tick": info.get("ticksGame") or ((info.get("state") or {}).get("tick")),
                   "fangs": [{"id": q.get("id"), "x": q.get("x"), "z": q.get("z"), "dead": q.get("dead"), "downed": q.get("downed"),
                              "hostile": q.get("hostile"), "job": ss.get(q.get("id"))} for q in lp if "Flamefang" in str(q.get("id"))],
                   "players": [{"id": q.get("id"), "x": q.get("x"), "z": q.get("z"), "downed": q.get("downed"), "dead": q.get("dead"),
                                "job": ss.get(q.get("id"))} for q in lp if q.get("isPlayer")]}
            with open(LOG, "a") as f:
                f.write(json.dumps(rec) + "\n")
        return out
    g["_venom_wait"] = watched
    print("[venom-watch] _venom_wait wrapped; log", LOG)
    return suite


runner.load_validation = _patched
sys.argv = [os.path.join(UT, "northstar_driver", "cli.py")] + sys.argv[1:]
sys.path.insert(0, os.path.join(UT, "northstar_driver"))
import runpy  # noqa: E402
runpy.run_path(sys.argv[0], run_name="__main__")
