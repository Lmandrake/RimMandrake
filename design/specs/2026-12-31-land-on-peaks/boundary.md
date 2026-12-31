# Boundary for a ship that lands on impassable mountains

Code: `src/RimMandrake/BiomesShell/Source/RM_LandOnPeaks.cs`, the switch in `src/RimMandrake/BiomesShell/Source/RM_BiomesMod.cs`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_land_on_peaks.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_land_on_peaks_live.py` (the caller holds the game).

The user, 2026-12-31: "We should ensure we can land on the mountains where the contagion the forge dwell. Is that a setting we simply specify? Or will the game
resist due to mountainous nature?"

The answer: the game lets a ship land on mountainous tiles, which are all 44 tiles of the Forge and 440 of the 504 tiles of the Contagion. It refuses impassable
mountains, which are the other 64 tiles of the Contagion. No setting of the game changes that.

## How it works

- One rule of the game refuses those tiles: `TileFinder.IsValidTileForNewSettlement`, which reads the hills of the tile once. The pilot console asks it for a
  gravship, and the world map asks it for people who settle.
- In that one method the read of the hills asks `RM_LandOnPeaks.HillsFor` instead. For a gravship an impassable tile then counts as mountainous.
- The tile never changes, so the globe draws the peaks and people on foot cannot cross them.
- Fuel and distance need no change: the game counts the path of a ship over impassable tiles.
- The game makes the map of an impassable tile as it makes one of a mountainous tile, with a little more rock, and it
  clears the place of the ship, by the ship's own cells, before all else. So a ship of any size that fits on the map gets its place on the first landing, also on the
  Forge, where the game puts rock in the place of lava under the hull.

## ACCEPTS

- Mod Settings of Baroque Biomes: "A gravship can land on impassable mountains" (`landOnPeaks`, on).

## DOES NOT SURVIVE

- A version of the game that reads the hills in that rule more than once, or not at all: the patch writes an error in the log at the start.
- People who leave the ship on foot: they come out on the nearest tile that can be crossed, and cannot walk back to the peak. The ship is the only way in and out.

## PROMISES

- **one-read-is-swapped.** The rule reads the hills once, and that read is the only thing that the patch changes.
- **a-ship-may-land.** With the switch on, the rule takes an impassable tile for a gravship.
- **nobody-else-may.** For people on foot, and with the switch off for a gravship too, the rule refuses as the game does.
- **other-hills-stay.** For each other kind of hills the rule sees what the tile says.
- **switch-is-kept.** The switch is on by default, is saved, and is in the settings window.
- **shipped.** The committed DLL is built from these sources.
- Live: **refused-when-off**, **every-peak-is-open.** The check of the pilot console refuses each impassable tile of our planet with the switch off, and none with it on.
- Live: **the-peak-stays.** The same tiles are impassable with the switch on.
- Live: **a-ship-lands.** The clan's ship flies to an impassable Contagion tile, a mountainous Contagion tile and a mountainous Forge tile, and the player's own
  landing tool takes the place that the map keeps for it.
- Live: **the-map-has-room.** Beside the ship each of those maps has an open square of 30 x 30 cells at least, with no roof, deep lava or deep water.

## COST

One comparison each time the game judges a tile for a landing. Nothing runs in play.
