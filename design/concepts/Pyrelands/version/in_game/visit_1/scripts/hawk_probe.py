"""Visit 1 experiment (fire-hawk job error): on the freshly reloaded registered site, read RM_FireHawk75819's job and toil
and its flight state paused, then advance 2500 ticks in 250-tick steps reading its job and the new error lines of the log
(jawa/list_logs errors since the start). Reads only; no flight is watched or captured (owner's flyer rule)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
h, p, tk = R.resolve_endpoint()
out = {"reads": []}
with R.RimBridge(h, p, tk) as rb:
    def hawk():
        ps = rb.call("jawa/list_pawns", {"limit": 2000}).get("pawns") or []
        return [{k: q.get(k) for k in ("id", "x", "z", "job", "curJob", "toil", "flying", "dead")} for q in ps if q.get("kindDef") == "RM_FireHawk"]
    out["flight0"] = rb.call("jawa/pawn_flight", {"pawn": "RM_FireHawk75819"})
    mark = "hawk probe mark"
    rb.call("jawa/log_message", {"level": "Warning", "message": mark}) if False else None
    before = set(str(m.get("text", ""))[:200] for m in (rb.call("jawa/drain_log", {"limit": 1000, "errorsOnly": True}).get("messages") or []))
    for i in range(10):
        rb.call("jawa/safe_advance", {"ticks": 250})
        out["reads"].append({"t": 250 * (i + 1), "hawks": hawk()})
    after = [str(m.get("text", ""))[:220] for m in (rb.call("jawa/drain_log", {"limit": 1000, "errorsOnly": True}).get("messages") or [])]
    out["new_errors"] = [m for m in after if m[:200] not in before][-10:]
print(json.dumps(out, indent=1)[:6000])
