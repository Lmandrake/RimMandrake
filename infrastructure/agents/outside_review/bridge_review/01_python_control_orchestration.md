<!-- Source: Work Desktop read-only audit, 2026-12-01 01:45 AM PST, subagent b7507176-5a26-4160-9a2b-4f909c9d0418 (parent 347e25ee-32c3-4c4c-bf8c-10491d828bf8) -->

# Bridge Python Control/Orchestration Bug Audit (12 Files)

Every finding below was verified directly against the source files and their callers/dependencies.

---

## 1. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/preflight_bridge.py`

### 1a. `c_bridge_lease` returns false-GREEN when `pipe_hold` is active or `control.db` is unreadable while held [SIGNIFICANT]
- **Lines:** 208-219 (`c_bridge_lease`), interacting with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/game_lock.py:275-282`
- **Code / Root cause:**
  ```python
  if r['state'] == 'UNKNOWN':
      return UNM(r['line'])
  holder = (r.get('seat') or '') if (r.get('alive') or r.get('owner_hold')) else ''
  seat = bridge_holder.identity(ctx['seat'].upper())
  if holder and (r.get('mine') or holder.upper().startswith(seat)):
      return PASS('held by this seat: ' + r['line'])
  if holder:
      return FAIL(...)
  if r.get('pipe_hold'):
      return FAIL(...)
  if r['code'] != game_lock.EX_FREE:
      return UNM(r['line'])
  ```
  When a game is held (`state='HELD'`) AND either `./pipe off game:<g>` is active (`r['pipe_hold']` set, `code=EX_HIS`) OR `control.db` is unreadable (`r['cause']` set, `code=EX_BLIND`), `game_lock.query()` keeps `r['state'] == 'HELD'` (not `'UNKNOWN'`). Line 212 returns `PASS` before lines 216-219 ever inspect `r.get('pipe_hold')` or `r['code']`.
- **Concrete failure scenario:** A seat holds `ArchBig`, then the owner runs `./pipe off game:ArchBig` (or `control.db` is locked/corrupt). Running `preflight_bridge.py` returns `PASS` for `O02` instead of `FAIL`/`UNMEASURED`.

### 1b. `c_bridge_lease` `holder.upper().startswith(seat)` gives false-GREEN on empty `RIMFLOW_SEAT=""` (including `OWNER` hold) and on concurrent `BENCH` runs [SIGNIFICANT]
- **Lines:** 211-213, 834
- **Code / Root cause:**
  ```python
  ap.add_argument('--seat', default=os.environ.get('RIMFLOW_SEAT', 'FOUNDRY'))
  ...
  seat = bridge_holder.identity(ctx['seat'].upper())
  if holder and (r.get('mine') or holder.upper().startswith(seat)):
      return PASS('held by this seat: ' + r['line'])
  ```
  1. If `RIMFLOW_SEAT=""` is exported (empty string), `default` is `""`, `seat == ""`, and `holder.upper().startswith("")` is `True` for **every** holder — including `OWNER` (`owner_hold=True`).
  2. Every detached run uses seat `BENCH`. If Run A holds `ArchBig` as `BENCH`, Run B (`r.get('mine') == False`, `RIMFLOW_SEAT=BENCH`) matches `holder.upper().startswith("BENCH")` and returns `PASS` ("held by this seat") for another process tree's live lock.
- **Concrete failure scenario:** Detached helper B runs preflight while detached helper A holds `ArchBig` (both `BENCH`), or any shell with `RIMFLOW_SEAT=""` runs preflight while `OWNER` holds `ArchBig`; `O02` reports `PASS`.

### 1c. `intended()` silently discards `missing` and `refusals` from `modset_builder.resolve_tier()` [SIGNIFICANT]
- **Lines:** 148-151 (calling `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modset_builder.py:1213-1237`)
- **Code / Root cause:**
  ```python
  if ctx.get('modset'):
      import modset_builder as mb
      ids, missing, refusals = mb.resolve_tier(ctx['modset'], mb.scan())
      return [x.lower() for x in ids], 'modset_builder tier %s' % ctx['modset']
  ```
  `resolve_tier()` omits uninstalled dependencies from `ids` (putting them in `missing`) and puts forbidden/retired-donor or missing-DLC guard violations in `refusals`. `intended()` discards both, so `c_list_sane` never sees omitted deps or tier-guard refusals.
- **Concrete failure scenario:** A `--modset <tier>` run whose closure pulls a retired donor or lacks an installed dependency/DLC passes `O04`/`O05` and exits `0` (`GREEN`).

### 1d. `c_def_lint` turns `effective_def_lint` `UNMEASURED` checks into `PASS` [SIGNIFICANT]
- **Lines:** 531-542 (reading output from `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/effective_def_lint.py:494, 598`)
- **Code / Root cause:**
  ```python
  failed = [n for n, c in rep['checks'].items() if c['status'] == 'FAIL']
  unsup = [n for n, c in rep['checks'].items() if c['status'] == 'UNSUPPORTED']
  ...
  if crash: return FAIL(...)
  if failed: return FAIL(...)
  return PASS('clean | ' + summary)
  ```
  `effective_def_lint.py` explicitly emits `status='UNMEASURED'` on `costlist` (sanity failure) and `member_mayrequire` (`Biomes.compose.json` unreadable). `c_def_lint` never checks for `'UNMEASURED'` and returns `PASS ('clean | ...')`.
- **Concrete failure scenario:** `effective_def_lint` fails its `costlist` sanity check or cannot read `Biomes.compose.json`, writes `status: "UNMEASURED"`, and `preflight_bridge.py` reports `O14 PASS clean`.

### 1e. `c_def_lint` silently lints live `ModsConfig.xml` instead of requested `--tier` under `--only O14` [SIGNIFICANT]
- **Lines:** 498-505
- **Code / Root cause:**
  ```python
  want_src = ctx.get('want_src', '')
  if want_src.startswith('snapshot'): ...
  elif want_src.startswith('manifest.'): ...
  else:
      mc = gp.MODS_CONFIG
  ```
  Only `O04` (`c_modsconfig`) populates `ctx['want_src']`. Running `--tier full --only O14` leaves `want_src == ''`, silently falling back to whatever minimal/other list is currently in `ModsConfig.xml`.
- **Concrete failure scenario:** `preflight_bridge.py --tier full --only O14` while `ModsConfig.xml` holds a 19-mod minimal list lints the 19-mod list and prints `PASS clean`.

### 1f. Concurrent preflight runs race on fixed scratch filenames (`effective_def_lint_last.json` and `emit_req.json`) [SIGNIFICANT]
- **Lines:** 508, 518, 528 (`c_def_lint`); 747-755 (`deployed_trees`)
- **Code / Root cause:**
  ```python
  out_json = os.path.join(SCRATCH, 'effective_def_lint_last.json')
  ...
  os.remove(out_json)
  ...
  req = os.path.join(SCRATCH, 'emit_req.json')
  json.dump(..., open(req, 'w'))
  ```
  Both ArchBig and ArchSmall share `SCRATCH`. Process B deletes/overwrites Process A's `effective_def_lint_last.json` (which runs 1–5 min under `--deep`) or overwrites `emit_req.json` before `python.exe --emit-trees` reads it, causing A to read B's lint report (false PASS/FAIL) or get `None` for its mod dirs (falsely reporting every mod `not deployed`).
- **Concrete failure scenario:** Two parallel runs (ArchBig + ArchSmall) invoke `preflight_bridge.py` simultaneously.

### 1g. `--live` check ordering reads `Player.log` and calls bridge BEFORE `O01`/`L01` verify game/log identity [LOW/NO-IMPACT]
- **Lines:** 696-720, 851-855
- **Code / Root cause:** `run_checks` sorts by `(cost_s, cid)`. In `--live` mode, `L05` (0.3s), `L02` (0.5s), `L03` (1.0s), `L04` (1.0s) execute before `O01` (`game_down`, 2.0s) and `L01` (`live_identity`, 3.0s).
- **Concrete failure scenario:** If `Player.log` is from a previous run with a core reset or stale companion (or no game is running), fail-fast aborts at `L05`/`L02` with a misleading previous-run error before `O01`/`L01` runs. Cannot cause false-GREEN (since `O01`/`L01` still run if earlier checks pass).

### 1h. Explicit `--json` write failure is silently swallowed [LOW/NO-IMPACT]
- **Lines:** 871-876
- **Code / Root cause:** `except OSError: pass` silently swallows failures writing `a.json` (and writes `LAST_REPORT` non-atomically).
- **Concrete failure scenario:** Caller passes `--json /bad/dir/out.json`; preflight exits `0` without writing the file or printing any error.

---

## 2. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_lineup.py`

