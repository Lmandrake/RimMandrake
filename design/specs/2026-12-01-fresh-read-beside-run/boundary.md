# Boundary for the fresh read beside the fixing run

Code: `src/RimMandrake/rimflow/fresh_read_beside.py`, `src/RimMandrake/rimflow/fresh_reader.py` (the beside entry point), `src/RimMandrake/rimflow/fresh_read_gemini.py` (the Gemini reader), `src/RimMandrake/rimflow/fresh_read_claude.py` (the Claude reader), `src/RimMandrake/rimflow/selftest_fresh_read_beside.py` (the acceptance tests), `src/RimMandrake/Utils/selftest_fresh_reader_claude_route.py` (the Claude route's tests).

## ACCEPTS

- A published fix commit and its repo-relative file paths. Every code file, including a test, lint, hook or small utility, can be requested.
- A fixing run of any provider. The program selects an independent reader session.

## DOES NOT SURVIVE

- Provider or credential failure. The call reports an unfinished read. A retry resumes a sealed finding in its reader session and may retry an unsealed judgment.
- A deleted path, link, binary file or file that cannot be read as UTF-8 source text. A path that cannot be read leaves the batch unfinished.
- Review-specific comments in the files themselves. A reader sees the file as it stands.

## PROMISES

- **a-sealed-snapshot-covers-unchanged-file-bytes.** A completed sealed read covers each requested path's accepted git blob, including a file unchanged in the reviewed snapshot. PASS and withdrawn findings cover their reviewed bytes; a repaired finding covers its published repair and a reviewed file left unchanged by that repair. Refused bytes replaced by a repair gain no coverage from the index. Current-read and Stop checks credit those bytes without another reader. A derived path/blob index points back to the intact original decision or completion receipt; a different path, changed or dirty bytes, or a broken original seal clears no debt. Known completed snapshots backfill the index without a new inspection. Lookup reads one path/blob entry and its original record, with no whole-store scan. The Stop backfill reads only this session's published code commits.

- **packet-reuses-its-page-reads.** Pages read while resolving a packet's inputs supply those same committed bytes
  when the packet includes them, including a requested page. Each contributing page is read once; the packet's
  requested paths, input mapping and file contents stay identical. A two-file production packet at41d71a36d72d
  previously read five of its contributing pages twice (39 source reads total).

- **the-packet-contains-only-review-inputs.** The judgment receives the fixed bytes at the requested commit, their named pages and tests, and the reader rules. The preparation contains only the reader brief and rules. Tools and session search are disabled while the reader decides. The packet carries no git history, fixer reasoning or previous verdict.
- **a-packet-over-the-input-cap-leaves-out-supporting-tests-largest-first.** The packet stays under
  `PACKET_MAX_CHARS`, below Codex's input cap of 1,048,576 characters (the read of `maturation_autonomy.py` at
  7afcbe5fc0fb sent 1,416,985 and was refused whole). Supporting files that are not a requested file, a boundary page
  or a mod's version input leave first, largest first, each named under `omitted`. When the requested files and their
  pages alone pass the cap, the read is COULD NOT LOOK with the size and the cap named.
- **the-mod-packet-contains-no-result-or-lock-history.** Mod test tables contribute test definitions and the test
  files declared to read the fix. The packet drops lock history and test runs. The cut table keeps each bar's id,
  decides and supports, and names itself a cut with the top-level keys it leaves out (`_cut`): a cut shown as the
  whole file read to two readers as a table with no `bars` (2026-12-13).
- **the-command-reads-beside-any-provider.** The command waits for its independent reader and files no ticket. The session never starts from the fixing run or a session that has judged work.
- **flagged-files-are-skipped.** A flag on the current bytes or on older bytes excludes the path from the synchronous read. The command keeps reading eligible paths in a mixed request. A request with no eligible paths succeeds without starting a reader.
- **only-a-sealed-decision-counts.** The atomic JSON decision holds the commit, paths, packet hash and independent session id. A program checks its SHA-256 seal. An unavailable or incomplete reading is visible and cannot clear the debt.
- **a-case-and-repair-given-as-lists-are-read-as-one-text.** A FIX or TEST GAP whose `case` or `repair` is a list of
  non-empty texts is a fault of form: the gate joins the list with `; ` and seals the finding. An empty list, an empty
  item or an item that is not text stays COULD NOT LOOK. Found 2026-12-03: a Codex reader of 6cbef8d0bf answered both
  as lists and its four findings were refused.
