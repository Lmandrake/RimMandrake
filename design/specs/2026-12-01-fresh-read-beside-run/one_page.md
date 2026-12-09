# Read a fix beside its run

The fixing run starts its independent reader before it leaves. Both efficiency audits found that the ticket can add hours before a read starts. Keep one fresh read for every fix, including tests, lints and small fixes. Keep the flag and stop after the second significant repair.

The fixing run publishes the fix, then calls the reader with the commit and the paths. The program builds the blind packet from the files at that commit and their pages and tests. The reader gets its brief and rules in a prepared session. A provider without forks can start from the same compact brief in a fresh session. The provider of the fixing run does not determine who may read its fix.

The read stores a sealed result for each file. A significant finding stays with the same reader for repair after it has made its decision. The reader sees its regression test fail, lands the fix after the test passes, and flags the file. For a test gap, it shows a planted failure and keeps the file clean. Polish for other files goes on the subsystem's polish page. There is no new ticket, no later cold run, and no third reader.

## Acceptance

Call the same entry point used in a fixing run from Claude, Codex and Gemini contexts. Use a published fixture that includes a test file and ordinary code. Check that the reader receives only the selected snapshot, pages and tests, and starts independently of the maker's session. Read the sealed verdict with a program. Repeat the command and verify the finished read is reused. Exercise a significant second repair and confirm it is flagged, with no third read. Exercise an interrupted reader and confirm the command reports an unfinished read. Observe no ticket filing. Keep the open reader tickets as they were.

The brief, acceptance and boundary landed first at `2de3f81caf`. The implementation reads Claude, Codex and Gemini fixing runs with a prepared Codex reader, or with a Gemini (`agy`)
reader when Codex cannot read (boundary.md §Provider). When its Codex CLI has no headless fork, it starts a tool-free session with the
same brief. Tweak uses an independent Codex fork for the read after repair, regardless of the provider that made it.
The first Tweak review keeps its existing provider choice.

Skills for this work are `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md` and `skills/BY_WORK.md`.

## File holds

The Cards job still holds `judge_beside.py`. The inline reader checks the SHA-256 seal of a covering PASS at its call
site. Move the seal check into `has_sealed_look` after Cards releases the file, so it skips a malformed or altered row
and can still find a valid earlier seal. The inline reader and Fast Add use the checked result tonight.

The Hooks trial landed its Bash check without changing the Stop registration. The active Stop hooks contained no
fresh-reader ticket prompt. The ready integration point for a Stop prompt is
`python3 "${CLAUDE_PROJECT_DIR:-.}/src/RimMandrake/rimflow/fresh_reader.py" stop-check`. The handler reports read commands
for this session's published fixes that still owe a verdict. The active builder and reviewer instructions run the reader
in the fixing run. The dated continuation still calls the former bundle reader step, which returns without filing or
launching anything.

## Clients running tonight

The former `file` commands still work. They read beside the caller and reuse a completed seal. Existing tickets keep
their checks and briefs. The held router can still call its old command, and `brief_new.py` renders the new rule through
`fixer_rule.py`. The tests check the runtime brief and its behavior. They accept changes to the root rule text.

## Rule text owed

The Conductor applies these replacements after the crystallize run. The standing rulings, role files and
`fixer_rule.py` apply the new rule tonight. The old root text still describes two ticket routes, including the
Fast Add ticket requirement.

### Touching code has a cost; if you see it, do it

```diff
-- Test 1 comes first. Test 2 never makes a fix that fails test 1 worth it.
+- Test 1 comes first. Test 2 never makes a fix that fails test 1 worth it. When a judging role must stay independent,
+  it seals its verdict before it takes up a repair that its role requires.
-    parent, green on the fix), the fix, and the check shown passing. Then one fresh reader, a run that did not make the
-    fix, reads only that fix, once.
+    parent, green on the fix), the fix, and the check shown passing. Validate each repair beside the fixing run. Give the
+    reader the fixed files, their pages and tests. The reader starts with a prepared brief and rules. When the reader
+    cannot fork, it starts in a fresh session with those rules. For repeated mod repairs, follow the report-card judge loop.
```

### A fast add takes one small idea of his to the game

```diff
-  (each with its row in the mod's `test_table.json`), and one fresh reader ticket (`fresh_reader.py file`) for a run that did not make the change. His look at his walk
-  decides the idea.
+  (each with its row in the mod's `test_table.json`), and one fresh reader beside the fixing run (`fresh_reader.py read`).
+  His look at his walk decides the idea.
-  recorded or UNRUN with its command, the bar is on the locked version, the station is on the walk map, and the fresh reader
-  ticket is filed (or a sealed look verdict from `judge_beside.py` covers the fix). A note does not close the ticket.
+  recorded or UNRUN with its command, the bar is on the locked version, the station is on the walk map, and a sealed
+  fresh read covers the fix. For an existing fast add, the older reader ticket also counts. A note does not close the ticket.
```

### Code is clean when its promises are tested

```diff
-- A run that fixes code files the fresh reader of its fix as a ticket, before it ends (`python3 src/RimMandrake/rimflow/fresh_reader.py file --fix <sha> <path>...`); the ticket lane launches the reader. A fix that already has the sealed verdict of a `judge_beside.py` look gets no fresh-reader ticket: the sealed verdict is the record.
+- A run that fixes code reads its fix with a fresh reader beside the run (`python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`).
+  The reader gets the fixed files, their pages and tests. Keep the diff, the fixer's reasoning and earlier verdicts out
+  of the packet. The fixing run waits for the sealed verdict and yields the affected files if the reader must fix them.
+  The read files no ticket. A sealed verdict of a `judge_beside.py` look can serve as the record of that read.
-- A run that adds pipeline machinery files its blind Opus review before it ends. After `./publish` prints PUBLISHED <sha>, run
-  `python3 src/RimMandrake/rimflow/new_machinery_review.py file <sha>...` with your published commits in order.
+- The same fresh read covers new pipeline machinery in that commit. Include the new files in the read's paths.
+  Every code fix gets a fresh read, including tests, lints, hooks and small utilities.
-  with `code_review_status.py flag <path> --why "…"`. Nobody reviews a FLAGGED file again. There is no third read.
+  with `code_review_status.py flag <path> --why "…"`. The reader's repair and its tests end this read. The flag goes to the weekly examination. There is no third read.
```
