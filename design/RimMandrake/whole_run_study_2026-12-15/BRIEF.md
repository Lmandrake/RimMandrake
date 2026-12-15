# Brief: classify every stage-6 live check of some RimMandrake mods by the cheapest test that still decides it

You are a read-only reading helper for a study of wasted time in live game tests. Read code and records only.
Do NOT start or touch any game, bridge, rimflow command, ledger, git commit, or publish. Do not edit any repo file.
Write only the output files named below.

Repo (read it here, absolute paths): /home/mandrake/rm/runs/clones/RIMMANDRAKE_STUDY_WHOLE_LIVE_TEST_RUNS_FOR_WASTED_TIME_AND.det
(call it REPO). The clone is slim (no media files); a missing png is not a finding.

## The checks
For each mod named in your task, the checks are the entries of REPO/design/concepts/<Mod>/version/test_table.json key
"tests" whose "stage" is "6" (string). Each has "id", "observes" (what it reads, with Pass/Fail text), "file" (the code
that runs it), sometimes "command", "check", "bars". List them with:
  python3 -c "import json;t=json.load(open('REPO/design/concepts/<Mod>/version/test_table.json'))['tests'];[print(k,v.get('file')) for k,v in t.items() if str(v.get('stage'))=='6']"

## For each check, one row
Find the code path that runs it (the scene / function in "file"; grep the id or check name). Then decide:
1. claim: what the claim reads, in at most 20 plain words.
2. scene: the scene / function name that runs it (checks that share a scene share its ticks).
3. ticks: how many game ticks the scene advances on this check's path (sum of safe_advance / step / s.run / run_until /
   _advance / _wait_days etc. on the path; 60,000 ticks = 1 game day; 2,500 = 1 game hour... note RimWorld: 2,500 ticks
   per in-game hour, 60,000 per day). Give the number and its basis: "MEASURED <record path>" if a record states it,
   "COUNT <file>:<line>" if you summed it from the source, "GUESS" with a reason, or "unknown". A loop that advances until
   a condition: give its step, its cap, and (if a record says) the typical ticks.
4. category, the cheapest test that still decides the claim, exactly one of:
   (a) offline, no game: the claim is arithmetic, a def/XML read, a settings default, a pure function a selftest can hold;
   (b) in game, no clock: build/spawn and read once (a UI field, a def resolved in the loaded game, a gizmo shown, a
       settings page, a patch applied, a graphic chosen) — no tick needs to pass;
   (c) in game, a short advance: say the ticks needed and why (e.g. "250 ticks: one job start"; "1 explosion + 60 ticks
       of flight");
   (d) the advance of today is needed: say why (e.g. "the bar is a share over a two-day window").
   Judge by what the claim needs, not by how the code does it today. If today's code already uses the cheapest form,
   the category is that form (e.g. a settings read today = (b)). A claim about a player SEEING motion over time needs
   the ticks of that motion only.
5. today_vs_cheapest: if the category is cheaper than today's code, one sentence on what today's code does beyond it
   (e.g. "advances 5 ticks per step up to 1,800 steps with a Python read between: one s.run until job==Wait does it").
6. rebuilds_site: "yes" if the check's scene destroys and rebuilds its site (clears/emptied cells and spawns its cast or
   buildings again) on a saved map that already holds that site (a standing save / range save / sitting save named in
   REPO/design/concepts/<Mod>/version/range_saves.json, range.json, walk_stage.json or the code); "no" if it builds on
   an empty or fresh map or loads a save that holds the staged site; "unknown" otherwise. Give one-line evidence.
7. wall_s: seconds of wall per visit for this check's scene if a record gives it (REPO/design/concepts/<Mod>/version/
   range_rehearsal.json "scenes" -> wall_seconds; scene_runs.jsonl; in_game/visit_*/rows.jsonl; stage_record.json),
   with "MEASURED <path>"; else null with "unknown". Do not invent.
8. saved_s_per_visit: if (a)/(b)/(c) is cheaper than today, the wall seconds a visit would save, as a number with
   "MEASURED"/"GUESS" (at speed 1 the game plays about 60 ticks per wall second — MEASURED 2026-12-14 on ArchSmall; a
   scene-library step costs about 1 s of driver overhead per s.run on code before commit e8713f865e; a game load of a
   small list is about 22 s), or null.
9. proof_reading: for a cheaper test, the reading that would prove it agrees with the old one (e.g. "on the same build,
   the offline selftest and the live row read PASS on the same 5 inputs").

## Output
Write one JSON file per mod: /mnt/d/ClaudeWork/scratch/whole_run_study/checks/<Mod>.json, a list of row objects with keys
  mod, id, claim, scene, ticks, ticks_basis, category, cheap_ticks (int or null, for (c)), why, today_vs_cheapest,
  rebuilds_site, rebuild_evidence, wall_s, wall_basis, saved_s_per_visit, saved_basis, proof_reading, source (file:line).
Every number says MEASURED, COUNT, GUESS or unknown in its basis field. A missing record is "could not look", never 0.
Write the file early (skeleton with all ids), then fill rows; rewrite it as you go so a crash keeps the work.
Also write /mnt/d/ClaudeWork/scratch/whole_run_study/checks/<Mod>.summary.md: at most 25 lines: counts per category, the
5 changes per mod that save the most wall time per visit (seconds, basis, whether it can move a verdict, the proof
reading), and what you could not look at.
Many checks share one scene: read each scene once, then fill its checks. Be quick and factual; do not over-read.
Validate your JSON parses (python3 -m json.tool) before you end. Your final reply: one line per mod with the counts
per category and the path written (under 15 lines).
