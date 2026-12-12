#!/usr/bin/env python3
"""Selftest: modset_builder refuses to write a game's ModsConfig.xml while another live driver holds that game.

Danger: two runs of one seat on one game. The seat gate (bridge_ok's rfmodel.bridge_gate) passes a run of the same seat,
so a run whose `./game down` was refused by the other run's driver lock still wrote the list, and the other run's
restart then loaded it (2026-12-12 05:01 PST, ArchSmall: the DirectSun run's tier under WreckedMachines' rehearsal).
Run: python3 src/RimMandrake/Utils/selftest_modset_driver_gate.py   (exit 0 every case green, 1 otherwise)
"""
import io
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))
import modset_builder as MB  # noqa: E402
import game_lock  # noqa: E402


def _gate(answer, override=None):
    real = game_lock.query, game_lock.mine
    game_lock.query = lambda g, pipe=True, path=None: dict(answer, game=g)
    game_lock.mine = lambda g, path=None: (0 if answer.get("mine") else 1, "")
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            ok = MB.driver_ok(override)
    finally:
        game_lock.query, game_lock.mine = real
    return ok, out.getvalue()


def _apply_gate(other):
    before = b"<ModsConfigData><activeMods><li>holder.list</li></activeMods></ModsConfigData>"
    out = io.StringIO()
    with TemporaryDirectory() as tmp:
        config = Path(tmp) / "ModsConfig.xml"
        config.write_bytes(before)
        with patch.multiple(
            MB, CONFIG=str(config), BACKUPS=os.path.join(tmp, "backups"),
            CONFIG_LOCK=os.path.join(tmp, "lock"), scan=lambda: {MB.ZOOM: {"name": "Zoom"}},
            bridge_ok=lambda override: True, game_running=lambda: False,
            resolve_tier=lambda tier, installed: ([MB.ZOOM], [], []),
            full_mod_count=lambda: 0, game_version=lambda: None, journal=lambda *a, **kw: None,
        ), patch.multiple(
            game_lock, current_game=lambda: "a",
            query=lambda game: dict(other, game=game), mine=lambda game: (1, ""),
        ), patch.object(sys, "argv", ["modset_builder.py", "--tier", "bridge", "--apply"]), patch.object(
            sys, "path", sys.path[:],
        ), patch.dict(sys.modules, {"telemetry_emit": SimpleNamespace(emit_change=lambda *a, **kw: None)}), redirect_stdout(out):
            rc = MB.main()
        if config.read_bytes() != before:
            return "--apply overwrote the holder's ModsConfig.xml"
        if rc != 1 or other["purpose"] not in out.getvalue():
            return "--apply did not report the driver refusal (exit %s): %s" % (rc, out.getvalue())
    return None


def main():
    bad = []
    other = {"state": "HELD", "seat": "BENCH", "purpose": "full WM range rehearsal", "alive": True, "mine": False}
    cases = [
        ("another live driver holds the game: refused", other, None, False),
        ("this process holds it: written", dict(other, mine=True), None, True),
        ("the game is free: written", {"state": "FREE"}, None, True),
        ("the lock cannot be looked at: written, as before this gate (the seat gate still stands)",
         {"state": "UNKNOWN", "cause": "no lock path"}, None, True),
        ("another live driver, overridden with a reason: written", other, "the holder asked me to", True),
    ]
    for name, answer, override, want in cases:
        ok, said = _gate(answer, override)
        if ok is not want:
            bad.append("%s: driver_ok -> %s (%s)" % (name, ok, said.strip()[:200]))
        elif not want and "full WM range rehearsal" not in said:
            bad.append("%s: the refusal does not name the holder's purpose: %s" % (name, said.strip()[:200]))
        print("%s %s" % ("PASS" if ok is want else "FAIL", name))
    failure = _apply_gate(other)
    if failure:
        bad.append(failure)
    print("%s --apply leaves the holder's list intact" % ("FAIL" if failure else "PASS"))
    total = len(cases) + 1
    print("%d of %d green" % (total - len(bad), total))
    for b in bad:
        print("FAIL " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
