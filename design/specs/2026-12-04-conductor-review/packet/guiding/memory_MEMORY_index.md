# RimMandrake auto-memory (Conductor window and helpers)
Rules live in CLAUDE.md, the CHARTER and skills. This index holds owner preferences, rulings with no other home, and traps no skill owns yet; one line per memory. Memories retired because their rule moved to CLAUDE.md, the user-level CLAUDE.md or a rulings file are kept verbatim in `MEMORY.history.md` (not a memory, not indexed). ⛔ Never write a dated session order ("AFK tonight, N subagents") here — restate it in the session; see the `night-shift-orchestration` skill. A memory whose name carries a passed date is deleted at the weekly cleaning.

## Windows, roles, modes
- [Modes: BENCH, BELT, AFK](owner-modes-bench-belt-afk.md) — BENCH suspends paperwork; "tell me only the exception". Unattended shifts: `night-shift-orchestration` skill.
- [Delegated picks name a stream](delegated-pick-names-a-stream-not-a-build.md) — "pick the next one" carries the stream's verb; state it back before filing.
- [Current priority: GSS/FlowWorks first](gimmesomeslack-flowworks-first.md) — owner 2026-10-11.
- [GPT/Codex: consults and reviews](gpt-codex-consult-and-reviews.md) — authorized, default reviewer (art sheets too) so Claude stays on dev; `gpt_consult.py` gpt-6.1-sol high; pipeline-machinery reviews back on under the significance rule (owner by card 2026-11-23); whole jobs go to Codex when it can do them, and Codex writes its own brief and check (owner 2026-11-30); whole items with Codex's own harness, orchestration and landing, the Conductor stops orchestrating (owner 2026-12-01).
- [agy runs Opus like a Claude account](agy-runs-opus-like-a-claude-account.md) — agy has Claude Opus/Sonnet 5.5 on its own quota; never park Claude-class work for a Claude reset while Gemini or agy has room; account reports from accounts.py (owner 2026-12-02); MEASURED: two Opus-high jobs empty its 5-hour pool in about 25 min.
- [Gemini reads unread pipeline code; fixes first](gemini-reads-unread-pipeline-code-fixes-first.md) — the Work Desktop Gemini worker blind-reads every pipeline file it has not read; fix and build work comes before review (owner 2026-12-02).
- [SteveDesktop: Codex only, no agy](stevedesktop-codex-only-no-agy.md) — no Gemini install there; Gemini jobs run on Archmagi (owner 2026-12-02).
- [No asset idle; the Conductor is custodian](no-asset-idle-conductor-is-custodian.md) — never "stand by": ask what the system NEEDS and load every free machine, worker and account at once; the Work Desktop worker takes several tickets through the door (owner 2026-12-02).
- [The Work Desktop opens the channel](work-desktop-opens-the-channel.md) — Archmagi never connects to the JPL Mac; it reaches us through `work_desktop_door.sh` (owner 2026-12-02).
- [No time limits on runs](no-time-limits-on-runs.md) — detached/helper runs get no wall-clock bound; spend bound stays; how to lift one live (owner 2026-11-08).
- [Geometry solved offline in Python first](geometry-solved-offline-in-python-first.md) — sweep the whole space in Python, rule every region, then C#; game only for the final look (owner 2026-10-24).

