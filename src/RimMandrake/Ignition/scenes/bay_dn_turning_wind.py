"""Ignition's quiet-range bay dn_turning_wind: the module its row of design/concepts/Ignition/version/range.json names.

It imports the shared adapter core (range_scenes.py, which imports no scene by name) and, statically, only this bay's
scenario and members, so the range's bay fingerprint (range_live.bay_fingerprints) changes only when one of them does.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import range_scenes as _core  # noqa: E402
import dn_turning_wind  # noqa: E402,F401
import sc_turning_wind  # noqa: E402,F401

stage, read, SPLIT_READ = _core.stage, _core.read, _core.SPLIT_READ