- **a-second-fix-ends-the-read.** Once the decision is sealed, the same session gains tools to repair, test first, and publish. The separate completion record binds the original decision and the published repair. A significant repair flags its changed file. A finding whose repair lands in another file (a hook's fault fixed in the module it calls; a census's false refusal of the read file fixed in the census, which is no finding of the read) leaves its own file unchanged; the repair stands when at least one file that the reader's repair changed or made carries its flag of the landed bytes. A flag also names the landed bytes when it names the bytes that the reader saw: the landed repair's own change of the file, laid on the file at the read sha or at a later commit that touched it (a peer's commit on the same file landed first and ./publish rebased the repair onto it; found 2026-12-05). A repair that flags no changed file, or flags other bytes, stays COULD NOT LOOK. A test gap keeps the file clean and shows red on a planted fault. Either completed outcome clears the debt. The completion receipt covers changed paths in the reader's own repair and stops a third read.

- **a-later-flag-receipt-links-a-repair-landed-after-the-read.** When the caller supplies the read commit, a later
  flag receipt can seal a repair that landed after that commit and before the receipt. The flag must name the repair's
  landed bytes. A file unchanged since the read commit, or a flag naming other bytes, clears no repair debt.
  Without a supplied read commit, the receipt's own commit must change the flagged file.
  `src/RimMandrake/rimflow/selftest_fresh_read_beside.py::t_a_later_flag_receipt_links_a_repair_landed_after_the_read`
  checks those cases in a temporary git repository.

- **an-answer-without-the-stamp-takes-the-stamped-published-repair.** When the sha that the reader answers lacks its maker stamp, the repair is the one commit after the read sha on origin/main that carries that stamp. No such commit, or more than one, stays COULD NOT LOOK. Found 2026-12-02: a cut ./publish printed another run's head on its rerun.
- **a-repair-keeps-the-callers-branch-and-unpublished-commit.** The reader repairs in the caller's clone. After the
  repair lands, the caller's clone is on its own branch, with each commit that it made after its last publish replayed
  on the landed repair. The replay uses publish's plumbing and skips patch-equivalent commits already landed under
  another sha. Commits made after the published repair remain in the restored history. Dirty tracked edits, ledger
  appends and untracked files survive through the same dirty-preserving move
  as publish. A replay that conflicts restores the caller's old HEAD when that move is safe; a true dirty overlap
  leaves the clone where the repair left it and prints where the caller's original branch and commits remain. Clone
  restoration never turns a verified published repair into an unfinished read. The real-git regression
  `selftest_fresh_read_beside.py::test_a_repair_keeps_dirty_caller_bytes_and_skips_landed_commits` covers a duplicate
  patch, upstream/live ledger appends and the sealed completion receipt. Found 2026-12-03: the
  reader checked out `sealed-*` from origin, ./publish reset it, and the caller's polish commit fell out of HEAD.
- **a-withdrawn-finding-ends-the-read.** In its repair session the reader may answer `WITHDRAWN: <reason>` for a sealed
  finding it no longer holds after reading the rules (it reverses a promise a page states), when the read sealed only
  that one finding. The seal stays as written; the completion record carries the withdrawal and its reason, and no
  repair or flag follows. A withdrawal with no reason clears nothing. On 2026-12-02 (e798ca85703) a reader withdrew a
  sealed TEST GAP twice and the command asked it again each time.
- **a-withdrawal-names-each-finding-it-drops-and-the-rest-are-repaired.** When a read sealed two or more findings, a
  withdrawal drops only the findings that it names, one line each (`WITHDRAWN <path>: <reason>`); every other finding is
  repaired and published, and the answer gives the repair's sha. The completion record carries the repair and the
  withdrawn paths with their reasons; flags are checked only for the findings that were repaired. A bare
  `WITHDRAWN: <reason>` beside two or more findings, or a withdrawal of some findings with no published repair of the
  rest, completes nothing and asks the reader again. Every finding withdrawn by its path ends the read with no repair.
  On 2026-12-04 (the read of 169c559a2d7) a reader sealed six findings and answered `WITHDRAWN:` with a reason about
  one of them; the read ended with two FIX and three TEST GAP findings unrepaired and counted complete.
- **an-ordered-fix-passes-the-mod-off-and-none-does-not.** The read stops while his owner hold or a stop holds a mod
  of its files. An ordered fix passes the control-layer off of those mods (`pipe off <Mod>`), of `all` and of
  family:role: the order that the reading run's launch carries (`detached_helper.py launch --ordered-fix`, or, for the
  Conductor window's hand launch with no flag, its launch order, which never passes an off with his words: control
  page promise a-conductor-launch-is-its-own-order), read from that run's admitted spec in the control store, or the
  Conductor window's `fresh_reader.py read --ordered "<why>"`. An order whose spec and brief name no mod covers the
  mods of the files this read reads (`gate_order(own_fix=True)`; ./tweak never gets this).
  The same order passes the check before the reader's repair. Each pass writes one control act of kind `ordered_fix`
  that names who ordered it, why and the offs it passed. A run with no order is refused as before; his owner hold and a
  narrow off (an item, a unit, a role) still refuse; a launched run's own `--ordered` is refused with its path to pass.
  A refusal that an order would pass names the path (`control.ORDER_PATH`: `fresh_reader.py read --ordered "<why>"`).
  Found 2026-12-05: the read of the FlowWorks guard 8c74c497b50e that he ordered was refused "OFF by pipe". Item
  RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD.
