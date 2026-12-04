A ./publish, or a rimflow write with --publish, can run well past 10 minutes (queued for a tree-check slot behind other helpers' publishes or under heavy machine load, or running the pipeline checks of a pipeline file or widely imported brief), and a Bash call that the harness moves to the background is killed at 10 minutes, leaving the commit unlanded in the clone. Run each one in the foreground under waitalive.py run from the start ('waitalive.py run --name <n> -- ./publish ...', 55-minute wait; Bash timeout 3420000), never as a plain Bash call and never inside a bare timeout; after a kill, a bare ./publish lands the local commit.

Sightings:
- 2026-11-26 (LIGHT_LEDGER_ONE_1): a rimflow write with --publish, or ./publish, waited over 10 minutes in the publish queue when other helpers published at the same time.
- 2026-11-26 (CANON_DRAIN_1): when many helpers publish at once, a plain ./publish can sleep 20+ minutes on its retry loop and the harness moves it to the background and cuts it at 10 more minutes. Measured 2026-11-26: batch 2a of CANON_DRAIN_1 took about 28 minutes to land.
- 2026-11-26 (TREE_SHADE_BUILD_CROWNS_ON_STILTS): a ./publish can queue an hour for a tree-check slot when the machine is busy (measured 2026-11-26: 55+ min behind two live publishes). Wrapping it in timeout 600 or 3000 kills it mid-queue and leaves an unlanded local commit; run it through waitalive.py run (attach to wait again), never a bare timeout.
- 2026-11-27 (RIMMANDRAKE_CONFIRM_FLOWWORKS_CYCLE_FIVE_EXIT_MET): a ./publish under heavy machine load (load ~35) waited 25 to 55 min for a tree-check slot on 2026-11-27. A plain Bash call moved it to the background and killed it at 10 min with the commit still unlanded. Start every ./publish in a helper under waitalive.py run, never as a plain Bash call.
- 2026-11-28 (OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ): a ./publish run in a Bash call without a timeout parameter is moved to the background after 120 s and killed at 10 min; its commit stays local and unpushed. Run ./publish with timeout 3420000 under waitalive.py; a bare ./publish then lands the local commit. Seen again 2026-11-28: a pipeline-file ./publish ran its pipeline checks for 638 s (168 tests); without waitalive the harness killed it at 10 min and the commit stayed local.
- 2026-11-28 (RIMMANDRAKE_RULE_UNTESTED_PROMISE_SIGNIFICANT_ELEVEN_FLAGS_ASK): a ./publish that changes a widely imported brief file (fresh_reader.py, the agent change block) runs about 200 pipeline checks for about 16 min. A plain Bash call with a 120 s timeout moves it to the background, and the harness kills it at 10 min, so the commit stays only in the clone. Run such a publish under waitalive.py run from the start.
- 2026-11-28 (RIMMANDRAKE_READ_FIX_C06651542E_WITH_FRESH_EYES): a ./publish that changes a pipeline file runs about 12 min of door tests (165 tests, 712 s on 2026-11-28). A Bash call that the harness moves to the background is killed at 10 min, and the publish dies before its push. Run every ./publish of a pipeline file under waitalive.py run in the foreground.

Seen again 2026-12-03 on SteveDesktop: a publish of one design .md selected 39 pipeline tests and waited about 50 minutes in the wide line, while the run sat idle under a foreground Bash timeout.

A plant harness that runs longer than 10 minutes, started as a background Bash command, is killed at the harness's background limit and loses all its output when Python buffers stdout to a file. Run it in the foreground under waitalive.py run with python3 -u, and attach again when waitalive reports STILL RUNNING.

Seen again 2026-12-04 on SteveDesktop: a text-only publish under a bare 'timeout 900' was killed after its local commit and before its push, with about 38 publish processes queued; waitalive.py run landed it on the second try.
item: CANON_DRAIN_1
item: TREE_SHADE_BUILD_CROWNS_ON_STILTS
item: RIMMANDRAKE_CONFIRM_FLOWWORKS_CYCLE_FIVE_EXIT_MET
item: OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ
item: RIMMANDRAKE_RULE_UNTESTED_PROMISE_SIGNIFICANT_ELEVEN_FLAGS_ASK
item: RIMMANDRAKE_READ_FIX_C06651542E_WITH_FRESH_EYES
item: LIGHT_LEDGER_ONE_1
home: skills/clone-landing-commits
