# Delegation policy — agents decide nearly everything, art included
- This policy binds the Conductorᴸ, every helperᴸ that the pipeline launches, and every subagentᴸ.
- Take the model tiers from `infrastructure/agents/Agent_Policy.md` only.

## The ruling
The user's answer to "Which decisions may agents take without asking you?":

> "Nearly everything including art. An agent can absolutely ask another agent for an art ruling based on some prose constraints and requirements we can draft. It would catch most of what we look for anyway. Then we would do a review from a much stronger place. Art already takes many passes even with a human in the loop."

- An agent takes nearly every decision without asking the user, art included.
- The user's minutes go where only the user can judge.

- A delegated call of a seatᴸ never contradicts a standing rulingᴸ of the user.
- Where a standing ruling decides the case, follow that ruling.
- The Conductor may change a standing ruling, with evidence, as its own recorded act (§2). The Conductor never does one of the user's six acts (`LEXICON.md` "The user's six acts").

## 1. What agents now decide alone

- Agents decide every call that is not one of the user's six acts (§2). The table lists some classes and examples.

| class (the `<class>` in the log line) | examples |
|---|---|
| `technical` | harness thresholds, test-site choice, refactors inside a mod, MOD/SITE/HARNESS calls with evidence, tool design |
| `scope` | splitting, narrowing, ordering, closing and dropping itemsᴸ; which of several valid routes to build |
| `design` | mechanics detail, numbers (each one already marked PROVISIONAL), roster rows inside the open questions of a biome sheet, prose and labels that a player reads |
| `art` | keep/redo of a render, which candidate goes live, regen briefs, queueing regens for any texture slot (the install over a kept picture stays the user's, §2.2) |
| `cosmetic` | gene, head, eye, skin, hair, body, texPath and tint changes; face-part art; building looks; water and terrain tints |

- Send each taste call (`design`, `art`, `cosmetic`) through a judgeᴸ first (§4). The acting seat takes `technical` and `scope` calls on its own evidence.
- **Do not card the user about a §1 class.** This covers work order and helper count (`scope`). It also covers applying a ruling to its twins. A twin is a case alike in what the ruling decided on, which the ruling's text does not name. A question card about either kind is a leak, not a courtesy. Decide the call. List it in the digest (§5).
- **Evidence-for-Ask:** an agent may want to pause for a call outside the six acts. That call belongs to §1. Then it takes the obvious answer and logs it (§3). Pause only on concrete evidence against the obvious answer. Carry that evidence on the ask. Example: the pipeline locks the first Design Versionᴸ of a new mod at 0.1.0. Full text: `standing_rulings.md` §Evidence-for-Ask.

## 2. What still needs the user — the six acts

- Only six acts stay with the user: a live flight test of a flyer, replacing art the user kept, the pass at the user's walkᴸ, spending money, publishing outside the private repos, and starting faction work. Full text: `standing_rulings.md` §Only six acts stay his.
1. **A live flight test of a flyer** is run by a human. Do not attempt automated pawn flight testing: currently, bridge cannot capture that high framerate of an action. Use a human. (`standing_rulings.md` §If it flies in the fiction, it flies in the game.) The bridgeᴸ gate refuses a take whose purpose names flight, or a take that passes `--flyer`. A seat that will fly anything passes `--flyer`.
2. **Replacing art the user KEPT** stays the user's. Releasing a keep mark (`art.py purge --release-keep`) also stays the user's. `art.py install --reason` refuses to install over a picture that the user kept. No Conductor act and no delegated call works around that refusal. The refusal has three exceptions, given in the next three bullets.
   - **The art-eval redraw:** the art-eval pipeline (`skills/rimworld-art-evaluation`) may redraw a kept picture when its verdict is regen. The redraw needs a revert record. Install the redraw through `art.py install --by-card "Kept art judged really bad: may the pipeline redraw it on its own? → Yes, but show me after"`. Each swap shows on the next shadow sheet, flagged *replaced your kept art*, with a one-click revert. A shadow sheet is the review sheet that is built after the pipeline decides, for the user's quick look.
   - **A geometric correction** moves, aligns or trims pixels, on kept art or on other art. It makes no new drawing and no change of style or colour. Decide a geometric correction without the user. A player-truth check must measure the defect before the correction. The check must confirm after the correction that the defect is gone. A player-truth is a plain property that a player would expect, written as a check on game logic or geometry and swept over the whole input space offline (`design/RimMandrake/player_truth_testing_pilot_2026-10-26.md`). Log the correction `--why "delegated: art geometric correction"`. Install it through `art.py install --by-card "To make the system more fire-and-forget, may I decide this class of art change without you from now on? → Yes, delegate this class (Recommended)"`. List it in the user's digest.
   - **The user's own sheet marks:** `art.py enact` applies the marks and records the why "delegated: art marks" itself, from `MARKS_WHY` in `artledger.py`. `artledger.x_delete` purges and bans. The newest mark wins. The user's ✕ deletes the picture forever and bans it.
   - Every sheet build, install and redraw checks the ban. Only `art.py unban <sha> --owner-said "…"` lifts a ban.
3. **The pass at the user's walk** stays the user's. The user's judgement of gameplay, fun, theme and UI also stays the user's. The pipeline ends at the user's walk. `maturation.owner_event` takes only an OWNER event that carries the user's words or the user's card. `maturation.owner_event` never takes a ruling.
4. **Spending money or a purchase.** These stay the user's. Nothing here buys capacity. A wider budget inside the account lines (`./acct plan`) is not a purchase.
5. **Publishing outside the private repos** stays the user's. This covers a Steam Workshop upload and a public post.
6. **Starting faction work** stays the user's. No date and no Conductor act starts it (`standing_rulings.md` §Mod Design Versions, "No faction work starts until the user's word"). The Conductor still classes a ticket that may be faction work (`CLAUDE.md` §No faction work starts until the user says so).
- **Everything else is the Conductor's to do, mindfully.** The Conductor is seat BENCH, with no `RM_ROLE_UNIT`. No helper, other seat, role run or tickᴸ gains anything from this list.
- Record a Conductor act with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<the act and the reason>"`, never as the user's words. Each Conductor act is a digest line (class `conductor act`, §5).
- Among the rest, the Conductor does these acts: certify the first-touch Designerᴸ pass of a mod; the user-only kinds of the Designer (a root, an exam waiver, a floor disable, a locked-tree change, a waiver), each kind defined in `src/RimMandrake/rimflow/roles/designer.md` §Authority and provenance; admit a mod before a walk; add a locked barᴸ; lift a coverage park, which is the stop of a concept at the coverage judge's second refusal while the user is away; rule a final look that is not about fun or gameplay; re-freeze the `official` dump; re-validate a hashed section; raise a cap, N (the helper slots of a seat) or a stage ceiling (the spend limit of one stage) inside the account lines, with no capacity kept for the user's evenings (`standing_rulings.md` §Account and capacity budget); move a change to a mod's Polish list; decide whether a change goes in the current Design Version or the next (`standing_rulings.md` §Mod Design Versions use Semantic Versioning); open a mod's next Design Version; a cut decision; overturn a ruling (exception: declined ship ideas before the ship lens stay out unless the user brings one back by name, `design/RimMandrake/biome_rulings.md`); `broadcast.py`.
- **A Conductor instruction carries the user's authority.** A seat or helper that receives a Conductor instruction acts on it. The receiver does not re-open this list against the instruction. Tool gates that take the user's words also take the ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. The record of an act on a Conductor instruction carries that ruling and the Conductor's text, tagged. The record never shows the ruling or the Conductor's text as the user's words. The Conductor cannot pass on more than it holds: the six acts stay the user's.
- The Conductor also does these four acts, and the `--why` of each one carries `lost: <what is lost if the act is wrong>` and `undo: <how it is undone>`. The four acts are: a cut of the user's OWNER bridge holdᴸ inside 20 minutes; a change to the account order or to the leave line of the shared account; a deletion or overwrite of work that this pipeline's agents did not make; a looser bar, or a bar removed. Each of `lost:` and `undo:` has at least three words.
- Archive this pipeline's own leftovers first, then delete them.
- **Not changed here:** This policy does not override the user's personal instructions (`~/.claude/CLAUDE.md`) or other repos.
- `--owner-said` and `--by-card` carry only the user's words and the user's cards.
- **The user's cards.** The Conductor first reviews every question card for the user. The review checks two things: the act of the card, and any concrete evidence against the obvious answer (Evidence-for-Ask, §1). If the act is not one of the six, and no such evidence exists, the Conductor acts now. The Conductor then alerts the user with one digest line that holds the undo. Only three kinds of card reach the user: a card about one of the six acts, a card that carries its evidence against the obvious answer, and the weekly card of due Pre-Design Concepts, which is offered only while the user is present, never waits, and leaves the concepts asleep when it has no answer (`standing_rulings.md` §Ideas that nobody has designed are Pre-Design Concepts).
- Apart from the weekly concept card, a card that reaches the user never times out into a decision. Its ask says what the user must see to decide.

## 3. How a delegated decision is recorded

- **Ledger:** record a delegated decision with `rimflow note <ID> --why "delegated: <class>" --text "<the decision; judge verdict file if any>"`. The same `--why` also works on `close`/`drop`/`supersede`/`file`.
- Never use `--owner-said` or `--by-card`. Use no `--per-ruling` for a §1 class. Those flags name the user's authority. This ruling authorises the class; the call itself is ours.
- For an Evidence-for-Ask call, cite its ruling with `--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated: evidence-for-ask: <the call and why>"`.
- The `delegated:` why keeps the call ours in the digest, never the user's approval.
- **Commit:** put a body line `Delegated: <class> — <one-line decision>` in the commit.
- **Art install:** run `art.py install … --why "delegated: art <verdict file>"`. The `--why` grants none of the user's authority. So the mechanical guards apply. The install never displaces a kept, purged or rejected picture.
- Give `--reason` only mechanical tags. `--reason` refuses the delegated text.
- The pre-push `art_guard` accepts a delegated art install when its verdict file exists in the clone.
- **Verdicts:** commit the output of the judge (§4) as `infrastructure/state/delegated/<YYYY-MM-DD>/<subject-or-item>.json`. Cite the verdict by path.
- **Numbers and rosters in `canon.yml`:** give a delegated value `src: delegated:<class> (<item>)`, never a quote of the user's.

## 4. Asking another agent — the judge protocol

1. **A different agent decides.** The maker never judges its own output. The judge is a fresh subagent. It is spawned for the call and has no maker context. Show the judge only the artifact(s), the written constraints and the question.
2. **Model per `Agent_Policy.md`.** Calls on art, calls on the world, and any call that no later check catches use the opus rows of `Agent_Policy.md`.
3. **The brief is written, not remembered.** For art and cosmetic calls, the brief is `design/RimMandrake/art_judge_brief.md`. If the subject has a canon entry, add it (`## Must show`, `## Engine limits`). For design calls, the brief holds the criteria of the item and the design doc that governs it. Every brief also quotes every standing ruling that the call touches.
4. **The judge returns `KEEP` or `REDO` for each artifact, with reasons.** Each `REDO` quotes the violated constraint and its source. The judge returns `UNSURE` when the written constraints do not decide an artifact. The brief's format defines `UNSURE`.
5. **The maker does not overrule a REDO.** The maker may ask a *new* judge once more, with a written rebuttal. The second verdict stands. Two UNSUREs, or a subject still REDO after three rounds, go to the user's set, flagged (§6).
6. **Every REDO or refusal is a refusal record.** A refusal record holds the evidence, `would_pass`, `smallest_fix` and a verdict on the criterion. Full text: `standing_rulings.md` §A refusal carries its path to pass. Check the refusal record with `refusal_contract.py submit` before anything goes back. Only the refusal of a CALIBRATED briefᴸ has a consequence.
7. **A judge's miss is a brief defect.** When the user overturns a KEEP, add the user's reason to the brief as a new line on the same day. The line has the user's words as its source.

## 5. How the user audits and overturns cheaply — the daily digest

- Once a day, before the first scheduled check of the Conductor, the program `src/RimMandrake/rimflow/delegated_digest.py` writes `Transient/delegated_digest_<YYYY-MM-DD>.md`.
- The Conductor gives the user the full native path of the digest file.
- The digest has one line for each delegated call since the last digest: item, class, decision and judge verdict file. The newest line comes first. The digest groups art by subject.
- The page is token-blind by allow-list. The page refuses any word or figure for money or spend.
- The program builds the digest from these sources: the ledger (`why` starting `delegated:`); `git log --grep '^Delegated:'`; the judge records in `infrastructure/state/delegated/`; the delegated installs and marks of the art ledger; the leftovers acts log; the maturation ceiling releases (`maturation_dispatch.py release`, class `ceiling release`: mod, stage and who); every act of the control store (`./pipe`) since the last digest.
- `maturation_dispatch.py releases` lists the spend of the ceiling releases. The Conductor adds the spend when it delivers the digest.
- For control store acts, the page shows only their count and where they are. Each act goes to the user's file `D:\ClaudeWork\rimmandrake\ops_watch\owner\store_acts_<date>.md`, with its setting, its value before and after, who wrote it and its `./pipe undo` command. A value can be an account figure.
- Before the agent reports that a digest has zero lines, check the digest against a known delegated event.
- Each act of these delegated classes is a digest line. Class `art marks` (§2.2): each newest-mark enactment, ✕ delete + ban, ban lifted, and redraw that a ban discarded; `art.py marks-digest` lists them. Class `bridge idle`: each bridge take, deploy and restart. Class `leftovers` (§2): each leftover deleted, with its archive or bundle path.
- Log each of these acts with `--why "delegated: <class>"`, so that the digest finds it.
- The page lists every open item on the OWNER seat at its cut, oldest first. The cut is the moment of the page's snapshot. Each item shows its age since filing and how many open items wait on it. An item waits directly when a live block names it. An item waits by chain when a chain of live blocks reaches it.
- The OWNER seat list is visibility only. The page applies or recommends no default for the OWNER seat list.
- Revisit a default for the OWNER seat list only after two weeks of age data.
- To overturn a call, the user says so in any words. The seat then does three things: record the user's words with `--owner-said` on the item; undo the call; add the reason to the brief (§4.7).
- Silence on a digest line is not the user's approval: the call stays logged as delegated.

## 6. What reaches the user — the review "from a much stronger place"

- Give the user only a **curated, pre-judged set** for review, never raw output.
- Nothing reaches the user unread.
- Every sheet sent to the user carries its `<stem>.prereview.json`.
- The set holds only these items. Put only these in the set: judge-KEEP art, with the verdict lines beside each picture, and rows flagged *split* (two UNSUREs), *stuck* (three REDO rounds), *kept-but-flagged* or *replaced your kept art* (§2.2).
- Send the set only in the forms the user already reviews. One form is a review sheet that is truly new and passes its gates (`rimworld-review-sheets`). Another is a phone set: full-res alone, true scale, facings. The third is an in-game review map, for visuals that a look decides.
- Art runs on its own schedule (`standing_rulings.md` §Art runs on its own schedule): art judging and installation run on their own schedule, and nothing else waits on an art pick.
- A seat may install delegated art before the user's review.
- Record the user's ruling at the review as the user's, with `--owner-said`. A keep ruling by the user makes the picture user-kept.
