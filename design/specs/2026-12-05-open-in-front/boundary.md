# BOUNDARY: a picture, page or folder opened for the owner comes to the front, Design Version 0.1.0

Code: `src/RimMandrake/Utils/open_front.py` (all of it); `src/RimMandrake/Utils/show.sh` (its opener call);
`src/RimMandrake/rimflow/messenger.py` (`open_target`, `_opener`); `src/RimMandrake/Utils/pages_open.py` (`front_plan`,
`launch_front`, and the launcher choice in `main`); `src/RimMandrake/Utils/art/review_queue.py` (`open_url`).
Item: `RIMMANDRAKE_MAKE_EVERY_OPENER_OF_A_PICTURE_OR_PAGE_FOR`, written 2026-12-05. The owner, that day: "Oddu art
approved, but please from now on when showing art to look at, do not force it to the background. That is only for the
Rimworld game itself during auto-testing."
Each promise has a test of its name in `src/RimMandrake/Utils/selftest_open_front.py`. The live behaviour is measured
by `open_front.py --no-raise` against `open_front.py` (section LIVE).

## The cause (read 2026-12-05)

- The Conductor opened the Oddu pictures with `powershell.exe Start-Process '<png>'` from WSL (11:44 AM PST).
- No game guard was alive then: the two guards of that morning (`launch_behind.py`, logs
  `guard_20261205T100358_*` and `guard_20261205T101040_*`) wrote their last line at 10:51 AM PST, and the next guard
  started at 12:11 PM PST. A guard also acts only on windows of RimWorld and Steam.
- A process that WSL starts is not the foreground process and had no recent input, so Windows' foreground lock leaves
  the new viewer window behind the window that he is in. MEASURED: `--no-raise` on SteveDesktop (two Explorer windows,
  both NOT IN FRONT) and on Archmagi (a Photos window of a probe picture, NOT IN FRONT, Typora stayed in front).

## ACCEPTS (the only inputs this is built for)

- **a-target.** A WSL path, a Windows path (`D:\...`), or a web address (`http://` or `https://`, no space or quote),
  on a WSL machine whose user is logged on at the console, with `powershell.exe` reachable.
- **an-opener.** `default` (the Windows default viewer of the file), `chrome` (`chrome.exe --new-window`), `typora`
  (`C:\Program Files\Typora\Typora.exe`), `explorer` (a folder, or a file selected in its folder). With none named,
  `.md` opens in Typora, `.html`/`.htm` and a web address in Chrome, a folder in Explorer, another file in its default
  viewer.

## DOES NOT SURVIVE (not promised)

- **a-viewer-that-shows-no-window-in-thirty-seconds.** The answer is COULD NOT LOOK, and no window is raised.
- **a-reused-window-with-the-same-title.** A viewer that shows the same file again in a window whose title already held
  its name is found only after the wait (30 s), then raised.
- **a-viewer-whose-title-lacks-the-file-name.** For the default viewer, the first new window of any process is taken
  after 3 s with no title match. An unrelated window that opens in those seconds can be raised instead.
- **a-windows-that-refuses-every-route.** When the plain call, the Alt tap and the thread attach all fail, the window
  stays behind and the answer says NOT IN FRONT.
- **a-keystroke-in-the-alt-tap.** The Alt tap is a synthetic key press. A key that he types in the same milliseconds
  can combine with it.
- **the-minimised-logon-start.** `pages_open.py` without `--show` (the logon shortcut) still starts Chrome minimised, so
  a logon never takes the focus from a game. That start is not a showing for him.
- **an-agent-that-starts-a-viewer-by-hand.** A Bash line of an agent that runs `Start-Process` itself is not code;
  the selftest reads only `src/RimMandrake`. The live-review skill names this opener.

## PROMISES (each one is owed a test of the same name)

- **open-front-raises-the-window.** One PowerShell process records every top-level window, starts the target, finds its
  window, and brings it to the front: the plain call, then an Alt tap, then a thread attach. A minimised window is
  restored first. `--no-raise` starts and measures only. The answer reads the foreground after the raise.
- **open-front-picks-the-opener.** The opener of each kind of target is as ACCEPTS says. Chrome always opens a new
  window for a page that is not open yet, never Edge. A bad web address, a missing path, or a folder for an opener other than Explorer is refused, and
  nothing starts.
- **open-front-shows-an-open-page-in-its-own-window.** A local page that a Chrome window shows already comes to the front in that
  window; no second copy opens. The window loads the page again when a file in the page's folder changed since the window last loaded
  it, unless typed text could be lost by it: then the line says that it was not loaded again. When the windows cannot be read, or
  the window went away, a new window opens. Each showing is on record for `review_pages.py`.
- **open-front-four-answers.** Exit 0 opened, wholly on a screen and in front; 1 opened and measured NOT IN FRONT or
  NOT WHOLLY ON THE SCREEN; 2 COULD NOT OPEN (no such path, no Windows path, the start failed); 3 COULD NOT LOOK (no
  window of it seen, the window not measured, or no answer from PowerShell). The line names the case and the window.
- **open-front-keeps-the-window-on-the-screen.** The window and the work area of its screen are read in real pixels.
  A window that is partly outside that work area, or under half of its height, is moved to the right half of the work
  area (the whole work area when a half is narrower than 1280 pixels) and measured again; the line says from where to
  where. IN FRONT is never said of a window that was not measured wholly inside the work area, except a maximized one.
  `--no-raise` moves nothing.
- **open-front-leaves-a-well-placed-window.** A window wholly inside the work area and at least half its height, and a
  maximized window, is not moved or resized.
- **open-front-keeps-unparsed-diagnostics.** When PowerShell exits without an answer on stdout, the verdict names
  its exit code and keeps the complete diagnostic text from stdout and stderr. Leading and trailing whitespace may
  be removed. An answer on stdout can be read when PowerShell also prints to stderr.
- **open-front-text-stays-data.** A path reaches PowerShell only inside a single-quoted string, with each quote
  doubled, in one `-EncodedCommand`. No shell parses it.
- **open-front-never-opens-under-test.** In a test process (`test_process.under_test`), the real PowerShell is never
  started: the call is recorded in the file that `OPEN_FRONT_FAKE` names, or refused (COULD NOT LOOK, the line names the
  test process).
- **every-opener-goes-through-open-front.** `show.sh`, `messenger.py open`, `pages_open.py --show` and
  `art/review_queue.py` open through `open_front`. No other file under `src/RimMandrake` starts a viewer by hand, except
  the game's own starts (`launch_behind.py`, `game_instance.py`, `fake_two_games.py`) and the minimised logon start of
  `pages_open.py`. The live-review skill names `open_front.py`.

## LIVE (measured by hand, not by the selftest)

- SteveDesktop, 2026-12-05: `--no-raise` on two new Explorer windows: NOT IN FRONT both times. With the raise: IN FRONT
  by the Alt tap (the plain call was refused), and a separate read of the foreground after the run found the raised
  window still in front. `show.sh` and `messenger.py open` on a folder: IN FRONT.
- Archmagi, 2026-12-05: `--no-raise` on a probe picture: its Photos window (title `probe_red.png`) was found and was
  NOT IN FRONT. The raise on Archmagi was not run, because it would take the focus from him without a reason to look.