### 2a. Always exits `0` even when every pawn spawn fails [SIGNIFICANT]
- **Lines:** 84-121
- **Code / Root cause:**
  ```python
  if r.get("success"):
      ok += 1
  else:
      fail += 1
  ...
  return 0
  ```
  `fail` is counted and printed (`placed ok=0 fail=N`), but `main()` unconditionally returns `0`.
- **Concrete failure scenario:** Every `execute_debug_action` fails (wrong map state, bridge error, bad action path); script prints `placed ok=0 fail=68` and exits `0`.

### 2b. `--apply --dry-run` still moves camera and takes a live screenshot; `--per-row 0` crashes; god mode never restored [LOW/NO-IMPACT]
- **Lines:** 49, 82-83, 87-88, 106-118
- **Code / Root cause:** Line 82 checks `if a.apply and not a.dry_run:` (comment notes p1.F22), but line 106 checks only `if a.apply:`. Passing `--apply --dry-run` skips spawning, then calls `rimworld/frame_cell_rect` and `rimworld/take_screenshot` anyway. Also: `set_god_mode(True)` at line 83 is never restored in `finally`; `--per-row 0` raises `ZeroDivisionError`; `--skip-humanlike` (L68-71) silently keeps all humanlikes if neither `"Alpaca"` nor `"Alphabeaver"` is present; `kinds()` (L40) raises `AttributeError` if bridge returns `None`.
- **Concrete failure scenario:** Invoking with both `--apply --dry-run` triggers live camera/screenshot side effects. Low impact because conflicting flags are rare and the script is an interactive visual utility.

---

## 3. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/bridge_latency.py`

### 3a. `AttributeError`/`TypeError` crash when bridge replies contain explicit JSON `null` fields [SIGNIFICANT]
- **Lines:** 121 (`find_designator`), 194-201 (`run`)
- **Code / Root cause:**
  ```python
  "paused": (status or {}).get("state", {}).get("paused"),
  "bridgeVersion": (status or {}).get("version", {}).get("bridgeVersion"),
  ...
  for d in listing.get("designators", []):
  ```
  In Python, `{"state": None}.get("state", {})` returns `None` (default applies only when key is absent). C# JSON serializers routinely emit `"state": null` on partial/failed responses (compare `load_session.py:213-224`), immediately crashing with `AttributeError: 'NoneType' object has no attribute 'get'` (or `TypeError: 'NoneType' object is not iterable` for `"designators": null`).
- **Concrete failure scenario:** Running `bridge_latency.py` during early boot or when `get_bridge_status` returns `{"success": false, "state": null}` crashes with an unhandled traceback.

### 3b. JSON report falsely records `"terrainBenchCell": "jawa/set_terrain not registered"` on every default (`--real` off) run and when original terrain is unreadable [SIGNIFICANT]
- **Lines:** 285-315
- **Code / Root cause:**
  ```python
  original = None
  if "jawa/set_terrain" in tool_names and do_real:
      original = ...
      results["context"]["terrainBenchCell"] = {"x": cx, "z": cz, "original": original}
      if not original: ...
  if original:
      ...
  else:
      results["context"]["terrainBenchCell"] = "jawa/set_terrain not registered"
  ```
  Whenever `do_real` is `False` (the default safe mode) OR `original` is `None` under `--real`, `if original:` is `False`, so the `else:` branch overwrites `results["context"]["terrainBenchCell"]` with `"jawa/set_terrain not registered"` even when `jawa/set_terrain` IS registered.
- **Concrete failure scenario:** Every normal `bridge_latency.py` invocation (without `--real`) writes false diagnostic metadata into the JSON report.

### 3c. Unprotected `rb.call()` inside `finally:` masks original exception on terrain bench failure [SIGNIFICANT]
- **Lines:** 305-312
- **Code / Root cause:**
  ```python
  finally:
      if original:
          rb.call("jawa/set_terrain", {"x": cx, "z": cz, "terrainDef": original})
          back = ((rb.call("rimworld/get_cell_info", ...) or {}) ...)
  ```
  If `jawa/set_terrain` fails mid-loop with `IndeterminateError`, `TimeoutError`, or broken socket, `finally:` calls `rb.call("jawa/set_terrain", ...)` unguarded, raising a second `IndeterminateError`/`RimBridgeError` that replaces the original failure.
