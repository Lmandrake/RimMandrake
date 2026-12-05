# RIMMANDRAKE_ROUTE_LIVE_LOOK_TO_BRIDGE_FROM_WSL

judge_beside live look cannot reach a game on Archmagi

Found in Ignition in-game visit 2 (item RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_TWO, 2026-12-04 about
5:15 PM PST). The visit brief says: start the fresh judge beside the game with
`python3 src/RimMandrake/rimflow/judge_beside.py look <Mod> live_game --sha <sha> --scene <name>` in the foreground. On
Archmagi that command cannot reach the game from either interpreter:

- WSL `python3`: `scene_world.RealBridge` connects to 127.0.0.1:5175 and WSL2 (NAT mode) refuses it. Result: "Look could
  not finish: NO_GAME: the bridge did not answer (python.exe, not WSL python, reaches it)", rc 2.
- Windows `python.exe`: `judge_beside.py` line 36 imports `fcntl`, so it stops at import (ModuleNotFoundError), rc 1.
  The look stack also reads WSL-only state (detached_helper unit records, the control store, spend lines, the claude
  runner), so a Windows-only run is not a small port.

So no fresh judge beside the live game can start on Archmagi, and the live_game card has no route to a sealed verdict
there. No live_game verdict exists for Ignition (version/judge_looks/verdicts.jsonl holds offline_build and
blind_challenge only).

## spec

Give the live look a route from WSL to the game: for example, LiveEvidence's bridge calls (map_info, list_things, the
capture) go through a python.exe relay, the way scene.py runs whole under python.exe; or make the bridge half of the look
a python.exe child that writes the captures and state reads to the look's evidence folder. The judge, the seal and the
spend stay in WSL.

## verify

Acceptance test: with ArchSmall up and a scene staged (for example the walk save IGNITION_0.1.0_WALK_LABELLED loaded),
`python3 src/RimMandrake/rimflow/judge_beside.py look Ignition live_game --sha <a published sha> --game ArchSmall --scene
sc_plumes` ends with a sealed verdict row, not NO_GAME. Red today: rc 2, NO_GAME. An offline unit test with a fake relay
that refuses a WSL socket and answers through the relay is the cheaper red-first test.

## not now

fix-unknown: tried python3 (NO_GAME) and python.exe (no fcntl; the look stack reads WSL-only state). The route is a
design choice between a relay and a Windows-safe judge_beside.
