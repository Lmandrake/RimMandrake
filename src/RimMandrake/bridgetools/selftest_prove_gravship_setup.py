#!/usr/bin/env python3
"""The ship proof must clear an infestation on the quicktest it builds on."""

from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
from unittest.mock import patch


class BuildStarted(Exception):
    """Stop the proof at its first build-site mutation."""


def test_calm_replacement_quicktest():
    current_map = 0
    infested = {2}

    def call(tool, params):
        nonlocal current_map
        if tool == "rimworld/get_game_info":
            return {"status": "game_loaded" if current_map else "main_menu"}
        if tool == "rimworld/start_debug_game_ready":
            current_map += 1
        if tool == "jawa/quiet_site" and params["action"] == "calm":
            if params["clear"]:
                infested.discard(current_map)
            return {"success": True, "verdict": "CALM"}
        if tool == "jawa/gravship_status":
            return {"success": True, "engineCount": 0}
        if tool == "jawa/get_roof_batch":
            return {"success": True, "roofs": ["ThinRockRoof" if current_map == 1 else "None"]}
        if tool == "jawa/get_terrain_batch":
            return {"success": True, "terrains": ["Soil"]}
        if tool == "jawa/destroy_batch":
            assert current_map == 2, "the roofed first map should be rerolled"
            assert current_map not in infested, "the replacement quicktest still has an infestation"
            raise BuildStarted
        return {}

    bridge = SimpleNamespace(connect=lambda: None, call=call)
    modules = {
        "rimbridge_client": SimpleNamespace(
            resolve_endpoint=lambda: ("localhost", 0, ""),
            RimBridge=lambda **kwargs: bridge,
        ),
        "await_lifecycle": SimpleNamespace(
            await_lifecycle=lambda *args: SimpleNamespace(ok=True),
        ),
    }
    with patch.dict(sys.modules, modules), patch.object(sys, "path", sys.path[:]), \
            patch("time.sleep"), patch("atexit.register"):
        try:
            runpy.run_path(str(Path(__file__).with_name("prove_gravship.py")))
        except BuildStarted:
            return
    raise AssertionError("the proof never started building on the replacement quicktest")


if __name__ == "__main__":
    test_calm_replacement_quicktest()
    print("PASS: the replacement quicktest is calmed before building")
