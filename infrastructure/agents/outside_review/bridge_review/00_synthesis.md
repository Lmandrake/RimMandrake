# Bridge Subsystem & Companion Code Review — Synthesis

> Conducted 2026-12-01 01:46 AM PST on Work Desktop (read-only audit, session `347e25ee-32c3-4c4c-bf8c-10491d828bf8`).

## Part 2A — Bridge Python Client, Scene, Driver & Orchestration Layer

### Significant Bugs (Real Live-Testing Impact / Frequency)

#### Transport, Client, Ticking & Concurrency
1. **`RimBridge.call("rimworld/step_game_ticks", ...)` fast-path silently drops `RESERVED_ARGS`, skips `check_params()`, ignores `timeoutMs`, and changes return shape**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py:1420-1431` + `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/tickburst_step.py:75-111`
   - When `n > 60` and `pauseFirst` is not `False`, `RimBridge.call()` bypasses `_call_one()` and calls `TS.advance(..., check=False, timeout_ms=p.get("timeoutMs"))`. Any `expectGameEpoch`/`expectMapId`/`expectCurrentMapId` is silently dropped; unknown params aren't checked; `TS.advance()` ignores `timeout_ms` on the fast path (`line 99`); and it returns an unwrapped dict instead of `_call_one()`'s raw envelope.
   - **Fix:** Forward `RESERVED_ARGS`, run `check_params`, pass `timeout_ms` through `advance_chunk`, and normalize envelope shape.
2. **`clockgate.advance_chunk()` requests up to 250 s server `timeoutMs` without raising socket `timeout` (default 30 s) and ignores `pause_first=False`**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/clockgate.py:344-384`
   - Calls `jawa/safe_advance` with `timeoutMs=max(60000, ticks*100)` (up to 250 s) on a client socket whose default timeout is 30 s, stranding an `INDETERMINATE` marker while `safe_advance` keeps running uncancelled inside RimWorld. Also ignores `pause_first=False` when `has_safe_advance(session)` is true.
   - **Fix:** Temporarily raise socket timeout above `timeoutMs / 1000 + slack` around `jawa/safe_advance` (and clamp to remaining deadline).
3. **`clockgate.has_safe_advance()` permanently caches `False` on any transient error**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/clockgate.py:155-168`
   - A single busy-frame timeout on the first `jawa/safe_advance(action="status")` sets `session._safe_advance_ok = False` for the rest of the session, silently downgrading every subsequent advance to slow legacy 1-tick-per-frame stepping.
   - **Fix:** Cache `False` only on definitive "unknown tool" errors, not transient transport/timeout errors.
4. **`clockgate.Supervisor._run()` watchdog skips `kill_worker()` whenever `on_expire()` raises**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/clockgate.py:675-682`
   - `self.on_expire()` (typically opening a bridge connection to pause the game) and `self.kill_worker()` are in the same `try` with no `finally`. When the game/bridge is truly hung (the exact case the watchdog exists for), `on_expire()` fails and raises, so `kill_worker()` is **never called**.
   - **Fix:** Wrap `self.on_expire()` in its own `try/except` or put `self.kill_worker()` in `finally`.
5. **Raw `OSError`/`ConnectionResetError` (`WinError 10054`) escapes `_send()`/`_fill()` without closing `self.sock` or wrapping in `RimBridgeError`**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py:1191, 1241-1252, 1593-1607`
   - `_fill()` only catches `socket.timeout`. A Windows reset leaves `self.sock` unclosed and bypasses `except RimBridgeError:` in `_settle_load_ready()` and CLI `_main()`, crashing load-ready loops instead of polling cleanly.
   - **Fix:** Catch `OSError` in `_send()`/`_fill()`, close `self.sock`, and raise `RimBridgeError`.
6. **`_journal_settle()` picks `min(mine, key=started)` across `[t - 2s, now]`, mis-attributing a prior completed call to a later lost call**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py:746-754`
   - If call #1 of a tool completed at `T-1s` and call #2 at `T` timed out/never arrived, `min(mine)` matches call #1 and wrongly settles call #2 as `"applied"`.
   - **Fix:** Match against call IDs / exact args hash, or pick the latest call started `>= t - slack` that wasn't already accounted for by an earlier completed evidence row.
7. **`_settle_load_ready()` does not clamp `self.timeout` on `get_game_info`/`map_info` polls to remaining budget**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py:1583-1614`
   - Callers commonly pass `timeout=300..600s` for `load_game_ready`; a single hung read poll blocks for the full 300–600 s, blowing past `LOAD_READY_WAIT_S` (180 s) and `RIMBRIDGE_CALL_DEADLINE`.
   - **Fix:** Temporarily clamp `self.timeout` to `min(self.timeout, remaining_budget, 15.0)` during settle polls.
8. **`bridge_concurrency_guard.own_endpoint()` ignores `RM_GAME_INSTANCE` / `game_instance.port()`**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/bridge_concurrency_guard.py:74-79`
   - Defaults to port `5174` whenever `GABP_SERVER_PORT` is unset (unlike `rimbridge_client.resolve_endpoint()`, which resolves `RM_GAME_INSTANCE=b` to `5175`). On Game B without explicit `GABP_SERVER_PORT`, it guards Game A instead of Game B.
   - **Fix:** Resolve default port via `game_instance.port()`.
