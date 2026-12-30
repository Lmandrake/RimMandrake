# MONOLITH_HANDOFF_202612300011 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612280802`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
Monolith runs its detached work as tmux loops of `claude -p` (Opus 5.5, high effort), not `detached_helper.py` (it needs systemd-run, which macOS lacks). The template is `/Users/mandrake/ClaudeWork/rimmandrake/norm-shared/` (`BRIEF.tmpl.md`, `start_job.sh JOB`) and `/Users/mandrake/ClaudeWork/rimmandrake/balance-job/loop.sh`: fresh sessions until `DONE` or `STOP` in the job folder, each with `PROGRESS.md` and `inbox/`. A loop can sit hours in one session while it polls a helper with `sleep 595`; check the helper's own rows (`parent_tool_use_id`) in `metrics/session-*.jsonl` for fresh tool calls before calling it stuck (filed: LESSONS).

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Six overnight jobs (balance, FACTION_KITS, PEOPLES_AND_FAITHS, ECONOMY, LIVING_WORLD, THREAT_AND_PROGRESS) are DONE; their branches on HanSolo hold patches that no game has loaded. "FOR THE USER, THIS MORNING" in `infrastructure/agents/MONOLITH_REPORT.md` (published 696c14f78f) is the summary; he read it ("It reads superbly, well done", 9:38 AM via the Conductor).
- He approved the balance summary and its six picks (Dec 28 ~9:30 PM, Monolith session), with stun batons common for Hutts, Empire and keepers of slaves.
- Jawa food is canon by his cards of Dec 29 ~9:50 AM; the in-game build is the Conductor's ticket `RIMMANDRAKE_COOK_JAWA_FOOD_CANON_WITH_HARDY_GARDENS` (needs a game). The game still bars Jawa sowing (JawaRules sow ban); the ticket removes it.
- The alignment page's first findings need his eye: a water run earns ~1,230 silver a day at Reach 1 against salvage 20, and a season's income is 1.7x its bill at Reach 1 (the first ring is not lean) [simulated].

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `ALIGNMENT` (job 4, `infrastructure/agents/MONOLITH_ALIGNMENT_JOB.md`) — tmux `norm-alignment`, session 1 since 09:48, alive [measured 16:09]; the page stands on HanSolo `concepts/WholeGame/alignment/`, attack 1 answered (fae86504da0); its fresh-Opus attack 2 helper is running (planting faults, reading decomp); after it: answer, repair, READERS.md, ten worst mends, "done" milestone and FOR THE USER section, DONE file; NEXT: read `/Users/mandrake/ClaudeWork/rimmandrake/norm-alignment/PROGRESS.md` and the session jsonl tail; if `DONE` exists, relay its FOR THE USER section to him; if no helper tool call is newer than 30 min, tell him it looks stuck (never stop it without his order).
- `MONOLITH_TIMERS` — this session's cron: the 30-min Conductor check (:13/:43) dies with the session; NEXT: on wake, recreate a 30-min check of new commits on `infrastructure/agents/MONOLITH_*.md` if he still wants it.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- On a Mac, `./publish` of a change to `src/RimMandrake/Utils/truestore_page.py` is refused by checks already red on macOS; land it from a full clone on Archmagi (see: infrastructure/state/facts/tool_traps.md).
- The lore tool could not write the Truestore on a Mac (HanSolo keys cite `/home/mandrake/hansolo/...`); mended in 3e672df245 (see: infrastructure/state/facts/tool_traps.md).

## Commits

```
a08a0dca22a Test Claude resume on the session owner account
af6acf2bbea ledger: detached run on RIMMANDRAKE_DESIGN_SMALL_PASSAGES_AND_DOORS_AGAIN_FROM_HIS ended
c59b93ee032 said: 1 event(s) of his words from Archmagi (said.py lander)
3a14d16586a ledger: RIMMANDRAKE_DESIGN_SMALL_PASSAGES_AND_DOORS_AGAIN_FROM_HIS direct
0f0bdcbd380 ledger: RIMMANDRAKE_REDRAW_THE_MAULITH_AS_A_PLANT_MEND_THE_REDRAW direct
64b3c6e3023 account_route: the promise a-resume-on-another-account-starts-fresh has a check of its name
e1c77acf621 rimflow: a run starts FRESH, and says so, when the session it would resume began on another account
f233bc1e907 said: 1 event(s) of his words from Archmagi (said.py lander)
922c5f24dbf said: 1 event(s) of his words from Archmagi (said.py lander)
84d67758a91 said: 1 event(s) of his words from Archmagi (said.py lander)
df12896b028 said: 1 event(s) of his words from Archmagi (said.py lander)
a5c9aa77fbf ledger: RIMMANDRAKE_WRITE_THE_NATURE_PASS_ONE_PROMPT_AND_ITS_CHECKS direct
0aa39fa9e04 said: 1 event(s) of his words from Archmagi (said.py lander)
c32c24f867e lessons: three from the droid sound judge run (reference songs, recording quality, copied web clips)
c83825f16c4 ledger: RIMMANDRAKE_FREE_HIM_FROM_SOUND_REVIEW_A_MEASURED_DROID clone bundled
5dd7ad7b768 ledger: detached run on RIMMANDRAKE_FREE_HIM_FROM_SOUND_REVIEW_A_MEASURED_DROID ended
d40574c5209 ledger: RIMMANDRAKE_FREE_HIM_FROM_SOUND_REVIEW_A_MEASURED_DROID note
93b175f2db6 ledger: DISPATCHER notes (1)
07cb49e9fe1 Truestore: Jawa passages have no bridges, and a crawl space is larger than a duct
05e1142c47a said: 1 event(s) of his words from Archmagi (said.py lander)
... 1157 more: git log --oneline 1e79610b104..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

