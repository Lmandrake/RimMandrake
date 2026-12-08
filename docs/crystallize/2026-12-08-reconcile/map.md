# Map: RimMandrake guiding documents (origin/main 938563f487, 2026-12-08 06:45 PT)

Source snapshots: `/Users/mandrake/ClaudeWork/crystallize/RimMandrake/2026-12-08-reconcile/src/`.
Word counts are `wc -w` on the origin/main text [measured]. "Loaded by" comes from `git grep` over `.claude/agents`,
`.claude/hooks`, `src/RimMandrake/rimflow/roles`, `skills/` and non-selftest Python in `src/` [measured]. No hook or
launcher injects the full text of any file below except `CLAUDE.md` (harness-loaded in every session); every other file
is read when an agent follows a pointer [measured: the only injection, `.claude/hooks/set_session_title.py:456`, names
`CHARTER.md` in prose and injects the seat's identity file, not the charter].

Provenance counts are rough markers: ISO dates, lines with a double quote, and `ALL_CAPS_ID_LIKE_THIS` ids [measured,
regex, overcounts code ids].

| file | words | dates / quote-lines / ids |
|---|---|---|
| `CLAUDE.md` | 15988 | 13 / 48 / 12 |
| `GUIDING_PRINCIPLES.md` | 1266 | 1 / 3 / 0 |
| `PURPOSE.md` | 1393 | 2 / 4 / 1 |
| `infrastructure/agents/CHARTER.md` | 3616 | 1 / 22 / 3 |
| `infrastructure/agents/Agent_Policy.md` | 3300 | 0 / 12 / 6 |
| `design/RimMandrake/standing_rulings.md` | 42965 | 205 / 279 / 270 |
| `design/RimMandrake/biome_rulings.md` | 3631 | 13 / 8 / 4 |
| `design/RimMandrake/delegation_policy.md` | 2891 | 1 / 14 / 3 |

## `CLAUDE.md` (the root)
- **Purpose:** the always-loaded rule list: one line per rule plus a pointer to its full text (its own line 3).
- **Words:** 15988 (858 lines; 8 `##`, 71 `###`, 565 bullets). It does not meet its own "rules and pointers only" line: many `###` sections carry 5-25 bullets of full text.
- **Rule kinds:** read-first pointers; a full-text routing table (`## Where the full text lives`); "Always" process rules (pipeline, queue naming, authority, six acts, limits, spend, accounts, providers, Codex, git, what-is-where, tools, skills); content-design rulings (worldgen, biomes on hold, factions held, naming tiers, LLM transport, pits, Direct Sun, mechanics by conditions, Mod Settings, flight, draw order); live-game and bridge rules; pipeline/judge/test rules; code rules.
- **Loaded by:** every session (harness). Pointed at by the session-title hook.
- **Entry shape:** `### <rule as a sentence>` then bullets in STE, ending in a pointer "Full text: `<file>` §<heading>". Grouped by activity (`## Always`, `## When you design content`, `## When you drive a live game`, `## When you run, judge or test a mod`, `## When you write or review code`).

## `PURPOSE.md`
- **Purpose:** what the repo is (an experimental agent software factory whose product is a game) and why this domain.
- **Words:** 1393.
- **Rule kinds:** identity and north star of the repo; the list of experiments (seats, ledger, blind judging, Design Versions, refusal, delegation, instrument distrust, live proof, self-fixing pipeline); what the repo is not (no worldgen, not commercial); a where-to-go table; the tier rule (`design/` `observed/` `deployed/` `research/`).
- **Loaded by:** `CLAUDE.md` "Read these first"; `README.md`; scanned by `src/RimMandrake/rimflow/era_text.py` (LIVE_ALWAYS) and `selftest_retired_word_gone.py`. No role page, agent definition or skill points at it.
- **Entry shape:** prose bullets under thematic `##` headings, plus a declaration paragraph and a table. No rule/example/scope shape.

## `GUIDING_PRINCIPLES.md`
- **Purpose:** what is always true of the game, above any mod or biome; binds designers and judges.
- **Words:** 1266.
- **Rule kinds:** five game principles (mechanic works by its conditions; meaningless visible effect removed; limits live in the world; an effect that implies harm is true; mechanics justify combined load); file meta-rules (at most 7 entries, only the user adds one, proposals section).
- **Loaded by:** `CLAUDE.md` "Read these first" (before design or judging); `src/RimMandrake/rimflow/roles/designer.md:19`; `roles/conductor_cards/design_talk.md`; `biome_rulings.md:7`; cited by many design docs and concept records. No agent definition or skill.
- **Entry shape:** the only file with a declared entry shape (its line 10): the sentence; one example that honours it and one that breaks it; scope; how it is checked; review trigger. Entry 1 follows it fully; entries 2-5 carry it loosely (no bold part labels, scope missing in 2-5).

## `infrastructure/agents/CHARTER.md`
- **Purpose:** the process rulebook binding the Conductor and its helpers. Self-rule: "gains no rule: a new rule must replace a rule".
- **Words:** 3616.
- **Rule kinds:** test economics (Impactful Evidence, strictness of comparisons); direct line vs pipeline; posture (act first, the user's word, see it fix it); the expensive list (ceremony); git pointers; queue and ledger verbs; correctness over seat ownership; Conductor authority logging; decisions and Evidence-for-Ask; rules-and-lessons meta; instruments order; debugging; game state and bridge; windows and the handoff ritual.
- **Loaded by:** `CLAUDE.md` "Read these first"; `PURPOSE.md`, `README.md`, `GUIDING_PRINCIPLES.md:5`; role pages `designer.md`, `designer_cleanse.md`, `operations.md`; 4 skills; hooks `queue_lint.py`, `set_session_title.py` (by name); `selftest_documented_commands.py` checks its commands; `selftest_rule_files_lose_nothing.py` and `selftest_touching_code_cost_rule.py` pin sentences in it.
- **Entry shape:** `## <topic or rule sentence>` then imperative bullets; mixes full rules with "For this rule, read CLAUDE.md §..." pointers (the pointers run upward to the root, the opposite of the root's own design).

## `infrastructure/agents/Agent_Policy.md`
- **Purpose:** which model does which work in this repo; applies the fleet ladder to seats, helpers and jobs.
- **Words:** 3300.
- **Rule kinds:** seat models; the "who catches it" routing table; the ladder; effort; stuck-worker ladder; Sonnet vs Opus; helper types and helper practice (worktrees off, clones, fan-out, cards, status lines); subagent table; four forbidden cheap-tier places; the escalation clause; Claude Code hook and session quirks (a facts/traps list, not policy).
- **Loaded by:** `CLAUDE.md` "Read these first" ("Only that file holds it"); `CHARTER.md` §Windows; `delegation_policy.md:3,73`; `.claude/agents/rm-testpilot.md`; role pages `builder.md`, `conductor.md`, `conductor_cards/brief.md`, `design_talk.md`; hook `block_agent_without_model.py` (names it in its refusal); 1 skill.
- **Entry shape:** `##` topic, bullets plus tables; the routing rule is a table. The last two sections are trap facts with no rule shape.

## `design/RimMandrake/standing_rulings.md`
- **Purpose:** full text of the user's standing rulings and process detail that `CLAUDE.md` points at (its line 3).
- **Words:** 42965 (3390 lines; 91 `##`, 20 `###`). 2.7 times the root, 12 times any other file.
- **Rule kinds:** everything: authority and the six acts (duplicating `delegation_policy.md`); north-star validation; in-game LLM; pits; naming tiers; Mod Settings; biome mechanics (duplicating `GUIDING_PRINCIPLES.md` 1); Direct Sun; DLC; art; draw order; git; code cleanliness and the touch rule; what is where; review before the user; savegame options; spare capacity and account budget; live games and the bridge lock; pipeline mechanics (judges, stages, small changes, fast add, blind rounds, live tests, offline simulation, Design Versions, stops, form faults, retest scope); spend; the control store; boundary pages; hold; Todoist; root-file meta; worldgen; retired pipelines; facts-you-cannot-guess; Crystallize; flight; ledger authority fields; providers; records.
- **Loaded by:** the most-pointed file: 7 agent definitions and `.claude/rm_agent_shared_block.md`; 12 role pages; 21 skills; hook `block_delegated_cards.py`; 59 non-selftest Python files cite it in strings or comments; `src/RimMandrake/rimflow/ruling_fast.py` WRITES the user's words into its sections (`--section`); `section_pointers.py` uses it as a fallback target; `selftest_rule_homes_in_briefs.py`, `selftest_rule_files_lose_nothing.py`, `selftest_touching_code_cost_rule.py` pin its headings and sentences.
- **Entry shape:** no single shape. `## <ruling sentence>` sometimes with "(owner, <date>, by card)" in the heading; bodies mix rule bullets, the user's quoted words, "His words, <date>" subsections, numbered sub-rules, history, item ids and incident stories.

## `design/RimMandrake/biome_rulings.md`
- **Purpose:** biome, roster, sea and naming-tier rulings.
- **Words:** 3631.
- **Rule kinds:** mechanics by conditions (restates `GUIDING_PRINCIPLES.md` 1); zero-tile biomes; the tiles CSV as a record; which biomes exist; design process for biomes; roster rules; naming tiers vs IP; anima trees; no biome-specific sun; natives drink their water; hydrocarbon life inedible; per-biome map-makers; stones; the user's card answers (five, seven and six answers) which are per-biome design decisions.
- **Loaded by:** `CLAUDE.md` full-text table; role pages `designer.md:22-23`, `design_talk.md`, `designer_cleanse.md`, `outside_reviewer.md`; `detached_helper.py:143` names it in briefs; `selftest_rule_homes_in_briefs.py` checks it reaches briefs. No agent definition or skill.
- **Entry shape:** `##` ruling sentence (some in capitals), bullets; first two lines declare "every line states a present fact... delete a false line". The card-answer sections are per-biome design records, not rules.

## `design/RimMandrake/delegation_policy.md`
- **Purpose:** who decides: agents decide nearly everything, art included; the six acts; how a delegated call is logged, judged, digested and reviewed.
- **Words:** 2891.
- **Rule kinds:** the ruling (with the user's quoted words); delegated classes; the six acts in full with art exceptions; Conductor acts and `lost:`/`undo:`; cards; ledger and commit recording; the judge protocol; the daily digest; what reaches the user.
- **Loaded by:** `CLAUDE.md` (via §Only six acts... pointer); `CHARTER.md` §Decisions, §The expensive list, §Instruments, §Game state; `Agent_Policy.md` table row; role pages `builder.md`, `card_for_owner.md`, `designer.md`, `designer_grounding.md`; 12 skills; hooks `block_delegated_cards.py`, `block_forged_validation.py` (name it in refusal text).
- **Entry shape:** numbered `## N. <topic>` sections cited as `§N` and `§N.M` from elsewhere (the numbers are load-bearing pointers: `§2.2`, `§4.7` appear in other files), bullets and one class table.
