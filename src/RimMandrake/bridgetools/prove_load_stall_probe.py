"""Interrogate a cold-load stall live: call jawa/load_stall_probe twice, 30s apart.

COLD_LOAD_STALL_INTERMITTENT_1. Run under WINDOWS python.exe while RimWorld is
stuck loading (or healthy - a baseline reading is valuable too).

DELIBERATELY never calls start_debug_game_ready or anything that marshals to the
main thread: during a stall the main thread never services the queue, and such a
call would hang this script alongside the game. The probe reads static state from
the bridge thread; two readings 30s apart let the cpuSeconds diff name the
spinning native thread. The offline test of the diff is selftest_prove_load_stall_probe.py.
"""
_RM_ROOT = __import__("pathlib").Path(__file__).resolve().parents[3]  # repo root, derived (not hardcoded)
import sys, json, time
sys.path.insert(0, str(_RM_ROOT / 'src' / 'RimMandrake' / 'Utils'))


def spinners(a, b, top=5):
    """-> lines naming the biggest cpuSeconds deltas between readings a and b, biggest first. A thread absent from the
    first reading (not yet in its top-8) counts from 0 s, so a thread that only STARTS spinning still shows. The native
    rows (Toolhelp32) carry id and cpuSeconds only; state and waitReason print only when a row has them."""
    try:
        first, second = a["probe"]["topThreads"], b["probe"]["topThreads"]
    except (KeyError, TypeError) as ex:
        return ["UNMEASURED: a reading has no topThreads (%r)" % (ex,)]
    if not second:
        return ["UNMEASURED: the second reading has no thread rows"]
    ta = {t["id"]: t for t in first}
    rows = sorted(((t["cpuSeconds"] - ta.get(t["id"], {"cpuSeconds": 0})["cpuSeconds"], t) for t in second),
                  key=lambda r: r[0], reverse=True)
    out = []
    for d, t in rows[:top]:
        extra = "".join(" %s=%s" % (k, t[k]) for k in ("state", "waitReason") if k in t)
        out.append("thread %s: +%.1fs%s" % (t["id"], d, extra))
    return out


def main():
    import rimbridge_client as rb
    host, port, token = rb.resolve_endpoint()
    S = rb.RimBridge(host=host, port=port, token=token, timeout=60.0)
    S.connect()

    def call(t, **p):
        r = S.call(t, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try: r = json.loads(r["content"][0]["text"])
            except Exception: pass
        return r

    def snap(label):
        out = {"label": label, "t": time.strftime("%H:%M:%S")}
        try:
            out["probe"] = call("jawa/load_stall_probe")
        except Exception as ex:
            out["probe_error"] = repr(ex)
        return out

    a = snap("first")
    print(json.dumps(a, indent=1)[:6000])
    time.sleep(30)
    b = snap("second")
    print("\n=== cpuSeconds delta over 30s (top spinners) ===")
    for line in spinners(a, b):
        print("  " + line)
    print("\n=== second reading, load-state core ===")
    p = b.get("probe", {})
    print(json.dumps({k: p.get(k) for k in
        ("programState", "coreStaticAssetsLoaded", "currentEvent",
         "queuedEventCount", "executingToExecuteWhenFinished",
         "toExecuteWhenFinished", "eventThread", "fieldErrors")}, indent=1))


if __name__ == "__main__":
    main()
