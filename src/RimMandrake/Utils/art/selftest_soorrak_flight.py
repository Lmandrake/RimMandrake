#!/usr/bin/env python3
"""selftest_soorrak_flight.py - the soaring soorrak that the user accepted on 2026-12-25 is whole in the mod.

The frames are redrawn poses, not a cut-out of the standing picture, so flyer_gate.py (WHOLE_BODY) asks this check in
place of the body lock. Offline, read-only. Checks:
  1. form: 12 frames in each of the three views, square, one size, no drawn pixel within 2 % of the canvas edge;
  2. motion: a beat in every view. A soaring bird holds its poses on purpose (frames 11, 12, 1 and 2 are one glide), so
     the check is four different poses or more, and none held longer than four frames round the loop;
  3. def: 12 frames, 4 ticks each, drawOffscreen (without it the game culls the bird by its one cell, and a wing still
     in view vanishes at the screen's edge);
  4. rock top: RM_SoorrakFlight.cs lifts the bird over the fog and the rock's top while either lies within a wing's
     reach, so the radius that NearFog searches covers the farthest drawn pixel of the largest life stage, lift included.
  5. facing: a soar sets the bird's facing once, along the whole line. Set again at each cell, a slanted soar flips
     between the rear and the side view; the game restarts the beat at each flip, and for one tick it draws the side
     view unmirrored, so the bird flies tail first (seen live, 2026-12-25).
  6. fog: the game culls a pawn by the cell it is drawn on, which lags behind the cell it stands on. The over-fog switch
     (CullPrefix) asks both, or the bird vanishes for a few ticks as it leaves the unseen rock (seen live, 2026-12-25).
  7. threads: the game reads DrawPos on the worker threads of its pre-draw job, so the lift reads no UnityEngine.Time
     (main thread only; RealTime.frameCount is the game's cached copy), and the night tint compares the same clock.
Planted faults, each red: a beat stuck on one pose, a frame that touches the edge, the old radius, no drawOffscreen, a
facing set at each cell, an over-fog switch that asks only the standing cell, a lift that reads Time.frameCount.
Exit 0 = all pass, 1 = a check failed.

    python3 src/RimMandrake/Utils/art/selftest_soorrak_flight.py
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[1] / "Stillsand"
sys.path.insert(0, str(HERE))
from selftest_skinflap_flutter import changed_share, parse_size  # noqa: E402

DEF = "RM_Soorrak"
FRAMES, TICKS = 12, 4
FACINGS = ("east", "north", "south")
MARGIN = 0.02          # of the canvas: a drawn pixel nearer to the edge is a clipped wing
MIN_CHANGED = 0.005    # share of the drawn bird that differs between two poses: a held pose reads 0
MIN_POSES, MAX_HOLD = 4, 4
LIFT = 0.6             # cells: the game draws a flying pawn this far north of its cell (Pawn_DrawTracker)


def edge_faults(frames: list[np.ndarray]) -> list[int]:
    """The frame numbers with a drawn pixel in the margin."""
    out = []
    for i, a in enumerate(frames, 1):
        m = int(a.shape[0] * MARGIN)
        inner = a[m:-m, m:-m, 3] > 8
        if (a[..., 3] > 8).sum() != inner.sum():
            out.append(i)
    return out


def beat(frames: list[np.ndarray]) -> tuple[int, int]:
    """(different poses, the longest hold round the loop in frames)."""
    poses: list[np.ndarray] = []
    order = []
    for a in frames:
        k = next((i for i, p in enumerate(poses) if changed_share(a, p) < MIN_CHANGED), len(poses))
        if k == len(poses):
            poses.append(a)
        order.append(k)
    longest = run = 1
    for a, b in zip(order * 2, (order * 2)[1:]):
        run = run + 1 if a == b else 1
        longest = max(longest, run)
    return len(poses), min(longest, len(frames))


def beats(frames: list[np.ndarray]) -> bool:
    poses, hold = beat(frames)
    return poses >= MIN_POSES and hold <= MAX_HOLD


def reach(frames: list[np.ndarray]) -> float:
    """The farthest drawn pixel from the canvas centre, as a share of the canvas width."""
    far = 0.0
    for a in frames:
        ys, xs = np.where(a[..., 3] > 64)
        c = (a.shape[0] - 1) / 2
        far = max(far, float(np.hypot(xs - c, ys - c).max()) / a.shape[0])
    return far


def lift_radius(source: str) -> float:
    body = source[source.index("private static bool NearFog"):]
    return float(re.search(r"NumCellsInRadius\(([\d.]+)f\)", body).group(1))


def _brace_span(text: str, start: int) -> tuple[int, int] | None:
    open_brace = text.find("{", start)
    if open_brace < 0:
        return None
    depth = 0
    for j in range(open_brace, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return open_brace, j + 1
    return None


def _method_body(source: str, signature: str) -> str:
    m = re.search(signature, source)
    if not m:
        return ""
    head = re.search(r"\{|=>", source[m.end():])
    if not head:
        return ""
    if head.group(0) == "=>":
        end = source.find(";", m.end() + head.end())
        return source[m.start():end + 1] if end >= 0 else ""
    span = _brace_span(source, m.end() + head.start())
    return source[m.start():span[1]] if span else ""


def facing_faults(source: str) -> list[str]:
    fly = source[source.index('ToilMaker.MakeToil("RM_SoarFly")'):]
    fly = fly[:fly.index("yield return fly")]
    sets = [m.start() for m in re.finditer(r"pawn\.Rotation\s*=", fly)]
    if len(sets) != 1:
        return [f"the soar sets the facing in {len(sets)} places, not one"]
    pos = sets[0]
    if pos >= fly.index("while (lineIndex < line.Count)"):
        return ["the soar sets the facing at each cell"]
    tick = re.search(r"\btick(?:Interval)?Action\b", fly)
    if tick and pos > tick.start():
        init = re.search(r"\bif\s*\(\s*line\s*==\s*null\s*\)", fly[tick.start():])
        span = _brace_span(fly, tick.start() + init.end()) if init else None
        if not span or not (span[0] < pos < span[1]):
            return ["the soar sets the facing on every tick"]
    return []


def fog_faults(source: str) -> list[str]:
    body = source[source.index("public static void CullPrefix"):source.index("public static void CullPostfix")]
    helper = _method_body(source, r"bool DrawnOverFog\([^)]*\)")
    has_standing = bool(re.search(r"Position\.Fogged\(", helper))
    has_drawn = bool(re.search(r"DrawPos\.ToIntVec3\(\).*?(?<!Position)\.Fogged\(", helper, re.S))
    return [] if "DrawnOverFog(p, map)" in body and has_standing and has_drawn else [
        "CullPrefix does not ask both standing and drawn cells"
    ]


def thread_faults(source: str) -> list[str]:
    """DrawPos is read on worker threads (DynamicDrawManager's pre-draw job), where UnityEngine.Time throws."""
    lift = _method_body(source, r"void DrawPosPostfix\([^)]*\)")
    near = _method_body(source, r"bool NearFog\([^)]*\)")
    tint = _method_body(source, r"void TintPostfix\([^)]*\)")
    if not (lift and near and tint):
        return ["DrawPosPostfix, NearFog or TintPostfix not found"]
    bad = [f"the DrawPos lift reads {m} off the main thread" for m in re.findall(r"\bTime\.\w+", lift + near)]
    if not ("liftedFrame = RealTime.frameCount" in lift and "RealTime.frameCount - liftedFrame" in tint):
        bad.append("the lift's frame stamp and the night tint do not both read RealTime.frameCount")
    return bad


def def_faults(race: ET.Element, kind: ET.Element) -> list[str]:
    bad = []
    for tag, want in (("flyingAnimationFrameCount", str(FRAMES)), ("flyingAnimationTicksPerFrame", str(TICKS))):
        if (kind.findtext(tag) or "").strip() != want:
            bad.append(f"{tag} is {kind.findtext(tag)}, not {want}")
    if (race.findtext("drawOffscreen") or "").strip().lower() != "true":
        bad.append("drawOffscreen is not true")
    return bad


def main() -> int:
    fails = []

    def want(ok: bool, what: str) -> None:
        print(("PASS " if ok else "FAIL ") + what)
        if not ok:
            fails.append(what)

    root = ET.parse(MOD / "Defs/ThingDefs_Races/RM_Stillsand_Fillout.xml").getroot()
    race = next(e for e in root.findall("ThingDef") if e.findtext("defName") == DEF)
    kind = next(e for e in root.findall("PawnKindDef") if e.findtext("defName") == DEF)
    faults = def_faults(race, kind)
    want(not faults, "def: " + ("; ".join(faults) or "12 frames, 4 ticks each, drawn past the screen's edge"))

    prefix = MOD / "Textures" / kind.findtext("flyingAnimationFramePathPrefix").strip()
    views = {}
    for f in FACINGS:
        paths = [Path(f"{prefix}{i}_{f}.png") for i in range(1, FRAMES + 1)]
        missing = [p.name for p in paths if not p.is_file()]
        want(not missing, f"form {f}: " + (f"missing {missing}" if missing else "12 frames"))
        if missing:
            continue
        views[f] = fr = [np.array(Image.open(p).convert("RGBA")) for p in paths]
        want(len({a.shape for a in fr}) == 1 and fr[0].shape[0] == fr[0].shape[1], f"form {f}: square, one size")
        want(not edge_faults(fr), f"form {f}: frames that touch the edge: {edge_faults(fr)}")
        want(beats(fr), f"motion {f}: (poses, longest hold) = {beat(fr)}")

    source = (MOD / "Source/New/Nest/RM_SoorrakFlight.cs").read_text(encoding="utf-8")
    want(not facing_faults(source), "facing: " + ("; ".join(facing_faults(source)) or "set once, along the whole soar"))
    old = 'ToilMaker.MakeToil("RM_SoarFly") while (lineIndex < line.Count) { pawn.Rotation = x; } yield return fly'
    want(bool(facing_faults(old)), "planted: a facing set at each cell is red")
    per_tick = ('ToilMaker.MakeToil("RM_SoarFly") fly.tickAction = () => { if (line == null) { line = L(); } '
                'pawn.Rotation = x; while (lineIndex < line.Count) { } }; yield return fly')
    want(bool(facing_faults(per_tick)), "planted: a facing set every tick before the cell loop is red")
    want(not fog_faults(source), "fog: " + ("; ".join(fog_faults(source)) or "the over-fog switch asks the drawn cell too"))
    old = "public static void CullPrefix p.Position.Fogged(map) public static void CullPostfix"
    want(bool(fog_faults(old)), "planted: an over-fog switch that asks only the standing cell is red")
    standing_only = ("public static void CullPrefix DrawnOverFog(p, map) "
                     "private static bool DrawnOverFog(Pawn p, Map map) { return p.Position.Fogged(map); } "
                     "public static void CullPostfix void Other(Pawn p, Map map) { var c = p.DrawPos.ToIntVec3(); c.Fogged(map); }")
    want(bool(fog_faults(standing_only)), "planted: a DrawnOverFog that asks only the standing cell is red")
    drawn_only = ("public static void CullPrefix DrawnOverFog(p, map) "
                  "private static bool DrawnOverFog(Pawn p, Map map) { IntVec3 d = p.DrawPos.ToIntVec3(); return d.InBounds(map) && d.Fogged(map); } "
                  "public static void CullPostfix")
    want(bool(fog_faults(drawn_only)), "planted: a DrawnOverFog that asks only the drawn cell is red")
    want(not thread_faults(source), "threads: " + ("; ".join(thread_faults(source)) or "the DrawPos lift reads the cached frame"))
    stubs = "bool NearFog(IntVec3 at) { } void TintPostfix(int a) { if (RealTime.frameCount - liftedFrame > 1) { } } "
    old = stubs + "void DrawPosPostfix(Pawn p) { liftedFrame = Time.frameCount; }"
    want(bool(thread_faults(old)), "planted: a DrawPos lift that reads Time.frameCount is red")
    mixed = ("bool NearFog(IntVec3 at) { } void DrawPosPostfix(Pawn p) { liftedFrame = RealTime.frameCount; } "
             "void TintPostfix(int a) { if (Time.frameCount - liftedFrame > 1) { } }")
    want(bool(thread_faults(mixed)), "planted: a night tint on another clock than the lift's stamp is red")
    if len(views) == len(FACINGS):
        size = max(parse_size(s.findtext("bodyGraphicData/drawSize")) for s in kind.findall("lifeStages/li"))
        size *= float(kind.findtext("flyingAnimationDrawSize"))
        cells = max(reach(fr) for fr in views.values()) * size + LIFT
        want(lift_radius(source) >= cells, f"rock top: lifted within {lift_radius(source)} cells, wings reach {cells:.1f}")
        fr = views["east"]
        want(not beats([fr[0]] * 6 + fr[6:]), "planted: a beat stuck on one pose is red")
        cut = fr[0].copy()
        cut[300:340, :4] = 255
        want(edge_faults([cut]) == [1], "planted: a frame that touches the edge is red")
        want(2.9 < cells, "planted: the old radius of 2.9 cells is red")
    want("drawOffscreen is not true" in def_faults(ET.Element("ThingDef"), kind), "planted: no drawOffscreen is red")
    print(f"selftest_soorrak_flight: {'FAIL ' + str(len(fails)) if fails else 'ok'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
