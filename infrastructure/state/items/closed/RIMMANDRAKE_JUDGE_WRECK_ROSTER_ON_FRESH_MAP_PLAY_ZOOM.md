# RIMMANDRAKE_JUDGE_WRECK_ROSTER_ON_FRESH_MAP_PLAY_ZOOM

Replaces `FASCINATING_WORLD_JUNK_1` (filed 2026-09-12 on the owner's words, kept in
`infrastructure/state/items/closed/FASCINATING_WORLD_JUNK_1.md`). Its four phases are built: the census, the donor
ideas, the roster `design/Jawa/worldbuilding/junk/junk_roster.json`, and the re-graphic and re-text (29b71f8f34,
274e6da319). Its live criteria passed on 2026-11-26 on SteveDesktop (`infrastructure/state/live_proofs/FASCINATING_WORLD_JUNK_1.txt`):
A1, 622 junk things of 30 defs, none cut, none in no kind, no car, truck or tank label (J20261126T210118Z-43bce0); A2,
the RUT_FallLine mutator carries the no-old-junk step and a junk factor of 0. One criterion is left: the judge's look.

## spec

1. On a free game, load the small list that the 2026-11-26 proof used (StarWarsPatches, FallLineArrivals, and
   StarWarsRaces, without which no quicktest map generates) and generate a fresh map at a build at or after 039ac93be3.
2. On that map, run `src/RimStarWars/StarWarsPatches/prove_junk_roster_live.py` once more for A1. The codebase is moving
   to RimWorld 1.7 (design/specs/2026-12-03-rimworld-1-7-move/strategy.md); a 1.7 game can add ancient junk defs that no roster
   kind holds, as Biotech's exostrider remains did on 2026-11-26. A def in no kind is a roster fault: add it to a kind
   or the cut list in the roster, regenerate with `gen_junk_roster_cut.py`, and run `selftest_junk_roster.py`.
3. Take a screenshot of that map at play zoom, with the wrecks in view.
4. Make a new roster contact sheet. The sheet of 2026-11-11 (git `8130ec9f07:whittle/fascinating_world_junk_1/evidence/roster_contact_sheet.png`)
   predates the kind `fallen_assault_walker`.
5. A judge agent that did not make the work looks at both against `design/RimMandrake/art_judge_brief.md`: do the
   wrecks read as Star Wars scavenger junk? This is a delegated taste call (CLAUDE.md §Only five acts stay his). Record
   the verdict under `infrastructure/state/delegated/<date>/`.

Never put the game in fullscreen or in focus.

## criteria

- A1 on the fresh map: `prove_junk_roster_live.py` A1 PASS (no cut def, every junk def in a kept kind, no car, truck or
  tank label).
- The judge's verdict file says the wrecks read as Star Wars scavenger junk, or names each wreck that does not. A
  named wreck is fixed by its roster row and art install, and a fresh judge looks again.

Acceptance test: `python.exe src/RimStarWars/StarWarsPatches/prove_junk_roster_live.py` exits 0 on the fresh map, and
the judge's verdict file exists with a pass.

## refs
file: design/Jawa/worldbuilding/junk/junk_roster.json
file: src/RimStarWars/StarWarsPatches/prove_junk_roster_live.py
file: src/RimStarWars/StarWarsPatches/Patches/AncientJunk_RosterCut.xml
file: src/RimStarWars/StarWarsPatches/Patches/AncientJunk_RosterText.xml
file: src/RimUtinni/FallLineArrivals/Defs/GenStepDefs/RUT_FallLine_NoOldJunk.xml
