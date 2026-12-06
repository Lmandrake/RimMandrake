"""Run Graffiti scene chains each on its own fresh quicktest map, one modcheck run per chain.

modcheck starts a quicktest only when no map is Playing (runner.ensure_playing_map), so every chain of a run, and runs made one after another,
share one map: an earlier chain's pawns, its mod-setting changes and the save's classic-mode flag stay for the next (visit 1 on ArchBig,
2026-12-06: spree_wall vanished the starting colonists and four later chains found no colonist; the settings chain left classic mode on and
H1_IDEO_RELOAD's site refused). This sends the game to the main menu before each chain, so modcheck starts a new quicktest for it.

Run from the repo root under Windows Python (the bridge binds Windows loopback), with MODCHECK_KEEP_MODLIST=1 passed through WSLENV when the
game already runs the mod's small list:

    MODCHECK_KEEP_MODLIST=1 WSLENV="$WSLENV:MODCHECK_KEEP_MODLIST" python.exe src/RimMandrake/Graffiti/scenes/run_fresh_each.py <chain>...

One line per chain: '<chain> rc=<modcheck exit> sheet=<the newest Transient/modcheck/Graffiti_*.json>'. A menu that is not reached is
'<chain> rc=MENU' and the chain is not run (no reading, never a verdict).
"""
import glob
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))

MENU_WAIT_S = 300          # hang guard for the main menu (measured: a few seconds on the 12-mod list), never a speed bar


def _state(rb_mod):
    h, p, t = rb_mod.resolve_endpoint()
    with rb_mod.RimBridge(h, p, t) as rb:
        return ((rb.call("rimworld/get_game_info", {}) or {}).get("state") or {}).get("programState")


def to_menu():
    """True once the game stands at the main menu (programState Entry)."""
    import rimbridge_client as rb_mod
    try:
        s = _state(rb_mod)
    except Exception:
        s = None
    if s == "Playing":
        try:
            h, p, t = rb_mod.resolve_endpoint()
            with rb_mod.RimBridge(h, p, t) as rb:
                rb.call("rimworld/go_to_main_menu", {})
        except Exception:
            pass                       # a timeout is fatal to the connection, not the call: poll the post-condition
    end = time.time() + MENU_WAIT_S
    while s != "Entry" and time.time() < end:
        time.sleep(1.0)
        try:
            s = _state(rb_mod)
        except Exception:
            s = None
    return s == "Entry"


def newest_sheet(since=0.0):
    """The newest Graffiti sheet written after `since` (a time.time()), or '-' when the run wrote none: a run that crashed before its
    sheet once printed the last chain's sheet, and every later chain read as that chain's result (visit 1, 2026-12-06)."""
    files = sorted((f for f in glob.glob(os.path.join(ROOT, "Transient", "modcheck", "Graffiti_*.json")) if os.path.getmtime(f) >= since),
                   key=os.path.getmtime)
    return os.path.relpath(files[-1], ROOT) if files else "-"


def main(chains):
    for c in chains:
        if not to_menu():
            print("%s rc=MENU sheet=-" % c, flush=True)
            continue
        began = time.time()
        rc = subprocess.call([sys.executable, os.path.join(ROOT, "src", "RimMandrake", "Utils", "modcheck", "cli.py"), "run", "Graffiti",
                              "--chains", c, "--seat", os.environ.get("RM_SEAT", "BENCH")], cwd=ROOT)
        print("%s rc=%d sheet=%s" % (c, rc, newest_sheet(began)), flush=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
