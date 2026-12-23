"""Blue Desert cold hold: the game's heat unit in joules, the ice's real heat budget, a hold's leak.
Inputs and their sources are in README.md. Run: python3 calc_blue_ice.py"""
TICKS_PER_DAY = 60000                      # GenDate.TicksPerDay [measured, game source]
S_PER_TICK = 86400 / TICKS_PER_DAY         # 1.44 s of game time per tick
S_PER_GAME_SECOND = 60 * S_PER_TICK        # energyPerSecond is per 60 ticks (CompTickRare x 250/60) -> 86.4 s
J_PER_UNIT = 175 * S_PER_GAME_SECOND / 21  # vanilla Heater: 21 units/s on 175 W, resistive [measured, Core defs]
L_F = 333.55e3; C_ICE = 2050.0; M = 3.0    # J/kg, J/(kg K) at -10 C, kg per block (RM_BlueIce Mass 3)
TILES = {"coldest": -58.0, "p10": -55.1, "median": -42.6, "p90": -30.2, "warmest": -19.4}  # 1029 tiles [measured]
TARGET = -5.0

print(f"1 heat unit = {J_PER_UNIT:.0f} J; a pile's -12/s draw = {12*J_PER_UNIT/S_PER_GAME_SECOND:.0f} W")
print(f"melting one block (latent only) = {M*L_F/1e3:.0f} kJ = {M*L_F/J_PER_UNIT:.0f} units")
for k, t in TILES.items():
    sens = M * C_ICE * (TARGET - t)
    print(f"{k:8s} {t:6.1f} C: warming a block to {TARGET} C absorbs {sens/1e3:5.0f} kJ = {sens/J_PER_UNIT:4.0f} units"
          f"  (game: 500, ratio {500/(sens/J_PER_UNIT):.2f})")

def leak_units_per_s(cells, eq_cells, eq_temps, t_room, outdoor, thin_roof=1.0):
    """RoomTempTracker.EqualizeTemperature, every 120 ticks: walls + thin roof, in units per game second."""
    mean_dt = sum(t - t_room for t in eq_temps) / len(eq_temps)
    wall = mean_dt * eq_cells * 120 * 0.00017 / cells          # degrees per interval
    roof = (outdoor - t_room) * thin_roof * 5e-5 * 120
    return (wall + roof) * cells / 2.0                         # 120 ticks = 2 game seconds

def equilibrium(cells, eq_temps, outdoor):
    lo, hi = -80.0, 40.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if leak_units_per_s(cells, len(eq_temps), eq_temps, mid, outdoor) > 0: lo = mid
        else: hi = mid
    return mid

# 5x5 hold, 20 equalize cells. Case A: one side (5 cells) against a 21 C room, rest outdoors. Case B: walled in by 21 C rooms.
for name, out in (("median", -42.6), ("warmest", -19.4)):
    a = [21.0] * 5 + [out] * 15
    print(f"{name}: 5x5 hold, one wall on a 21 C room, no ice: settles at {equilibrium(25, a, out):.1f} C")
    b = [21.0] * 20
    need = -leak_units_per_s(25, 20, b, TARGET, out)
    print(f"{name}: 5x5 hold walled in by 21 C rooms, thin roof: settles at {equilibrium(25, b, out):.1f} C;"
          f" holding {TARGET} C costs {-need:.2f} units/s -> a 500-unit block lasts {500/-need*60/2500:.1f} h,"
          f" a real ({M*C_ICE*(TARGET-out)/J_PER_UNIT:.0f}-unit) block {M*C_ICE*(TARGET-out)/J_PER_UNIT/-need*60/2500:.1f} h")