- **a-run-order-is-kept-when-no-switch-stands.** `check_stops` returns the reading run's order also when no off stands
  to pass (`passed` empty, no act), so the router gets it, and the repair prompt then carries no `ORDERED FIX` line.
  Found 2026-12-25: run 1798222959 was launched `--ordered-fix` on SouthDrawsFront, which no `pipe off` held; the
  order was dropped and all three readers refused the read of d65b2dec3150 as `NOT ADVANCING`.
- **a-published-fix-is-read-off-the-advancing-list-and-offs-still-refuse.** A fresh read needs a commit on origin/main,
  so it starts no game work and changes no plan of a mod: the one-mod rule (`mod_pipeline.advancing`) does not stop it,
  with or without an order, and the repair prompt says so. The router's spec names the role `fresh_reader` for it. His
  owner hold, `pipe off <Mod>` (without an order) and `pipe off role:fresh_reader` still refuse, at `check_stops` or at
  the router. Found 2026-12-25: three runs could not have their published fixes read because the mod waits.
- **an-ordered-read-carries-its-order-into-the-repair-session.** When an order passed a stop before the reader's
  repair, the repair session's prompt carries that order on a line that starts `ORDERED FIX:`: who gave it, why, the
  stops it passed and the id of the `ordered_fix` act that recorded the pass. The line says that the stop does not apply
  to this repair, that the stop stays for all other work, and that his owner holds and every other stop still bind. This
  holds for the Conductor window's `--ordered` and for a launched run's order read from its admitted spec (the repair
  session's environment drops the run's unit, so the prompt is the carrier). A read that no order passed keeps the line
  "Respect owner holds and pipe stops"; a read with no order on a stopped mod is refused before any repair session
  starts. Found 2026-12-05: the read of 8c74c497b50e passed the stop on FlowWorks, then the Codex repair session read
  `pipe why FlowWorks` and answered "BLOCKED: ... The repair session has no recorded ordered-fix exception". The Tweak's
  review repair has no such session: its readers have no repo or tools, and `tweak.py` applies their repair patch
  itself after its own control read passed the order. Item RIMMANDRAKE_CARRY_ORDERED_FIX_INTO_FRESH_READER_REPAIR_SESSION.
