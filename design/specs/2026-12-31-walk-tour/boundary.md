# BOUNDARY: a tour, several mods' walks in one game, Design Version 0.1.0

Line: `RIMMANDRAKE_THE_FIRST_TOUR_SEVERAL_MODS_WALKS_IN_ONE_GAME`, written 2026-12-31.

The danger: each walk of the user costs a set-up of 30 to 49 minutes before the first look, so most finished mods never get
one. A tour puts the walks of several mods into one loaded game, which stands ready before he asks: one wait, then mod after mod.

Code: in the bridge companion, `src/RimMandrake/bridgetools/JawaBench.BridgeTools/`: `JawaBenchStationPosts.cs` and `JawaBenchStationPostsCore.cs` (the way through several maps),
the signs of several maps in `JawaBenchReviewLabels.cs`, and `JawaBenchMapRest.cs`. The program that builds and holds a tour lives in the
HanSolo repository (`harness/tour.py`, `harness/tour_merge.py`, `harness/walk.py`; its rules: `field_guide/walks.md`).
Offline tests: `selftest_tour_maps.py` (each promise by its name), `selftest_station_posts.py` (its planted faults), `selftest_bridge_hooks.py`. Live: `prove_tour_maps.py`, `prove_station_posts.py`.

## ACCEPTS

- **a-game-with-one-walk-map-or-more.** Each mod stands on a map of its own with one board; the numbers of the stations run on
  from map to map and no number stands twice.
- **signs-in-the-sidecar-of-the-save.** One file for each save, one block `# map <uniqueID>` for each map.
- **a-caller-that-holds-the-game.** `jawa/map_rest` and `jawa/review_label` change a live game.

## DOES NOT SURVIVE (not promised)

- **two-mods-on-one-map.** A map has one board. A second walk on the same map gets no board and no "Pass this mod".
- **time-limits-of-resting-people.** The clock goes on while a map rests, so a person whose job had a time limit takes a new job
  when that map comes into view.
- **a-mod-that-acts-on-all-maps-from-the-game-itself.** A game component or a world component that changes things on a map that is not
  in view still runs.

## PROMISES

- **next-leads-from-the-last-station-of-a-mod-to-the-board-of-the-next.** Across maps; after the last mod, to the first.
- **a-board-offers-the-next-mod.** "Pass this mod, go to: X".
- **back-leads-the-same-way-back.**
- **one-map-works-as-before.** A walk of one map gets the two posts that it always had.
- **the-signs-of-every-map-come-back-with-the-save.** A file that an older companion wrote for one map is read as before.
- **signs-go-on-a-map-that-is-not-in-view.** `mapId` of `jawa/review_label`; the map he looks at stays in view.
- **the-camera-shows-the-scene-that-the-plan-names.** `scene=x1,z1,x2,z2` in the format of a sign: "Next" brings these cells on the
  screen with the sign. Without it the posts look for things near the sign, as before. A bad scene is refused, never ignored.
- **only-the-map-in-view-runs.** With `jawa/map_rest` on: things, people, weather, plants and mod parts of the other maps stay as they
  stand. Off is the default, and a load ends it.

## Live reading

NomadH3, 2026-12-31, 9:58 PM PST, a merged save of three walks (One Light, Jawa people, Windswept): signs, the round and the rest PASS, with
the control (rest off: the other map changes in the same seconds). The clicks need a game that draws; read on ArchSmall with the tour.
