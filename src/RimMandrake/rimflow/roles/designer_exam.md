# Designer packet: Stage 4, the Cold Reader exam
- The launcher injects this file with `designer.md` into each run at stage 4.
- For the readers and judges, read the skill `evaluation-independence`.
- `designer_stage.py check` refuses many breaks of the rules below and names each fault. Every rule binds whether or not `check` catches its break.

## Procedure

1. **Freeze the input.**
- Record the current tree hash and sheet hash. `designer_stage.py status` shows the inputs. The launcher checks that the exam matches them.
- These changes void this exam: a change to the tree, sheet, scenes or floor, or a new OWNER event on this mod's concept item. The launcher then reopens the stages that depended on the voiding change.

2. **Scenarios, built by the Examiner.**
- The Examiner is a fresh agent that is not the tree's author.
- The Examiner writes at least 10 concrete play situations (scenarios).
- Each scenario has an id, its text, its expected verdict (`expect`: accept or reject, and why) and `expect_source`.
- The source is a leaf (`leaf:<id>` or the bare id) or an `OWNER:<tsn>` event.
- No two scenarios share an id or a text (case and spacing aside).
- At least a third of the scenarios probe the reject case of a core line. A core line or core leaf states a concept that must be true for the mod to pass. A line that the user delegated or waived is not core.
- Freeze the scenarios: `scenarios_hash` is `concept_tree.sha(scenarios)`. Write it before any Reader sees them.

3. **Challenger.**
- The Challenger is a second fresh agent, neither the author nor the Examiner. Name it in `challenger`.
- The Challenger writes the scenarios most likely to make a Reader accept what a core line rejects.
- The Challenger's scenarios join the set before the freeze. Mark each one `"by": "challenger"`. Mark the Examiner's scenarios `"by": "examiner"`.
- Each `challenger_misses` entry is one of the Challenger's scenarios.

4. **Two Readers.**
- A Reader is a fresh agent that sees only `sheet.md`, `tree.json` and the scenario text. A Reader never sees `expect`, `record.json`, `log.md` or your notes.
- No Reader is a Designer run (this run included), the author, the Examiner or the Challenger. The two Readers are different agents.
- Each Reader says accept or reject for each scenario, with the leaf that it relied on.
- Land their answers in exam.json as `reader_verdicts`, keyed by each Reader's agent id: `{"<agent id>": {"s1": {"verdict": "reject", "leaf": "winch_side"}, ...}}`.
- The read map records which leaves each scenario read. `exam_retake.py` builds it from `reader_verdicts`. Without `reader_verdicts`, no map is recorded.
- Name everyone by agent id, the author, Examiner and Challenger included. `check` compares the ids.
- Neither Reader declares a self-read or a role in its own words. `check` refuses a Reader entry that names its own role.

5. **Control.**
- One Reader runs on a broken copy of the tree, with a core leaf removed. The control Reader must miss what the real tree catches.
- **A control run must strip every mention of the removed leaf's rule, and the program does the stripping.** The program makes the copy. `designer_stage.py exam-control <dir> --leaf <id>` writes `exam_control/tree.json`, `exam_control/sheet.md` and `exam_control/copy.json` (which leaf, from which tree, which phrases). The copy drops the leaf and every line and list entry that names its id. Never edit the copy by hand.
- A `## delegated` or `## pruning` clause can name the same check as the removed leaf. Then the control Reader still rejects, and the control does not discriminate. Name each such paraphrase with `--strip "<phrase>"` (repeatable): `designer_stage.py exam-control <dir> --leaf <id> --strip "new-game cleanup"`.
- The program drops each sheet line and list entry with the phrase. Other text with the phrase becomes `(removed)` (case and spacing aside).
- The program refuses a phrase found in a kept leaf's `id` or `experience`.
- Give the control Reader exactly that copy. Land the copy with `exam.json`. `check` regenerates the copy from the current tree and the recorded phrases, and refuses any difference.
- Record `control` with `broken_leaf` (a leaf of the tree), `missed` true and `missed_ids`. The `missed_ids` are the scenarios that the control Reader got wrong. At least one of them is sourced on the removed leaf.

6. **Score.**
- A scenario is right when both Readers match `expect`. `accept_where_reject_core` counts each time a Reader accepts where a core line rejects.
- The exam passes when all three hold: right ≥ 9/10 of the total; `accept_where_reject_core` = 0; every Challenger miss is accounted for (the leaf is fixed, or the miss is shown not to come from the tree).

