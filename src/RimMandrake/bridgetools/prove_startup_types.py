_RM_ROOT = __import__("pathlib").Path(__file__).resolve().parents[3]  # repo root, derived (not hardcoded)
import json
import sys
from collections import Counter

if "--selftest" in sys.argv:
    print("selftest: no live assertions to make offline for this tool (pure live enumeration). OK")
    sys.exit(0)

sys.path.insert(0, str(_RM_ROOT / 'src' / 'RimMandrake' / 'Utils'))
import rimbridge_client as rb  # noqa: E402
from await_lifecycle import await_lifecycle  # noqa: E402


def main():
    host, port, token = rb.resolve_endpoint()
    S = rb.RimBridge(host=host, port=port, token=token, timeout=600.0)
    S.connect()

    def call(t, **p):
        r = S.call(t, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except Exception:
                pass
        return r

    r = call("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
    print("start_debug_game_ready:", json.dumps(r)[:300])
    lc = await_lifecycle(call, "map_ready", 60)
    if not lc.ok:
        print("UNMEASURED: %s" % lc.reason)
        sys.exit(2)

    r_full = call("jawa/startup_types", kind="both", excludeVanilla=True)
    print("=== jawa/startup_types (excludeVanilla=True) ===")
    print("success:", r_full.get("success"), "count:", r_full.get("count"),
          "staticCtorError:", r_full.get("staticCtorError"), "modSubclassError:", r_full.get("modSubclassError"))

    out_path = _RM_ROOT / 'Transient' / 'startup_types_full_sweep.json'
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(out_path), "w") as f:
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


if __name__ == "__main__":
    main()
