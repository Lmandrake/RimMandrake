# Offline wire-job decider investigation

## Plan and range, before code changes

The outcome is T_WIRE_JOBS_OFFLINE green on the current inputs and the certificate
for in-game visit 2 exiting zero. No game, bridge, or helper is used.

For link_is_colonist_job and unlink_is_colonist_job the game can vary an absent
or existing span; Up, Cut, Planned, or Unlinking state; manual versus build-time
link; wireWorkIsJob on or off; completion or cancellation; save/load; roof,
faction, range, map, endpoint death, launch, and alternate paths that rejoin a cut.
The finite state partitions are all four states, both settings, both origins and
both existing-span conditions. Length and construction speed affect duration,
not which state conducts. Geometry, seeds, surroundings and time affect the
physical fallen wire and its contacts, and are read by the shared aerial checks.
Live pawn scheduling and actual Scribe persistence belong to sc_wire_jobs_live;
the offline enum roundtrip alone does not establish those promises.

The existing WireJobs check reads four states, 32 link regimes, eight unlink
regimes, lifecycle paths, build-time bypass, watchdog, removal, launch, rejoin,
and 15 length/speed cases. The existing aerial-only command reads 365 checks;
it passed before any edit. The registered command also reads the entire ground
cord suite. The work run attributes any failure before changing a wire-job rule.

Before changing a source or check, search every reader of that input and run
all affected checks after the change. Sweep every discrete regime; if a numeric
sweep fails, read a denser neighborhood before drawing a conclusion. No bar or
limit is relaxed. Any conflict map distinguishes owner bars from implementation
rules. Every added numeric bound needs a bar or a measured source.

## Result

The recorded red did not reproduce on input hash `380b8dad2b3afb3f6a49`.
The required certificate rerun changed T_WIRE_JOBS_OFFLINE from rc 1,
6160/6161 checks passed, to rc 0, 6163/6163 checks passed. The separate captured
full run exited zero with 6161/6161 checks passed, including 5120 fuzz cases
and 168349 steps. Dynamic assertion counts differ between runs; both exits
are green. No source, test, bar, limit, command or input hash changed.

The slim checkout initially omitted media and the certificate refused to run;
restoring the full checkout recovered the existing media checks' build hashes.
The completed certificate reran one red test and kept 70 current green rows.
A further certificate --run kept all 71 green rows without rerunning them.

This uses the item's explicit rerun-and-stamp completion path. The run does
not claim a causal repair of the earlier one-assertion failure: that run kept
only the last summary line in the table, not the failing assertion. No failing
case was found in the current captured full run. No game, bridge or helper
was started. The three existing red-seen grandfather warnings remain unchanged.

The in-game-entry certificate exited zero. Its existing diagnostic lines report
empty-game scene coverage that did not run (one sandbox-refused subprocess,
36 scenes without a live chain and 12 tests without an empty-game adapter).
Those lines do not refuse the certificate and establish no live pass.
