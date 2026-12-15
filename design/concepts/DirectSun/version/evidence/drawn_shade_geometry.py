#!/usr/bin/env python3
"""The geometry of DirectSun's drawn shade, solved offline before the C# (brief of
RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR, step 3: "Solve the geometry offline in Python first, over the
whole range of sun elevation and direction, then write the C#").

Sweep the pin and drawn lee over E = 1..89 degrees and every bearing in 5-degree steps.
Compare the clock and tidal-lock alternatives on a separate 10-degree tile lattice.
  Q1. Does the game's own shadow vector point where DirectSun's shade grid casts? Read three sources of that vector:
      the base game by the clock (GenCelestial.GetLightSourceInfo, RimWorld 1.7 decompile), the tidal-lock mod
      (AlienWorlds.TidallyLocked 1.7, LightSourceInfoPatch.DayPercentPatched, decompiled with ilspycmd 2026-12-15), and
      the fix (the shade grid's own direction, pinned through RM_WeatherEvent_PinnedSun.OverrideShadowVector).
  Q2. Where is the drawn lee? The fix stamps each cell's grid shade into the drawn layer by bilinear sampling across
      cell centres (RM_MountainShade.StampBandShadow). Read the drawn alpha at the centre of every cell round a wall, a
      3x3 tent and a mast's lee, and compare it with the grid's shade there.
  Q3. How long is a pawn's drawn shadow? The pinned vector's length is cot E clamped to [MinRenderLength,
      MaxRenderLength]; read the length the game's shadow shader gets at each E.

Run: python3 design/concepts/DirectSun/version/evidence/drawn_shade_geometry.py   (prints the reading; exit 0)
The C# twin of every rule here is tested in src/RimMandrake/CreatureBehaviors/Source/SelfTest/Program.cs (cases
drawn_shade_*); this file decides nothing at build time.
"""
import math

# ---- the base game's clock vector (GenCelestial.GetLightSourceInfo, LightType.Shadow, daytime branch) ----


def vanilla_vector(day_percent):
    x = -15.0 + 30.0 * day_percent
    y = -1.5 - 2.5 * (x * x / 100.0)
    return x, y


# ---- the tidal-lock mod's vector: GetLightSourceInfo with DayPercent replaced by a constant per tile ----


def tidal_day_percent(lon, lat):
    eff = math.degrees(math.acos(math.cos(math.radians(lon)) * math.cos(math.radians(lat))))
    if lon < 0:
        eff = -eff
    return min(1.0, max(0.0, 0.55 + eff / 180.0))


# ---- DirectSun: the great-circle bearing from the tile to the substellar point (0, 0), shadows fall away ----


def sun_at(lat, lon, sub_lat=0.0, sub_lon=0.0):
    la1, la2 = math.radians(lat), math.radians(sub_lat)
    dl = math.radians(sub_lon - lon)
    cos_arc = math.sin(la1) * math.sin(la2) + math.cos(la1) * math.cos(la2) * math.cos(dl)
    arc = math.degrees(math.acos(max(-1.0, min(1.0, cos_arc))))
    y = math.sin(dl) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dl)
    bearing = math.degrees(math.atan2(y, x))
    return 90.0 - arc, bearing


def shadow_dir(bearing):
    b = math.radians(bearing)
    return -math.sin(b), -math.cos(b)


def angle_between(a, b):
    la, lb = math.hypot(*a), math.hypot(*b)
    if la < 1e-9 or lb < 1e-9:
        return float("nan")
    c = (a[0] * b[0] + a[1] * b[1]) / (la * lb)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


# ---- the grid's cast (RM_SunHeatMath.CastInto, depth overload) ----


def cast_into(grid, w, h, cx, cz, dx, dz, length, tip, depth=1.0):
    if depth <= 0 or length <= 0:
        return
    n = math.hypot(dx, dz)
    dx, dz = dx / n, dz / n
    steps = math.ceil(length * 2)
    last = -1
    for s in range(1, steps + 1):
        t = min(s * 0.5, length)
        rx, rz = dx * t, dz * t
        x = cx + int(math.copysign(math.floor(abs(rx) + 0.5), rx))
        z = cz + int(math.copysign(math.floor(abs(rz) + 0.5), rz))
        if x < 0 or z < 0 or x >= w or z >= h:
            return
        if x == cx and z == cz:
            continue
        i = z * w + x
        if i == last:
            continue
        last = i
        frac = t / length
        v = 1.0 if frac <= 0.75 else 1.0 - (1.0 - tip) * ((frac - 0.75) / 0.25)
        v = max(0.0, min(1.0, v)) * depth
        grid[i] = max(grid[i], v)


def stamp(cells, w, h, tpc):
    """RM_MountainShade.StampBandShadow: bilinear across cell centres."""
    tw, th = w * tpc, h * tpc
    a = [0.0] * (tw * th)
    for tz in range(th):
        vz = (tz + 0.5) / tpc - 0.5
        z0 = math.floor(vz)
        fz = vz - z0
        z1 = min(max(z0 + 1, 0), h - 1)
        z0 = min(max(z0, 0), h - 1)
        for tx in range(tw):
            vx = (tx + 0.5) / tpc - 0.5
            x0 = math.floor(vx)
            fx = vx - x0
            x1 = min(max(x0 + 1, 0), w - 1)
            x0 = min(max(x0, 0), w - 1)
            b00, b10 = cells[z0 * w + x0], cells[z0 * w + x1]
            b01, b11 = cells[z1 * w + x0], cells[z1 * w + x1]
            top = b00 + (b10 - b00) * fx
            bot = b01 + (b11 - b01) * fx
            a[tz * tw + tx] = max(0.0, min(1.0, top + (bot - top) * fz))
    return a, tw


