# Boundary for the landing and close command

Code: `src/RimMandrake/Utils/finish.py` and `src/RimMandrake/Utils/selftest_finish.py`.

Item: `RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS`.

Every detached brief offers the command in its filled command block (`brief_commands.py`); the Workshop Pipeline Work,
Take, and lane-cause briefs also name it. Pass an operational item's `--live` promise before `--` and list its files after `--`.

Offline simulation: **yes**. The selftest runs the real orchestration with fake command results and tests Git evidence in a temporary repository. The rank 1 acceptance covers the same command boundary. A private publication checks the live path.

## ACCEPTS

- A filed item ID, explicit file paths relative to the clone or absolute within it, a one-line commit subject, and the closer's evidence. A deleted tracked file counts as a file. The command reads the registered outcome check from the ledger. An operational close can include its `--live` promise.
- The Python entry point accepts a command runner for offline tests. Its result has `status`, `sha`, `line`, and `why`.

## DOES NOT SURVIVE

- A substantive publish refusal, an unknown path, or a close that needs the agent's judgment. The tool returns the refusal and the failing step.
- Simultaneous writers in the same clone, a process killed during a ledger write, and history rewritten after publication. An ambiguous reading returns `could_not_look`. A ledger write that stands locally prints the repair command from rimflow if its publication fails again.

## LIMITS

- Retry a confirmed lost origin race twice after the first publish call. The census saw 26 lost races and the acceptance exercises both two consecutive races and races that keep rejecting the push. The bound stops contention from keeping a run forever. The door retains its own push retries.
- Reuse the repository's command deadlines as hang guards. `list_effect` owns the outcome check's deadline. The outer runner uses the existing Git call, publish, and ledger publication guards.

## PROMISES

- **explicit-paths-only.** `finish` validates required input before writing. It sends explicit file paths to `./publish`, including paths that would otherwise look like options. It refuses unrelated unpublished work in the clone.
- **the-landed-sha-is-proven.** The close cites the commit that carries the named work on origin/main. For a no-op, `finish` finds the commit by subject and path and compares its bytes and mode with the requested state. A SHA printed without proof cannot earn a close.
- **the-outcome-check-stands-in-the-path.** The ledger's check runs against the landed tree before any note or close. A measured failure leaves the item open. The result says when the item has no check.
- **a-red-check-stops.** A red publish check, content conflict, or hook stops at once and keeps the door's words. Only a confirmed origin race gets a publish retry.
- **could-not-look-never-closes.** A hung or unreadable step, or a publish without a receipt, cannot earn a close. The result distinguishes measured refusal from an unreadable step.
- **the-ledger-close-must-land.** `finish` writes the evidence note and calls the ordinary rimflow close gate with the landed SHA and live promise. If the close event was written and its first publication failed, it retries publishing the written paths without writing another close. Success requires publication of the close. The report is one line.

The CLI exits 0 when closed, 1 on a measured refusal, 2 for invalid input, 3 when it could not look, and 4 when the close was written locally and still needs publication.