- **Concrete failure scenario:** A single timed-out `jawa/set_terrain` under `--real` leaves an in-flight marker; `finally:` immediately hits `IndeterminateError` and masks the original timeout.

### 3d. Mutation loops ignore `success: false`, silently reporting fast error-path latency as real mutation latency [SIGNIFICANT]
- **Lines:** 297-300 (`jawa/set_terrain`), 321-326 (`apply_architect_designator`)
- **Code / Root cause:** `ms, _out = timed(rb, ...)` discards `_out` without checking `_out.get("success")`. If every mutation fails immediately (e.g., invalid terrainDef, out-of-bounds cell, campaign profile refusal), `bridge_latency.py` averages the fast error replies and reports them as healthy mutation latencies.
- **Concrete failure scenario:** Running `--real` on a map with campaign profile or unbuildable center cells reports e.g. 2 ms mutation latency when zero mutations succeeded.

### 3e. Edge cases: `-n 0` `IndexError` in `summarise()`; early `return` skips `jawa/set_terrain` if concrete designator missing [LOW/NO-IMPACT]
- **Lines:** 96 (`s[0]`), 252-255 (`return results`)
- **Root cause:** `--samples 0` crashes `summarise` with `IndexError`; missing `"Floors"/"build-concrete"` returns early at L255 before reaching the independent `jawa/set_terrain` benchmark. Rarely hit in normal use.

---

## 4. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/load_policy.py`