def cot(e):
    e = math.radians(max(0.5, min(90.0, e)))
    return math.cos(e) / math.sin(e)


MIN_RENDER, MAX_RENDER = 0.25, 15.0      # RM_SunHeatMath.PinnedShadowMinLength / MaxLength (the fix)


def pinned_sweep():
    """Read direction error and length from the modeled RM_SunHeatMath.PinnedShadowVector."""
    readings = {}
    for e in range(1, 90):
        length = min(MAX_RENDER, max(MIN_RENDER, cot(e)))
        for bearing in range(0, 360, 5):
            direction = shadow_dir(bearing)
            scale = length / math.hypot(*direction)
            vector = (direction[0] * scale, direction[1] * scale)
            readings[e, bearing] = angle_between(vector, direction), math.hypot(*vector)
    return readings


def main():
    print("# Drawn shade geometry, DirectSun (offline study)\n")
    # Q1 ------------------------------------------------------------------------------------------------------
    worst_clock, worst_tidal, n = 0.0, 0.0, 0
    tidal_rows = []
    for lat in range(-80, 81, 10):
        for lon in range(-170, 181, 10):
            e, bearing = sun_at(lat, lon)
            if e <= 1 or e >= 89:
                continue
            want = shadow_dir(bearing)
            n += 1
            for hour in range(6, 19):       # a day/night world's daylight hours
                worst_clock = max(worst_clock, angle_between(vanilla_vector(hour / 24.0), want))
            tv = vanilla_vector(tidal_day_percent(lon, lat))
            dt = angle_between(tv, want)
            worst_tidal = max(worst_tidal, dt)
            if (lat, lon) in ((40, 0), (-40, 0), (0, 40), (0, -40), (60, 60), (-30, 120)):
                tidal_rows.append((lat, lon, e, want, tv, dt))
    print("Q1. The game's drawn shadow direction against the shade grid's, over %d sunlit tiles on a 10-degree lattice:" % n)
    print("  base game by the clock: worst disagreement %.0f degrees in daylight hours (it swings with the hour)" % worst_clock)
    print("  tidal-lock mod (fixed per tile, its own formula): worst disagreement %.0f degrees" % worst_tidal)
    for lat, lon, e, want, tv, dt in tidal_rows:
        print("    tile lat %+d lon %+d (E %.0f): grid casts toward (%.2f, %.2f), tidal mod draws (%.2f, %.2f): off by %.0f deg"
              % (lat, lon, e, want[0], want[1], tv[0] / math.hypot(*tv), tv[1] / math.hypot(*tv), dt))
    readings = pinned_sweep()
    worst_fix = max(error for error, length in readings.values())
    print("  pinned vector over %d suns (E 1..89, bearing every 5 deg): worst disagreement %.6f degrees\n"
          % (len(readings), worst_fix))

    # Q2 ------------------------------------------------------------------------------------------------------
    w = h = 24
    tpc = 3
    worst_centre = 0.0
    lit_drawn = 0
    shaded_undrawn = 0
    cases = 0
    for e in range(1, 90):
        for bearing in range(0, 360, 5):
            d = shadow_dir(bearing)
            grid = [0.0] * (w * h)
            # a wall (height 1) at (8, 12), a mast (lee height 3.5) at (16, 12), a 3x3 tent footprint at (11..13, 4..6)
            cast_into(grid, w, h, 8, 12, d[0], d[1], min(16.0, 1.0 * cot(e)), 0.6)
            cast_into(grid, w, h, 16, 12, d[0], d[1], max(1.0, min(16.0, 3.5 * cot(e))), 0.6, 0.8)
            for x in range(11, 14):
                for z in range(4, 7):
                    grid[z * w + x] = max(grid[z * w + x], 0.8)
            a, tw = stamp(grid, w, h, tpc)
            cases += 1
            for z in range(h):
                for x in range(w):
                    g = grid[z * w + x]
                    c = a[(z * tpc + tpc // 2) * tw + x * tpc + tpc // 2]
                    worst_centre = max(worst_centre, abs(c - g))
                    if g <= 0 and c > 0:
                        lit_drawn += 1
                    if g > 0 and c <= 0:
                        shaded_undrawn += 1
    print("Q2. Drawn lee against the grid's lee, %d suns (E 1..89, bearing every 5 deg), wall + mast + tent:" % cases)
    print("  worst |drawn alpha - grid shade| at a cell centre: %.4f" % worst_centre)
    print("  cells lit in the grid but drawn at their centre: %d; cells shaded but not drawn at their centre: %d" % (lit_drawn, shaded_undrawn))
    print("  (between two cell centres the drawing eases over one cell, as the mountain band does)\n")

    # Q3 ------------------------------------------------------------------------------------------------------
    print("Q3. The pinned vector's length (the shader's _CastVect), cot E clamped to [%.2f, %.0f]:" % (MIN_RENDER, MAX_RENDER))
    print("  Sample of all 89 elevations at bearing 0 degrees:")
    for e in (2, 5, 10, 14, 20, 30, 45, 60, 75, 85, 89):
        L = readings[e, 0][1]
        print("  E %2d: cot %.2f -> drawn vector %.2f (a pawn's blob shadow leans %.2f cells down-sun per unit height)"
              % (e, cot(e), L, L))
    print("\nResult: pin the game's vector to the grid's direction times the clamped cot E; stamp the grid's solid lee"
          " and gear cover into the one drawn layer; hide the base game's building edge shadows where the grid casts.")


if __name__ == "__main__":
    main()
