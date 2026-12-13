# Paired bridge tower acceptance

The independent Gemini art judgment passes all seven current post assets:
`art_judge_final.txt`, conversation `ed6b4225-4168-4673-9298-cbaa14215f00`.
The judgment compares both orientations at station-61 scale and at play zoom
beside the original owner capture. The judgment also reads production
`RM_DeckArt.PrintEnd` and `PostDrawWidth` against the panel projection.

`installed_green.log` records the seven open, tapered silhouettes, unchanged canvases,
grounded feet and cable seats 4–6% below the picture top. `red.log` records the
original solid posts; `parallel_red.log` records the first parallel-sided
candidates. The failed visual rounds are preserved in `round1/` and `round2/`.

`geometry.log` records `DeckEnds_anchor_table_sweep`: 14 styles, 560 ends,
zero faults. The other two `DeckEnds_*` checks also pass. The assembly was
built with `winbuild.py`, then copied into the clone's ignored SelfTest output
folder so the test reads the current source and XML above the assembly. The
shared Windows build stage held an older styles XML; that staged XML was not
used for the passing reading.

The standard sprite validator passes all seven candidates. `validation.log`
records the six unchanged final candidates; `scrapper_validation.log` records
the final brightened Scrapper picture. The validator's faint-edge warnings
and concrete-rim warning are covered by the independent visual judgment.

The evidence is offline. New Unity captures, night lighting and pale terrain
were not tested. The game renderer and all style dimensions remain unchanged.

Reproduce the asset and installed-source checks:

```sh
python3 src/RimMandrake/FlowWorks/art_source/PairedPortals/check.py
python3 src/RimMandrake/FlowWorks/selftest_flowworks_deck_strips.py
```

Reproduce the geometry reading after a SelfTest build copied into this clone:

```sh
DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 DOTNET_ROLL_FORWARD=Major /home/mandrake/.dotnet/dotnet src/RimMandrake/FlowWorks/Source/SelfTest/bin/Release/net8.0/RimMandrakeFlowWorks.SelfTest.dll --only 'DeckEnds_*'
```

The generated prompts and original image paths are in `generation.json`.
`conform.py` registers transparent sprites; `panels.py` composes the comparisons.
The existing mockup renderer keeps decorative lashing caps by default. The
comparison disables that mockup pass because production draws no lashing dots
over the Scrapper saddle.

The sealed Codex code read is `fresh_read.json`; the completed repair is
`fresh_read_repair.json`, commit `f9a9da6312a1f1279950ceaa9dfcf92e12ad47be`.
`repair_tests.log` records both affected selftests passing after the repair.
The regression cases reject a flared solid shaft, reject a deep saddle before
saving, and detect a missing geometry fault response. Hash and geometry plants
are checked independently in `canfail.log`. The repair leaves all seven art
files unchanged. The code-review flag on `conform.py` follows the rule for a
reader that fixes code; no third code read is owed.
