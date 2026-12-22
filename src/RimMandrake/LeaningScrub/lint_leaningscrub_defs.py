#!/usr/bin/env python3
"""Offline lint of the LeaningScrub mod (defs/patches vs C#): see lint_mod_defs.py for the checks.

    python3 src/RimMandrake/LeaningScrub/lint_leaningscrub_defs.py [--mod-dir <dir>] [--quiet]
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint_mod_defs  # noqa: E402

if __name__ == "__main__":
    sys.exit(lint_mod_defs.run("LeaningScrub", sys.argv[1:]))
