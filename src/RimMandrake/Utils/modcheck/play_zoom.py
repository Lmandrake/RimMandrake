"""Capture a cell rect at a measured px-per-cell ("play zoom"), for screenshots a judge must read.

Why (GRAFFITI_NORTHSTAR_GREEN_FULL_1, live 2026-11-05): `rimworld/screenshot_cell_rect` with no rootSize
captures at the CURRENT camera zoom (rootSize 24 = 19.7 px per cell), and the judge called 7 Graffiti bars
UNJUDGEABLE ("marks repeat about every 20 px", "the crop is too small"). The bar wants ~64 px per cell,
measured on the PNG (Graffiti_trial_plan.md 3.9), so the zoom here is MEASURED, never assumed:

  * px per cell is inversely proportional to rootSize, so K = ppc * rootSize is one number per window.
    K comes from the tool's own reply: clipRect px / paddedRect cells, times appliedRootSize.
  * The first rect shot of a context probes at the current zoom to learn K (and how many cells tall the
    screen is per unit rootSize, from cameraDuringCapture.viewRect); every shot after reuses it. If the rect
    is clipped, probe its center cell instead.
  * Each real shot is taken with rootSize = K / ppc and its measured ppc is checked (TOL); off by more,
    K is re-learned from that reply and the shot retaken once; still off -> UNMEASURED.
  * A rect taller than one screen at that zoom is shot in bands (no padding between them) and stitched
    into ONE image, so a component keeps its single judged shot (judge_cli judges a component's LAST shot).
  * A rect wider than one screen is shot in columns too and stitched side by side (Pyrelands visit 9, 2026-11-24: the game
    window had been resized to 1458 px, and a 23-cell front crop lost the whole watched day as UNMEASURED).
  * A caller that must not get a stitched picture passes `one_shot=True` and sizes its rects by `fit()`: shots taken
    apart meet at a seam that a judge reads as a fault (a brightness step, a live wire caught at two moments; Steve2,
    1280 x 720 px, GimmeSomeSlack walk look arrival 2, 2026-12-13). `calibrate()` learns the zoom before any rect is
    planned.

`shoot()` raises `fail("UNMEASURED: ...")`: the caller passes its ExpectationFailed (no circular import).
"""
import math
import os

TOL = 0.05              # 640 +/- 32 px per 10 cells (Graffiti_trial_plan.md 3.9)
MARGIN_CELLS = 1        # cells kept off the screen edge per band
# A band the game refuses as not fitting the viewport is split smaller and shot again, at most FIT_RETRIES times, each
# shrinking the learned screen by FIT_SHRINK. Danger guarded: a probe whose viewRect overstates the screen sized bands the
# game refused, and the refusal ended a live check with no verdict (Steve1 2026-12-15, sc_fire_catches_and_runs hour 8).
REFUSED_FIT = "does not fit in the viewport"
FIT_RETRIES = 3
FIT_SHRINK = 0.7


class Calibration(object):
    def __init__(self):
        self.k = None           # px per cell * rootSize
        self.tall = None        # visible cells tall per unit rootSize
        self.wide = None        # visible cells wide per unit rootSize

    def learn(self, r):
        if (r or {}).get("fullyVisible") is False:
            return False
        ppc, root = measured_ppc(r), _num((r or {}).get("appliedRootSize"))
        if not ppc or not root:
            return False
        self.k = ppc * root
        cam = (r or {}).get("cameraDuringCapture") or (r or {}).get("cameraBefore") or {}
        vr, croot = cam.get("viewRect") or {}, _num(cam.get("rootSize"))
        if croot and _num(vr.get("height")) and _num(vr.get("width")):
            self.tall = float(vr["height"]) / croot
            self.wide = float(vr["width"]) / croot
            if self.tall > 2.0:
                # the screen is 2 x rootSize cells tall; viewRect adds the partial cells at its edges, and one read in
                # the frame of a zoom change is the old zoom's (Steve3, 1028 x 720 px, 2026-12-15, rootSize 22.5: 67-68
                # x 47-48 read, the tool took 64 x 45 and refused 65 wide or 46 tall; selftest_play_zoom_fit.py)
                self.wide *= 2.0 / self.tall
                self.tall = 2.0
        return True


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def measured_ppc(r):
    """px per cell of a screenshot_cell_rect reply, from the crop it wrote; None when unreadable."""
    r = r or {}
    clip = r.get("clipRect") or {}
    cells = r.get("paddedRect") or r.get("requestedRect") or {}
    vals = [_num(clip.get(a)) / _num(cells.get(a)) for a in ("width", "height")
            if _num(clip.get(a)) and _num(cells.get(a))]
    return sum(vals) / len(vals) if vals else None


def bands(z, h, max_h):
    """Split rows [z, z+h) into the fewest near-equal bands of at most max_h rows, low z first."""
    n = max(1, int(math.ceil(float(h) / max_h)))
    base, extra = divmod(h, n)
    out, zz = [], z
    for i in range(n):
        bh = base + (1 if i < extra else 0)
        out.append((zz, bh))
        zz += bh
    return out


def local_path(p):
    """A Windows path the game wrote, openable from this interpreter (python.exe or WSL)."""
    if not p or os.path.exists(p):
        return p
    if len(p) > 2 and p[1] == ":" and os.name != "nt":
        return "/mnt/%s/%s" % (p[0].lower(), p[3:].replace("\\", "/"))
    return p


def _call(session, rect, root, fname):
    x, z, w, h = rect
    kw = dict(x=x, z=z, width=w, height=h, paddingCells=0, fileName=fname, suppressMessage=True)
    if root:
        kw["rootSize"] = round(root, 3)
    return session.call("rimworld/screenshot_cell_rect", **kw) or {}


