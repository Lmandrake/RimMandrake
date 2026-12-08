## The work

Write today's readiness list for each advancing mod, so game work can open

The user said at 6:35 AM PST 2026-12-08: "Full functionality now. Diagnose and repair. We are going to start game content soon." Game content work is paused (`python3 src/RimMandrake/rimflow/list_dispatch.py status`, line "game work is paused"). The rule `design/RimMandrake/standing_rulings.md` section "No mod runs forward on a broken pipeline" says a mod runs only when its readiness list reads READY. No readiness list of today exists. Write them. Read that section first; it defines the list and the classes BLOCKS, RARE and NOT ON PATH.

The advancing mods are in the control store: `./pipe settings`, key `mod_pipeline.advancing`. `./now` shows the stage of each mod. Older lists show the form: `design/concepts/GimmeSomeSlack/version/readiness_0_3_0_preflight_to_build_20261130.md` and `design/concepts/<Mod>/version/readiness.md`.

The work, in this order:
1. Class every open pipeline ticket once, against current code: BLOCKS, RARE or NOT ON PATH for each component. A ticket whose fault is already fixed on origin/main gets closed with its evidence, not classed. Filter old tickets first (`CLAUDE.md`, section "Old work is filtered before any process takes it").
2. Write the list for the three mods at the stage in_game first (Pyrelands, GimmeSomeSlack, UtilityCreatures), then for each other advancing mod. Each list is `design/concepts/<Mod>/version/readiness.md`: every component that the next step of the mod touches, in path order, judges and the road back included; for each component, whether you looked at it and how; each open ticket on it with its class; the last line READY or NOT READY.
3. Changes of this morning to read as part of the path: `router.binds` went on at 6:37 AM PST (act ct_000824); the Claude start pause is off; the setting `mod_pipeline.build_provider` was "gemini" and the Conductor sets it to null today, so Stage 3 builds start on the provider that the work router picks. Read on the live system that the tick and the router would start the next step of each mod correctly: use the dry forms (`maturation_dispatch.py next --within 30m`, `work_router.py plan`), and start no game work.
4. Seven pipeline selftests were not PASS at 2:05 AM PST, all in mod content or the game install (run `rm-detached-bench-rimmandrake-make-every-pipeline-check-gr-1796712035`; its result is in `/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached/`). For each: say which mod it belongs to and whether it is BLOCKS for that mod.
5. A BLOCKS ticket with a known fix: fix it in this run, test first, when the fix is small. For each other BLOCKS ticket, make sure a ticket with an acceptance test exists, and name it.
6. End with one table: mod, stage, READY or NOT READY, and for NOT READY each BLOCKS ticket. Land the lists with `./publish`. Close the ticket of this run with the sha.

Level that is enough: each component looked at once, by its tests or by one dry reading. Stop looking at a component when its tests pass and no open ticket names it. A finding that is not BLOCKS is one line in the list, never a ticket.

Rules for this run:
- Read `skills/using-rimflow/SKILL.md` and `skills/clone-landing-commits/SKILL.md` before the first rimflow call or commit.
- Two tests bind every touch of code (`CLAUDE.md`, section "Touching code has a cost").
- Log each ledger act with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` and this text in `--why`: "Conductor, on the order of the user of 6:35 AM PST 2026-12-08: full functionality now; we are going to start game content soon".
- Start no workers of your own. Stop no run of another agent. Start no game work and lift no pause or hold.
- End with a result that a reader with no context understands.
