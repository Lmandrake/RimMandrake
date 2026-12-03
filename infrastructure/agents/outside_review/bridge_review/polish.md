# Bridge review polish

Each line corresponds to a Low / No-Impact bullet in the synthesis or a part of a bullet that still applies.

- Python rimbridge_client.py. Bound retained unsolicited events when the event reader defines a drain and loss policy. risk: dropping the only copy of a subscribed event changes an existing public reading.
- Python rimbridge_client.py. Identify the exact instance when auto-reconciling a local marker after a restart. risk: clearing a marker against the other game's PID can allow a duplicate mutation.
- Python northstar_driver/lint_calls.py. Handle reserved arguments, explicit params=None and unrelated call methods in the static analysis.
- Python load_policy.py. Keep tasklist errors unreadable and reject boolean timing budgets.
- Python launch_ready.py. Resolve Windows Python in a Tailscale SSH shell with no Windows PATH. risk: picking a different interpreter to reach loopback can change the module and address resolution.
- C# JawaBenchModHooksCore.cs and JawaBenchModHooks.cs. Count stale sinks before clearing them, track scope on prove and reset, and report unknown mod names on digest.
- C# JawaBenchPatchSwitch.cs. Register counters after Harmony confirms the patch and read the save and driver guards for arm_count.
- C# JawaBenchTpsWriter.cs. Recognize the current session's stall dumps during pruning.
- C# JawaBenchTpsProfiler.cs. Check thread identity before timeline work and count concurrent skips atomically.
- C# JawaBenchFirstExceptionCore.cs. Keep the repeat count current on first-error and cross-window records.
- C# JawaBenchTpsTier.cs and JawaBenchTpsTierCore.cs. Use one atomic counter discipline and remove a failed flight dump's temporary file.
- C# JawaBenchAwarenessTools.cs. Lock incident snapshot reads and guard null maps on the main menu.
- C# JawaBenchAllocProbe.cs. Refresh paused expiry and count chained GC overloads once.
- C# JawaBenchLogAutoOpenSuppress.cs and JawaBenchHookGuard.cs. Review cross-thread flags and counters.
- C# JawaBenchBatchReadTools.cs. Reject undefined numeric enum values.
- C# JawaBenchMapTools.cs, JawaBenchGroupTools.cs and JawaBenchTypeVisibilityTools.cs. Check the stuff definition before clearing building cells, guard the missing world object manager, and marshal type visibility reads.
- Python bridgetools/load_session.py. It writes `observed/<date>_load_session.md` under the checkout it runs from, so the owed run from the read-only mirror wrote into `D:\Luke\dev\RimMandrake\observed` (seen 2026-12-02; the file was moved out by hand). Take the output folder from the agent storage root or a flag.