## Talking to the owner
- [Asking the owner](asking-the-owner-cards.md) — cards with evidence, gain AND cost, plain words, every subject re-explained, no dates/ids, choices not facts; Simplified Technical English for code questions ("REALLY helped", 2026-11-18); only the five acts wait for him.
- [Ask him to check only what gives value](ask-him-to-check-only-what-gives-value.md) — never a re-look for record completeness; check in code or by a run (owner 2026-11-22).
- [Never say "the family" bare](never-say-the-family-bare.md) — spell out the range meant: "hunt parameter regimes and regions, not examples" (owner 2026-11-16).
- [Conductor diagnoses, not relays](conductor-diagnoses-not-relays-run-reports.md) — each run report or fault gets five questions, a filed and launched fix, a stop of wasteful work and a half-hourly peek; quiet events get no message of their own (owner 2026-12-03).
- [A stalled queue is unblocked, not watched](stalled-queue-is-unblocked-not-watched.md) — runs idle behind a gate: act in the same turn (land the fix past the queue, add capacity, or a ready card); never "I will look again" (owner 2026-12-03).
- [Conductor is a proactive situation officer](conductor-is-proactive-situation-officer.md) — measure throughput first, fix stalls with helpers, one ranked situation brief; "You are being too passive" (owner 2026-11-02).
- [No poking idle windows after an outage](no-poking-idle-windows-after-outage.md) — resume suspended pipeline runs only; window pokes were waste (owner 2026-11-04).
- [Batch: one agent, one context; check tickets are real](batch-one-agent-one-context-check-tickets-are-real.md) — unit of work is a system, not a bug; now the work-bundle design (`design/specs/2026-11-24-work-bundles/`); stale tickets closed first; Conductor uses detached workers, not subagents (owner 2026-11-24).
- [Conductor designs; subagents build the code](conductor-designs-subagents-build-code.md) — "work it yourself" = design in the window, Opus/Sonnet subagent writes and lands the code; Fable does not do routine coding (owner 2026-11-24); a Fable helper is allowed for design or an extremely difficult problem (owner 2026-11-26).
- [Walk faults: fix live, do not ticket](walk-faults-fixed-live-not-ticketed.md) — his walk finds a fault: launch a live fixer subagent at once, work it with him as a live loop, no ticket until there is more than a problem (owner 2026-12-01).
- [Use it, break it, grow](use-it-break-it-over-predictive-review.md) — real live failures beat predictive "might be stronger" review rounds; ship, watch, fix (owner 2026-11-02).
- [Call him Mandrake; connectors are Steven's](owner-identity-connected-accounts-are-stevens.md) — Owner is Lukas Mandrake, addressed as Mandrake (lukas.mandrake@gmail.com, GitHub Lmandrake); the claude.ai account and its Gmail/Calendar/Drive…
- [Owner likes powerful tech](owner-likes-powerful-tech.md) — Owner prefers broadly useful, powerful tech; balance it by other means, never by narrowing a good idea's scope.
- [70s brown palette](owner-likes-70s-brown-palette.md) — The owner's preferred dashboard/page aesthetic is the warm dark-brown "70s" palette; don't replace it with cool blue-grey themes.
- [Biome sheets are a conversation loop](biome-sheets-are-a-conversation-loop.md) — The owner defines biomes WITH me one at a time - open with a mechanism, he rules and adds, one more pass, write it. Not an audit.
- [Owner design loop: mockups first](owner-design-loop-mockups-first.md) — How the owner runs a visual design decision - offline PNG options first, then implement the pick.
- [Visuals reviewed in game](visuals-reviewed-in-game-not-browser-sheets.md) — How the owner reviews FlowWorks visuals (pits, canals, water, tar) — in the game on a review map, never a browser sheet; first-wave…
- [Review tiers](review-tiers-and-review-environments.md) — Owner ruling 2026-09-01 — never use humans where a screenshot will do; Opus-eval tier exists; human review gets staged "review environments", not…
- [Dashboard hub artifact](dashboard-hub-artifact.md) — pinned status hub URL and per-tab data contract.
- [Status lives on static pages](live-progress-board-for-long-builds.md) — MATURATION_NOW (mods) and Augur's `D:\ClaudeWork\augur\dashboard\FLEET_NOW.md` (machines, accounts; code in MandrakeWorkflows/augur); RimMandrake's own FLEET_NOW.html and RELENTLESS_NOW.md were removed on his order 2026-11-24, never rebuild them; no new model-written boards.
- [Open what he must look at](open-what-he-must-look-at.md) — open it myself (markdown in Typora, owner 2026-11-11) and give the full Windows path (owner 2026-11-12).
- [Reports: plain human, blind-read first](reports-to-owner-plain-human-not-cryptic.md) — briefings read like an ops console; blind reader before he sees one (owner 2026-10-27).
- [Phone check-ins](phone-checkins-chat-text-and-single-images.md) — documents in chat text, never .html; art as single images with full-res alone, true-scale and facings; never whole sheets.

## Game, bridge, live testing
- [Key paths](rimworld-key-paths.md) — RimWorld log/config/data paths on Archmagi; CLAUDE.md owns the Mods folder and ModsConfig; cold-load figures are in `design/RimMandrake/CLAUDE.history.md`.
- [Owner screenshots location](rimworld-screenshot-location.md) — The owner's screenshots are Steam captures on F10, not F12, and land in Steam userdata — not RimWorld's own folder.
- [Game said-flag](game-said-flag.md) — his words only; self-initiated changes use --why, card clicks --by-card, standing rulings --per-ruling.
- [Map state is disposable](map-state-is-disposable-debug.md) — nothing outside git is protected except the canonical world saves; incl. saved states cover live testing.
- [Kill hostiles on review maps](kill-hostiles-on-review-maps.md) — every review map: kill all hostiles at build and re-sweep on every goto (owner 2026-10-05).
- [Visitors: record, remove, no redo](validation-visitors-record-remove-no-redo.md) — Unexpected visitor in a validation/north-star run is recorded and removed, not redone, unless evidence it disrupted the test
- [Campaign bridge stays; 10% budget](campaign-bridge-stays-monitoring-off-10pct-budget.md) — Owner 2026-10-10 rulings: campaign keeps bridge for authoring (monitoring off), 10% recorder budget, full-list order, visitor reasoning
- [Northstar: seed guesses, economical tests](northstar-seed-guesses-keep-tests-economical.md) — provisional bars now, a helper never validates; each test load-bearing and multi-coverage.

## Mods, defs, deploy
- [Cherry Picker](cherry-picker.md) — a temporary bridge; cuts invisible to the dump; three cut sources; `cut_name` is any-type.
- [Galactic Empire is reskinned vanilla](galactic-empire-is-reskinned-vanilla.md) — The campaign's Galactic Empire is vanilla Royalty's Empire faction, reskinned — not OuterRim_GalacticEmpire.
- [Weapon tag/money audit](rimworld-tag-and-money-audit.md) — weapon_tag_audit.py answers "who spawns bare-handed" — three silent causes, and why a dump can never attribute the cut.
- [Liquids framework ruled](liquids-framework-ruled.md) — The universal liquids framework was ruled 2026-09-13 — core LiquidDef registry + client mods; the design doc and nine FOUNDRY items are the canon.
- [Bazaar ruled](bazaar-trade-window-ruled.md) — The Bazaar (custom trade window) was ruled 2026-09-13 — whole-deal haggling, read-side economy, VTE rejected; six FOUNDRY items filed.

## World and biomes
- [Ash'karr map](rimworld-ashkarr-map.md) — The hand-authored Ash'karr planet: the canonical start save, the governing doc, how to render it, and the tidal-lock geometry.
- [Local features, not repaints](ashkarr-local-features-not-repaints.md) — Regional character on Ash'karr is a small LOCAL feature justifying a settlement — never a region-wide repaint. The world stays mostly desert.
- [Sun angle is the instrument](ashkarr-sun-angle-is-the-biome-instrument.md) — On a tidally locked planet the whole dryland biome ladder is one number - sun elevation = 90 - arc - and it generates the design, not just…
- [Map representation ≠ measurement](map-representation-is-not-measurement.md) — A value read off the painted RimWorld map can be an engine artifact, not a fact about the world — check whether the engine could have drawn the truth.
- [World remake is the last step](world-remake-is-the-last-step.md) — The Ash'karr world will very likely be remade from scratch as the final act before the first play session — stop paying in-place migration tax now.
- [Sheet "Owed" lists are not filed work](frozen-sheet-owed-lists-are-not-filed-work.md) — A biome sheet's "## Owed" list is design intent, not a ledger item — commissioned content can sit there unbuilt for weeks with nothing tracking it.
- [Worldmap docs pass owed](worldmap-docs-pass-owed.md) — a joint doc update with him when authoring settles (owed work; file it as an item).
- [Spring-cleaning rulings 2026-09-23](spring-cleaning-rulings-2026-09-23.md) — CLAUDE.md entries: plain rule line + pointer, Simplified Technical English, no provenance (owner 2026-11-19; "regroup, cut nothing" superseded).

## Art
- [Art runs on its own schedule](art-runs-on-its-own-schedule.md) — no game work pause, one-mod order or mod hold holds an art pipeline run or its install; start by hand if a gate refuses (owner 2026-12-02).
- [No donor art kept](no-donor-art-kept.md) — Owner 2026-10-05 — no donor art (MLIE, Alpha Animals/Biomes, etc.) is kept; every donor row on a review sheet gets at least one render of ours
- [Generated art is not disposable](generated-art-is-not-disposable-test-output.md) — Deleted 4 real generated images (incl. validator-REJECTs) as 'verification-test cleanup' after fixing CODEX_WORKER_SANDBOX_WRITE_1 — they were the…
- [Material palettes](material-palettes.md)
- [Artist tile is the daemon](artist-tile-is-the-daemon-not-a-seat.md) — The purple 'Artist' fleet tile runs artpiped.py (no LLM) by design; and check a thing's creating commit before "reconciling" it to a pattern.
- [Local imagegen parked](local-imagegen-track-parked.md) — Owner PARKED the local ComfyUI/Flux generation track 2026-09-05 — do not relaunch local generation without his explicit word.
- [Review-sheet persistence pattern](ashkarr-render-and-review-sheets.md)

## Claims, numbers, delegation (skills own the doctrine)
- [Rimflow redesign: built/validated, leases](rimflow-redesign-built-validated-leases-2026-10-07.md)
- [Nothing learned is dropped](nothing-learned-is-dropped-for-space.md) — A budget may cost words, never knowledge — facts that will not fit go to infrastructure/state/facts/, which is unbudgeted.
- [Verify what you displaced](verify-what-you-displaced.md) — A pass that verifies each change against its OWN intent reports 100% success while destroying other people's work; diff the whole artifact and…
- [First-party CLIs bridge subscriptions](first-party-clis-bridge-subscriptions.md)

## Shell and git (until promoted to GIT_WORKFLOW / a shell skill)
- [Queue art only for NONE/PLACEHOLDER/DONOR](art-queue-only-none-placeholder-donor.md) — never KEPT, regenerated or renamed; fail closed (owner 2026-10-19); exception: art-eval pipeline redraws of kept art, shown after with revert (card 2026-10-23).
- [Never leave a broken game running](never-leave-broken-game-running.md) — error storm or failed map: stop, close, stamp down, root-cause first exception (owner 2026-10-19).
- [Register art on rigid body, not extremes](head-art-centre-on-skull-mass-not-appendages.md) — heads: skull mass not ears/horns; fliers: body static, never bbox-register wings (owner 2026-10-20).
- [Tokens: pause and pacing lifted; test constantly](token-budget-plentiful-test-constantly.md) — 2026-11-04 token pause and token pacing lifted; system-before-content, Steve 50% stop, per-item spend monitoring stay.
- [Steven account: sparingly](steven-account-is-steves-use-sparingly.md) — Steve's own; 52% reserved in the 48 h after his reset, then reserved Mon 30%, Tue 20%, Wed 10% before the reset (owner by card 2026-12-01); the account plan (`./acct`) decides the switch.
- [SteveDesktop is ours; say its name](stevedesktop-is-ours-say-its-name.md) — Steve no longer plays; no step may need a hand at its keyboard; DRIVE IT every session via testq submit; always "SteveDesktop", never "Steve" (2026-11-07).
- [Phone typos are not his voice](phone-typos-are-not-his-voice.md) — never imitate phone typos; fix them when quoting him (owner 2026-11-03).
- [He controls the clock in sittings](live-sitting-he-controls-the-clock.md) — never unpause/advance game time while he watches; stage paused, he runs it (owner 2026-11-08).
- [Owner looks are a matrix, not one case](owner-looks-are-a-matrix-not-one-case.md) — stage a replicated grid over the variables, agent looks at every cell first (owner 2026-11-12).
- [No save-migration code before release](no-save-migration-code-before-release.md) — no official saves exist; delete old defs/systems outright, never convert legacy (owner 2026-11-08).
- [Browser is Chrome, never Edge](browser-is-chrome-never-edge.md) — pages and opener tools for him use chrome.exe by name (owner 2026-11-19).
- [Renew sign-ins myself through his Chrome](renew-logins-myself-through-his-chrome.md) — revoked Codex/ChatGPT login: start the flow, open his Chrome, click through; never block or ask first (owner 2026-11-22).
- [Art for his judgement: one clean pick sheet](art-for-his-judgement-is-one-clean-pick-sheet.md) — one image per decision, options large and labelled, looked at by me first; never forward a run's review page unread (owner 2026-11-22).
- [He does not play; no game or saves are his](owner-does-not-play-no-game-or-saves-of-his.md) — never protect "his play" or "his saves"; only canonical world saves are protected (owner 2026-11-23).
