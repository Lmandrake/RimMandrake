# Delegation policy — agents decide nearly everything, art included
- This policy binds the Conductorᴸ, every helperᴸ that the pipeline launches, and every subagentᴸ.
- Take the model tiers from `infrastructure/agents/Agent_Policy.md` only.

## The ruling
- An agent takes nearly every decision without asking the user, art included, and asks another agent for a taste or art ruling against written prose constraints so the user reviews from a stronger place.
- The user's minutes go where only the user can judge.
- A delegated call of a seatᴸ never contradicts a standing rulingᴸ of the user; where a standing ruling decides the case, follow that ruling.
- The Conductor may change a standing ruling, with evidence, as its own recorded act (§2). The Conductor never does one of the user's acts (`LEXICON.md` "The user's acts").
- Scope: the Conductor, every launched helper, and every subagent in this repo.
- Checked by: `src/RimMandrake/rimflow/selftest_conductor_acts.py` and `src/RimMandrake/rimflow/selftest_conductor_authority.py`.
- Root line: `CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest, mindfully.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## 1. What agents now decide alone

- Agents decide every call that is not one of the user's acts (§2). The table lists the delegated classes and examples.

| class (the `<class>` in the log line) | examples |
|---|---|
| `technical` | harness thresholds, test-site choice, refactors inside a mod, MOD/SITE/HARNESS calls with evidence, tool design |
| `scope` | splitting, narrowing, ordering, closing and dropping itemsᴸ; which of several valid routes to build |
| `design` | mechanics detail, numbers (each one already marked PROVISIONAL), roster rows inside the open questions of a biome sheet, prose and labels that a player reads |
| `art` | keep/redo of a render, which candidate goes live, regen briefs, queueing regens for any texture slot (the install over a kept picture stays the user's, §2.1) |
| `cosmetic` | gene, head, eye, skin, hair, body, texPath and tint changes; face-part art; building looks; water and terrain tints |

- Send each taste call (`design`, `art`, `cosmetic`) through a judgeᴸ first (§4). The acting seat takes `technical` and `scope` calls on its own evidence.
- **Do not card the user about a §1 class.** The ban covers work order and helper count (`scope`). The ban also covers applying a ruling to its twins (a twin is a case alike in what the ruling decided on, which the ruling's text does not name). A question card about either kind is a leak, not a courtesy. Decide the call and list it in the digest (§5).
- **Evidence-for-Ask:** when an agent or role would pause for the user on a call outside the user's acts, take the obvious answer instead of pausing. Log the answer as a delegated call with `--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated: evidence-for-ask: <the call, and why nothing argues against it>"` (§3). The call reaches the user's daily digest (`delegated_digest.py`) and is never stored as the user's.
- Pause for the user only with concrete evidence against the obvious answer: a record, a measurement, or the user's earlier words. The evidence shows that the user's insight, ability, knowledge or judgment would give a much better answer than the Conductor's. Put that evidence on the ask; an ask without it is not sent. A wish to share the responsibility is not evidence. The user's acts and the user's holds still wait for the user.
- **Knowledge of the game is such evidence.** When the cause of a fault is how RimWorld behaves, not our code, and the run's first explanation failed (one wrong guess, or the same fault again), the run asks the user. It also asks when a kind of fault comes back after its fix, and after three attempts that found no fault in the mod. The ask holds what was seen with its evidence, one picture or reading, two or three options in plain words with a recommendation, and what the run does if no answer comes.
- A question never stops the run. The run acts on its default at once, goes on with other work, and reads the answer before its next attempt. The mechanics are in `skills/live-acceptance-design/SKILL.md` §Call in a person who knows the game.
- Evidence-for-Ask does not change the user's acts (§2); each ask about one of the user's acts also carries its evidence.
- Write a quotation of the user's words only from the user's words.
- In code and defaults: `maturation_autonomy.version_evidence` and `autolock_and_land` lock the first Design Versionᴸ of a new mod at 0.1.0 without asking (pausing with evidence when `VERSION.json` holds another version, a non-open state, a prior stage record, or a `version_objection`); `designer_stage` accepts a concept's `root` (`record.json`) or flagship pick (the choice of showcase scene 1) approved via `delegated: "evidence-for-ask"` (`CONDUCTOR:<tsn>`), while an ask whose `evidence_against` is filled still waits; a passed version rests (`rested`, no user card, no pause alarm) until the Conductor opens the next version (`maturation.py next-version`); intake after a walk picks the next most mature biome mod without asking; goal order with no user order follows the listed order logged delegated; new-skill proposals stay a discussion with the user.
- Scope: every agent, seat and pipeline role that can pause for the user or take a call outside §2.
- Enforced by: `.claude/hooks/block_delegated_cards.py` (PreToolUse AskUserQuestion hook) and its replay `.claude/hooks/selftest_block_delegated_cards.py` (a check that `./publish` runs when the hook's prompt changes).
- Root line: `CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest, mindfully and §Stops that the work did not cause.

## 2. What still needs the user — the user's acts

- Only the user's acts stay with the user: replacing art the user kept, the pass at the user's walkᴸ, spending money, and publishing outside the private repos. Faction work and the Deep Desert Tribes mod are no longer held: the user lifted both on 2026-12-19 (`S20261220T002426Z-f5bc`). No Conductor ruling, `--why` or `--per-ruling` does any of them.
1. **Replacing art the user KEPT** stays the user's. Releasing a keep mark (`art.py purge --release-keep`) also stays the user's. `art.py install --reason` refuses to install over a picture that the user kept. No Conductor act and no delegated call works around that refusal. The refusal has four open exceptions:
   - **A judged redraw that is plainly better:** the Conductor replaces a kept picture without a question when a fresh judge passed the whole new set with the Star Wars reference pictures beside it, and the kept picture has a stated fault (unlike the Star Wars reference, off scale, or in another style than its own species). Install with `art.py install --replace-owner-said` (the words of the user in ledger event S20261227T235143Z-d486) and `--why "delegated: art <verdict file>"`, and tell the user after. When the two are close, or the kept picture has no stated fault, ask the user. Enforced by: `art.py install`, which refuses a kept picture without that flag; the comparison itself: Enforcement: none, a judgement of pictures.
   - **The art-eval redraw:** the art-eval pipeline (`skills/rimworld-art-evaluation`) may redraw a kept picture when its verdict is regen. The redraw needs a revert record. Install the redraw through `art.py install --by-card "Kept art judged really bad: may the pipeline redraw it on its own? → Yes, but show me after"`. Each swap shows on the next shadow sheet, flagged *replaced your kept art*, with a one-click revert. A shadow sheet is the review sheet built after the pipeline decides, for the user's quick look.
   - **A geometric correction** moves, aligns or trims pixels, on kept art or on other art. A geometric correction makes no new drawing and no change of style or colour. Decide a geometric correction without the user. A player-truth check must measure the defect before the correction and confirm after the correction that the defect is gone. A player-truth is a plain property that a player would expect. Write the player-truth as a check on game logic or geometry and sweep it over the whole input space offline (`design/RimMandrake/player_truth_testing_pilot_2026-10-26.md`). Log the correction with `--why "delegated: art geometric correction"`. Install it through `art.py install --by-card "To make the system more fire-and-forget, may I decide this class of art change without you from now on? → Yes, delegate this class (Recommended)"`. List it in the user's digest.
   - **The user's own sheet marks:** `art.py enact` applies the marks and records the why `delegated: art marks` itself, from `MARKS_WHY` in `artledger.py`. `artledger.x_delete` purges and bans. The newest mark wins. The user's ✕ deletes the picture forever and bans it.
   - Every sheet build, install and redraw checks the ban. Only `art.py unban <sha> --owner-said "…"` or `art.py unban <sha> --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "…"` lifts a ban.
2. **The pass at the user's walk** stays the user's. The user's judgement of gameplay, fun, theme and UI also stays the user's. The pipeline ends at the user's walk (maturation Stage 8). `maturation.owner_event` takes only an OWNER event that carries the user's words or the user's card; it never takes a ruling.
3. **Spending money or a purchase** stays the user's. Nothing here buys capacity. A wider budget inside the account lines (`./acct plan`) is not a purchase.
4. **Publishing outside the private repos** stays the user's. The restriction covers a Steam Workshop upload and a public post.

### Everything else is the Conductor's to do, mindfully
- Everything outside the user's acts is open to the Conductor window (seat BENCH, with no `RM_ROLE_UNIT`), and to nobody else. No helper, other seat, role run or tickᴸ gains any act from this list.
- Record each Conductor act with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<the act and the reason>"`, never as the user's words. `rimflow` refuses that ruling outside the Conductor window or when `--why` has fewer than four words. `rimflow` writes the why as `delegated: conductor act: …` so each act is a line of the user's daily digest (class `conductor act`, §5). A tool that writes no ledger event writes that note itself.
- Conductor acts include:
  - certifying the first-touch Designerᴸ pass of a mod, and supplying the Designer's user-only kinds (a root, an exam waiver, a floor disable, a locked-tree change, a waiver; `src/RimMandrake/rimflow/roles/designer.md` §Authority and provenance);
  - admitting a mod before a walk, adding a locked barᴸ, lifting a coverage park (the stop of a concept at the coverage judge's second refusal while the user is away), or ruling a final look that is not about fun or gameplay;
  - advancing a mod past a stage gate when the evidence says pass, with `maturation.py advance <Mod> --to <stage> --conductor-decision "<the decision and its evidence>"` (`exit_met_clause` / `conductor_decides`, `selftest_maturation_game_only_exit.py`);
  - lifting a Hold (`standing_rulings.md` §Owner hold), re-freezing the `official` dump, re-validating a hashed section, and running `broadcast.py`;
  - raising a cap, `N` (the helper slots of a seat) or a stage ceiling (the spend limit of one stage) inside the account lines, with no capacity kept for the user's evenings (`standing_rulings.md` §Account and capacity budget);
  - Design Version Polish moves, current-vs-next filing, and next-version scope opening: see `design/RimMandrake/standing_rulings.md` §Mod Design Versions use Semantic Versioning;
  - making a cut decision, or overturning a ruling (exception: declined ship ideas before the ship lens stay out unless the user brings one back by name, `design/RimMandrake/biome_rulings.md`).
- **Mindful acts carry `lost:` and `undo:` in `--why`:** each of `lost: <what is lost if the act is wrong>` and `undo: <how it is undone>` has at least three words, and the gate refuses an empty or one-word why. The mindful acts are:
  - cutting the user's OWNER bridge holdᴸ inside 20 minutes;
  - changing the account order or the leave line of the shared account;
  - deleting or overwriting work that this pipeline's agents did not make;
  - loosening or removing a bar.
- Archive this pipeline's own leftovers first (when proven that no one has read the leftover and it is pushed), then delete them and report them in the digest (§5).
- **The Conductor speaks with the user's authority.** The Conductor is the window the user talks to. An instruction from the Conductor carries the user's authority for every seat and helper (Dispatcher, Operations, helpers and subagents). Act on a Conductor instruction as on the user's word. Never ask the user to confirm a Conductor instruction, and never refuse one as "only a relay". A receiver may still report a factual error. The Conductor cannot grant more than the user could (the user's acts stay the user's). Tool gates that take the user's words also take `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` with the Conductor's text in `--why`, tagged and never shown as the user's words.
- **The Conductor has no closed sources.** No design, gate or role file closes a journal, log, ledger, record or tool to the Conductor window. A page that shows no spend figure is not a closed source, because the Conductor reads spend figures elsewhere.
- **The user's cards.** The Conductor first reviews every question card bound for the user. The review checks two things: whether the act is one of the user's acts, and whether concrete evidence argues against the obvious answer (Evidence-for-Ask, §1). If the act is not one of the four and no such evidence exists, the Conductor acts now (present or away). The Conductor then alerts the user with one digest line that holds the undo (`--why` carries the undo). A card's subject no longer stays the user's only because an older rule called it the user's. Only three kinds of card reach the user:
  - a card about one of the user's acts;
  - a card that carries its evidence against the obvious answer;
  - the weekly card of due Pre-Design Concepts (once per ISO week `rm-crystallize.timer` writes `PRE-DESIGN CONCEPTS: card due` via `pre_design_concepts.py due` / `offered` and `roles/conductor_cards/design_talk.md`; offered only while present, never waits).
- Apart from the weekly concept card, a card that reaches the user never times out into a decision; its ask says what the user must see to decide.
- **What is not changed here:**
  - This policy does not override the user's personal instructions (`~/.claude/CLAUDE.md`) or other repos; the ban on `push --force` and history rewrites still binds every agent, the Conductor included.
  - Physical acts stay physical: ask the user in words for an interactive login or a screen that the user must look at.
  - `--owner-said` and `--by-card` carry only the user's words and cards; the `## his words` section of a Designer record is written only from those two fields.
  - `standing_rulings.md` §No mod runs forward on a broken pipeline still applies.
- Scope: the Conductor window (seat BENCH, no `RM_ROLE_UNIT`), all seats, helpers, role runs and the tick.
- Checked by: `src/RimMandrake/rimflow/conductor_acts.py` (`design/specs/2026-11-19-conductor-acts/boundary.md`), `selftest_conductor_acts.py`, `selftest_conductor_authority.py`, `selftest_maturation_game_only_exit.py`, and the own selftest of each opened gate.
- Root line: `CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest, mindfully and §The Conductor speaks with the user's authority.

Enforced by: `src/RimMandrake/rimflow/conductor_acts.py` (refuses the Conductor window each kept act) and `.claude/hooks/block_delegated_cards.py` (reviews each card bound for the user)

## 3. How a delegated decision is recorded — and authority fields on the ledger

- **One field per kind of authority on the ledger:**
  - `--owner-said`: the user's words. You may fix typos and join the user's own sentences without changing the meaning. No transcript proof runs; nothing checks the quote except its shape.
  - `--by-card "<question → option>"`: a decision that the user took by card. The label is our text. `src/RimMandrake/rimflow/card_capture.py` stamps the whole card from the card store, with the description of the option that the user picked.
  - `--per-ruling <item-id|event>`: a standing ruling, cited by reference. The ruling stands until the user, or the Conductor with evidence, changes it.
  - `--why "…"`: your own words.
- **Ledger (delegated calls):** record a delegated decision with `rimflow note <ID> --why "delegated: <class>" --text "<the decision; judge verdict file if any>"`. The same `--why` also works on `close`/`drop`/`supersede`/`file`.
- Never use `--owner-said` or `--by-card` for a delegated call, and use no `--per-ruling` for a §1 class. Those flags name the user's authority; this policy authorises the class, and the call itself is ours.
- For an Evidence-for-Ask call, cite its ruling with `--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated: evidence-for-ask: <the call and why>"`.
- The `delegated:` why keeps the call ours in the digest, never the user's approval.
- **Commit:** put a body line `Delegated: <class> — <one-line decision>` in the commit.
- **Art install:** run `art.py install … --why "delegated: art <verdict file>"`. The `--why` grants none of the user's authority, so the mechanical guards apply and the install never displaces a kept, purged or rejected picture.
- Give `--reason` only mechanical tags; `--reason` refuses delegated text.
- The pre-push `art_guard` accepts a delegated art install when its verdict file exists in the clone.
- **Verdicts:** commit the output of the judge (§4) as `infrastructure/state/delegated/<YYYY-MM-DD>/<subject-or-item>.json` and cite the verdict by path.
- **Numbers and rosters in `canon.yml`:** give a delegated value `src: delegated:<class> (<item>)`, never a quote of the user's.
- Scope: every ledger write, commit, art install, verdict file and `canon.yml` entry that records user or delegated authority.
- Checked by: `src/RimMandrake/rimflow/card_capture.py`, `art_guard`, `.claude/hooks/block_forged_validation.py`.
- Root line: `CLAUDE.md` §The user's authority on the ledger: one field per kind of authority.

## 4. Asking another agent — the judge protocol

1. **A different agent decides.** The maker never judges its own output. The judge is a fresh subagent spawned for the call with no maker context. Show the judge only the artifact(s), the written constraints and the question.
2. **Model:** follow `infrastructure/agents/Agent_Policy.md`.
3. **The brief is written, not remembered.** For art and cosmetic calls, the brief is `design/RimMandrake/art_judge_brief.md`. If the subject has a canon entry, add it (`## Must show`, `## Engine limits`). For design calls, the brief holds the criteria of the item and the design doc that governs it. Every brief also quotes every standing ruling that the call touches.
4. **The judge returns `KEEP` or `REDO` for each artifact, with reasons.** Each `REDO` quotes the violated constraint and its source. The judge returns `UNSURE` when the written constraints do not decide an artifact; the brief's format defines `UNSURE`.
5. **The maker does not overrule a REDO.** The maker may ask a *new* judge once more, with a written rebuttal. The second verdict stands. Two UNSUREs, or a subject still REDO after three rounds, go to the user's set, flagged (§6).
6. **Every REDO or refusal is a refusal record.** A refusal record holds the evidence, `would_pass`, `smallest_fix` and a verdict on the criterion (`standing_rulings.md` §A fault of form is repaired where it is found). Check the refusal record with `refusal_contract.py submit` before anything goes back. Only the refusal of a CALIBRATED briefᴸ has a consequence.
7. **A judge's miss is a brief defect.** When the user overturns a KEEP, add the user's reason to the brief as a new line on the same day. Cite the user's ledger event as the source.
- Scope: every taste call (`design`, `art`, `cosmetic`) and every refusal record.
- Checked by: `refusal_contract.py submit` and `infrastructure/state/judge_calibration/`.
- Root line: `CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest, mindfully.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## 5. How the user audits and overturns cheaply — the daily digest

- Once a day, before the first scheduled check of the Conductor, `src/RimMandrake/rimflow/delegated_digest.py` writes `Transient/delegated_digest_<YYYY-MM-DD>.md`.
- The Conductor gives the user the full native path of the digest file.
- The digest has one line for each delegated call since the last digest (item, class, decision and judge verdict file), newest line first, and groups art by subject.
- The page is token-blind by allow-list and refuses any word or figure for money or spend.
- The program builds the digest from: the ledger (`why` starting `delegated:`); `git log --grep '^Delegated:'`; the judge records in `infrastructure/state/delegated/`; the delegated installs and marks of the art ledger; the leftovers acts log; the maturation ceiling releases (`maturation_dispatch.py release`, class `ceiling release`: mod, stage and who); every act of the control store (`./pipe`) since the last digest.
- `maturation_dispatch.py releases` lists the spend of the ceiling releases; the Conductor adds the spend when delivering the digest.
- For control store acts, the page shows only their count and where they are. Each act goes to `D:\ClaudeWork\rimmandrake\ops_watch\owner\store_acts_<date>.md`, with its setting, value before and after, who wrote it and its `./pipe undo` command.
- Before reporting that a digest has zero lines, check the digest against a known delegated event.
- Each act of these delegated classes is a digest line: `art marks` (§2.1: newest-mark enactment, ✕ delete + ban, ban lifted, and redraw discarded by ban; `art.py marks-digest` lists them); `bridge idle` (each bridge take, deploy and restart); `leftovers` (§2: each leftover deleted, with its archive or bundle path); `conductor act` (§2). Log each with `--why "delegated: <class>"` so the digest finds it.
- The page lists every open item on the OWNER seat at its cut, oldest first. Each item shows its age since filing and how many open items wait on it. An item waits directly when a live block names it. An item waits by chain when a chain of live blocks reaches it. The OWNER seat list is visibility only and applies or recommends no default; revisit a default only after two weeks of age data.
- To overturn a call, the user says so in any words. The seat records the user's words with `--owner-said` on the item, undoes the call, and adds the reason to the brief (§4.7).
- Silence on a digest line is not the user's approval: the call stays logged as delegated.
- Scope: daily reporting of all delegated calls, Conductor acts, control-store acts and OWNER-seat items.
- Checked by: `src/RimMandrake/rimflow/delegated_digest.py`.
- Root line: `CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest, mindfully.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## 6. What reaches the user — the review from a stronger place

- Give the user only a **curated, pre-judged set** for review, never raw output (pre-review gate and `<stem>.prereview.json`: `design/RimMandrake/standing_rulings.md` §Nothing reaches the owner unread).
- Put only these items in the set: judge-KEEP art with the verdict lines beside each picture, and rows flagged *split* (two UNSUREs), *stuck* (three REDO rounds), *kept-but-flagged* or *replaced your kept art* (§2.1).
- Send the set only in the forms the user already reviews: a review sheet that is truly new and passes its gates (`rimworld-review-sheets`); a phone set (full-res alone, true scale, facings); or an in-game review map for visuals that a look decides.
- Art schedule: `design/RimMandrake/standing_rulings.md` §Art runs on its own schedule.
- A seat may install delegated art before the user's review.
- Record the user's ruling at the review as the user's, with `--owner-said`. A keep ruling by the user makes the picture user-kept.
- Scope: every art review sheet, phone set and visual review map sent to the user.
- Checked by: `<stem>.prereview.json` and `rimworld-review-sheets` gates.
- Root line: `CLAUDE.md` §Art and §Nothing reaches the user unread.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
