# MONOLITH_HANDOFF_202612241840 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612240644`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
Monolith is the Conductor's source engine for HanSolo: it writes, compiles and Opus-blind-reads fix passes; landers on Archmagi and Guardian land them. ORDERS come as Conductor lines in D:\ClaudeWork\hansolo\steward_scripts\nomad_sweep_progress.md on Archmagi, so every sweep reads the new Conductor lines there BEFORE next_step.py (the Conductor holds review claims, so next_step.py can show nothing due while an ORDER waits). The kit is /Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/bin/: mkfix.sh <builder run> <review run> (now pulls inbox/ and the review outbox from the run's host), fixer.sh and blind.sh (each run in its own session via setsid), pass_pipeline.sh <folder>... under a Monitor (fixer -> blind -> report; HOLD_BLIND in a folder holds its blind read), deliver_early.sh for early reads. FIX_BRIEF.tmpl now makes LANDER.md name the review run, say "Write DONE at the root of the run folder, not in outbox/.", and list files outside mod/ to copy whole. Claim with next_step.py claim MOD fix --by Monolith at once: Nomad's "first hour" goes unused (owner, 2026-12-23: "Nomad isn't doing anything anymore on this project."). (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Questions the blind reads left for him (each also in the run's outbox or nomad_sweep_progress.md): Warscar, may a struck chotrix go mad or only flee; Windswept 0.6.4, should the gust swing stop during haboobs that name no side, and is a 30-45 degree swing in fire spread wanted; Abyss/EmpirePursuit, the Witchfire storm call, whether the search sees deepfire, and the heat numbers (questions 8 to 10 in the Abyss run's outbox/questions.md); WeepingStones, does a raid walking up to the pool count as attacking before its first shot, and what becomes of a penned vhorrin when Pool pens is switched off.
- Art waiting for his pick: FeverWood's eye and natives (art_wanted 12, 13); Greentide's gristle (outbox/art_wanted.md).
- Chosen without him, by the Conductor's YES (2026-12-24 4:15 AM PST): every kessaroth in the colony's Home area counts as the colony's trap (Webwork 0.1.14, landed). Lantern Deeps' cave is set to -105 C by the Conductor's reading of his words "INTENSELY cold, supremely absurdly cold, and not livable without advanced technology".

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HanSolo passes READY, not yet LANDED` — Contagion 1.0.3, Lantern Deeps 0.3.8, Greentide 0.1.4 (Archmagi), Droidworks 0.1.1, TheRot 0.1.4, FeverWood 1.0.4, Cuisine 1.2.2, Miasma 1.0.3, CrackedLands 0.2.5, GelatinousSlime 0.1.2 (Guardian), Windswept 0.6.4 (Archmagi): each has a READY FOR A LANDER line in nomad_sweep_progress.md with its folder under /Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/; NEXT: keep those folders untouched until each LANDED line appears, then answer any lander finding there.
- `Monolith sweep` — the 30-minute in-session cron (17,47 past each hour) dies with this window; NEXT: on wake, recreate it with CronCreate from the prompt in this handoff's carry-forward (Conductor lines first, then next_step.py; claim, mkfix.sh, fixer.sh, pass_pipeline.sh under a Monitor; READY lines; an hourly line).
- `FLEET_NOW mirror` — /Users/mandrake/ClaudeWork/scratch/fleet-now-mirror/mirror.sh still copies FLEET_NOW.md to Nomad each 60 s; NEXT: leave it, or touch /Users/mandrake/ClaudeWork/scratch/fleet-now-mirror/STOP when he no longer wants it.
- `Monolith publish` — ./publish on Monolith fails at control.db (~/.local/state/rimmandrake/control/control.db does not exist); ./sync then ./publish worked for lessons once the tree was level; NEXT: ask the Conductor whether Monolith should run `pipe init --import`, and do not create the store unasked.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- A Monolith sweep that reads only next_step.py misses Conductor orders. (filed: lessons 20261224T095826Z-UNSEATED-monolith-sweep-that-reads-only-next)
- A headless claude -p started inside a Monitor script dies when the Monitor expires. (filed: lessons 20261224T105736Z-UNSEATED-monolith-headless-claude-p-started-from)
- The Mac HanSolo clone lags the run's host for inbox/ as well as a review outbox. (filed: lessons 20261224T064454Z-MONOLITH-hansolo-sync-lags-review-outbox)
- A stale ~/dev/HanSolo/.git/index.lock (0 bytes, no git process) froze the Mac clone twice; remove it when no git runs. (filed: lessons 20261224T184111Z-UNSEATED-monolith-0-byte-dev-hansolo-git)

## Commits

```
7e7a3787d1 ledger: RIMMANDRAKE_PAINTED_SAND_ON_EVERY_DESERT_PICTURE_TAKES_THE direct
592f95e16b lesson: the 1.7 Cutout shader discards alpha under one half; the shaders are readable source
5eae98a3e2 said: 1 event(s) of his words from Archmagi (said.py lander)
a0f815a7e9 said: 1 event(s) of his words from Archmagi (said.py lander)
f1372ae411 said: 1 event(s) of his words from Archmagi (said.py lander)
c01235fa66 said: 1 event(s) of his words from Archmagi (said.py lander)
88b1b1e9ba said: 2 event(s) of his words from Archmagi (said.py lander)
085934e16c Flyer step page: safe per-candidate asset folders and tighter selftest
d7440711d9 ledger: RIMMANDRAKE_DESIGN_PASS_BY_FABLE_AN_AGENTIC_WAY_TO_TURN direct
5e73e166cb said: 1 event(s) of his words from Archmagi (said.py lander)
b8510a2eb4 said: 1 event(s) of his words from Archmagi (said.py lander)
2dc31ef584 said: 1 event(s) of his words from Archmagi (said.py lander)
b6e82318cf said: 1 event(s) of his words from Archmagi (said.py lander)
037017e94a said: 1 event(s) of his words from Archmagi (said.py lander)
90369b3590 said: 1 event(s) of his words from Archmagi (said.py lander)
24e275175a said: 1 event(s) of his words from Archmagi (said.py lander)
13ee6e162a ledger: RIMMANDRAKE_PUT_THE_VAULTS_THE_SPIRE_THE_STONE_BELOW_AND direct
a6ec0581e0 said: 1 event(s) of his words from Archmagi (said.py lander)
c3396078e9 ledger: detached run on RIMMANDRAKE_DESIGN_PASS_BY_FABLE_HEAT_CLOTHING_OF_EVERY ended
5ae5ab2d70 ledger: RIMMANDRAKE_DESIGN_PASS_BY_FABLE_HEAT_CLOTHING_OF_EVERY direct
... 321 more: git log --oneline 615a49fdb5..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Uncommitted (replace each marker below with whose it is — yours, another agent's, generated):

```
D src/RimMandrake/Utils/art/people_gear_provenance.py   not mine: present at session start (gitStatus), deleted by another writer; left untouched
```

