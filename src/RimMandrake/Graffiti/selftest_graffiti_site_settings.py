#!/usr/bin/env python3
"""The Graffiti site preflight checks every scribed setting at its shipped default (item
RIMMANDRAKE_CHECK_GRAFFITI_SITE_SETTINGS_SIX_OF_EIGHT; bundle step 5 of Graffiti 0.1.0).

Reads `RM_GraffitiSettings.ExposeData` (every `Scribe_Values.Look(ref x, "x", default)` in RM_GraffitiMod.cs, a named
kernel constant resolved from RM_GraffitiKernel.cs) and `northstar_site.DEFAULTS`. PASS when DEFAULTS names every scribed
setting with its default; a setting the preflight does not check can be off on a site unseen. Exit 0 PASS, 1 FAIL,
2 could not read either file. The planted fault: drop a key from DEFAULTS (or change a default) and it reads FAIL."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
G = os.path.join(ROOT, "src", "RimMandrake", "Graffiti")


def scribed(cs, kernel):
    out = {}
    for name, key, d in re.findall(r'Scribe_Values\.Look\(ref (\w+), "(\w+)", ([\w.]+f?)\)', cs):
        if d in ("true", "false"):
            v = d == "true"
        elif re.fullmatch(r"-?\d+", d):
            v = int(d)
        elif re.fullmatch(r"-?[\d.]+f?", d):
            v = float(d.rstrip("f"))
        else:
            m = re.search(r"\b%s\s*=\s*(-?[\d.]+)f?\s*[,;]" % re.escape(d.split(".")[-1]), kernel)
            v = float(m.group(1)) if m else None
        out[key] = v
    return out


def defaults(py):
    for n in ast.parse(py).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "DEFAULTS":
            return ast.literal_eval(n.value)
    return None


def main():
    try:
        cs = open(os.path.join(G, "Source", "RM_GraffitiMod.cs"), encoding="utf-8").read()
        kernel = open(os.path.join(G, "Source", "Kernel", "RM_GraffitiKernel.cs"), encoding="utf-8").read()
        site = open(os.path.join(G, "northstar_site.py"), encoding="utf-8").read()
    except OSError as e:
        print("UNMEASURED: %s" % e)
        return 2
    want, have = scribed(cs, kernel), defaults(site)
    if not want or have is None or any(v is None for v in want.values()):
        print("UNMEASURED: scribed %r, DEFAULTS %r" % (want, have))
        return 2
    miss = sorted(set(want) - set(have))
    wrong = sorted(k for k in want if k in have and have[k] != want[k])
    extra = sorted(set(have) - set(want))
    print("settings scribed %d, checked %d, missing %s, wrong %s, not scribed %s" % (len(want), len(have), miss, wrong, extra))
    if miss or wrong or extra:
        print("FAIL")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