9. **`TimedTransport.call_many()` (pipelined mode) does not discard `self.rb.abandoned` replies, causing permanent TCP stream desync**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/transport.py:122-127`
   - Stores late replies for previously timed-out IDs into `got`, exits the `while len(got) < len(ids)` loop one reply early, leaves the last batch reply unread on the wire (and out of `abandoned`), and permanently poisons subsequent calls with `unexpected response id`.
   - **Fix:** Skip and discard `msg.get("id") in self.rb.abandoned` before inserting into `got`, matching `rimbridge_client.py:1278-1286`.
10. **`FastSession._open()` caches `self._transport` across `_reconnect()`, reusing dirty `RimBridge.buf`, stale `abandoned`, and stale token**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/session.py:26-37` (with `rimbridge_client.py:1144-1158`)
    - On reconnect after a mid-frame drop or game restart, `self._transport` is reused: leftover bytes in `rb.buf` corrupt the fresh `session/hello` frame, and `resolve_endpoint()` is never re-called for a new token.
    - **Fix:** Reset `self._transport = None` in `_disconnect()` (or clear `rb.buf`/`rb.abandoned` in `RimBridge.close()` and re-resolve token on reconnect).

#### Scene Library, North Star Driver & Preflight
11. **`scene.py`: orphaned C# `jawa/session` on open/close failure, and `end_session` cannot recover it**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:561-566, 646-649, 1327-1350`
    - `self._insession = True` is set *after* `jawa/session(action="open")` returns (unlike `_calmed`/`_recorded`). On `ReplyLost`, `_put_back` skips `end_session` and clears `RM_SCENE_STATE["session"] = None`. Then `scene.py end-session <game>` exits `0` ("no session is open") without querying `jawa/session(action="state")`; even when `RM_SCENE_STATE` exists, `end_session` ignores `abort` failure and does not wait for `stage == "closing"` to drain to `"aborted"`. Also `s.bridge.close()` in `end_session`'s `finally:` isn't wrapped in `try/except OSError`, which can skip `lock_release`.
    - **Fix:** Set `_insession = True` before `action="open"`; only `forget()` if `end_session` succeeded; in `end_session`, query `jawa/session(action="state")` when `RM_SCENE_STATE` is empty, wait for drain, check `success`, and guard `bridge.close()`.
12. **`scene.py`: `_put_back` aborts all remaining cleanup if `put_back_stations` raises `scene_stations.Refused`/`ValueError`/`StopIteration`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:597-601, 644-661` (calling `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene_names.py:634, 637`)
    - `scene_stations.Refused` is not a subclass of `scene_core.Refused`. Because `put_back_stations` is the very first step of `_put_back`, any corrupted/replaced stage file causes `_put_back` to abort before `end_session`, `forget`, `uncalm`, `bridge.close()`, and `unlock` — leaking every game and host lock.
    - **Fix:** Catch `Exception` inside `step()` (or include `scene_stations.Refused`, `ValueError`, `KeyError`, `StopIteration`).
13. **`scene.py`: raw `CallFailed`/`ReplyLost` escape `_wait`/`s.run`/`state`/`cancel_run`/`_take`/`end_session` without receipts**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:571, 575, 736, 742-744, 792-797, 912, 937, 959-977, 1323`
    - `RunUntil`/`Slice` wrap raw `self._call`, not `self._look`. When RimWorld hangs and `_wait` calls `self.hand.cancel(request)` at line 912, `ReplyLost` bypasses `Session.run`'s `except Fault:`, dropping the receipt from `receipts.jsonl` and crashing `accept`/`main` with exit `1` instead of exit `2` (`COULD_NOT_LOOK`).
    - **Fix:** Pass `self._look` (or convert `CallFailed`/`ReplyLost` to `Fault("COULD_NOT_LOOK")` at boundaries).
14. **`scene.py`: `open()` and `attach()` call `s._finish(rec)` outside the cleanup `try/except BaseException`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:161-176, 1303-1311`
    - Any `OSError`, `RmDataRootUnset`, or `KeyboardInterrupt` inside `_finish(rec)` leaks the driver lock, C# session, calm lease, and bridge socket because `s` is never returned to the caller's `with` block.
    - **Fix:** Move `s._finish(rec)` inside the `try:` block before `except BaseException: s._put_back(); raise`.
15. **`live_session.py` treats `deploy_custom_mods.py --apply` exit code `1` as SUCCESS, and bypasses `game_instance.launch()` holds on Game A**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py:59-70, 100-104, 136-138, 150-156`
    - `deploy_custom_mods.py --apply` exits `1` on **every** failure (unknown mod, held game, compose error, leftover drift, crash), yet line 154 checks `if rc not in (0, 1):`, silently running tests against stale/undeployed mods. Also `launch_and_wait` calls `game_instance.fire_a()` directly (bypassing `pipe off game:a` and Steam checks); `stop_game` ignores `game_instance.Refused` and `stop()`'s return code; and line 136 calls `cli.py bridge who` without `--host` (reading Archmagi's lock on SteveDesktop).
    - **Fix:** Require `rc == 0` for deploy; use `game_instance.launch()` for Game A; pass `game_instance.bridge_host_args(...)` to `bridge who`; handle `game_instance.Refused` and `stop()` rc.