- **the-stop-guard-reports-only-unread-fixes-made-here.** Stop names the beside command for this session’s published
  fixes that still owe a read, including executable tests in design folders. A built DLL and its stamp
  travel with the fix and the reader sees the source. A flag, a Tweak receipt or an existing sealed read clears the debt.
  The Stop handler works while the producer is alive. The existing role briefs call the reader before finishing.
  Bundle finish has no filing or launch step.
- **every-codex-call-carries-a-name-in-words-for-the-fleet-page.** Each Codex call of the read sets
  `AUGUR_JOB_NAME` to what it reads: `Fresh read: <files> for fix <sha7>`, `Fresh reader: prepared session (brief
  only)`, `Fresh read repair: <files> for fix <sha7>`, or `Tweak review: <files>`. Augur's FLEET_NOW draws that name,
  never the session id. The owner saw the bare id `01a239dc-…` there on 2026-12-02.
- **a-failed-codex-call-names-its-cause.** A Codex call that fails or returns no reader result reads COULD NOT
  LOOK with the error messages of its JSON events (a usage limit, a refusal) beside its stderr, never an empty cause.

- **the-read-goes-to-the-other-reader-with-no-wait.** The router is asked for Codex first. When its route is closed (spent,
  an owner hold, a pipe stop) or its call cannot look (a usage limit, a refusal, no result), the read goes to Gemini at
  once: no wait for the Codex reset. Gemini is asked only when Codex cannot read, and Claude only when Codex and Gemini both
  cannot (the order of asking is `fresh_reader.PROVIDERS`: Codex, Gemini, Claude). When none of the three can look the read
  is COULD NOT LOOK and names the three causes (`none of the three readers could look -- Codex: <why>; Gemini: <why>;
  Claude: <why>`); nothing is sealed. With `router.binds` off, the unbound routes are Codex, then Gemini, then Claude. A
  route of another provider than the one asked, or that names the maker's session, authorizes no read. Found 2026-12-09:
  Codex was spent from about 1:20 PM to 11:36 PM PST and two fixes waited. Item
  RIMMANDRAKE_EXTEND_FRESH_READER_TO_GEMINI_EQUAL_TO_CODEX; `src/RimMandrake/Utils/selftest_fresh_reader_gemini_route.py`
  checks each Codex and Gemini case, and `src/RimMandrake/Utils/selftest_fresh_reader_claude_route.py` each Claude case.
- **when-codex-and-gemini-cannot-look-claude-reads.** Found 2026-12-11 to 2026-12-13 (fixes 21bdf434f3, a6e5eb6f09,
  3cae3ca28e, e2070c0d21, 1ff5e531bf, c5c5e43071): Codex over its leave line, Gemini with its four slots full or
  Archmagi over its load line, and every read ended COULD NOT LOOK with the fix unread. Then the third reader, Claude
  (`fresh_read_claude.py`, one whole call of the Claude Code CLI, `claude -p`, never an HTTP API), is asked with the same
  packet and the same verdict contract as the other two, and its sealed verdict clears the debt as theirs does. Claude is
  never asked while Codex or Gemini can read. Item RIMMANDRAKE_ADD_CLAUDE_AS_THE_THIRD_FRESH_READER_SO_A.
- **the-claude-reader-keeps-the-read-blind.** The read is one tool-free call (`--tools ""`) with the packet on stdin, in an
  empty room under the fresh-read store, a new session id, no resume, no project or user settings, no MCP server, no memory
  and no git instructions, and the environment of `judge_beside.clean_env` (no builder or maker session variable). The
  prompt is the reader brief and the packet and nothing of the maker's session, history or reasoning; the reader sees the
  files, the page and the tests, never the diff. A session id equal to the maker's is refused as for the other readers.
  Design choice (a question the page left open): Claude reads with no tools at all, as the Codex reader does, so the
  blindness rests on the call's contents and not on a one-file rule in a prompt as it does for agy.