### 4a. `game_alive()` ignores `returncode` on non-default image (can report `DEAD` on `tasklist` error) and ignores `timeout` / leaks `InstanceError` on default image [LOW/NO-IMPACT]
- **Lines:** 99-116
- **Code / Root cause:**
  ```python
  if image == GAME_IMAGE:
      import game_instance
      try:
          return game_instance.running()
      except game_instance.Blind:
          return None
  exe = "tasklist" if os.name == "nt" else "tasklist.exe"
  try:
      out = subprocess.run([exe, "/FI", "IMAGENAME eq %s" % image, "/FO", "CSV", "/NH"], capture_output=True,
                           text=True, timeout=timeout).stdout
  except (OSError, subprocess.SubprocessError):
      return None
  if image.lower() in out.lower():
      return True
  return False if out.strip() else None
  ```
  1. For `image == GAME_IMAGE`: ignores the `timeout` parameter (always uses `game_instance`'s 60s timeout) and does not catch `game_instance.InstanceError` (bad `RM_GAME_INSTANCE`) or `ImportError`, crashing `deadline_exceeded()` while formatting a timeout error.
  2. For any other `image`: `returncode` is never checked; if `tasklist` fails with a non-empty stdout message, `out.strip()` is truthy and it returns `False` (`DEAD`) instead of `None` (`UNKNOWN`).
- **Concrete failure scenario:** Calling `deadline_exceeded()` in a shell with a malformed `RM_GAME_INSTANCE`, or calling `game_alive("other.exe")` when `tasklist` errors to stdout. Low impact because `RM_GAME_INSTANCE` is normally valid and callers almost always use default `GAME_IMAGE`.

### 4b. `load()` accepts `bool` for integer budgets and omits validation of `minimal_max_active_mods` [LOW/NO-IMPACT]
- **Lines:** 48, 53, 67
- **Code / Root cause:** `isinstance(True, int)` is `True` in Python, and `pol["minimal_max_active_mods"]` (used in `profile_name` at L67) is never checked in `load()`. Low impact because `load_policy.json` is committed in git and schema-tested.

---

## 5. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/await_lifecycle.py`

### 5a. `start=True` swallows fatal bridge errors (`DriverHeldError`/`IndeterminateError`), immediately erases `startError`, ignores `deadline_s`, and burns the entire deadline polling the menu [SIGNIFICANT]
- **Lines:** 41, 124, 130-137
- **Code / Root cause:**
  ```python
  START_PARAMS = {"timeoutMs": 280000, "readiness": "mapData", "pauseIfNeeded": True}
  ...
  while True:
      phase, ui = phase_of(call, ...)
      ...
      if start and not started and phase == "menu" and state != "menu":
          started = True
          try:
              call("rimworld/start_debug_game_ready", **START_PARAMS)
          except Exception as ex:
              ui = dict(ui, startError=str(ex))
          continue
      if waited >= deadline_s: ...
  ```
  1. `start_debug_game_ready` is a mutating call. If `rimbridge_client` refuses it with `DriverHeldError`, `IndeterminateError`, `DeadlineError`, or an invalid-param error, line 134 catches `Exception`, writes `startError` to `ui`, and `continue`s — where line 124 **immediately overwrites `ui`**, permanently erasing `startError`. The loop then spins for the full `deadline_s` (400s in `prove_shade_lessons.py`, `prove_deep_harness.py`, `prove_jawatow.py`, etc.) and times out with `"the game is at the main menu"`, hiding the actual refusal.
  2. Line 130 runs before `if waited >= deadline_s:` (L137) and hardcodes `timeoutMs=280000`, so a caller with `deadline_s=60` (or an already-expired deadline) still fires a 280s blocking mutation.
- **Concrete failure scenario:** Any `start=True` proof script runs while another driver holds the lock or an indeterminate marker exists; it silently wastes 400s and reports a bogus menu timeout instead of the lock/indeterminate refusal.

### 5b. `await_leaving(..., "playing")` can falsely return `ok=True` while still in `"Playing"` if `get_game_info` transiently raises [SIGNIFICANT]
- **Lines:** 79-85 (`phase_of`), 159-164 (`await_leaving`)
- **Code / Root cause:**
  ```python
  # phase_of:
  if ps != "Playing":
      return ("loading" if ps else "unreachable"), ui
  try:
      gi = _open(call("rimworld/get_game_info"))
  except Exception as ex:
      return "loading", dict(ui, gameInfoError=str(ex))
  # await_leaving:
  phase, ui = phase_of(call)
  if not _reached(state, phase):
      return Lifecycle(True, "left " + state, phase, ...)
  ```
  When `await_leaving(call, "playing")` runs, `get_ui_state` already confirmed `programState == "Playing"`, and `_reached("playing", phase)` returns `True` for every non-exception outcome of `get_game_info`. Calling `get_game_info` adds no signal for `"playing"`, and if `get_game_info` fails transiently while the old map is still up, `phase_of` returns `"loading"` -> `_reached("playing", "loading")` is `False` -> `await_leaving` immediately returns **`ok=True ("left playing")`** before the load even starts.
- **Concrete failure scenario:** After `load_game`, poll #1 sees old map `Playing`, `get_game_info` hits a 5s main-thread timeout, `await_leaving` declares the old map gone and the caller immediately passes `await_lifecycle("map_ready")` on the **old** map!

### 5c. `phase_of(..., settle=True)` crashes outside `try` if `"state"` is a truthy non-dict [LOW/NO-IMPACT]
- **Lines:** 89-94
- **Code / Root cause:** `st = _open(call("rimbridge/get_bridge_status")).get("state") or {}` is inside `try`, but `st.get("automationReady")` at L93 is outside `try`. Only triggers on severely malformed bridge JSON (not observed from RimBridgeServer).

---

## 6. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/build.py`

### 6a. `bridge_holder()` FAILS OPEN on Windows `python.exe`, on SteveDesktop `Steve1`, on corrupt/blind locks, AND against another `BENCH` run on `ArchBig` [SIGNIFICANT]
- **Lines:** 429-468 (`bridge_holder`, `_held_by_my_take`, `_my_seat`), 583-587 (`plan_deploy`), interacting with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/model.py:85, 1393-1414`
- **Code / Root cause:**
  ```python
  def bridge_holder():
      ...
      try:
          import model
          d = model.game_a_lock_record()
          if d and d.get("holder") != "OWNER" and _held_by_my_take(model, d):
              return None
          return d.get("holder") if d else None
      except Exception as e:
          print("  bridge hold check UNMEASURED (%s: %s)" % (type(e).__name__, e))
          return None
  ...
  holder = bridge_holder()
  if holder and holder != _my_seat() and not ignore_hold:
      sys.exit("REFUSING TO DEPLOY ...")
  ```
  Four distinct fail-open paths:
  1. **Windows `python.exe` (all machines):** `rimflow/model.py:85` has a top-level `import fcntl`. Every Windows `python.exe build.py --apply` raises `ModuleNotFoundError: No module named 'fcntl'`, caught by `except Exception`, returning `None` (FREE) — bypassing even an active `OWNER` hold!
  2. **Corrupt/unreadable lock (`game_lock.Blind`):** Caught and converted to `return None` (FREE) instead of refusing.
  3. **SteveDesktop `Steve1` (`GAME == "a"`):** `model.game_a_lock_path()` (`model.py:1397`) returns `None` whenever `local_machine() != "archmagi"`, so Steve1's driver lock is never checked.
  4. **Another `BENCH` run on `ArchBig`:** `_held_by_my_take` explicitly rejects another detached `BENCH` run so `bridge_holder()` returns `"BENCH"`. Line 584 then compares `holder != _my_seat()`, where `_my_seat()` is also `"BENCH"` -> evaluates `False` and deploys right under the other `BENCH` run's active lock!
- **Concrete failure scenario:** Any Windows `python.exe build.py --apply` while `OWNER` holds ArchBig, or any detached `BENCH` helper deploying while another `BENCH` helper holds ArchBig, silently bypasses the hold guard.

### 6b. `GAME_ROOT` / `aim()` hardcodes `C:\Program Files (x86)\Steam\...` for `GAME == "a"`, breaking SteveDesktop `Steve1` deploy and `aim("b") -> aim("a")` [SIGNIFICANT]
- **Lines:** 80-84, 104-115
- **Code / Root cause:**
  ```python
  GAME_ROOT = ("/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld" if STAGED
               else r"C:\Program Files (x86)\Steam\steamapps\common\RimWorld")
  ...
  def aim(name=None):
      ...
      GAME = gi.check_name(name or gi.current())
      if GAME != "a":
          GAME_ROOT = gi._native(gi.game_dir(GAME))
          ...
  ```
  `aim()` skips updating `GAME_ROOT`/`DEPLOY_DIR` when `GAME == "a"`, ignoring `RM_STEAMAPPS` (`D:\SteamLibrary\steamapps` on SteveDesktop, which `game_instance.game_dir("a")` already resolves!). It also fails to reset `DEPLOY_DIR` if `aim("a")` is called after `aim("b")` in the same process.
- **Concrete failure scenario:** Running `build.py --apply` on SteveDesktop for `Steve1` fails with `game root not found: /mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld` (or deploys to the wrong Steam folder).

### 6c. `build_staged()` silently drops `RIMDEFDUMP_MOD_DIR` and `DROIDWORKS_MOD_DIR` env overrides, and passes UNC `\\wsl.localhost` paths for repo fallback DLLs; Windows `build()` ignores `RM_STEAMAPPS` [SIGNIFICANT]
- **Lines:** 187-214 (`build_staged`), 240-260 (`build`)
- **Code / Root cause:**
  1. Lines 187-194 iterate over 6 `*_MOD_DIR` vars (including `RIMDEFDUMP_MOD_DIR`, `DROIDWORKS_MOD_DIR`) and `continue` if `os.environ.get(env)` is set, delegating to lines 201-210 — **which only list 4 of them** (omitting `RIMDEFDUMP_MOD_DIR` and `DROIDWORKS_MOD_DIR`). Setting either env var silently drops the override.
  2. Lines 199-200 pass `winbuild.win(repo)` directly (a `\\wsl.localhost\...` UNC path under `STAGED`) instead of staging via `extra_dirs`/`late`.
  3. Windows `build()` (L240-260) ignores `RM_STEAMAPPS`, `RIMDEFDUMP_MOD_DIR`, `DROIDWORKS_MOD_DIR`, and `WINBUILD_DOTNET` (hardcoding `~/.dotnet/dotnet.exe` at L66).
- **Concrete failure scenario:** Building on SteveDesktop via Windows `python.exe`, or overriding `RIMDEFDUMP_MOD_DIR`/`DROIDWORKS_MOD_DIR` in WSL, silently compiles against stale/missing default `C:\Program Files (x86)\Steam` paths.

---

## 7. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/companion_identity.py`

### 7a. `srchash_at()` has no read timeout on `git cat-file --batch`, does not check for truncated reads or exit code, leaks/hangs child on error, and uncaught `TimeoutExpired`/`OSError` breaks fail-closed callers [SIGNIFICANT]
- **Lines:** 71-104 (`srchash_at`), 133-144 (`descends`, `known`)
- **Code / Root cause:**
  ```python
  r = subprocess.run(["git", "-C", repo_root, "ls-tree", ...], capture_output=True, timeout=120)
  ...
  p = subprocess.Popen(["git", "-C", repo_root, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
  try:
      for rel, oid in entries:
          p.stdin.write(oid.encode() + b"\n")
          p.stdin.flush()
          head = p.stdout.readline().split()
          ...
          size = int(head[2])
          files[rel] = p.stdout.read(size)
          p.stdout.read(1)
  finally:
      p.stdin.close()
      p.wait(timeout=60)
  return digest(files)
  ```
  1. **No length check on `p.stdout.read(size)` and no `p.returncode` check:** If `git cat-file` exits early/crashes mid-blob, `read(size)` returns truncated bytes (`len < size`) and `srchash_at` hashes the truncated buffer, returning a **corrupt sha256** instead of `None`.
  2. **Process/handle leak and `BrokenPipeError`:** `p.stdout` is never closed; if `p` exits early, `p.stdin.close()` in `finally:` can raise `BrokenPipeError` before `p.wait()` runs (leaving a zombie); if `p.wait(timeout=60)` times out, `p.kill()` is never called; `p.stdout.readline()`/`read()` has no timeout at all.
  3. **Uncaught `TimeoutExpired`/`OSError`:** `srchash_at`, `descends`, and `known` promise `None`/`False` on git failure, but let `subprocess.TimeoutExpired` and `OSError` escape, crashing `companion_stage.py` and `testq.admit`.
- **Concrete failure scenario:** Under WSL memory pressure or slow I/O, `git ls-tree`/`cat-file` times out or fails with `ENOMEM`, crashing `companion_stage.py`/`testq` instead of returning `UNMEASURED`/`None`.

### 7b. `verdict()` does not guard `open(dll, "rb")` against TOCTOU / `OSError` [LOW/NO-IMPACT]
- **Lines:** 160-163
- **Root cause:** If the DLL disappears or raises `OSError` between `os.path.isfile(dll)` and `open(dll, "rb")`, `verdict()` raises instead of returning `MISSING`/`UNMEASURED`. Rare unless racing with a concurrent delete/drvfs hiccup.

---

## 8. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/launch_ready.py`

### 8a. Post-kill polling calls `game_instance.procs()`, which raises `Blind` on a dying RimWorld process and aborts the launch with `LAUNCHER_ERROR` [SIGNIFICANT]
- **Lines:** 123-128 (Step 1), 244-252 (`_no_process`), 279-280 (`RealEnv.list_game_procs`), interacting with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/game_instance.py:434-451`
- **Code / Root cause:**
  ```python
  for p in old:
      env.kill_pid(p["pid"])
  ...
  while env.list_game_procs():   # -> game_instance.procs()
  ```
  As documented in `game_instance.py:448-451` (observed live 2026-11-22 on Pyrelands visit 5): *"a closing RimWorld reads an empty command line before it leaves the list, so `pids()` raised `Blind` on our own stopped game."* `game_instance.stop()` switched to `alive(left)` for this exact reason, but `launch_ready.py` still calls `game_instance.procs()` directly after `taskkill /F` with zero retry. `Blind` escapes `_run()` and is caught at L98 as `LAUNCHER_ERROR` (exit 1) — killing the old game and never launching the new one.
- **Concrete failure scenario:** `launch_ready.py` kills an existing RimWorld; on the very next poll 0ms later, WMI returns an empty `CommandLine` for the terminating process -> `game_instance.procs()` raises `Blind` -> `LAUNCHER_ERROR`.

### 8b. `TypeError` crash when `game_instance.procs()` returns `start=None` [SIGNIFICANT]
- **Lines:** 144, 161, 176, 237 (with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/game_instance.py:429`)
- **Code / Root cause:**
  ```python
  # game_instance.py:429
  "start": int(m.group(2)) / 1000.0 if m.group(2) else None
  # launch_ready.py:144
  new = [p for p in env.list_game_procs() if p["start"] >= t0 - SLACK_S]
  ```
  If WMI returns an empty `CreationDate` for a newly-spawning or dying process, `p["start"]` is `None`. `None >= float` (L144, L237), `abs(p["start"] - proc["start"])` (L161), and `env.now() - proc["start"]` (L176) raise `TypeError` -> `LAUNCHER_ERROR`.
