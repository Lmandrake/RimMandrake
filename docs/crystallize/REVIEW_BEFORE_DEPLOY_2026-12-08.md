# Review before deploy: the crystallize changes of 2026-12-07 and 2026-12-08

This note is for the Conductor, on the user's word (2026-12-08): "put it in a special note and tell me its name, and I
will inform it to look there... I will want it to review all these changes before we fully deploy."

It is a note, not a ticket. It changes no rule. Review each part below, run what is untested, and tell the user what you
find before the changes are treated as deployed.

The crystallize work was done from the MandrakeWorkflows session on the Work Desktop. Its run folders (orders, triage,
lost facts, the user's answers, review sheets) are on the Work Desktop at `~/ClaudeWork/crystallize/RimMandrake/`.

## 1. Landed: the role pages and trap files

Commit `69de976285`: the 24 role pages in `src/RimMandrake/rimflow/roles/` and
`infrastructure/state/facts/{instrument,tool}_traps.md`, rendered with the paradox answers of 2026-12-07 and the
user's card answers, provenance out, rules kept. The commit message gives the orders, the answers and every check.

What was checked:
- Each file passed the render's land check (prove, coverage, triage, lost facts).
- Reader tests, OLD against NEW, by Sonnet twice and Opus once over 36 validated situations per family. All four
  families pass, once the items the user's own orders changed are set aside. The readers found 13 real losses, and all
  13 were restored before landing.
- The 94 selftests that name a landed file, plus `check_doc_links`, ran on the Work Desktop before and after landing.
  Every test gave the same verdict both times.
- Four selftests now pin the rule, not the user's quoted words, because the provenance order cuts the quotes:
  `selftest_bench_word_prose.py`, `selftest_designer_first_version_rules.py`, `selftest_testpilot_route.py` and
  `selftest_testpilot_model.py`.

Untested:
- No role page has run in a live game.
- Archmagi has not run its copy of the selftests.
- The 12 selftests that are red on macOS (no `/proc`, no `/mnt`, an unset environment variable) were not run anywhere
  they can pass.

Review: read the diff of each role page against what that role actually does, and run the Archmagi selftests.

## 2. Landed: the answers of 2026-12-07

| Commit | What |
|---|---|
| `a7389dcd69` | Guiding prose: the paradox answers (the Conductor does all but the user's acts; act and alert; one 20-min presence clock; settings out of prose; false lines corrected) |
| `bc93b40d1d` | Only the user starts faction work |
| `3185c3eebb`, `8cea844fe1` | AFK is 20 min (1200 s) in code, the card hook and the prose; store rows `slot_allocator.presence.afk_min` and `bench_min` set to 20, and `role_schedule.seat_restart.bench.backstop_human_idle_s` set to 1200 |
| `13b2929e9a` | Control store `mod_pipeline.local_generation` = parked; the `Agent_Policy.md` line is struck. No code reads the row yet |
| `d49d9781d8` | The flyer rule, in the user's words: "Do not attempt automated pawn flight testing: currently, bridge cannot capture that high framerate of an action. Use a human." |
| `8398d57adf` | Starting faction work is the user's sixth act; "five acts" became "six acts" everywhere |
| `dd67db5339` | The quiet restart wait stays at 600 s (not a presence clock) |

Untested:
- No real card has been held back with "No response for 20 mins, assuming AFK", and no real 20-min bridge take has
  happened.
- On Archmagi, `selftest_ops_watch.py` timed out after 1800 s on the AFK change. It was walking about 96 archive tags in a
  busy pool clone, so its result is unknown, not a fail (`/home/mandrake/rm/scratch/UNKNOWN/afk20-after.log`).
- The ledger key `RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` still says FIVE. It was kept on purpose, because
  renaming it would orphan past acts.

## 3. Decided, not yet applied: the user's answers on reconciling the guiding documents (2026-12-08)

The documents in scope are `GUIDING_PRINCIPLES.md`, `PURPOSE.md`, `infrastructure/agents/CHARTER.md`,
`infrastructure/agents/Agent_Policy.md`, `design/RimMandrake/standing_rulings.md`, `design/RimMandrake/biome_rulings.md`,
`design/RimMandrake/delegation_policy.md`, and `CLAUDE.md` as the root.

The map, the 260 overlap rows, the 49 clash rows and the proposed order of work are in
`docs/crystallize/2026-12-08-reconcile/` (`map.md`, `overlaps.jsonl`, `clashes.jsonl`, `proposal.md`). Use them as input.

The user's answers, from the cards of Tue Dec 8 between 7:33 and 9:08 AM PST:

1. **No provenance in guiding documents.** The ban wins. `CHARTER.md:137`, "Write a ruling as one dated line", and
   `CLAUDE.md:3` (put the user's words in the pointed-at file) are rewritten. A ruling's date and words live on the
   ledger and in the commit.
2. **`ruling_fast.py`: "Strip it to ledger + ticket (Recommended)".** The tool still notes the user's words, sets any
   hold or park the user named, and files the follow-up ticket. It writes nothing into `standing_rulings.md`. The 79
   `Ledger:` lines there go in the provenance pass. On the tool itself the user said: "why do we even HAVE this tool?
   Why do we need a tool to insert claude items at all like that? ... I don't like it. It feels old."
3. **One home per rule.** `CHARTER.md:2`, "gains no rule", becomes: a rule that moves in leaves its old home in the same
   change.
4. **Who decides moves to `delegation_policy.md`:** Conductor authority, the six acts, cards and Evidence-for-Ask. The
   old homes keep pointers.
5. **Biome answers move to each biome's design doc.** `biome_rulings.md` keeps only the rules that cover every biome.
6. **No card on a delegated pick.** `delegation_policy.md:30` wins: the Conductor acts and lists the call in the
   digest. `Agent_Policy.md:108` is cut to its leak-detection half.
7. **Spare quota.** The user's answer was "1 plus we have a list for other ideas we recently made too". So
   `standing_rulings.md` gets one rule: quality work queued ahead comes first, then durable instruments, then parallel
   helpers up to about 10, with code-review waves only as the backup. `Agent_Policy.md` keeps a pointer. The rule
   refers to the BURN row of `design/RimMandrake/operating_modes_2026-10-26.md` §1.1, in the user's words, "and other
   recent lists about what to do with a short-term need to burn tokens".
8. **A known defect in the pipeline's own code, for the Conductor: "CHARTER: direct line (Recommended)".** The
   Conductor fixes it in the sitting, with no ticket. The helper half of this rule is pipeline control, so it is left to
   item 4 below.

Two false lines need no card, and the proof is in `proposal.md`:
- `CLAUDE.md:655` says "the user's other four acts". It should say five, making six in total.
- `standing_rulings.md:241` says "Each entry has the user's words". It takes the entry shape of `GUIDING_PRINCIPLES.md:10`.

## 4. RimMandrake's own work, not crystallize: the pipeline control docs

The user, 2026-12-08: "Stop! This is too delicate of work to do as crystalize. These are the actual pipeline docs...
stop crystallization of these. This is work for RimMandrake itself."

The 14 pipeline-mechanics rules in the last bullet of `docs/crystallize/CARRIED.md` are left as they stand for this
work, along with the helper half of item 3.8 above. A read-only brief is in `docs/crystallize/2026-12-08-pipeline-brief.md`.
For each rule it quotes the rules, says what the code does today, and gives a recommended home, grouped into five
rulings. It is input only. The user has ruled on none of it.

## 5. Later crystallize passes

These stay in `docs/crystallize/CARRIED.md`:
- the `CLAUDE.md` passes;
- the rest of the guiding prose, starting with `standing_rulings.md` (42,965 words, 192 dates);
- "the user" for "the owner" in `LEXICON.md`;
- the reconcile in item 3, applied.
