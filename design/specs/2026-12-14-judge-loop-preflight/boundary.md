# A judge loop checks the loaded build and its prompt size before it starts, and repairs a malformed verdict

Code: `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/selftest_judge_loop_preflight.py`, `src/RimMandrake/Utils/boundary_pages.d/2026-12-14-judge-loop-preflight.boundary.md.json`, `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_judge_loop_preflight.py.json`, `design/specs/2026-12-14-judge-loop-preflight/boundary.md`.
Tests: `src/RimMandrake/rimflow/selftest_judge_loop_preflight.py`.
Command: `python3 src/RimMandrake/rimflow/selftest_judge_loop_preflight.py`.

Design Version 0.1.0. Item `RIMMANDRAKE_CHECK_THE_LOADED_BUILD_AND_THE_PROMPT_SIZE_BEFORE`. Evidence:
`design/RimMandrake/waste_scan_2026-12-14.md` §4 (judge loops): in the week to 2026-12-14, 18 of 46 loops that ended
`real_stop` (45.1 million weighted tokens) ended on a fault of the pipeline, never of the mod. 7 loops (12.3 million) ended on a
loaded DLL that was not the committed build, 4 (3.6 million) on a prompt over the size guard, 1 (6.6 million) on a malformed verdict
after the re-ask. All three faults are known before the judge starts, or are repaired by one more call.

## PROMISES

- **a-deployed-file-that-is-not-the-judged-build-is-a-wrong-build**: `judge_beside.deployed_commit` and the loaded-build reading
  (`build_refusal`) raise `WrongBuild`, a `Refused`, for a deployed file that differs from the judged commit's, a deployed file that
  changed at or after the game start, a loaded DLL that is not in the committed file, a DLL not loaded, and a DLL loaded from outside
  the mod. A wrong game or a wrong mod list stays the plain `Refused`, which no deploy and reload of this mod cures.
- **a-wrong-build-is-deployed-and-reloaded-once-before-the-loop-goes-on**: a live look reads the build through
  `read_build_or_reload`. A `WrongBuild` is answered by one deploy and reload of the game (`reload_deployed_build`), then the build is
  read again and the loop goes on. One reload is the allowance of the whole loop: a later look that meets a wrong build again, and a
  reload that did not cure it, go up as the `WrongBuild`. A build that is already the judged one reloads nothing. A look given no
  `--restage` command refuses as before, because a reload ends the scene that the builder staged and only the builder's own command
  stages it again.
- **the-reload-deploys-the-judged-payload-and-stages-the-scene-again**: `reload_deployed_build` deploys the clone's tree only when
  the clone's payload of the mod equals the judged commit's (else `Refused`, nothing deployed), restarts the game through
  `maturation.deploy_repair` (a deploy when the copy drifted, a restart alone when it is current), and runs the `--restage` command.
  A hold on the game is a `RouteWait`; a deploy, a reload or a staging that did not finish is `CouldNotLook`.
- **a-prompt-over-the-size-guard-is-cut-by-reference-and-the-judge-starts**: when a look's packet or prompt is over
  `PACKET_MAX_CHARS`, `cut_by_reference` moves whole fields to files of the judge's room and leaves a short reference and a note in the
  packet: the evidence of the look first (each state read's data, the repaired check's readings), then the checks' context
  (`eye_checks`, `round_checks`), the largest field first. The caller's own evidence is not changed. The judge then starts.
- **the-cut-never-takes-the-bar-or-the-claim**: the bars, the scope, the criterion hashes, the commit and the role file are never
  cut. A packet whose bars alone are over the guard still ends `CouldNotLook`, and a packet under the guard is unchanged and writes no
  file.
- **the-prompt-is-measured-with-its-instructions-before-a-judge-starts**: `fit_prompt` measures the rendered prompt (instructions,
  packet, re-ask text, lane-2 rows), folds the file list, then cuts by reference, and raises `CouldNotLook` only when the prompt is
  over the guard with nothing left to cut.
- **a-malformed-verdict-is-asked-for-again-once-from-the-same-judge-context**: the one re-ask of a malformed verdict resumes the
  judge's own Claude session with the form's faults named and does not send the packet a second time (`reask_or_same`). A first call,
  a routed Codex or Gemini judge (its session cannot be resumed) and a judge on another machine go on as before.
- **a-second-malformed-verdict-is-a-harness-fault-that-spends-no-trial**: a verdict still malformed after the re-ask (and after a room
  repair) raises `HarnessFault`, a `Refused`. The judge loop ends with cause `wait` and `harness_fault: malformed_verdict` in its record;
  a `wait` spends no trial of the mod and a fresh look follows (`maturation_dispatch.look_retriable`). A first malformed verdict that
  the re-ask repairs is an ordinary verdict.

## DOES NOT SURVIVE

- A reload without a restage command. A reload ends the staged scene, and the program has no stager of its own.

## What is not promised

- The production reload (`reload_deployed_build` with the real `maturation.deploy_repair` and a real game) and the resume of a real
  Claude session for the re-ask are not run in any test of this page: no game and no model are started. Each is read live at its first use.
