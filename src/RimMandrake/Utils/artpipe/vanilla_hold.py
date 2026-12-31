#!/usr/bin/env python3
"""vanilla_hold.py: the one hold on every drawing that repaints the base game's own art.

The user, 2026-12-31: "Please make sure we're not burning up CODEX again this time on the vanilla regeneration without talking about
art styles and things first, ok?" The switch is the scope art:vanilla of the control store, which ./pipe shows, sets and lifts:

    ./pipe why art:vanilla
    ./pipe off art:vanilla --standing "<the rule>" --why "..." --owner-said "<the user's words>"
    ./pipe on art:vanilla --why "..."

While it stands, each door that orders such a drawing refuses it (`refuse`), and the daemon leaves such a job in pending/ and draws the others
(`drawable`). A store that cannot be read holds these drawings, and no other. Page: design/specs/2026-12-31-vanilla-hold/boundary.md.
"""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "rimflow"))

SCOPE = "art:vanilla"
LIFT = './pipe on %s --why "<what the user ruled on art styles>"' % SCOPE
SHEETS = ("vrp_", "bbl_")       # the orders of repaint/vanilla_repaint.py and repaint/looks.py
GARMENTS, GARMENT_ITEM = "clothes_", "RIMMANDRAKE_REPAINT_EVERY_GARMENT_OF_THE_GAME_AND_ITS"      # clothes/orders.py: our own garments carry another item


def why() -> str | None:
    """Why no drawing of the base game's art may be ordered or drawn now; None: nothing holds it."""
    import sqlite3
    import control
    try:
        c = control.read()
        try:
            rows = control.blocking(c, [SCOPE])
        finally:
            c.close()
    except (control.Unreadable, sqlite3.Error) as e:
        return "could not look whether %s is held: %s" % (SCOPE, e)
    return control.describe(rows[0]) if rows else None


def refuse() -> None:
    """The order step of a door: ends the program while the hold stands."""
    held = why()
    if held:
        raise SystemExit("NOT ORDERED: no drawing that repaints the base game's art goes to Codex now.\n%s\nTo lift it, after the user has ruled: %s" % (held, LIFT))


@functools.lru_cache(None)
def _item(job: Path) -> str | None:
    return json.loads(job.read_text(encoding="utf-8")).get("rimflow_item_id")


def repaints(job: Path) -> bool:
    """Whether this job file orders a repaint of the base game's art. A second round and a reroll keep the beginning of the name."""
    if not job.name.startswith(GARMENTS):
        return job.name.startswith(SHEETS)
    try:
        return _item(job) == GARMENT_ITEM
    except (OSError, ValueError, AttributeError):
        return False


def drawable(jobs) -> list[Path]:
    """The job files that may be drawn now, in their order. The store is asked only when a repaint is among them."""
    jobs = list(jobs)
    held = {p for p in jobs if repaints(p)}
    return [p for p in jobs if p not in held] if held and why() else jobs


def in_flight(root: Path) -> int:
    """How many jobs of a queue wait for a painter or are with one. A held repaint is none of them, else the feeders would call the queue full."""
    waits, runs = ([f for f in (root / d).iterdir() if f.name.endswith(".json") and not f.name.endswith(".manifest.json")] for d in ("pending", "active"))
    return len(drawable(waits)) + len(runs)