- **Concrete failure scenario:** A process is polled during early startup/teardown when WMI `CreationDate` is blank; launch aborts with `LAUNCHER_ERROR: TypeError`.

### 8c. Step 5 `listener_pid` is single-shot with no retry, ignores PowerShell errors, checks only `out[0]`, and L188 falls back to port `5174` even on named games [SIGNIFICANT]
- **Lines:** 188, 192-195, 260-263, 311-314
- **Code / Root cause:**
  ```python
  r["port"] = _port(text) or 5174
  ...
  owner = env.listener_pid(r["port"])
  if owner != proc["pid"]:
      return done("LISTENER_NOT_OURS", ...)
  ...
  def listener_pid(self, port):
      out = _ps("Get-NetTCPConnection ...").split()
      return int(out[0]) if out and out[0].isdigit() else None
  ```
  1. No retry in Step 5: a single transient PowerShell error or brief delay before `Get-NetTCPConnection` sees the socket immediately fails a healthy 20-minute cold load with `LISTENER_NOT_OURS`.
  2. `_port(text) or 5174` hardcodes `5174` rather than `game_instance.port()` (`5175` for `ArchSmall`/`Steve2`).
  3. Only `out[0]` is inspected (unlike `preflight_bridge.py:576` which checks `pid in listen`).
- **Concrete failure scenario:** After a 15-minute cold load, `Get-NetTCPConnection` transiently returns empty/error once, aborting `launch_ready` as `LISTENER_NOT_OURS` even though the game is healthy and listening.

