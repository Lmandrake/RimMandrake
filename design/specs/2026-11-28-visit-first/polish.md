# Polish: visit first (and other lines on maturation_autonomy.py from its fresh read of 2026-11-28)

- not handled: `src/RimMandrake/rimflow/maturation_autonomy.py` `stop_tickets`: a coverage-stopped mod with an open road
  back still lists road-back items homed off the mod as fix tickets (rare combination). risk: while the mod is coverage-stopped, an open road-back item whose work lies in another home gets
  its one fixer run (a launch the stop's own scope does not cover), changing files of that other home while judging of this
  mod waits; it is met only when a road back is open at the stop and has an item homed off the mod.
- not handled: `src/RimMandrake/rimflow/maturation_autonomy.py` `_road_back`: at an offline stage, when every offline
  item cannot start but game-only items are open, it returns False, so the game-only exit is not considered (rare
  combination). risk: at an offline stage, while every offline item stays unstartable (a dated wait or
  `pipe off item:`) and a game-only item is open, the game-only exit to Stage 6 is never taken, so the mod sits on the
  stage's own decision for as long as the wait or switch stands; only the wait ending or the switch lifting moves it.