7. **On failure, mend it now, in this same run.**
- Do not end the run, and do not leave the repair to a later run.
- `return` to stage 3 with the decision named. The `return` records the move and does not end your run.
- Your repair of the tree or the sheet re-pins the accepted stage 3 result when this run closes with the exam passed (`designer_stage.py repin_exam_repair`). Repair no other file (scenes.json, floor.json, the root of record.json): a change there still sends the concept back to stage 3 at the next open.
- Rewrite only the leaves that the misses name.
- Take the exam again in this run by step 8. The Readers are fresh agents that never saw the old answers.
- For a miss that needs the user's answer, act on the obvious answer and alert the user after.
- A miss about wording that no player-facing experience turns on is polish: write one line in `log.md`. Do not rewrite.
- Never re-score the same scenarios against an edited tree without refreezing. A carry by `exam_retake.py carry` (step 8) is not a re-score. The carry re-checks every carried answer against the current tree.

8. **Retake after a coverage repair.**
- When stage 5 refused, stage 3 repaired the refusal, and a passed exam is on disk, first run `python3 src/RimMandrake/rimflow/exam_retake.py plan design/concepts/<Mod>`. The plan prints one of four jobs.
- **PARTIAL**: re-run only the scenarios that the plan names, through two fresh Readers (step 4).
- On PARTIAL, the control Reader (step 5) reads the whole set on a fresh `designer_stage.py exam-control` copy of the current tree.
- On PARTIAL, write the answers to one file. The file holds `readers`, `reader_verdicts` (step 4's shape), `scenarios_hash`, `control` and `accept_where_reject_core`. Add `inputs` {tree, sheet} from `status` now. Add `challenger_misses` for each retaken Challenger scenario that a Reader got wrong. The old entry for a retaken scenario is dropped.
- Then run `exam_retake.py carry design/concepts/<Mod> --fresh <file>`. It writes exam.json. Every other answer is carried forward and marked with the exam that it came from.
- **NONE_TOUCHED**: nothing that any scenario read changed. Retake nothing. Run `exam_retake.py carry design/concepts/<Mod> --fresh <file>` on a file that holds `{}`. The carry restamps the inputs of exam.json. A sheet edit that no scenario reads still moves the sheet hash. The gate checks that hash.
- **WHOLE**: the map cannot tell. The causes are no map, a new leaf, a changed shared part, or a leaf that every scenario reads. Do steps 1-6 in full.
- **CANNOT_RUN**: the plan could not read an input, or `carry` refused the fresh answers because the answer file is unreadable or has a missing or stale field. Fix what the message names. Rerun the command that refused. Never retake on CANNOT_RUN. Never read CANNOT_RUN as nothing touched.
- Once the exam passes, run `exam_retake.py record design/concepts/<Mod>`. It writes `exam_reads.json`. Land it with exam.json.

**Helpers.**
- Charge every Examiner, Challenger, Reader and Control run: `designer_stage.py charge --kind helper`.
- The helpers run on your own session, under this Designer run's own allowance. The allowance lives in the control store as `slot_allocator.role_runs`: `./pipe settings slot_allocator.role_runs`.
- A spawn refused `slots_full` is a wait, never a reason to end the run blocked. Wait for a helper to finish, then spawn.

## exam.json

- Write a tree's exam.json in this shape:

```
{"author": "<the tree's author run>", "examiner": "<a different agent>", "inputs": {"tree": "<tree hash>",
 "sheet": "<sheet sha256>"}, "scenarios": [{"id": "s1", "text": "...", "expect": "reject: ...",
 "expect_source": "leaf:winch_side", "by": "examiner"}, ...], "scenarios_hash": "...", "readers": ["...", "..."],
 "reader_verdicts": {"<reader agent id>": {"s1": {"verdict": "reject", "leaf": "winch_side"}, ...}, ...},
 "challenger": "<a fresh agent, by id>",
 "control": {"broken_leaf": "...", "missed": true, "missed_ids": ["s4", "s9"]}, "score": {"right": 10, "total": 10},
 "accept_where_reject_core": 0, "challenger_misses": [{"id": "s7", "accounted": "..."}]}
```

- A tree may carry `exam_waived` instead of an exam. The waiver is valid in only two forms. The first form is the user's words on an OWNER event. The second form is an act that the Conductor seat records: its event has speaker conductor and delegated "conductor-act", and its `why` field holds a `lost:` entry and an `undo:` entry. The gate checks both forms. No other agent waives the exam.
- A Conductor instruction carries the user's authority under `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. Never record or quote a Conductor instruction as the user's own words. The rules for this authority are in `designer.md`.