### 8d. Step 6 (`ping`) does not check process liveness during the 120s loop; wall clock used instead of monotonic clock [LOW/NO-IMPACT]
- **Lines:** 123-128, 138-152, 176-186, 198-205, 273-274
- **Root cause:**
  1. If RimWorld crashes immediately after printing `Bridge token:`, Step 6 pings a dead port for the full `bridge_to_dispatcher_s` (120s) and reports `DISPATCHER_SILENT` instead of `PROCESS_EXITED`.
  2. `RealEnv.now()` returns wall-clock `time.time()` instead of `time.monotonic()` (violating `load_policy`'s monotonic deadline rule); NTP/WSL2 clock skew >5s can make `p["start"] >= t0 - SLACK_S` fail and misclassify a launching game as `LAUNCH_NO_PROCESS`.
  3. Bare `"powershell.exe"`, `"taskkill.exe"`, `"python.exe"` (L261, L283, L318) fail in Tailscale SSH sessions lacking Windows PATH (unlike `game_instance._exe()`).

---

## 9. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/load_session.py`

### 9a. `playable()` checks nonexistent key `currentMapReady`, ALWAYS fails, and `main()` exits `0` (false-GREEN) [SIGNIFICANT]
- **Lines:** 224-226 (`playable`), 867-882 (`run`), 1076-1085 (`main`)
- **Code / Root cause:**
  ```python
  # playable (L225):
  ready = st.get("currentMapReady") and not st.get("longEventPending")
  # run (L875-882):
  if not ready:
      print("\n*** MAP IS NOT CURRENT YET ***")
      return
  # main (L1076, 1085):
  fails = [r for r in RESULTS if r["verdict"] in (FAIL, ERROR)]
  return 1 if fails else 0
  ```
  `rimbridge/get_bridge_status` has **NO `currentMapReady` key** (measured 2026-10-07 and documented in `await_lifecycle.py:27`, `live_site.py:120`, `Stillsand/validation.py:598`). `st.get("currentMapReady")` is always `None`. Even if `census()` passed, `run()` ALWAYS prints `MAP IS NOT CURRENT YET` and returns early without recording any `FAIL`/`ERROR`, so `main()` sees `fails == []` and exits **`0`**.
- **Concrete failure scenario:** Every live run with a passing census aborts before running any item and returns exit code `0`.

### 9b. `census()` checks exact tool count (`len(jawa) == 26`) instead of required-tool subset [SIGNIFICANT]
- **Lines:** 152-174, 229-245
- **Code / Root cause:**
  ```python
  ok = len(jawa) == expect   # expect == len(EXPECTED_TOOLS) == 26
  ...
  return set(jawa) if ok else set()
  ```
  The live companion registers >120 `jawa/` tools, so `len(jawa) == 26` ALWAYS fails and aborts `run()` before any check runs. (Conversely, if count matched with a missing expected tool + 1 extra tool, count-only equality would falsely pass.)
- **Concrete failure scenario:** Running `load_session.py` against any current companion fails immediately at `A0 companion census`.

### 9c. `i_factions()` and `i_cherry_picker()` return false-GREEN `PASS` when the bridge call fails [SIGNIFICANT]
- **Lines:** 287-298 (`i_factions`), 365-374 (`i_cherry_picker`)
- **Code / Root cause:**
  ```python
  r = s.call("jawa/list_factions", includeHidden=True)
  rows = (r or {}).get("factions") or []
  ...
  record("A1", "Rebel Alliance stays suppressed", FAIL if here else PASS, ...)
  ```
  and
  ```python
  r = s.call("jawa/drain_log", limit=200, contains="Cherry Picker")
  msgs = [m.get("text", "") for m in ((r or {}).get("messages") or [])]
  ...
  record("A6", "Cherry Picker: no total-loss line", FAIL if fatal else PASS, ...)
  ```
  Neither checks `ok(r)`! If either call returns `{"success": False, "message": "Timed out"}` or `None`, `rows`/`msgs` is `[]`, and both items are scored **`PASS`**.
- **Concrete failure scenario:** `jawa/list_factions` or `jawa/drain_log` fails with `success: false`; `A1` and `A6` record `PASS` in the ledger.

### 9d. `i_art_rows()` leaks `debugRotLocked=True` (persisted across save/load) if `s.look()` raises [SIGNIFICANT]
- **Lines:** 635-640, 667-671
- **Code / Root cause:**
  ```python
  s.call("jawa/set_pawn_rotation", pawnId=pid, dir=face, lockRotation=True)
  shot = s.look(x, z, name=rid.lower(), zoom=11)
  s.call("jawa/set_pawn_rotation", pawnId=pid, dir="unlock")
  ```
  No `try...finally`: if `s.look()` raises (e.g., screenshot timeout), line 700 catches `Exception` and skips `dir="unlock"`, leaving `debugRotLocked=True` permanently serialized on the pawn.
- **Concrete failure scenario:** Screenshot capture times out during an art row; the spawned pawn remains permanently rotation-locked in the save.

### 9e. `i_dune_seas()` `%d` formatting crashes with `TypeError` if `patchMakerCount` is `None` [LOW/NO-IMPACT]
- **Lines:** 444-446
- **Code / Root cause:** `"%d patchmaker(s)" % (..., extra.get("patchMakerCount"))` raises `TypeError` if `patchMakerCount` is absent/`None`, aborting the loop before checking the second biome.

---

## 10. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/game_lock.py`

### 10a. `run()` omits `RM_HOST_GUARD_GAME` check on `inherited` fast-path -> CROSS-GAME LOCK BYPASS + skips `pipe_hold` and `flight_purpose` [SIGNIFICANT]
- **Lines:** 71-73, 456-459 (`mine`), 541-556 (`run`)
- **Code / Root cause:**
  ```python
  # run (L541-545):
  inherited = None
  if path and os.environ.get(GEN_ENV):
      cur, _p = driver_lock._read(path)
      if cur and str(cur.get("generation")) == os.environ[GEN_ENV] and driver_lock._alive(cur)[0]:
          inherited = cur.get("generation")
  ```
  Compare with `mine()` (L456-458) and the module's own comment (L72-73: *"generations are counted per game's lock, so two games can share a number; `mine` requires the game too"*): `run()` **never checks `GAME_ENV` (`RM_HOST_GUARD_GAME`)**!
  Furthermore, when `inherited` matches, `run()` skips `claim()` entirely — bypassing `pipe_hold(g)` (`./pipe off game:<g>`) and `flight_purpose(purpose)` / `--flyer`.
- **Concrete failure scenario:**
  1. Job A runs `game_lock.py run ArchBig` (gen 5 -> exports `RM_HOST_GUARD_GEN=5`, `RM_HOST_GUARD_GAME=a`).
  2. Unrelated Job B holds `ArchSmall` at gen 5 (independent counter).
  3. A child of Job A runs `game_lock.py run ArchSmall --for ... -- CMD`. Line 544 sees ArchSmall's lock has `generation == 5 == RM_HOST_GUARD_GEN` and is alive, sets `inherited = 5`, and runs `CMD` against `ArchSmall` **simultaneously with Job B**!
  4. Same bypass applies if `./pipe off game:ArchBig` was set or a child passes `--flyer` under an inherited gen.

### 10b. `aim_env("a", env)` deletes `RM_GAME_USERDATA` and never restores it on SteveDesktop [SIGNIFICANT]
- **Lines:** 464-482 (interacting with `/Users/mandrake/dev/RimMandrake/infrastructure/stevedesktop/testcentre_env.sh:16-17` and `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/game_instance.py:355-360`)
- **Code / Root cause:**
  ```python
  _AIM_KEYS = ("RM_GAME_INSTANCE", "RM_GAME_USERDATA", "RM_GAME_LOGDIR", "GABP_SERVER_PORT", "GABP_TOKEN",
               "RIMFLOW_DRIVER_LOCK")
  ...
  if g == "a":
      for k in _AIM_KEYS:
          env.pop(k, None)
      if (env.get("RM_GAME_A_LOGDIR") or "").strip():
          env["RM_GAME_LOGDIR"] = env["RM_GAME_A_LOGDIR"]
      return env
  ```
  On SteveDesktop, `testcentre_env.sh` sets `RM_GAME_USERDATA=/mnt/c/Users/sjlewis/...` and `RM_GAME_LOGDIR="$RM_GAME_USERDATA"`. When switching from a `Steve2` (`RM_GAME_INSTANCE=b`) shell back to `Steve1` (`g == "a"`), `aim_env` restores `RM_GAME_LOGDIR` from `RM_GAME_A_LOGDIR` but **permanently deletes `RM_GAME_USERDATA`**. Child tools then resolve `game_paths.MODS_CONFIG`/`SAVES`/`LOCALLOW` to Archmagi's nonexistent `C:\Users\Mandrake\...`.
- **Concrete failure scenario:** Any process inside a `Steve2` environment invoking `game_lock.py run Steve1 -- CMD` points `CMD`'s `ModsConfig.xml` and `Saves/` at `C:\Users\Mandrake\...` instead of `C:\Users\sjlewis\...`.

### 10c. `pipe_hold()` silently reports "no hold" under Windows `python.exe` because `control.db` lives on WSL ext4 [SIGNIFICANT]
- **Lines:** 213-226 (`pipe_hold`), interacting with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/control.py:17, 99`
- **Code / Root cause:**
  ```python
  if not os.path.exists(control.db_path()):
      return None, None
  return control.game_held(g), None
  ```
  `control.DEFAULT_DB` is `os.path.join(os.path.expanduser("~"), ".local", "state", "rimmandrake", "control", "control.db")`. Under Windows `python.exe`, `~` is `C:\Users\Mandrake` (not WSL `/home/mandrake`), so `control.db` does not exist there, `os.path.exists()` returns `False`, and `pipe_hold()` silently returns `(None, None)` ("not held").
- **Concrete failure scenario:** Owner runs `./pipe off game:ArchBig` in WSL; any tool calling `game_lock.query()`/`claim()` (such as `preflight_bridge.py` under Windows `python.exe`) sees no pipe hold and reports `FREE`/`PASS`.

### 10d. `release(..., force=...)` omits `expect=cur`, allowing TOCTOU deletion of a new holder's lock [SIGNIFICANT]
- **Lines:** 407, 423 (`release`), interacting with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/driver_lock.py:606` and `host_guard.py:268-281`
- **Code / Root cause:**
  ```python
  cur, problem = _read_lock(path)
  ...
  r = _host_guard().release(seat, force=force, identity=driver_lock.my_identity(), path=path)
  ```
  `driver_lock.release()` has an `expect=None` parameter specifically so *"a forced release frees only the very lock its caller judged"*, but `game_lock.release()` / `host_guard.release()` never pass `expect=cur`. If holder X releases/dies and holder Y acquires gen N+1 between L407 and L423, `--force` blindly deletes holder Y's brand-new live lock.
- **Concrete failure scenario:** Concurrent `--force` cleanup of a stale lock races with a new worker claiming the game and deletes the new worker's live lock.

### 10e. `run()` crashes on Windows `python.exe` due to `signal.SIGHUP`; `release()` uses `_alive_fast` (45-min blind spot on dead Windows holder); `line()` hides `pipe_hold` when `state=='HELD'` [LOW/NO-IMPACT]
- **Lines:** 320-321 (`line`), 417 (`release`), 539 (`run`)
- **Root cause:**
  1. L539 references `signal.SIGHUP`, which raises `AttributeError` on Windows (`game_lock.py run` is normally invoked from WSL, so low impact unless run from Windows `python.exe`).
  2. L417 `release()` without `--force` uses `_alive_fast(cur)`, so a dead Windows holder read from WSL looks alive for 45 minutes (`EX_HELD`) even though `claim()` sees it dead.
  3. L320-321: when a game is both `HELD` and under `pipe off game:<g>`, `query()` returns `code=EX_HIS` (3) with `state="HELD"`, and `line()` never prints `pipe_hold`.

---

## 11. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/companion_grant.py`

### 11a. Hardcoded ArchBig WSL path ignores `RM_GAME_USERDATA`, `RM_GAME_INSTANCE`, and Windows `os.name == "nt"` [SIGNIFICANT]
- **Lines:** 56-57 (`profile_path`), 65 (`read`), plus `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/companion_grant.json:3`
- **Code / Root cause:**
  ```python
  # companion_grant.json:
  "profile_file": "/mnt/c/Users/Mandrake/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios/JawaBench/companion_profile.json"
  # companion_grant.py:56-57:
  def profile_path(conf):
      return os.environ.get("RM_COMPANION_PROFILE") or conf["profile_file"]
  ```
  It never consults `game_paths.LOCALLOW` (`RM_GAME_USERDATA`, `RM_GAME_INSTANCE`) or translates `/mnt/c` on Windows.
- **Concrete failure scenario:**
  1. On **SteveDesktop** (where `testcentre_env.sh` sets `RM_GAME_USERDATA=/mnt/c/Users/sjlewis/...`, not `RM_COMPANION_PROFILE`), `/mnt/c/Users/Mandrake/...` does not exist -> `read()` always returns `UNMEASURED` -> `rimflow next` withholds ALL `bridge`/`game-up` items and `ops_watch` fires `GRANT_UNSEEN`.
  2. Under `RM_GAME_INSTANCE=b` (`ArchSmall`/`Steve2`), it reads ArchBig's grant instead of `<instances>/b/JawaBench/companion_profile.json`.
  3. Under Windows `python.exe`, `/mnt/c/...` does not exist -> always `UNMEASURED`.

### 11b. Parser desync vs C# `JawaBenchSafetyCore.Parse()` causes false-GREEN `OK` while live companion forces `CAMPAIGN` [SIGNIFICANT]
- **Lines:** 69-85 (`read`), compared with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs:178-203, 221`
- **Code / Root cause:**
  Python uses `json.load()` and checks ONLY `d.get("profile") in conf["test_profiles"]`. In the live C# companion (`JawaBenchSafetyCore.cs:178-203`), `ParseFlat` rejects any nested object or JSON array (e.g. `"campaignSaves": ["x"]`), and `Parse()` sets `f.Error` if `"expiresUtc"` is present and non-ISO (e.g. `null` or invalid string) or `"campaignSaves"` is not a comma-separated string. Any `f.Error != null` forces the live companion to **`CAMPAIGN`** (`Effective()` L221).
  (Additionally, L69 opens with `encoding="utf-8"` instead of `utf-8-sig`, so a BOM written by PowerShell/Windows editors fails `json.load` and reads `LAPSED`.)
- **Concrete failure scenario:** `companion_profile.json` contains `"campaignSaves": ["save1"]` or `"expiresUtc": null` (both explicitly accepted in `selftest_companion_grant.py:54,66`!). `companion_grant.py` and `ops_watch` report **`OK`**, while the live companion rejects the file with `f.Error` and denies test tools under `CAMPAIGN`.

### 11c. CLI `main()` exits `1` with traceback instead of `2` (`UNMEASURED`) when `companion_grant.json` is missing/malformed [LOW/NO-IMPACT]
- **Lines:** 88-95
- **Code / Root cause:** `main()` calls `read()` without catching `OSError`/`ValueError` from `load_conf()`. Callers `cli.py` and `ops_watch.py` wrap `read()` in `try/except`, so only direct CLI runs get wrong exit code 1 instead of 2.

---

## 12. `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/testq/companion_stage.py`

### 12a. Remote `_READER` maps ALL `OSError` (including drvfs `ENOMEM` / `PermissionError` / unmounted `/mnt/d`) to `'absent'`, cancelling pending jobs [SIGNIFICANT]
- **Lines:** 57-64 (`_READER`), 79-93 (`probe`), interacting with `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/testq/testq.py:672-690`
- **Code / Root cause:**
  ```python
  _READER = ("import re,sys\n"
             "for p in sys.argv[1:]:\n"
             "    try:\n"
             "        b=open(p,'rb').read()\n"
             "    except OSError:\n"
             "        print('absent'); continue\n" ...)
  ```
  Only `FileNotFoundError` means `'absent'`. Catching broad `OSError` prints `absent\nabsent\n` with exit code `0` on `PermissionError`, `IOError`, drvfs 9p `ENOMEM`, or a broken `/mnt/d` mount. `probe()` returns `{"inbox": "absent", "game": "absent"}` instead of `None` (`unread`).
- **Concrete failure scenario:** A transient 9p `ENOMEM` on SteveDesktop's `/mnt/d` causes `probe()` to report both DLLs `absent`; `testq.admit` (`testq.py:676-690`) immediately **cancels pending filler and sha-tied jobs**, and `companion_stage run` triggers a spurious build/push failure that flips the stager to `failed` and holds the lane.

### 12b. `want in got.values()` only checks `Steve1`'s game dir and `inbox`, starving `Steve2` when `Steve1` is fresh but `inbox` is stale/absent [SIGNIFICANT]
- **Lines:** 75-76 (`remote_paths`), 145 (`decide`), 213 (`unready_at`), 279 (`main`), interacting with `/Users/mandrake/dev/RimMandrake/infrastructure/stevedesktop/worker.py:861-865, 1269-1291`
- **Code / Root cause:**
  ```python
  def remote_paths():
      return {"inbox": M.INBOX + "/" + CI.DLL_NAME, "game": M.GAME + "/BridgeTools/JawaBench/" + CI.DLL_NAME}
  ...
  if want in got.values():
      return dict(rec, state="staged", how="present", staged_at=S.utcnow())
  ```
  `Steve2` has its own install (`<instances>/b/game/BridgeTools/JawaBench`) and installs updates from `inbox` (`worker.py:862`: *"Steve2 reads Steve1's inbox, the one the stager fills"*). If `Steve1`'s game copy has `want` (e.g., manual deploy or cleared/older `inbox`), `want in got.values()` is `True`, so `companion_stage.py` marks `state="staged"` and **never pushes to `inbox`**.
- **Concrete failure scenario:** `Steve1`'s game DLL matches `origin/main` while `inbox` is absent/older; `companion_stage` stays `staged`, `testq.admit` admits jobs onto `Steve2`, and every `Steve2` job fails `INVALID/DEPLOY` (`companion STALE, staged copy STALE`).

### 12c. Uncaught `subprocess.TimeoutExpired` and `OSError` in `decide()`, `probe()`, and `wanted()` crash the stager and `testq` callers [SIGNIFICANT]
- **Lines:** 71-72 (`wanted`), 86-88 (`probe`), 133-134 (`decide`)
- **Code / Root cause:**
  1. L133: `subprocess.run(["git", "-C", M.REPO, "rev-parse", "--short", "origin/main"], ..., timeout=60)` has no `try/except` at all.
  2. L86-88: `probe()` catches only `subprocess.TimeoutExpired`, not `OSError` (e.g., fork `ENOMEM` or missing `ssh`).
  3. L72: `wanted()` calls `CI.srchash_at()`, which does not catch `TimeoutExpired`/`OSError` (Finding 7a).
- **Concrete failure scenario:** Transient `git` timeout or `ENOMEM` crashes `companion_stage.py run` (leaving stale `companion_stage.json`) or crashes `testq.admit`/`companion_hold`.

### 12d. TOCTOU race deletes a newly-filed `RECHECK` marker; redundant post-push `probe()` can overwrite `rec` with pre-push hashes [LOW/NO-IMPACT]
- **Lines:** 156-158 (`decide`), 164-170 (`run_pass`)
- **Code / Root cause:**
  1. `run_pass()` checks `ask = os.path.exists(T.q(RECHECK))` before `decide()` (which may spend up to 420s building/probing), then unlinks `RECHECK` afterwards — deleting any newer `RECHECK` written during `decide()`. Low impact because `testq-tick.service` runs `companion_stage run` before `admit` sequentially in one unit.
  2. At L156, `got = probe() or got` falls back to the pre-push `got` (from L141) if the redundant second SSH `probe()` fails after `stage()` already verified the push at L124, recording stale `inbox`/`game` hashes inside a `state="staged"` record.