16. **`northstar_driver/preflight.py`: four false-GREEN / broken checks (`check_area_clear`, `check_paused`, `check_deployed`, `check_dev_god`)**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py:64-66, 93-106, 130-147, 174, 243-244, 298-299, 366, 378-388`
    - `check_area_clear` reads `t.get("defName")` instead of C# `jawa/list_things`'s `"def"` key (always `None` live -> breaks `allow_defs` & reports `[None]`) and ignores `isCompleteList` truncation.
    - `check_paused` checks only a 150 ms `ticksGame` delta and never reads `paused` -> false `PASS` on a slow/lagging unpaused game.
    - `check_deployed` only iterates `k in a` (repo), ignoring stale extra `.xml`/`.dll` files left in `deployed_dir`, and treats mutually unreadable files (`None == None`) as `PASS`.
    - `check_dev_god` downgrades a measured `dev OFF` `FAIL` to `UNMEASURED` when `godMode` is absent; `check_loaded_not_zombie` turns transport errors into `FAIL` instead of `UNMEASURED`; `check_needed_mods`/`check_modlist` don't strip `_steam` suffixes.
17. **`tool_schemas.py` & `tool_snapshot_guard.py`: schema drift already corrupting `tool_schemas.json`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/tool_schemas.py:153-156, 192`
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/tool_snapshot_guard.py:29-34, 41-51`
    - `supplement_csharp` only unions parameters/required and never prunes deleted params or deleted tools — live `tool_schemas.json` currently carries 7 deleted params on `jawa/safe_advance`, stale `required: ["tree"]` on `jawa/cond_eval`, and deleted tool `jawa/cond_watch`. Meanwhile `tool_snapshot_guard.py` only checks tool *names*, missing all parameter edits on existing tools.
    - **Fix:** Replace `jawa/*` entries from C# source instead of unioning; make `tool_snapshot_guard.py` diff `(parameters, required)` and removed tools.

#### Locks, Grants, Launcher, Staging & Preflight Orchestration
18. **`game_lock.py`: `run()` omits `RM_HOST_GUARD_GAME` check on inherited fast-path (cross-game lock bypass + skips `pipe_hold`), `aim_env("a")` deletes `RM_GAME_USERDATA`, `pipe_hold()` fails open on Windows `python.exe`, and `release(..., force=...)` omits `expect=cur`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/game_lock.py:213-226, 407-423, 464-482, 541-556`
    - If Job A holds `ArchBig` at gen 5 and Job B holds `ArchSmall` at gen 5, a child of Job A running `game_lock.py run ArchSmall` matches `cur["generation"] == RM_HOST_GUARD_GEN` without checking `RM_HOST_GUARD_GAME` and runs simultaneously with Job B (also bypassing `pipe off game:<g>`).
    - `aim_env("a")` pops `RM_GAME_USERDATA` and only restores `RM_GAME_LOGDIR`, pointing Steve1 children at Archmagi's `C:\Users\Mandrake\...`.
    - Under Windows `python.exe`, `os.path.exists(control.db_path())` checks `C:\Users\Mandrake\.local\...`, returns `False`, and silently treats `./pipe off game:<g>` as not held.
    - `release()` doesn't pass `expect=cur` to `host_guard.release()`, allowing `--force` to race and delete a new live holder's lock.
19. **`preflight_bridge.py`: `c_bridge_lease` false-GREEN under `pipe_hold`/empty `RIMFLOW_SEAT`/concurrent `BENCH`; `intended()` drops `missing`/`refusals`; `c_def_lint` turns `UNMEASURED` into `PASS` & ignores `--tier` under `--only O14`; fixed scratch filenames race across ArchBig/ArchSmall**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/preflight_bridge.py:148-151, 208-219, 498-505, 508-542, 747-755, 834`
    - `c_bridge_lease` returns `PASS` on `holder.upper().startswith(seat)` *before* checking `pipe_hold`/`code` (and `RIMFLOW_SEAT=""` makes `startswith("")` match every holder including `OWNER`; two concurrent `BENCH` runs pass each other's lock).
    - `intended()` discards `missing` and `refusals` from `modset_builder.resolve_tier()`.
    - `c_def_lint` never checks `status == 'UNMEASURED'`, falls back to live `ModsConfig.xml` under `--only O14`, and shares fixed `effective_def_lint_last.json` / `emit_req.json` across concurrent ArchBig/ArchSmall runs.
20. **`bridgetools/build.py`: `bridge_holder()` fails open on Windows `python.exe` (`import fcntl`), Steve1, corrupt locks, and BENCH-vs-BENCH; `aim()` hardcodes Archmagi's `C:\Program Files (x86)\Steam` for Game A; `build_staged()` drops `RIMDEFDUMP_MOD_DIR`/`DROIDWORKS_MOD_DIR`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/build.py:80-84, 104-115, 187-214, 240-260, 429-468, 583-587`
    - On Windows `python.exe`, importing `rimflow/model.py` raises `ModuleNotFoundError: fcntl`, caught by `except Exception` -> returns `None` (bypasses even `OWNER` holds). Corrupt locks also return `None`. On ArchBig, `_held_by_my_take` rejects another `BENCH` run so `bridge_holder()` returns `"BENCH"`, which then equals `_my_seat()` (`"BENCH"`) and deploys anyway!
21. **`companion_grant.py`: hardcoded ArchBig WSL path breaks SteveDesktop / Game B / Windows `python.exe`, and JSON parser desyncs from C# `JawaBenchSafetyCore.Parse()`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/rimflow/companion_grant.py:56-57, 65-85` + `companion_grant.json:3`
    - Ignores `RM_GAME_USERDATA`/`RM_GAME_INSTANCE`/Windows paths -> always `UNMEASURED` on SteveDesktop/Windows.
    - Accepts `"campaignSaves": ["x"]` or `"expiresUtc": null` as `OK` while C# `ParseFlat`/`Parse` rejects them with `f.Error != null` and forces `CAMPAIGN`.
22. **`launch_ready.py`: post-kill poll calls `game_instance.procs()` (raises `Blind` on dying RimWorld -> `LAUNCHER_ERROR`), crashes `TypeError` on `start=None`, and Step 5 `listener_pid` has no retry & hardcodes port `5174`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/launch_ready.py:123-128, 144, 161, 176, 188, 192-195, 237, 244-252, 260-263, 279-280, 311-314`
    - `game_instance.stop()` already worked around WMI returning empty `CommandLine` on a closing RimWorld (`Blind`), but `launch_ready.py` still calls `procs()` directly after `taskkill /F`. Also `p["start"]` can be `None` (crashes `>=`), and a single transient PowerShell hiccup in Step 5 aborts a 15-min cold load as `LISTENER_NOT_OURS`.
23. **`await_lifecycle.py`: `start=True` swallows fatal bridge errors and erases `startError` while burning the full 400 s deadline; `await_leaving(..., "playing")` can false-PASS on transient `get_game_info` error**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/await_lifecycle.py:41, 79-85, 124, 130-137, 159-164`
    - Fatal refusals (`DriverHeldError`/`IndeterminateError`) from `start_debug_game_ready` are caught, stored in `ui["startError"]`, immediately overwritten on the next loop iteration, and masked as a 400 s menu timeout. In `await_leaving(..., "playing")`, a single `get_game_info` timeout returns phase `"loading"` -> `ok=True ("left playing")` while still on the old map.
24. **`testq/companion_stage.py`: `_READER` maps all `OSError` (including 9p `ENOMEM`) to `'absent'` (cancelling jobs); `want in got.values()` starves `Steve2` when `Steve1` is fresh but `inbox` is stale; uncaught `TimeoutExpired`/`OSError` crashes stager**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/testq/companion_stage.py:57-64, 71-93, 133-134, 145`
    - Also `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/companion_identity.py:71-104, 133-144`: `srchash_at()` has no read timeout on `git cat-file --batch`, never checks `len(read) == size` (can return corrupt sha256 on truncation) or `returncode`, leaks/hangs child on `BrokenPipeError`, and lets `TimeoutExpired`/`OSError` escape fail-closed callers.
25. **`bridgetools/load_session.py`: checks nonexistent `currentMapReady` (always aborts early with exit `0`!), requires `len(jawa) == 26`, scores failed `list_factions`/`drain_log` calls as `PASS`, and leaks `debugRotLocked=True`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/load_session.py:152-174, 224-245, 287-298, 365-374, 635-640, 667-671, 867-882, 1076-1085`
26. **`bridge_latency.py` & `rimbridge_lineup.py`**:
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/bridge_latency.py:121, 194-201, 285-315, 321-326`: crashes on explicit JSON `null` fields (`{"state": None}.get("state", {})`); falsely records `"jawa/set_terrain not registered"` whenever `--real` is off; unguarded `rb.call()` in `finally:` masks exceptions; mutation loops ignore `success: false` and average fast error-path latency.
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_lineup.py:84-121`: unconditionally returns exit `0` even when `ok=0 fail=N`.
    - Side catch from `selftest_bridge_caller_args.py`: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/LeaningScrub/validation.py:2239` calls nonexistent `"jawa/get_game_info"` instead of `"rimworld/get_game_info"`.

### Low / No-Impact Findings — Bridge Python *(likely not significant due to low impact or frequency)*
- `rimbridge_client.py:1224-1226, 1252`: `self.buf += chunk` quadratic bytes copying on multi-MB frames; `line 1273`: valid non-dict JSON (`null`/`[]`) raises `AttributeError` instead of `_malformed()`; `line 1274`: unbounded `self.events` growth if subscribed to high-volume events; `line 585`: `reconcile_auto()` can't separate Game A vs Game B process start times if only one restarted.
- `bridge_concurrency_guard.py:107-111`: mid-call 20 MB log rotation moves a foreign call's `start` row into `.1`.
- `scene.py:524, 543-552, 604-617, 902-912, 944-979, 1031-1033, 1260-1277`: `_wait` spins 60 s on `UNKNOWN_REQUEST` before failing; `Session.raw` drops receipt if post-call `_status()` dies; `_calm` early `success is not True` makes `repaired`/`verdict` diagnostics dead code; `_settle` treats `None == None` as identical ticks; `accept()` doesn't reset `overlay`/`rands`/`plant` in global `LAUNCH`.
- `northstar_driver/transport.py:85-105, 128-133`: pipelined `call_many` raises instead of returning per-call exceptions; `northstar_driver/session.py:47-53`: `call_many` skips `_reconnect()` and `.timing` throws `AttributeError` if `_open()` failed.
- `northstar_driver/tool_schemas.py:66-135` & `lint_calls.py:33, 110-156`: `parse_csharp` ignores `[ToolParameter(DefaultValue = ...)]` (falsely marks `setBodyWaterM` required), C# comments, and char literals; `lint_calls.py` flags valid `RESERVED_ARGS`, `params=None`, and non-bridge `subprocess.call(var)` (false-red, fails closed).
- `northstar_driver/live_session.py:142-145, 167-172`: `shutil.copy` assumes `deployed/config/` exists; `a.extra.split()` splits quoted args; `TimeoutExpired` escapes before writing log.
- `preflight_bridge.py:696-720, 851-855, 871-876`: `--live` check cost sorting runs `L02`/`L05` before `O01`/`L01` (misleading message, never false-green); `--json` write `OSError` swallowed.
- `rimbridge_lineup.py:40, 49, 68-71, 82-88, 106-118`: `--apply --dry-run` still frames/screenshots; god mode not restored; `--per-row 0` ZeroDivisionError.
- `bridge_latency.py:96, 252-255`: `-n 0` `IndexError`; early return skips terrain bench if concrete designator missing.
- `load_policy.py:48, 53, 67, 99-116`: `game_alive()` ignores `timeout`/leaks `InstanceError` on default image and ignores `returncode` on non-default images; `load()` accepts `bool` for int budgets.
- `await_lifecycle.py:89-94`: `st.get("automationReady")` outside `try` if `"state"` is a truthy non-dict.
- `companion_identity.py:160-163`: unguarded `open(dll, "rb")` TOCTOU.
- `launch_ready.py:123-205, 261-318`: Step 6 doesn't check process liveness during 120 s ping loop; wall clock instead of monotonic clock; bare `.exe` names in Tailscale SSH without Windows PATH.
- `load_session.py:444-446`: `%d` crashes on `patchMakerCount=None`.
- `game_lock.py:320-321, 417, 539`: `signal.SIGHUP` crashes on Windows; non-force `release()` uses `_alive_fast` (45-min blind spot on dead Windows holder); `line()` omits `pipe_hold` when `state=='HELD'`.
- `companion_grant.py:88-95`: CLI exits `1` instead of `2` on bad `companion_grant.json`.
- `testq/companion_stage.py:156-170`: TOCTOU unlinking `RECHECK` after `decide()`; redundant post-push `probe()` can overwrite hashes with pre-push values.

---

## Part 2B — Bridge C# Companion (`JawaBench.BridgeTools`, 194 `.cs` files / 467 `[Tool]`s)

*(Checked clean: all 467 `[Tool]` methods are `public` returning `Task<object>`/`object` with proper Harmony profile-gate coverage, zero duplicate tool names, zero `ReservedArgs` collisions, main-thread marshaling on all game-touching tools, `.ToList()` snapshots before destructive iterations, `jawa/drain_log` is strictly read-only, and no `JawaBenchTpsTools..ctor()` vs `JawaBenchInit` race.)*

### Significant Bugs (Real Live-Testing / Campaign-Safety Impact)

1. **`jawa/calm_profile` `ClearSite` runs *before* `Watch()` parses `_keepDefs`/`_keepIds` — destroys kept pawns/structures/conditions**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs:56-64, 85-87, 91-102, 120, 238-265`
   - `Arm()` and `Rearm()` invoke `S.Arm(..., (c, r) => Apply(...))` (which executes `ClearSite(r, map)`) *before* calling `Watch(map, p)`, which is the only place `_keepDefs` and `_keepIds` are parsed. On first arm both sets are empty (vanishing everything caller asked to keep); on later arms they hold the previous profile's sets (and `_weatherWant` is never cleared when `"weather"` is excepted).
   - **Fix:** Reset `_weatherWant = null` and parse `_keepDefs`/`_keepIds` before `S.Arm`/`S.Rearm`.
2. **`jawa/session action=take` orphans `JawaBenchDeviations.Record.Holder` on the dead driver — skips revert on `close`/`abort` and wedges the game until restart**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHands.cs:39-40, 90-99` + `JawaBenchHandsCore.cs:387-405` + `JawaBenchDeviationCore.cs:107-108, 151-158`
   - `Hands.Take` changes `Core.Cur.Driver` to the new driver without touching `JawaBenchDeviations.Record.Holder`. On `close`/`abort`, `PutBackSettings()` checks `Record.Holder == Core.Cur.Driver`, sees a mismatch, and silently returns `null`. Overlay settings and `jawa/patch_switch` overrides remain permanently active, and every subsequent `session(overlay=...)`, `mod_settings_field`, or `patch_switch` fails with `NOT_THE_DRIVER` until RimWorld restarts.
   - **Fix:** In `Session` `case "take":`, capture `prev = Core.Cur?.Driver` before `Core.Take(...)`; on success, if `Record.Holder == prev`, revert `prev`.
3. **`jawa/mod_settings_fields` bypasses CAMPAIGN profile, canonical-save, type-allowlist, driver-ownership, and deviation-journal guards**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldsBatchTools.cs:60-165` (compare `JawaBenchModSettingsFieldTools.cs:146-173`)
   - Absent from `CampaignDenied` and skips `SettingsWriteRefusal`, `JawaBenchHands.SettingsDriver`, and `JawaBenchDeviations`. Any caller can write arbitrary static fields in the AppDomain under CAMPAIGN, and TEST writes via `mod_settings_fields` are never reverted on session close.
   - **Fix:** Gate `wantSet` with CAMPAIGN/canonical-save, `SettingsDriver`, `FieldRefusal`, `SettingsTypeWritable` (plus explicit TEST-only `*Probe` allowlist for `validation_core.py`), and `JawaBenchDeviations`.
4. **Stale `JawaBenchCompanionSafety.CurrentPolicy` and unkeyed 2 s cache bypass CAMPAIGN gating on game load**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCompanionSafety.cs:72, 85-110` + `JawaBenchTpsSampler.cs:461-488, 880-891` + `JawaBenchAwareness.cs:127-132, 337` + `JawaBenchTpsTier.cs:135-140`
   - `Effective()` caches `_effective` for 2.0 s without keying on `Current.Game` or `SaveName`, and `JawaBenchTpsSampler.RootPrefix` never refreshes `CurrentPolicy` on load. Loading a canonical save after a TEST session leaves `TpsTier` and `Awareness.GenPre` running indefinitely until a `jawa/*` tool is called, and a `jawa/*` call within 2.0 s of load can execute a `CampaignDenied` tool on the canonical save.
   - **Fix:** Key cache on `(Game weak ref, SaveName)` and call `InvalidateAndRefresh()` from `RootPrefix` on lifecycle transitions.
5. **`jawa/rand_trace` begins with `"READ ONLY"` and is omitted from `CampaignDenied` & `ReadActions` — bypasses both run lock and CAMPAIGN gate**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRandTrace.cs:105-153, 257-297` + `JawaBenchRunLockCore.cs:39-83` + `JawaBenchSafetyCore.cs:103-125`
   - `action="arm"` + `isolate=...` Harmony-patches `Verse.Rand` and arbitrary methods with `Rand.PushState`/`PopState`, yet passes the active scene run lock as a read and runs under CAMPAIGN.
   - **Fix:** Add `jawa/rand_trace` to `CampaignDenied` (`FTestOnly`) and `ReadActions` (`new[] { "read" }`), and remove the leading `"READ ONLY"` prefix.
6. **`jawa/safe_advance` and `jawa/run_scenes` bypass mutual exclusion (`RefuseArm` / `JawaBenchHands.Busy`) when `until` is empty**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitalsTools.cs:215-259` + `JawaBenchSceneRunnerTools.cs:102-142`
   - Neither checks `JawaBenchHands.Busy` or `JawaBenchRunLockCore.RefuseArm(...)` unless `until` is non-empty, allowing `safe_advance` and `run_scenes` to run concurrently (both calling `DoSingleTick()` every frame) or step ticks inside an open `jawa/session`.
   - **Fix:** Call `JawaBenchHands.Busy` and `RefuseArm(...)` unconditionally in both tools before checking `until`.
7. **`jawa/run_scenes` silently drops `shortWhy` and returns `PASS` when `stepped == want`**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneRunnerTools.cs:302-314, 338` + `JawaBenchSceneRunnerCore.cs:286-296`
   - When `cond` hits on tick 50 but fails to close within 75 s, line 311 sets `shortWhy` and line 312 sets `want = stepped`; or when `cond` fails (`unknown`/`error`/`budget`/`aborted`) on the final tick, `stepped == want`. `SR.ShortAdvance` checks `if (stepped >= wanted) return rows;`, silently dropping `shortWhy` and reporting `PASS`.
   - **Fix:** Only set `want = stepped` when `cond.Stage == "closed" && (cond.State == "hit" || cond.State == "done") && shortWhy == null`, and degrade rows whenever `shortWhy != null || stepped < wanted`.
8. **`JawaBenchVitals.Arm` treats `row == null` as a renewal (`null == null`), leaking prior triggers/history into new runs**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs:110-122` + `JawaBenchVitalsTools.cs:42, 243`
   - `safe_advance` auto-arms with `Row = null`; a later explicit `jawa/vitals(action="arm")` omitting `row` evaluates `Armed && Row == row` (`null == null` -> `true`) and skips clearing `Latch`, `Clock`, `Modals`, `Prev`, `_threats`, `Tombs`, and `_specimenLost`.
   - **Fix:** `bool renew = Armed && !string.IsNullOrEmpty(row) && Row == row;`.
9. **`WaitForGameTicks` uses synthetic `elapsedMs += pollMs` instead of wall time, stretching 10 s waits to 60–210+ s under slow frames**
   - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWait.cs:27, 35, 38, 41`
   - Nearly all callers pass `clock = null`. On slow frames where `MainThread.InvokeAsync` takes 500–2000 ms, each iteration adds only `pollMs` (100 ms) to `elapsedMs`.
   - **Fix:** Use `var sw = clock ?? Stopwatch.StartNew();`, compare `sw.ElapsedMilliseconds >= (long)timeoutSeconds * 1000L`, and return `(int)sw.ElapsedMilliseconds`.
10. **`SafeAdvance` reads non-volatile `SA.Cur` off main thread after `await`, and `timeoutMs = 0` caps `MaxWallS` at 60 s**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitalsTools.cs:214, 250, 260-266` + `JawaBenchVitals.cs:806`
    - `var run = SA.Cur;` executes after `await` on the thread pool (can observe a subsequent advance if the first finished immediately). Also fire-and-forget `timeoutMs = 0` lowers `MaxWallS` from 1200 s to 60 s.
    - **Fix:** Capture `run = SA.Cur;` inside the main-thread lambda, mark `SA.Cur` `volatile`, and keep `MaxWallS = 1200` when `timeoutMs == 0`.
11. **`jawa/run_scenes`: releases `StepOwner` before `SuiteEnd`, calls `TicksGameSafe()` off main thread, and `SceneDispatch` ignores `cancellationToken`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneRunnerTools.cs:174-202, 384`
    - A second runner can start `SuiteBegin` before the first's `SuiteEnd` restores settings; `TicksGameSafe()` off main thread races with game unload; cancelled RPCs hang up to 10 min in `SceneDispatch`.
    - **Fix:** Release `StepOwner` after `SuiteEnd`; read `ticksGame` inside the `SuiteEnd` main-thread callback; pass `cancellationToken` to `Task.Delay(wait, ct)`.
12. **`JawaBenchCalmProfile.Rearm` leaves a 2.5 s (or indefinite) stale `Armed=true` & `DebugSettings=false` window after load (including into CAMPAIGN saves)**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs:68-89, 268-283`
    - On load, `Rearm()` returns early for 2.5 s (or indefinitely if `LoadedSave == null`) *before* putting back old entries, leaving `DebugSettings` switches disabled and reporting Game 1's `HELD` status on Game 2.
    - **Fix:** Put back old-game entries immediately on the first frame `!ReferenceEquals(Current.Game, S.Game)` is seen.
13. **`SceneRun.Settle()` samples the *new* game as the *old* run's `"last"` rows after `State == "epoch"`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTickCore.cs:389-407`
    - Unconditionally runs `Sample(tick, "last", true)` and `Cast.Reconcile(...)` even when `State == "epoch"` (game replaced).
    - **Fix:** Skip lines 398–405 when `State == "epoch"`.
14. **Uncaught `asm.GetTypes()` in `SettingsWriteRefusal` crashes `jawa/mod_settings_field(action="set")` & `jawa/session(overlay=...)` on mods with unloaded soft dependencies**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldTools.cs:151-155`
    - Runs eagerly even when `typeof(ModSettings).IsAssignableFrom(settingsType)` is already `true`, throwing unhandled `ReflectionTypeLoadException` on small-list test runs.
    - **Fix:** Short-circuit on `derives` first and catch `ReflectionTypeLoadException`.
15. **`jawa/set_faction_relation` calls `Faction.SetRelationDirect` on goodwill-bearing factions, failing when `kind` is passed alone and logging red `Log.Error` even with `goodwill`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs:6594-6646` (lines 6627–6629)
    - In RimWorld 1.6, `SetRelationDirect` logs `Log.Error` and returns without changing `kind` when both factions `HasGoodwill` (trips zero-error checks even when `goodwill` already succeeded).
    - **Fix:** Mirror `JawaBenchWorldTools.cs:3900-3935` (`faction_relations_set`).
16. **Strong-reference memory leaks of `Map` and `Game` across reloads (`_mapAtLoad`, `JawaReviewLabel.Game`, `AwarenessCore.GameKey`, `TpsSampler`/`TpsLifecycle`)**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs:47, 63, 103, 164, 169-178, 227` (plus `JawaBenchAwarenessCore.cs:326, 338-351`, `JawaBenchTpsSampler.cs:87, 448`, `JawaBenchTpsLifecycle.cs:19`)
    - `_mapAtLoad = Find.CurrentMap;` is set on every in-game load and **never cleared**, pinning the entire previous `Map`/`World`/`Game` in the Mono heap across every reload cycle even when zero review labels are used.
    - **Fix:** Null `_mapAtLoad` in `TryPendingSidecar()`, use `WeakReference` or `GameEpoch` for retained game refs.
17. **`jawa/load_stall_probe` `topThreads` always returns empty `[]` silently on Unity Mono**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLoadStallProbe.cs:182-203`
    - Iterates `Process.GetCurrentProcess().Threads` (all `null` entries on Unity Mono, as already documented in `JawaBenchStallDump.cs:196-198`) and swallows every `NullReferenceException` in `catch { }`.
    - **Fix:** Reuse `JawaBenchStallDump.NativeThreads()` (Toolhelp32 + `GetThreadTimes`).
18. **`JawaBenchEventRecorder` (`jawa/damage_log` & `jawa/thing_lineage`) never resets or scopes events across game reloads**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs:138-144, 1095-1173, 1219-1316`
    - Reloading a save at the same tick with identical `ThingID`s mixes Run 1's damage/kill/destroy history into Run 2's queries (`jawa/thing_lineage` has no `clear` action).
    - **Fix:** Clear both rings when `JawaBenchCompanionSafety.Epochs.For(Current.Game)` advances and include `epoch` in outputs.
19. **`jawa/drain_log` enumerates `Verse.Log.Messages` without `Verse.Log.logLock` (or `try/catch`)**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs:2000-2033` (line 2012)
    - Concurrent logging from any background thread throws unhandled `InvalidOperationException: Collection was modified`.
    - **Fix:** Snapshot under `Verse.Log`'s `logLock` via `Monitor.TryEnter` (matching `JawaBenchSessionHealth.cs:133-171`).
20. **`JawaBenchNullTextureProbe` is armed unconditionally (including CAMPAIGN) and captures a full `StackTrace` per null `GUI.DrawTexture` call with no rate limit**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchNullTextureProbe.cs:55, 129-150, 234-259` + `JawaBenchInit.cs:146`
    - On a null-texture flood (19k+ calls documented in file header), calls `new StackTrace(1, false)` before checking `ByStack.Count >= MaxStacks`, amplifying warning floods into multi-second main-thread UI stalls even in CAMPAIGN.
    - **Fix:** Disarm by default in CAMPAIGN and cap stack captures per second / total while still incrementing `NullCalls`.
21. **`jawa/fire_raid` omits `JawaBenchAwareness.BridgeBegin("jawa/fire_raid")`**
    - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs:627-629`
    - Causes raids fired via `jawa/fire_raid` to report `ourInvolvement: "unknown"` in `jawa/pawn_origin` / `jawa/thing_explain` (unlike `jawa/fire_incident` / `jawa/raid_shape_fire`).
    - **Fix:** Wrap `TryExecute` in `BridgeBegin`/`BridgeEnd`.

### Low / No-Impact Findings — Bridge C# *(likely not significant due to low impact or frequency)*
- `JawaBenchSceneTickCore.cs:139` / `JawaBenchSceneTick.cs:123`: non-volatile `SceneRun.Stage` read across threads (`LockHolder()` reads it twice); `Settle()` lines 408–422 don't put `Stage = "closed"` in `finally`.
- `JawaBenchModHooksCore.cs:42-43, 206-233, 284-330` & `JawaBenchModHooks.cs:35-48`: `StaleAtArm` always stays `0` because `Leave()` clears sinks before counting; `Prove`/`Reset` don't track `scope`; `digest` returns `success: true, []` on unknown `mod`.
- `JawaBenchPatchSwitch.cs:171-186, 264-300`: `Arm` adds to `PatchCounted`/`Calls` before `counter.Patch` succeeds; `action="arm_count"` skips `SaveRefusal()`/`SettingsDriver()`.
- `JawaBenchCalmProfile.cs:244-256, 446` & `JawaBenchCalm.cs:82, 139-148, 338`: `ClearSite` double-destroys manhunter wild predators; calm leases pause on Main Menu (`Root_Play.Update` stops); `renew` silently falls back on negative/`NaN` `minutes`; `Calm.Apply` overwrites `AW.Wild.By` even when already held by `calm_profile`.
- `JawaBenchVitals.cs:233-248, 827-848`: `EndedByScene` not checked before `DoSingleTick` (1 extra tick if `scene_slice` cancels a `safe_advance`); `EnsureTickHook` latches `KCoverage` while disarmed.
- `JawaBenchTpsWriter.cs:447, 462-497`: `Prune` `MetaRe` doesn't match `stall_<session>_<NN>.json` (live session's stall dumps aren't pinned).
- `JawaBenchTpsProfiler.cs:157, 184, 211-229`: `TlPre` runs `TlCat`/`StallProbe.Enter` before `OnMain()`; non-atomic `Stages.CountSkip()`.
- `JawaBenchFirstExceptionCore.cs:59-80`: `Repeats` stays `1` on `firstError` and cross-window `window.firstException`.
- `JawaBenchTpsTier.cs:205, 215, 328, 336` & `JawaBenchTpsTierCore.cs:484-504`: mixed `Interlocked`/plain increments on diagnostic counters; `.jsonl.gz.tmp` leaked on IO failure.
- `JawaBenchAwarenessTools.cs:162, 171, 241-253, 290`: `IncidentJournal` reads `Snapshot()` without `lock (AW.Rec.Gate)`; `AllPawnsEverywhere`/`ThingExplain` lack `Find.Maps == null` guard on main menu.
- `JawaBenchAllocProbe.cs:86, 216-221, 442`: stale `"running"` status after paused expiry; chained `GC.Collect` overloads overcount `_explicitCalls`; `calibrate` ungated in CAMPAIGN.
- `JawaBenchTpsLifecycle.cs:68-73`, `JawaBenchTpsSampler.cs:800`, `JawaBenchLogAutoOpenSuppress.cs:51, 172`, `JawaBenchHookGuard.cs:83`: minor ordering/volatile/atomic nitpicks; `log_autoopen_suppress action=testerror` not campaign-gated.
- `JawaBenchJobTrace.cs:113-152`: `action="arm"` not in `CampaignDenied`; `JawaBenchRunLockCore.cs:43, 62-63`: `damage_log action=status` omitted from `ReadActions`; `drawn_positions` in `Reads` despite `autoSettle="on"|"off"` toggle; `telemetry_mark dump=true` in `Reads`.
- Missing `Enum.IsDefined` after `Enum.TryParse`/`Parse` on numeric strings (`JawaBenchTerrainTools.cs:5724`, `JawaBenchBatchReadTools.cs:96`, `JawaBenchSceneTick.cs:294`, `JawaBenchModSettingsFieldTools.cs:140`, `JawaBenchHands.cs:676`); `JawaBenchStaticCallArgsCore.cs:40-46` rejects combined `[Flags]` enums.
- `JawaBenchMapTools.cs:933-938` (`build_batch` doesn't check `stuffDef.IsStuff` before clearing cells); `JawaBenchTerrainTools.cs:1060-1070, 2238-2286, 4599-4611` (`destroy_batch` misattributes readBack failure to `"0 cell(s) were off-map"`; `spawn_pawn` leaves `GenSpawn.Spawn` outside per-pawn `try`; `send_letter` lacks `Find.LetterStack` null check and silently falls back on bad `letterDef`); `JawaBenchGroupTools.cs:771` (`settlement_attack` lacks `Find.WorldObjects` null check); `JawaBenchTypeVisibilityTools.cs:89-165` (off-main-thread static list reads); `JawaBenchHands.cs:464-477` (`VerseHost.TypeOf` fallback ignores `ReflectionOnly`); `JawaBenchDeviationCore.cs:234` (`SaveDirty = false` on clean-save load while overlay active).
