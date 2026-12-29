"""pump.py - runs under Windows python.exe: one bridge session, one JSON request per line in, one JSON answer per line out.

game.py starts it, because the game's bridge answers only on the Windows side and one session for a whole edit costs one
connection, not one for each call. Request: {"tool": ..., "params": {...}}. Answer: {"ok": true, "result": ...} or
{"ok": false, "error": "<type>: <text>"}. The first line out is {"ok": true, "ready": true} or the reason that it is not.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def unwrap(r):
    if isinstance(r, dict) and r.get("content"):
        try:
            return json.loads(r["content"][0]["text"])
        except (ValueError, KeyError, IndexError, TypeError):
            pass
    return r


def main():
    out = sys.stdout
    sys.stdout = sys.stderr                     # whatever the client prints must not land among the answers

    def say(d):
        out.write(json.dumps(d) + "\n")
        out.flush()
    try:
        import rimbridge_client as rb
        host, port, token = rb.resolve_endpoint()
        s = rb.RimBridge(host=host, port=port, token=token, timeout=float(sys.argv[1]))
        s.connect()
    except Exception as e:                      # noqa: BLE001 - reported, and the pump ends
        say({"ok": False, "error": "%s: %s" % (type(e).__name__, e)})
        return 3
    say({"ok": True, "ready": True})
    try:
        for line in sys.stdin:
            if not line.strip():
                continue
            q = json.loads(line)
            try:
                say({"ok": True, "result": unwrap(s.call(q["tool"], q.get("params") or {}))})
            except Exception as e:              # noqa: BLE001 - one call's failure is its answer
                say({"ok": False, "error": "%s: %s" % (type(e).__name__, e)})
    finally:
        s.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
