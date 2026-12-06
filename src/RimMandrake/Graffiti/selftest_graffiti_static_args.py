#!/usr/bin/env python3
"""validation._static binds the probe's one string argument even when the caller passes none.

Live pass 1 on Steve2, 2026-12-05: every site_ready read-back (`Loaded`, `Set`) failed with "No public static Loaded with
0 params": the companion's jawa/static_call splits `args` on '|' and reads an EMPTY string as zero arguments
(JawaBenchCompanionProbeTools.cs, `string.IsNullOrEmpty(args) ? new string[0] : args.Split('|')`), and every Graffiti probe
is `X(string args)`. The same live game answered `args=" "` with the probe's result.

A1  a fake bridge with the companion's arity rule: `_static(t, PROOF, "Loaded")` is not refused (red on the parent, which
    sent args="").
A2  a caller's own argument reaches the probe unchanged.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for p in (UTILS, os.path.join(UTILS, "modcheck"), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import validation as V  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  -- " + str(detail)[:300]))
    if not ok:
        FAILS.append(name)


class CompanionArity(object):
    """The companion's rule, one string parameter per probe: '' is zero arguments, anything else is split on '|'."""

    def __init__(self):
        self.sent = []
        self._guard = lambda: True

    def bridge_call(self, tool, **params):
        a = params.get("args", "")
        self.sent.append(a)
        raw = [] if not a else a.split("|")
        if len(raw) != 1:
            return {"success": False, "message": "No public static %s with %d params." % (params["method"], len(raw))}
        return {"success": True, "result": "LOADED graffiti True", "ticksGame": 7}


def main():
    t = CompanionArity()
    try:
        text, tick = V._static(t, V.PROOF, "Loaded")
        check("A1 a probe called with no argument still binds its one string", text.startswith("LOADED") and tick == 7,
              (text, tick))
    except Exception as ex:          # noqa: BLE001 - the refusal raises ExpectationFailed: a red row
        check("A1 a probe called with no argument still binds its one string", False, "%s: %s" % (type(ex).__name__, ex))
    t2 = CompanionArity()
    V._static(t2, V.PROOF, "Set", "true;sooner;2")
    check("A2 a caller's argument reaches the probe unchanged", t2.sent == ["true;sooner;2"], t2.sent)
    print("selftest graffiti static args: %s (%d failure(s))" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
