## spec

`python.exe src/RimMandrake/bridgetools/prove_flowworks_pulse.py` reads 2 FAIL in its P2 rows on a working FlowWorks build.
The oracle is wrong, not the game or the bridge tool.

The bridge review's companion part (`c6ae43ed34`, "sheet water per pulse") made `jawa/flowworks_pulse` move spilled
sheet water once per pulse, as `RM_MapComponent_Excavation.DoPulse` does in play. On Steve2 on 2026-12-14, three natural
game pulses on one site gave `[5000,0,0,0]`, `[2803,2803,0,0]` and `[2101,2101,2101,0]`, with stock 1.2101. These are
identical to the tool's output on the same site. The oracle (`src/RimMandrake/FlowWorks/northstar/validation_v2.py`
`PulseOracle`, engine `src/RimMandrake/FlowWorks/northstar/level_water.py` `exact_pulse`) expects `[3334,3333,0,0]`,
`[2500,2500,2500,0]` and stock 1.25: it has no film or sheet model at all.

Port the film/sheet pass of `src/RimMandrake/FlowWorks/Source/RM_FilmMath.cs` into `level_water.exact_pulse`, so that
the oracle predicts what the game does. Do not change the game or the tool to meet the oracle.

## verify

Offline: a `level_water` selftest case of the P2 site, red today, that predicts `[2803,2803,0,0]` and
`[2101,2101,2101,0]`. Live: `python.exe src/RimMandrake/bridgetools/prove_flowworks_pulse.py` on a FlowWorks map reads
P2 PASS, while natural game pulses on the same site still equal `jawa/flowworks_pulse`'s.

## criteria

`prove_flowworks_pulse.py` reads 0 FAIL on a FlowWorks build whose pulses are correct, and the oracle's sheet pass is
held by an offline case.
