"""prove_startup_types.py - every [StaticConstructorOnStartup] type and Mod subclass the running game loaded
(jawa/startup_types, READ ONLY), the rows whose type name mentions biome/animal/wildlife, and the mods that own them. The
full sweep is written to Transient/startup_types_full_sweep.json.

    python.exe prove_startup_types.py              read the game that is loaded now; nothing is started or changed
    python.exe prove_startup_types.py --new-game   start a quicktest game first: this DISCARDS the loaded game
    python3 prove_startup_types.py --selftest      offline: exits 0 without the bridge (selftest_prove_startup_types.py
                                                   tests sweep() on a fake bridge)

Exit 0 = the sweep was read, 2 = UNMEASURED (no bridge, the start failed, or jawa/startup_types did not answer).
"""
_RM_ROOT = __import__("pathlib").Path(__file__).resolve().parents[3]  # repo root, derived (not hardcoded)
import json
import os
import sys
from collections import Counter

if "--selftest" in sys.argv:
    print("selftest: offline; sweep() is tested by selftest_prove_startup_types.py. OK")
    sys.exit(0)

sys.path.insert(0, str(_RM_ROOT / 'src' / 'RimMandrake' / 'Utils'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import proof_exit  # noqa: E402

OUT = str(_RM_ROOT / 'Transient' / 'startup_types_full_sweep.json')


def _map_ready(call):
    from await_lifecycle import await_lifecycle
    lc = await_lifecycle(call, "map_ready", 60)
    return True if lc.ok else lc.reason


def sweep(call, new_game=False, lifecycle=_map_ready):
    """-> 0 when the sweep was read. A new game is started only when asked (it discards the loaded one); a failed start
    or a failed jawa/startup_types exits 2."""
    if new_game:
        r = call("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
        print("start_debug_game_ready:", json.dumps(r)[:300])
        if r.get("success") is not True:
            proof_exit.could_not_look("quicktest start was refused: " + json.dumps(r)[:300])
        ready = lifecycle(call)
        if ready is not True:
            proof_exit.could_not_look("the new game did not reach a map: %s" % ready)

    r_full = call("jawa/startup_types", kind="both", excludeVanilla=True)
    print("=== jawa/startup_types (excludeVanilla=True) ===")
    print("success:", r_full.get("success"), "count:", r_full.get("count"),
          "staticCtorError:", r_full.get("staticCtorError"), "modSubclassError:", r_full.get("modSubclassError"))
    if r_full.get("success") is not True or not isinstance(r_full.get("types"), list):
        proof_exit.could_not_look("jawa/startup_types did not answer with types: %s" % json.dumps(r_full)[:300])

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(r_full, f, indent=1)
    print("full sweep written, count:", r_full.get("count"))

    # suspects: anything whose type name mentions biome/animal/wildlife
    KEYWORDS = ["biome", "animal", "wildlife", "wildanimal", "commonality"]
    suspects = [row for row in (r_full.get("types") or [])
                if any(k in (row.get("typeName") or "").lower() for k in KEYWORDS)]
    print(f"=== {len(suspects)} suspect rows (typeName mentions biome/animal/wildlife) ===")
    for row in suspects:
        print(" ", row)

    # mod summary
    mod_counts = Counter((row.get("modName") or "UNKNOWN", row.get("modPackageId")) for row in (r_full.get("types") or []))
    print(f"=== {len(mod_counts)} distinct mods own a StaticCtor/ModSubclass row ===")
    for (name, pkg), n in mod_counts.most_common(30):
        print(f"  {n:4d}  {name}  ({pkg})")

    r_bigsmall = call("jawa/startup_types", kind="staticctor", filter="BigSmall")
    print("=== filter=BigSmall (previously-ruled-out lead, sanity check on full list) ===")
    print(json.dumps(r_bigsmall)[:2000])
    return 0


def main():
    S = proof_exit.connect(timeout=600.0)

    def call(t, **p):
        r = S.call(t, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except Exception:
                pass
        return r
    return sweep(call, new_game="--new-game" in sys.argv[1:])


if __name__ == "__main__":
    proof_exit.run(main)
