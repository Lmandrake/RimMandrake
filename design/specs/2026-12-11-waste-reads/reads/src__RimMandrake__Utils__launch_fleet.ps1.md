# Whole waste read: launch_fleet.ps1

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 95.
Read all 328 lines (17,104 bytes) at origin/main `e1d2407bc3feb68974070b0031b56afd6d80b4b0` on
2026-12-16 at about 08:15 PST, by detached waste worker w4 on the Work Desktop (macOS).
Source SHA256 read: `bc009ee6159e8d219d90f8da7efc2d9ddc43fbce87bd745c8014ab35fa7bfcad`.
SHA256 after the fix: `497f0f2330b855b17e7646b22aa5ca9c26b892d162c50aafaf0484681d323208` (325 lines).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:805`, 2026-12-02,
before the rule date. The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:351` (2026-12-04) remains debt;
this historical waste read neither clears the flag nor declares the component CLEAN. No reads/ report covered the file.

## Callers

- The queue's static timer chain runs `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py`
  -> ... -> `selftest_conductor_identity.py`, which only reads this file's text (one string check); no timer runs
  the script itself.
- Real runs: the Desktop shortcut and its Startup copy (`install_fleet_shortcut.py`, `wslmove/move_wsl_to_e.ps1`),
  `claude-account use` through `~/.claude-accounts/machine.json`'s relaunch line with `-Fresh`, and
  `seat_restart.py`'s fallback with `-Seats <SEAT>`. All are launch paths on Archmagi, at human or switch pace.
- Readers of the text: `selftest_launch_fleet_tiles.py` and `selftest_conductor_identity.py`.

## Findings

- **Dead code: two P/Invokes declared and never called, fixed.** `GetForegroundWindow` and `keybd_event` were
  declared in the `Fleet` class and called nowhere in the file (count: 0 calls each; 11 of 13 externs were called).
  Each was compiled by `Add-Type` on every launch. Both declarations are removed.
- **Dead code: unread work-area width and height, fixed.** `$W` and `$H` were assigned from the work area and read
  0 times since every `$place` rect became literal (only `$X` and `$Y` are read, 9 times). The line is removed.
- **Rot: the documented `-Gap` parameter does nothing, listed.** `-Gap` is declared and documented
  ("pixels between tiles") here and in `install_fleet_shortcut.py:43`, and read 0 times: the literal rects ignore it.
  Removing it changes the script's documented interface and a caller's prose, so it is listed, not fixed.
- **Wasteful: closed-window wait re-enumerates every title, polish.** The 200 ms wait after the sweep calls
  `Find-Fleet` for all 7 titles each turn (7 `EnumWindows` passes per turn, at most 50 turns). It runs only when a
  window was closed, at launch pace; not significant.

The two fixed findings are dead code on a launch path; the selftest's new check `every Fleet P/Invoke is called`
and `every top-level variable is read` failed on the old source (`unused: ['GetForegroundWindow', 'keybd_event']`,
`unread: ['W']`) and pass on the new one. A planted unread variable is seen by the check.

## Tests

`python3 src/RimMandrake/Utils/selftest_launch_fleet_tiles.py`: ALL PASS before the change; with the new checks,
2 failed on the old source and ALL PASS on the new.
`python3 src/RimMandrake/rimflow/selftest_conductor_identity.py`: stops on the Mac with
`role_launch.UnknownModel` (ANTHROPIC_DEFAULT_FABLE_MODEL unset), the same on unchanged origin/main: pre-existing,
unrelated to this file. Its one check of this file (`BENCH     = 'CONDUCTOR'`) still matches the text.

## NOT READ

The script was not run: this Mac has no PowerShell, Windows Terminal, user32 or UI Automation. That the reduced
`Add-Type` block still compiles and that a launch still places every tile: COULD NOT LOOK (untested); the removed
lines have no other reference in the file. Launch time and the `Add-Type` compile cost saved: COULD NOT LOOK.
No daily saving is claimed.