- **the-claude-reader-runs-on-the-machine-the-router-names.** The router is asked for provider `claude` with the Claude
  reader's model kept (`keep_model`, a blind read-only fresh reader that needs only offline work). It may name SteveDesktop
  or Archmagi; a machine over its load line, a hold of the owner, a pipe stop
  and the account plan bind as for every route, and the account is the host's live plan account that the router names
  (`route["account"]`): no account, key or login is named in code, and the call runs with the machine's own login.
  When the routed machine is another machine than the caller's, the read is carried there by `judge_remote.run` (the empty
  room and the packet on stdin go over ssh, the transcript comes back to this machine so the repair resumes it here). The
  model is the role `fresh-reader-claude` of the control store (`./pipe model fresh-reader-claude`): Sonnet class by seed.
- **the-claude-repair-resumes-the-claude-session.** A record sealed with `reader.provider` Claude is repaired by
  `fresh_read_claude.repair_with_claude`: it copies the sealed transcript into the caller's clone project folder
  (`detached_helper.carry_session`), resumes that session (`claude -p --resume`, which keeps the session id) with tools in
  the caller's clone, with the maker marker `CLAUDE_SESSION_ID` set to the reader's session so `./publish` stamps the
  repair as the reader's, and gives the answer to `finish_repair` like the other two. A session with no transcript here is
  COULD NOT LOOK and the finding stays sealed.
- **a-sealed-record-names-the-provider-and-model-that-read.** The sealed decision carries `reader: {provider, model}`.
  A decision sealed by Gemini or Claude clears the debt as one sealed by Codex does; a record with no reader name is Codex's.
- **the-repair-goes-back-to-the-reader-that-sealed.** The repair resumes the sealed session of the provider that read
  (`fresh_reader.repair_for`); the prompt, the maker-stamp check, the flag checks and the FLAGGED rule are the same code
  for both providers (`repair_prompt`, `finish_repair`). The Gemini conversation id is a maker session (`review_identity`
  reads `ANTIGRAVITY_CONVERSATION_ID`).