def _is_transient_timeout(r):
    text = (str((r or {}).get("message") or "") + " " + str((r or {}).get("error") or "")).lower()
    return "timed out" in text


def _one(session, cal, rect, ppc, fname, fail):
    r = _call(session, rect, cal.k / ppc, fname)
    for attempt in (0, 1):
        got = measured_ppc(r)
        if not (r.get("success") and r.get("path")):
            if attempt == 0 and _is_transient_timeout(r):
                r = _call(session, rect, cal.k / ppc, fname)
                continue
            raise fail(("UNMEASURED: play-zoom shot %s returned no image: %r" % (fname, dict(r)))[:300])
        if r.get("fullyVisible") is False:
            raise fail("UNMEASURED: play-zoom shot %s: rect %s not fully visible at rootSize %s"
                       % (fname, rect, r.get("appliedRootSize")))
        if got and abs(got - ppc) <= TOL * ppc:
            return r
        if attempt or not cal.learn(r):
            raise fail("UNMEASURED: play-zoom shot %s measured %s px per cell, wanted %d +/- %d%%"
                       % (fname, got, ppc, int(TOL * 100)))
        r = _call(session, rect, cal.k / ppc, fname)
    return r


def stitch(rows, out_path):
    """Crops -> one PNG. `rows`: top-down, each a path or a list of paths left to right."""
    from PIL import Image
    grid = [[Image.open(local_path(p)).convert("RGB") for p in (r if isinstance(r, (list, tuple)) else [r])] for r in rows]
    canvas = Image.new("RGB", (max(sum(i.width for i in r) for r in grid), sum(max(i.height for i in r) for r in grid)))
    y = 0
    for r in grid:
        x = 0
        for im in r:
            canvas.paste(im, (x, y))
            x += im.width
        y += max(i.height for i in r)
    canvas.save(local_path(out_path))
    return out_path


def calibrate(session, cal, rect, fname, fail):
    """Learn the zoom (cal.k) and the screen's size from a probe at the current zoom, once."""
    if cal.k is None:
        probe = _call(session, rect, None, fname + "_probe")
        if probe.get("fullyVisible") is False:
            x, z, w, h = rect
            probe = _call(session, (x + w // 2, z + h // 2, 1, 1), None, fname + "_center_probe")
        if not cal.learn(probe):
            raise fail("UNMEASURED: play-zoom calibration: the probe reply is clipped or carries no clipRect/rootSize: %r"
                       % (dict(probe or {}),))
    return cal


def fit(cal, ppc):
    """-> (w, h): the cells one shot at `ppc` holds inside its MARGIN_CELLS, each None when the calibration did not learn
    that side of the screen."""
    root = cal.k / ppc
    return (max(1, int(math.floor(cal.wide * root)) - 2 * MARGIN_CELLS) if cal.wide else None,
            max(1, int(math.floor(cal.tall * root)) - 2 * MARGIN_CELLS) if cal.tall else None)


def shoot(session, cal, rect, padding, ppc, fname, fail, one_shot=False):
    """-> path of ONE image of `rect` (+padding cells) at `ppc` px per cell, or raises fail('UNMEASURED: ...'). With
    `one_shot`, a rect that one screen cannot hold is refused, never stitched."""
    session.call("jawa/clear_ui")
    p = int(padding or 0)
    x, z, w, h = rect[0] - p, rect[1] - p, rect[2] + 2 * p, rect[3] + 2 * p
    calibrate(session, cal, (x, z, w, h), fname, fail)
    for attempt in range(FIT_RETRIES + 1):
        max_w, max_h = fit(cal, ppc)
        parts, cols = bands(z, h, max_h or h), bands(x, w, max_w or w)
        try:
            if len(parts) == 1 and len(cols) == 1:
                return _one(session, cal, (x, z, w, h), ppc, fname, fail)["path"]
            if one_shot:
                raise fail("UNMEASURED: play-zoom shot %s: %d x %d cells do not fit one shot of %s x %s cells at %d px a "
                           "cell (a stitched picture has seams)" % (fname, w, h, max_w, max_h, ppc))
            rows = []
            for i, (bz, bh) in enumerate(parts):
                rows.append([_one(session, cal, (bx, bz, bw, bh), ppc,
                                  "%s_b%d%s" % (fname, i, "c%d" % j if len(cols) > 1 else ""), fail)["path"]
                             for j, (bx, bw) in enumerate(cols)])
            break
        except fail as ex:
            if REFUSED_FIT not in str(ex) or attempt == FIT_RETRIES:
                raise
            # the screen holds fewer cells than the probe's viewRect said (live 2026-12-15, Steve1: a 73x77 band at
            # root 30 refused, the same band at root 40 taken): learn the smaller screen and split again
            root = cal.k / ppc
            cal.tall = FIT_SHRINK * (cal.tall or float(max(parts, key=lambda p: p[1])[1]) / root)
            cal.wide = FIT_SHRINK * (cal.wide or float(max(cols, key=lambda c: c[1])[1]) / root)
    rows.reverse()                        # screen-up is +z: the highest band goes on top
    first = rows[0][0]
    sep = "\\" if "\\" in first else "/"
    out = first.rsplit(sep, 1)[0] + sep + fname + "_stitched__cell_rect.png"
    try:
        return stitch(rows, out)
    except Exception as ex:                # noqa: BLE001 - a missing band or no PIL: the shot is unmeasured
        raise fail("UNMEASURED: play-zoom stitch of %d bands x %d columns failed: %s" % (len(parts), len(cols), ex))
