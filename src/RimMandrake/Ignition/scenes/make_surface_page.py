#!/usr/bin/env python3
"""make_surface_page.py -- write design/concepts/Ignition/version/runtime_surface.md from surface.py (the one list).

    python3 src/RimMandrake/Ignition/scenes/make_surface_page.py [--check]   (--check: exit 1 when the page is stale)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import surface as S  # noqa: E402

PAGE = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "design", "concepts", "Ignition", "version",
                                    "runtime_surface.md"))


def text():
    out = ["# Ignition 0.1.0: the runtime surface the live scenes read", "",
           "Written by `src/RimMandrake/Ignition/scenes/make_surface_page.py` from `src/RimMandrake/Ignition/scenes/surface.py`."
           " Do not edit by hand.", "",
           "The 19 Stage-6 scenes (`src/RimMandrake/Ignition/scenes/sc_*.py`) read the mod only through these names. The",
           "builder implements each stored field under exactly this name, and the scenes then run unchanged. A scene reads a",
           "stored value through the scene library's path grammar; nothing calls a method. While a promised name is absent",
           "from the loaded mod, the row that needs it reads FAIL (the behaviour is missing), never UNMEASURED.", "",
           "Conventions:", ""]
    doc = S.__doc__.split("Conventions (all of them a choice of this page, kept by the build):")[1].strip()
    out += [ln.rstrip() for ln in doc.splitlines()]
    out += ["", "## The map component `%s.RM_IgnitionMapComponent` (read as `map` / `%s`)" % (S.NS, S.MAPCOMP), "",
            "| field | type and meaning |", "|---|---|"]
    out += ["| `%s` | %s |" % (k, v) for k, v in S.MAP_FIELDS.items()]
    out += ["", "SmokeMaterialKind ordinals: " + ", ".join("%s %d" % kv for kv in S.SMOKE_MATERIAL.items()) + "."]
    for title, cls, table in (("wind readers", "RM_CompWindReader", S.WIND_READER_FIELDS),
                              ("breathing pawns", "RM_CompBreathingWatch", S.BREATH_FIELDS),
                              ("the gas fan", "RM_CompGasFan", S.FAN_FIELDS),
                              ("the ash mound", "RM_CompAshMound", S.BURIAL_FIELDS)):
        out += ["", "## `%s.%s` (on %s)" % (S.NS, cls, title), "", "| field | type and meaning |", "|---|---|"]
        out += ["| `%s` | %s |" % (k, v) for k, v in table.items()]
    out += ["", "## Defs the build ships", "", "| defName | what |", "|---|---|"]
    out += ["| `%s` | %s |" % (k, v) for k, v in S.DEFS.items()]
    out += ["", "## Test fixtures (dev-only buildables, `Defs/Fixtures/`)", "",
            "Each fixture registers through the public entry point of its contract (`design/concepts/Ignition/contracts.md`),",
            "so a scene drives the mod with a placed thing and never with a live write (a tuned run counts for no bar).", "",
            "| defName | what it registers |", "|---|---|"]
    out += ["| `%s` | %s |" % (k, v) for k, v in S.FIXTURES.items()]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    t = text()
    if "--check" in sys.argv:
        cur = open(PAGE, encoding="utf-8").read() if os.path.isfile(PAGE) else ""
        print("runtime_surface.md: %s" % ("current" if cur == t else "STALE"))
        sys.exit(0 if cur == t else 1)
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(t)
    print("wrote %s" % PAGE)