- **the-gemini-reader-runs-where-agy-is.** agy runs here when it is installed here. Otherwise the read goes over ssh to the
  host that holds it (`RM_FRESH_READER_AGY_HOST`, else the Archmagi target of `live_line.HOSTS`) with the packet on stdin;
  no agy and no host is COULD NOT LOOK with that cause, and so is an agy or ssh call that hangs past its guard, cannot start,
  or answers a status other than SUCCESS (the cause is named, whatever the shape of agy's error). The Gemini repair
  with agy local edits and publishes in the caller's clone, as the Codex repair does. On a host with no agy it runs agy
  over ssh in a throwaway checkout of the sealed sha on the agy host (`RM_FRESH_READER_AGY_CLONE`, else the clone of the
  Gemini door's script), resuming the sealed conversation; the patch returns, the caller applies it and `./publish`
  lands it with `ANTIGRAVITY_CONVERSATION_ID` set to the reader's conversation, so the commit carries the reader's maker
  stamp. A patch that does not apply, a landing that is refused, or an agy that exits non-zero is COULD NOT LOOK and
  the finding stays sealed. Only the contract lines of the reader's answer count (a full sha, `WITHDRAWN <path>:` lines):
  agy's reply holds the narration between its tool calls too. The model is `FRESH_READER_GEMINI_MODEL`, else the
  Gemini lane's default.
- **the-gemini-reader-runs-on-the-machine-the-router-names.** agy is on Archmagi and, from 2026-12-23, on Guardian (the
  user: "If Gemini isn't installed on Guardian, it should be made to be."). A bound route that names the other one of the
  two sends the read there over ssh, though agy is here too, and the sealed record's `reader` then holds `machine`; the
  repair resumes the conversation on that machine and the caller lands its patch. A route on this machine, on the Work
  Desktop or with no machine (the router off: every read on Guardian) runs here. The room on Guardian is under
  `/home/mandrake/rmbig/scratch`, on its fast disk, never in its `/tmp` (the hard disk).
- **the-gemini-repair-resumes-in-the-read-room.** A resumed agy conversation runs its commands in the directory where
  it began (measured on Archmagi 2026-12-19). So the Gemini read's room is named by the sealed packet's digest
  (`room_path`: `/tmp/rm-gemini-room-<digest>` on the agy host, the same name under the fresh-read store with agy local),
  starts empty and goes when the read ends. The repair makes that room again for the length of the call; over ssh it
  checks the sealed sha out at `<room>/r` and the repair prompt names that checkout. A record with no packet digest gets a
  new room, as before. `src/RimMandrake/Utils/selftest_fresh_reader_gemini_route.py` (GeminiRepairResumesWhereTheReadRan)
  runs the real ssh scripts against an agy that behaves as measured. Item RIMMANDRAKE_FIX_GEMINI_REPAIR_RESUME_LOST_ITS_ROOM.
- **the-gemini-read-and-the-repair-begin-with-a-title.** Gemini's own list shows a conversation by the first line of its
  first prompt (read from `conversation_summaries.db` on Archmagi, 2026-12-22). So the Gemini read begins with the line
  `Code check, reading: <file> and N more`, and the repair prompt of every provider begins with `Code check, repairs:
  <file> and N more` (`READ_TITLE`, `REPAIR_TITLE`, `job_title.titled`). The instructions after that line are
  unchanged. A prompt too long for one argument keeps the title on the short argument that names its file. The owner,
  2026-12-22: "What is the "Your judgment is sealed." job in Gemini?"
- **every-sealed-caller-gets-the-gemini-route.** `fresh_read_beside.py` itself exposes the sealed providers (`SEALED_PROVIDERS = ("codex", "gemini", "claude")`) through `read_with_gemini`, `repair_with_gemini`, `read_with_claude`, `repair_with_claude`, `read_sealed` and `repair_sealed`, so every caller gets each provider for both the sealed read and the sealed repair. `tweak.py` keeps its own Claude reader (role `tweak-reader`) and sends only Codex and Gemini through `read_sealed`. `fresh_reader.py` routes both reads and repairs through `read_sealed` and `repair_sealed`; `tweak.py` routes both Codex and Gemini snapshot rereads through `read_sealed` and seals the provider on its receipt; `fast_add.py` accepts a Gemini-sealed read (PASS or repaired FIX) to clear the fresh-reader requirement. Item RIMMANDRAKE_EXTEND_FRESH_READER_TO_GEMINI_EQUAL_TO_CODEX (owner's widening order of 2026-12-09).

## LIFE CYCLES

- Prepare a tool-free session from the reader brief and rules. Reuse it only while its transcript hash matches.
- Publish the fix → build the blind packet → judge beside the parent → seal the verdict → repair in the same reader session if needed → record completion.
- The existing reader tickets retain their old effect checks and briefs.

## OFFLINE SIMULATION

Yes. Use the real entry point and record store with a fixture git repository and a fake provider. This controls the work snapshot, the reader response and interrupted calls without loading a game.

## Provider

Claude, Codex and Gemini fixers are read by the same three readers, equal in what they promise: a prepared Codex reader, a
Gemini (`agy`) reader and a Claude (`claude -p`) reader asked last. A Codex CLI without headless fork support uses one fresh tool-free call with the same rules and
packet. The Gemini reader makes one blind turn in an empty room that holds only `packet.json` (agy takes no prompt on
stdin and no argument of a megabyte); agy has no switch that turns its tools off, so the blindness of that turn rests
on the empty room, the one-file rule in the prompt, and a packet that carries nothing of the fixer. agy's `--conversation`
resumes the sealed conversation for the repair, as `codex exec resume` does.

## LIMITS

Reader and repair calls use the existing judge and publish hang guards in `time_budget.py`.
