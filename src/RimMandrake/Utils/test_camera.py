"""test_camera.py - point the game camera at the site of an automated live test, so that a person who glances at the game
sees the thing under test (owner, 2026-12-07: "May I ask that the automated tests simply point the camera where the tests
are, just for my sanity, so that when I glance over at what's happening I can see what's being tested?").

One helper for every staging point that live runs pass through (page: design/specs/2026-12-07-test-camera/boundary.md):
the scene library (s.stage, s.shot), validation_core.prepare_site, the FlowWorks concept scenes (_Stage.ticks) and the
modcheck runner (one jump per chain, to its anchor).

The jump is a courtesy. `point` never raises an Exception, never changes a verdict, never focuses the game window and
never sets the zoom: it returns one note, which the caller keeps beside its other notes. One bridge call per jump.

    centre(where)       -> (x, z) or None: a cell (x, z), a rect (x, z, w, h), an "x,z[,w,h]" text, or a list of these
    point(call, where)  -> (ok, note); call(tool, **args) is the caller's own bridge call
    cells_of(args)      -> the cells and rects that one staging call's arguments name (x/z, rect, rects, ops)
    Aim                 -> one site's camera: remember the site, jump before the clock, again after a load or a move
"""
import re

JUMP = "rimworld/jump_camera_to_cell"
# a tool that loads a map puts the camera on the save's own place: the next clock jumps again
LOADS = re.compile(r"^rimworld/(?:load_game|load_game_ready|start_debug_game|start_debug_game_ready)$")
# a tool that moves the camera on purpose: the scene framed its own view, so the courtesy leaves it there until the next load
FRAMES = re.compile(r"^rimworld/(?:jump_camera_to_cell|frame_cell_rect|set_camera_zoom)$")
# Coordinate-bearing tools that concept scenes use to stage the site. Reads and captures can name other plots.
STAGING_TOOLS = frozenset({
    "jawa/build_batch", "jawa/designate_batch", "jawa/destroy_batch", "jawa/flowworks_excavation_drive",
    "jawa/flowworks_pulse", "jawa/lord_assault_spawn", "jawa/order_pawn", "jawa/set_fog", "jawa/set_plants",
    "jawa/set_roof_batch", "jawa/set_terrain_batch", "jawa/spawn_batch", "jawa/spawn_pawn",
})
# A rect wider or taller than this is a map-wide sweep (a clean, a census), not a test site. The default view at the
# game's normal zoom shows about 60 x 35 cells; a site is the part a person can see at once.
SITE_MAX = 60
# The site moved this far from where the camera was put (a scene that stages a second place after its first clock): jump
# again. Below it the camera already shows the new cells.
MOVED = 12
_NUMS = re.compile(r"-?\d+(?:,-?\d+)+")


def _rect(parts):
    """-> (x, z, w, h) from 2, 3 (x, z, rot) or 4 numbers; None for a zero-size or map-wide rect."""
    if len(parts) == 4:
        x, z, w, h = parts
        if w <= 0 or h <= 0 or w > SITE_MAX or h > SITE_MAX:
            return None
        return x, z, w, h
    if len(parts) in (2, 3):
        return parts[0], parts[1], 1, 1
    return None


def _rects(where):
    if where is None or isinstance(where, bool):
        return []
    if isinstance(where, str):
        out = []
        for m in _NUMS.finditer(where):
            r = _rect([int(n) for n in m.group(0).split(",")])
            if r:
                out.append(r)
        return out
    if isinstance(where, (tuple, list)) and where and all(isinstance(n, int) and not isinstance(n, bool) for n in where):
        r = _rect(list(where))
        return [r] if r else []
    if isinstance(where, (tuple, list)):
        return [r for w in where for r in _rects(w)]
    return []


def centre(where):
    """-> (x, z), the centre of the box around every cell and rect in `where`; None when it names none."""
    rs = _rects(where)
    if not rs:
        return None
    x0, z0 = min(r[0] for r in rs), min(r[1] for r in rs)
    x1, z1 = max(r[0] + r[2] for r in rs), max(r[1] + r[3] for r in rs)
    return (x0 + x1) // 2, (z0 + z1) // 2


def point(call, where):
    """Jump the camera to the centre of `where`. -> (ok, note). Never raises an Exception: a failed jump is a note."""
    try:
        c = centre(where)
    except Exception as e:  # noqa: BLE001 - invalid site data must not break a test
        return False, "camera not pointed: could not read site (%s)" % type(e).__name__
    if c is None:
        return False, "camera not pointed: no site cell in %r" % (where,)
    try:
        r = call(JUMP, x=int(c[0]), z=int(c[1]))
    except Exception as e:  # noqa: BLE001 - a courtesy: nothing a jump does may change a test's outcome
        return False, "camera not pointed at %d,%d: %s" % (c[0], c[1], ("%s: %s" % (type(e).__name__, e))[:200])
    if isinstance(r, dict) and r.get("success") is False:
        return False, "camera not pointed at %d,%d: %s" % (c[0], c[1], str(r.get("message") or r.get("error") or r)[:200])
    return True, "camera on %d,%d" % c


def cells_of(args):
    """-> the cells and rects that one bridge call's arguments name: x and z (with w/h or width/height), rect, rects, ops."""
    out = []
    x, z = args.get("x"), args.get("z")
    if isinstance(x, int) and isinstance(z, int) and not isinstance(x, bool) and not isinstance(z, bool):
        w, h = args.get("w", args.get("width")), args.get("h", args.get("height"))
        if isinstance(w, int) and isinstance(h, int):
            out += _rects((x, z, w, h))
        else:
            out.append((x, z, 1, 1))
    for key in ("rect", "rects", "ops"):
        if isinstance(args.get(key), str):
            out += _rects(args[key])
    return out


class Aim(object):
    """One test's camera. `site(where)` adds cells to the site; `loaded()` says the map was loaded (the camera is back on the
    save's place); `framed()` says the scene moved the camera on purpose; `before_clock(call)` jumps when the camera is not
    on the site yet, and returns the note of that jump (None: no jump). At most one jump per load, plus one each time the
    site's centre moves MOVED cells or more. After a load the site is what is staged after it, else the site before it (a
    snapshot reload puts the same scene back)."""

    def __init__(self):
        self.cells, self.prior, self.at, self.notes, self.held = set(), set(), None, [], False

    def site(self, where):
        self.cells.update(_rects(where))     # a set: a scene that reads the same cells in a poll loop adds nothing

    def loaded(self):
        self.prior = self.cells or self.prior
        self.cells, self.at, self.held = set(), None, False

    def framed(self):
        self.held = True

    def seen(self, tool, args):
        """Feed one bridge call: a load resets, a framing call holds, a staging call's cells join the site."""
        if LOADS.match(tool or ""):
            self.loaded()
        elif FRAMES.match(tool or ""):
            self.framed()
        elif tool in STAGING_TOOLS:
            self.site(cells_of(args or {}))

    def before_clock(self, call):
        cells = sorted(self.cells or self.prior)
        c = centre(cells)
        if c is None or self.held:
            return None
        if self.at is not None and abs(c[0] - self.at[0]) < MOVED and abs(c[1] - self.at[1]) < MOVED:
            return None
        _ok, note = point(call, cells)
        self.at = c             # a refused jump is not tried again until the site moves or the map loads
        self.notes.append(note)
        return note
