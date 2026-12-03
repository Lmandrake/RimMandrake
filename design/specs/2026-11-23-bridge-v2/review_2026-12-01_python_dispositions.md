# Bridge Deep Review (2026-12-01) — Python Side Dispositions (Part 2A)

- **Ticket:** `RIMMANDRAKE_FIX_BRIDGE_REVIEW_PYTHON_FINDINGS_UNREAD_SINCE_DEC_ONE`
- **Source report:** `infrastructure/agents/outside_review/bridge_review/00_synthesis.md` Part 2A (plus `01_python_control_orchestration.md` and `02_python_driver_scene.md`), written 2026-12-01 01:46 AM PST on `origin/outside-review/BRIDGE_COMPANION_DEEP_REVIEW` (identical to the copy on `main`).
- **Audited against `main` on:** 2026-12-02 (starting at `5b9da092910`, offline with fakes; no game claimed or touched).
- **Prior work found on `origin/main`:** Before this run started, item `RIMMANDRAKE_FIX_BRIDGE_FAULTS_GEMINI_DEEP_REVIEW_FOUND_SIGNIFICANT_ONES` (closed 2026-12-02T01:05:18Z at `dd76f7292768`, verdicts in `infrastructure/agents/outside_review/bridge_review/verdicts.md`) already landed five Python fix commits on 2026-12-01: `b689d8709b47`, `980a871c9598`, `3cc27dffd970`, `a80b56ec9ccd`, and `6bfd55f59698`.
- **Verification of this run:** Every one of the 26 findings was filtered directly against current source code, caller reachability, and offline selftests (19 selftest files via `run_selftests.py`, plus `northstar_driver/selftest.py`, `load_session.py --selftest`, `tool_snapshot_guard.py --pair`, `selftest_second_game_sites.py`, and `selftest_tool_metadata_stale.py` — all GREEN). Three concrete gaps that survived at 10:00 AM PST 2026-12-02 were reproduced red-first and fixed in `d6795e2c394c` and `a8a9939289f8`.

## Summary Counts by End

| End | Count | Findings |
| --- | ---: | --- |
| `gone` (already fixed on `origin/main` prior to 10:00 AM PST 2026-12-02) | 23 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 25 |
| `fixed` (live remainder at 10:00 AM PST 2026-12-02, fixed test-first in this run) | 2 | 22 (pipe-hold bypass on ArchBig launch), 24 (`descends`/`known` fail-closed + `companion_stage.py status` shared inbox) |
| `handed on with evidence` | 1 | 26 (latency & lineup gone in `6bfd55f59698`; side catch `LeaningScrub/validation.py:2239` blocked by owner hold on `LeaningScrub`) |
| `unreachable` | 0 | — |
| `not worth the touch` | 0 | — |

## False Passes / Hold Bypasses Still Live at 10:00 AM PST 2026-12-02

- **Finding 22 (`src/RimMandrake/bridgetools/launch_ready.py`):** `RealEnv.launch()` checked `bridge_refusal` (driver lock) on ArchBig but skipped `game_instance.hold_refusal(game_instance.DEFAULT)` (`./pipe off game:ArchBig`) before calling `game_instance.fire_a()`, allowing a launch while ArchBig was down and pipe-held. Fixed test-first in `d6795e2c394c` (`selftest_launch_ready.py` 30/30).
- **Finding 24 (`src/RimMandrake/Utils/testq/companion_stage.py` & `src/RimMandrake/bridgetools/companion_identity.py`):** `companion_stage.py status` still checked `want in got.values()` and returned exit `0` when only Steve1's game copy matched while the shared `inbox` (required by Steve2) was stale; and `companion_identity.descends()` / `known()` still let `subprocess.TimeoutExpired` / `OSError` escape uncaught instead of failing closed (`False`). Fixed test-first in `a8a9939289f8` (`selftest_companion_stage.py` and `selftest_tool_metadata_stale.py`).

*(All other false passes flagged in the brief — Findings 15, 16, 19, 25, 8, 18, 20, 21 — were already fixed on `origin/main` on 2026-12-01 and verified green in code and offline selftests.)*

---

## Finding-by-Finding Dispositions (Priority Order)

### Group 1 — False Passes and Silent Wrong Targets (15, 16, 19, 25, 8, 18, 20, 21)

#### 15. `live_session.py` deploy rc=1 as success, Game A `fire_a()` hold bypass, `stop_game` & `bridge who --host`
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/northstar_driver/live_session.py` is reachable CLI tooling). Line 155 requires `if rc != 0: sys.exit(...)`; line 98 calls `game_instance.launch(game)` (enforcing `hold_refusal` and Steam check); lines 64–68 catch `(Blind, Refused)` and check `rc != 0`; lines 135–136 pass `*game_instance.bridge_host_args(game_instance.current())` to `cli.py bridge who`.
- **Concrete case:** A failing `deploy_custom_mods.py --apply` (exit 1) or a `pipe off game:ArchBig` hold previously let a live north-star run proceed against stale mods or a held game.
- **End:** `gone`
- **SHA:** `3cc27dffd970` (verified via `selftest_live_session_launch.py` PASS)
- **Live check owed:** None (offline launch/stop/deploy-rc tests cover the Python control flow).

#### 16. `northstar_driver/preflight.py`: four false-GREEN / broken checks
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/northstar_driver/preflight.py`, reachable from north-star runs). `check_area_clear` reads `t.get("def")` and refuses incomplete `isCompleteList` / unreadable rows as `UNMEASURED`; `check_paused` reads `rimbridge/get_bridge_status` `state.paused` (bool) alongside the tick delta; `check_deployed` checks extra stale `.xml`/`.dll` files in `deployed_dir` and marks unreadable files `UNMEASURED`; `check_dev_god` never downgrades `FAIL` to `UNMEASURED` and keeps re-read errors `UNMEASURED`; `check_loaded_not_zombie` maps `map_info` transport errors to `UNMEASURED`; `_package_id()` strips `_steam`.
- **Concrete case:** Live `jawa/list_things` returns `"def"` (not `"defName"`), a lagging unpaused game shows equal ticks over 150 ms, and a deleted repo `.xml`/`.dll` left in `Mods/` still loads into RimWorld.
- **End:** `gone`
- **SHA:** `3cc27dffd970` (verified via `northstar_driver/selftest.py` PASS)
- **Live check owed:** `LIVE CHECK OWED: python.exe src/RimMandrake/Utils/rimbridge_client.py --yes-i-know-this-is-live --call jawa/list_things --json '{"rect":"0,0,10,10"}' && python.exe -c "import sys; sys.path.insert(0,'src/RimMandrake/Utils'); from northstar_driver import preflight, session; s=session.FastSession(focus=False); s.connect(); print([c.as_dict() for c in (preflight.check_paused(s), preflight.check_area_clear(s,'0,0,10,10'))])"`
- **Live check result (2026-12-02, ArchSmall):** PASS. The owed command called `FastSession.open()`, which does not exist (AttributeError). The command above now calls `connect()`. `jawa/list_things` returned `"def"` rows. `check_area_clear` named the 15 plants in `0,0,10,10` (FAIL), and with an allow list it named only the one def left out. `check_paused` read PASS paused (1 → 1), FAIL unpaused (60 → 70), and PASS paused again.

#### 19. `preflight_bridge.py`: `c_bridge_lease`, `intended()`, `c_def_lint`, scratch races
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/preflight_bridge.py`, reachable CLI/preflight). `c_bridge_lease` checks `EX_BLIND` -> `UNM`, `EX_HIS` -> `FAIL`, and `EX_HELD` -> `PASS` only when `r.get('mine') or game_lock.mine(r['game'])[0] == EX_FREE`; `intended()` raises `ValueError` on `missing or refusals`; `c_def_lint` resolves `intended(ctx)` directly, isolates output in `tempfile.TemporaryDirectory(dir=SCRATCH, prefix="def_lint_")`, and maps `UNMEASURED` checks / non-zero exit to `UNM`; `deployed_trees` isolates `emit_req.json` in `tempfile.TemporaryDirectory`.
- **Concrete case:** A `BENCH` run or empty `RIMFLOW_SEAT=""` running preflight while another `BENCH` run or `OWNER` held ArchBig, or `./pipe off game:ArchBig`, previously passed `O02`; `--tier full --only O14` linted live `ModsConfig.xml`.
- **End:** `gone`
- **SHA:** `a80b56ec9ccd` (verified via `selftest_preflight_bridge.py` PASS)
- **Live check owed:** None (offline unit tests exercise all lock/tier/tempdir branches).

#### 25. `bridgetools/load_session.py`: nonexistent `currentMapReady`, exact tool count `== 26`, false-PASS on failed calls, leaked `debugRotLocked`
- **Status vs code of now:** Gone (`src/RimMandrake/bridgetools/load_session.py`, reachable live session script). `playable()` checks `programState == "Playing"`, `automationReady is True`, `not longEventPending`, and `jawa/map_info` (`success is True` and `mapId is not None`); `run()` returns `False` on census/playable failure and `main()` exits `2`; `census()` checks required subset `set(EXPECTED_TOOLS) - names`; `i_factions()` and `i_cherry_picker()` check `ok(r)` and record `ERROR` on failure; `facing_shot()` unlocks rotation in `finally:`.
- **Concrete case:** Live `get_bridge_status` has no `currentMapReady` key (always aborting early with exit 0) and failed `jawa/list_factions` / `jawa/drain_log` calls previously recorded `PASS`.
- **End:** `gone`
- **SHA:** `6bfd55f59698` (verified via `load_session.py --selftest` OK)
- **Live check owed:** `LIVE CHECK OWED: python.exe src/RimMandrake/bridgetools/load_session.py --phase any --settle 0` (against a disposable quicktest map).
- **Live check result (2026-12-02, ArchSmall):** PASS. The run did not exit early: it ran all 48 items to exit 1. A0 census PASS (27 tools). A1 faction census PASS (19 factions). The 11 FAIL rows name defs of mods that are not on the 21-mod list. The run wrote `observed/<date>_load_session.md` into the read-only mirror; that is a polish line in `infrastructure/agents/outside_review/bridge_review/polish.md`.

#### 8. `bridge_concurrency_guard.own_endpoint()` ignores `RM_GAME_INSTANCE` / `game_instance.port()`
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/bridge_concurrency_guard.py`, reachable from `rimbridge_client.py`). Lines 74–82 resolve default port via `game_instance.port()` when `GABP_SERVER_PORT` is unset.
- **Concrete case:** A process running on ArchSmall (`RM_GAME_INSTANCE=b`) without explicit `GABP_SERVER_PORT` previously guarded port 5174 (ArchBig) instead of 5175 (ArchSmall).
- **End:** `gone`
- **SHA:** `980a871c9598` (verified via `selftest_bridge_concurrency_guard.py` PASS)
- **Live check owed:** None.

#### 18. `game_lock.py`: inherited cross-game bypass, `aim_env("a")` deleting `RM_GAME_USERDATA`, Windows `pipe_hold()` fail-open, `release()` missing `expect=cur`
- **Status vs code of now:** Gone (`src/RimMandrake/rimflow/game_lock.py`, core driver lock). `run()` requires `inherited_game == g`, rejects `seat == "OWNER"`, and runs `_admission(...)` on inherited fast-path; `aim_env("a", env)` restores both `RM_GAME_LOGDIR` and `RM_GAME_USERDATA` from `RM_GAME_A_*` (exported by `game_instance.env()`); `pipe_hold()` delegates to `_pipe_hold_wsl(g)` under Windows `python.exe` without `RM_CONTROL_DB` and fails closed on errors; `release()` passes `expect=cur` through `host_guard.release()` and `driver_lock.release()` (`_ANY_LOCK` sentinel).
- **Concrete case:** Equal lock generations on ArchBig and ArchSmall allowed a child of Job A to run concurrently with Job B on ArchSmall; Windows `python.exe` saw `./pipe off game:<g>` as unheld.
- **End:** `gone`
- **SHA:** `a80b56ec9ccd` (verified via `selftest_game_lock.py`, `selftest_driver_lock.py`, `selftest_game_driver_readers.py` PASS)
- **Live check owed:** None (offline Windows/WSL fixtures cover all four paths).

#### 20. `bridgetools/build.py`: `bridge_holder()` fail-open, hardcoded Steam path in `aim()`, dropped `*_MOD_DIR` overrides
- **Status vs code of now:** Gone (`src/RimMandrake/bridgetools/build.py`, reachable companion build/deploy tool). `bridge_holder()` queries `game_lock.query(GAME, pipe=False)` and `game_lock.mine(GAME)` (no `fcntl` import, distinguishes concurrent `BENCH` runs, returns `"UNMEASURED: ..."` on blind/exception, and `plan_deploy` refuses `OWNER`, `UNMEASURED:`, and any foreign holder); `aim()` always sets `GAME_ROOT = gi._native(gi.game_dir(GAME))` including for `GAME == "a"`; `_REFERENCE_DIRS` carries all six `*_MOD_DIR` vars in both `build_staged()` and `build()` and stages repo-local fallbacks via `extra_dirs`/`late`.
- **Concrete case:** Windows `python.exe build.py --apply` failed to import `fcntl` and silently returned `None` (bypassing an `OWNER` hold); another `BENCH` run matched `_my_seat() == "BENCH"` and deployed under an active lock; Steve1 builds ignored `RM_STEAMAPPS`.
- **End:** `gone`
- **SHA:** `a80b56ec9ccd` (verified via `selftest_build_deploy.py` PASS)
- **Live check owed:** None.

#### 21. `companion_grant.py`: hardcoded ArchBig WSL path and JSON parser desync from C# `JawaBenchSafetyCore.Parse()`
- **Status vs code of now:** Gone (`src/RimMandrake/rimflow/companion_grant.py`, reachable from `rimflow next` and `ops_watch`). `profile_path()` resolves `game_paths.LOCALLOW` when `RM_GAME_USERDATA`, `RM_GAME_INSTANCE`, or `os.name == "nt"` is set; `_flat()` rejects nested dicts/lists, duplicate keys, and non-finite floats; `_valid_expiry()` checks ISO-8601 string; `campaignSaves` must be `str`.
- **Concrete case:** SteveDesktop (`RM_GAME_USERDATA` under `sjlewis`) and ArchSmall (`RM_GAME_INSTANCE=b`) read the wrong path; `"campaignSaves": ["x"]` or `"expiresUtc": null` read `OK` in Python while C# forced `CAMPAIGN`.
- **End:** `gone`
- **SHA:** `a80b56ec9ccd` (verified via `selftest_companion_grant.py` PASS)
- **Live check owed:** None.

---

### Group 2 — Leaks That Wedge a Game or Lock (11, 12, 13, 14, 4)

#### 11. `scene.py`: orphaned C# `jawa/session` on open/close failure, `end_session` recovery & drain
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/scene.py`, core scene library). `self._insession = True` is set before `action="open"` (recording `self._lost_session_open` on `ReplyLost`); `_put_back` runs `forget()` only if `end_session` succeeded; `end_session()` queries `s._hand_state()` even when `RM_SCENE_STATE["session"]` is `None`, waits for `stage == "closing"` to drain via `_end_hand("abort", ...)`, checks `quiet_site release` `success`, and guards `s.bridge.close()` in `try...finally` before `W.lock_release`.
- **Concrete case:** A `ReplyLost` on `jawa/session action="open"` or `end_session` timeout previously cleared `RM_SCENE_STATE` while leaving C# `Core.Cur` open for 600 s, and `scene.py end-session` exited `0` without aborting or draining it.
- **End:** `gone`
- **SHA:** `980a871c9598`, `3cc27dffd970` (verified via `selftest_scene_library.py` PASS)
- **Live check owed:** `LIVE CHECK OWED: python.exe src/RimMandrake/Utils/scene.py end-session <free_game>` (after an induced/orphaned session state on a disposable game).
- **Live check result (2026-12-02, ArchSmall):** PASS. A scene session was opened by `scene.open("ArchSmall")` in a process that then died by `os._exit` (session S1 open, driver `scn_c06de62b476d`). `scene.py end-session ArchSmall` printed "ended session scn_c06de62b476d (script); the game's session: aborted" and exit 0. `jawa/session state` read `stage aborted`.

#### 12. `scene.py`: `_put_back` aborts cleanup if `put_back_stations` raises uncaught exceptions
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/scene.py:646-652`). `step()` catches `except Exception as e:`, preventing `scene_stations.Refused`, `ValueError`, `KeyError`, or `StopIteration` from aborting `end_session`, `forget`, `uncalm`, `bridge.close()`, or `unlock`.
- **Concrete case:** A corrupted or replaced stage file during `close()` caused `put_back_stations` (first cleanup step) to leak the C# session, calm lease, socket, and driver lock.
- **End:** `gone`
- **SHA:** `980a871c9598` (verified via `selftest_scene_library.py` PASS)
- **Live check owed:** None.

#### 13. `scene.py`: raw `CallFailed`/`ReplyLost` escape `_wait`/`s.run`/`state`/`cancel_run`/`_take`/`end_session` without receipts
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/scene.py`). `state`, `cancel_run`, and `run` (covering `_play` and `_wait`'s `self.hand.cancel`) catch `(Fault, CallFailed, ReplyLost)` and route through `_fault_receipt(rec, e)` (writing the receipt and converting to `Fault("COULD_NOT_LOOK")`); `_catalog()` wraps `bridge.tools()`; `attach()` converts `(CallFailed, ReplyLost)` to `Fault("COULD_NOT_LOOK")`.
- **Concrete case:** When RimWorld hung mid-run and `_wait` timed out calling `self.hand.cancel`, raw `ReplyLost` escaped `Session.run`, dropping the receipt and exiting `1` instead of `2` (`COULD_NOT_LOOK`).
- **End:** `gone`
- **SHA:** `980a871c9598` (verified via `selftest_scene_library.py` PASS)
- **Live check owed:** None.

#### 14. `scene.py`: `open()` and `attach()` call `s._finish(rec)` outside cleanup `try/except BaseException`
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/scene.py:161-176, 1369-1382`). Both `open()` and `attach()` execute `s._finish(rec, ...)` inside the `try:` block before `except BaseException: ... s._put_back(); raise`.
- **Concrete case:** An `OSError`, `RmDataRootUnset`, or `KeyboardInterrupt` inside `_finish()` leaked the driver lock, C# session, calm lease, and bridge socket because `s` was never returned to the caller's `with` block.
- **End:** `gone`
- **SHA:** `980a871c9598` (verified via `selftest_scene_library.py` PASS)
- **Live check owed:** None.

#### 4. `clockgate.Supervisor._run()` watchdog skips `kill_worker()` whenever `on_expire()` raises
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/modcheck/clockgate.py:680-690`). `self.on_expire()` is wrapped in its own `try/except Exception as e: self.error = e`, followed unconditionally by `if self.kill_worker is not None: self.kill_worker()`.
- **Concrete case:** When RimWorld was hung (the exact case the watchdog exists for), `on_expire()` failed trying to pause the bridge and raised, skipping `kill_worker()` so the worker stayed wedged indefinitely.
- **End:** `gone`
- **SHA:** `b689d8709b47` (verified via `selftest_clockgate.py` PASS)
- **Live check owed:** None.

---

### Group 3 — Transport Faults (1, 2, 3, 5, 6, 7, 9, 10)

#### 1. `RimBridge.call("rimworld/step_game_ticks")` fast-path drops `RESERVED_ARGS`, skips `check_params`, ignores `timeoutMs`, changes return shape
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/rimbridge_client.py:1462-1492` + `src/RimMandrake/Utils/tickburst_step.py:93-112`). Fast-path runs `check_params()`, forwards `RESERVED_ARGS` on every non-status call, passes `timeout_ms` through `TS.advance()` -> `cg.advance_chunk()` with a monotonic deadline, and normalizes envelope shape via `_rewrap()`.
- **Concrete case:** A large `step_game_ticks` with `expectMapId` or a typo'd parameter silently dropped the guard/check and returned an unwrapped dict.
- **End:** `gone`
- **SHA:** `b689d8709b47` (verified via `selftest_rimbridge_client_rough_edges.py` PASS)
- **Live check owed:** None.

#### 2. `clockgate.advance_chunk()` requests up to 250 s server `timeoutMs` without raising socket timeout, ignores `pause_first=False`
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/modcheck/clockgate.py:354-371` + `src/RimMandrake/Utils/rimbridge_client.py:1514-1545`). `rimbridge_client._call_one()` raises `call_timeout` above `server_ms / 1000 + connect_timeout` for `jawa/safe_advance` (`action="start"`), clamping both to remaining `RIMBRIDGE_CALL_DEADLINE`; `advance_chunk()` routes `pause_first=False` to legacy `rimworld/step_game_ticks`.
- **Concrete case:** A 90–250 s `jawa/safe_advance` on a 30 s default client socket timed out early and stranded an `INDETERMINATE` marker while RimWorld kept advancing.
- **End:** `gone`
- **SHA:** `b689d8709b47` (verified via `selftest_rimbridge_client_rough_edges.py` and `selftest_clockgate.py` PASS)
- **Live check owed:** None.

#### 3. `clockgate.has_safe_advance()` permanently caches `False` on any transient error
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/modcheck/clockgate.py:155-170`). Only `True` is cached on `session._safe_advance_ok`; exceptions or non-ok replies return `False` for that call without poisoning subsequent probes.
- **Concrete case:** One busy-frame timeout on the first `jawa/safe_advance(action="status")` downgraded every later advance in the session to slow 1-tick-per-frame stepping.
- **End:** `gone`
- **SHA:** `b689d8709b47` (verified via `selftest_clockgate.py` PASS)
- **Live check owed:** None.

#### 5. Raw `OSError`/`ConnectionResetError` (`WinError 10054`) escapes `_send()`/`_fill()` without closing socket or wrapping in `RimBridgeError`
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/rimbridge_client.py:1227-1229, 1279-1285`). Both `_send()` and `_fill()` catch `OSError`, call `self.close()`, and raise `RimBridgeTransportError` (subclass of `RimBridgeError` and `ConnectionError`).
- **Concrete case:** A Windows socket reset during `_settle_load_ready()` crashed the settle poll loop with an unhandled `ConnectionResetError` instead of polling cleanly.
- **End:** `gone`
- **SHA:** `b689d8709b47`, `980a871c9598` (verified via `selftest_rimbridge_client_rough_edges.py` PASS)
- **Live check owed:** None.

#### 6. `_journal_settle()` picks `min(mine)` across `[t - 2s, now]`, mis-attributing a prior completed call to a later lost call
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/rimbridge_client.py:750-764`). Markers record `sent_after` float timestamps; `_journal_settle()` requires `exact` sub-second bounds and a unique match (`len(mine) == 1 and exact`), leaving ambiguous or whole-second multi-call windows unresolved instead of settling them as `"applied"`.
- **Concrete case:** Call #1 completed at `T-1s` and call #2 of the same tool at `T` timed out/never arrived; `min(mine)` matched call #1 and wrongly marked call #2 `"applied"`.
- **End:** `gone`
- **SHA:** `b689d8709b47` (verified via `selftest_bridge_reconcile_read.py` PASS)
- **Live check owed:** None.

#### 7. `_settle_load_ready()` does not clamp `self.timeout` on `get_game_info`/`map_info` polls to remaining budget
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/rimbridge_client.py:1645-1680`). `poll()` temporarily clamps `self._set_call_timeout(min(remaining, self.connect_timeout, full))` and restores `full` in `finally:`.
- **Concrete case:** A caller passing `timeout=600` for `load_game_ready` blocked up to 600 s on a single hung poll, blowing past the 180 s `LOAD_READY_WAIT_S` budget.
- **End:** `gone`
- **SHA:** `b689d8709b47` (verified via `selftest_load_ready_playing.py` PASS)
- **Live check owed:** None.

#### 9. `TimedTransport.call_many()` (pipelined mode) does not discard `self.rb.abandoned` replies, causing permanent TCP stream desync
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/northstar_driver/transport.py:130-149`). Pipelined `call_many()` tracks `pending = set(ids)`, discards `rid in abandoned`, closes the connection on unexpected IDs, and records timed-out batch IDs into `abandoned`.
- **Concrete case:** A late reply from an earlier timed-out call filled `got` one reply early, leaving the last batch reply unread on the wire and poisoning every subsequent `rb.call()` with `unexpected response id`.
- **End:** `gone`
- **SHA:** `980a871c9598` (verified via `selftest_pipecheck.py` PASS)
- **Live check owed:** None.

#### 10. `FastSession._open()` caches `self._transport` across `_reconnect()`, reusing dirty `RimBridge.buf`, stale `abandoned`, and stale token
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/northstar_driver/session.py:44-49` + `src/RimMandrake/Utils/rimbridge_client.py:1181-1184`). `FastSession._disconnect()` resets `self._transport = None` (when not injected) so reconnect resolves a fresh token and transport; `RimBridge.close()` clears `buf`, `abandoned`, `_param_index`, and `_safe_advance_ok`.
- **Concrete case:** Reconnecting after a mid-frame drop or game restart reused leftover bytes in `rb.buf` and a stale bridge token, immediately failing handshake.
- **End:** `gone`
- **SHA:** `980a871c9598` (verified via `selftest_pipecheck.py` PASS)
- **Live check owed:** None.

---

### Group 4 — Remaining Findings (17, 22, 23, 24, 26)

#### 17. `tool_schemas.py` & `tool_snapshot_guard.py`: schema drift corrupting `tool_schemas.json`
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/northstar_driver/tool_schemas.py` & `tool_snapshot_guard.py`). `supplement_csharp()` replaces companion entries from C# source instead of unioning (verified: `jawa/safe_advance` no longer holds the 7 deleted params, `jawa/cond_eval` no longer marks `tree` required, `jawa/cond_watch` is gone, `setBodyWaterM` honors `DefaultValue`); `tool_snapshot_guard.py` diffs `(parameters, required)` and removed tools (`--pair` exits 0).
- **Concrete case:** Editing or removing parameters on an existing C# `[Tool]` passed the pre-commit guard and left `tool_schemas.json` allowing calls with deleted parameter names.
- **End:** `gone`
- **SHA:** `3cc27dffd970` (verified via `selftest_tool_snapshot_guard.py` and `tool_snapshot_guard.py --pair` PASS)
- **Live check owed:** None.

#### 22. `launch_ready.py`: post-kill `Blind`, `start=None` `TypeError`, Step 5 `listener_pid` no retry & port 5174 fallback (+ ArchBig pipe-hold bypass)
- **Status vs code of now:** The three originally listed issues were fixed in `a80b56ec9ccd` (`_observe_processes` tolerating `Blind`, `_new_processes` guarding `start is not None`, Step 5 retry loop + `game_instance.port()` fallback). **However, one live hold-bypass gap remained at 10:00 AM PST 2026-12-02:** `RealEnv.launch()` checked `bridge_refusal()` (driver lock) on ArchBig but skipped `game_instance.hold_refusal(game_instance.DEFAULT)` (`./pipe off game:ArchBig`) before calling `game_instance.fire_a()`.
- **Concrete case:** Owner runs `./pipe off game:ArchBig` while ArchBig is down; `launch_ready.py` skips `kill_pid`, `bridge_refusal()` returns `None`, and `fire_a()` launches ArchBig past the owner's pipe hold.
- **End:** `fixed` (original items in `a80b56ec9ccd`; ArchBig pipe-hold bypass fixed test-first in this run)
- **SHA:** `a80b56ec9ccd`, `d6795e2c394c` (verified via `selftest_launch_ready.py` 30/30 and `selftest_second_game_sites.py` 0 failed; fresh reader landed follow-up `262c54885590` on launch-to-process cutoff)
- **Live check owed:** None (offline fake env + `selftest_second_game_sites.py` cover the launcher contract).

#### 23. `await_lifecycle.py`: `start=True` swallows fatal bridge errors & erases `startError`; `await_leaving(..., "playing")` false-PASS on `get_game_info` error
- **Status vs code of now:** Gone (`src/RimMandrake/Utils/await_lifecycle.py:131-180`). Fatal refusals (`DeadlineError`, `DriverHeldError`, `IndeterminateError`, `RetiredToolError`, `UnknownParameterError`, and `reply.get("success") is False`) return immediately with `startError`, `timeoutMs` is clamped to remaining `deadline_s`, and `start_error` is preserved on timeout; `await_leaving(..., "playing")` checks `ui.get("programState") == "Playing"` and waits through unreachable reads.
- **Concrete case:** Starting a proof while another driver held the lock burned 400 s and reported a bogus menu timeout; a transient `get_game_info` error during `load_game` caused `await_leaving("playing")` to false-PASS on the old map.
- **End:** `gone`
- **SHA:** `a80b56ec9ccd` (verified via `selftest_await_lifecycle.py` PASS)
- **Live check owed:** None.

#### 24. `testq/companion_stage.py` & `bridgetools/companion_identity.py`: `_READER` `OSError` -> `'absent'`, `want in got.values()` starving Steve2, uncaught git `TimeoutExpired`/`OSError`
- **Status vs code of now:** Most of Finding 24 landed in `a80b56ec9ccd` (`_READER` catches `FileNotFoundError` only; `decide()` checks `got.get("inbox") == want`; `srchash_at()` uses bounded `subprocess.run` with length/newline checks and catches `(OSError, SubprocessError, ...)`). **Two live remainders survived at 10:00 AM PST 2026-12-02:**
  1. `companion_identity.descends()` and `known()` (lines 133–145) still lacked `try/except (OSError, subprocess.SubprocessError)`, crashing fail-closed callers (`verdict(..., cover=True)` in `maturation.py` and `worker.py`) on git timeout/`ENOMEM`.
  2. `companion_stage.py status` (line 295) still returned exit `0` on `want in got.values()` when only `Steve1`'s game copy matched and the shared `inbox` (required by `Steve2`) was stale/absent. (`unready_at()` intentionally retains `want in got.values()` for Steve1 build-tied jobs as pinned by `selftest_companion_stage.py:100-112`.)
- **Concrete case:** A git `TimeoutExpired`/`ENOMEM` during `companion_identity.verdict(..., cover=True)` crashes `maturation.py` or `worker.py` instead of returning `STALE`; `companion_stage.py status` reports exit `0` (ready) while `Steve2` cannot deploy from a stale `inbox`.
- **End:** `fixed` (main fix in `a80b56ec9ccd`; remainders fixed test-first in this run)
- **SHA:** `a80b56ec9ccd`, `a8a9939289f8` (verified via `selftest_tool_metadata_stale.py` and `selftest_companion_stage.py` PASS; fresh reader PASS on `companion_identity.py` and landed TEST GAP commit `6e758c19ac88` on `selftest_companion_stage.py`)
- **Live check owed:** None.

#### 26. `bridge_latency.py`, `rimbridge_lineup.py`, and side catch `LeaningScrub/validation.py:2239`
- **Status vs code of now:** `bridge_latency.py` and `rimbridge_lineup.py` fixes are gone (landed in `6bfd55f59698`: explicit JSON `null` handling, accurate `terrainBenchCell` status when `--real` is off, guarded `finally:` restore, `mutation_timing` checking `success is True`, `rimbridge_lineup.py` returning exit `1` on failures and restoring god mode). **Side catch still live:** `src/RimMandrake/LeaningScrub/validation.py:2239` still calls nonexistent `"jawa/get_game_info"` instead of `"rimworld/get_game_info"`.
- **Concrete case:** Running `LeaningScrub/validation.py` calls `"jawa/get_game_info"`, which does not exist on the bridge.
- **End:** `handed on with evidence` — `LeaningScrub` is `HELD BY OWNER` (`mod_owner_hold.py show`: held 2026-11-16, *"Only Pyrelands as a biome mod right now"*; `CLAUDE.md` §Six biome mods are held by the owner forbids code/test edits while held). Switch line 2239 to `"rimworld/get_game_info"` when the owner lifts the `LeaningScrub` hold.
- **SHA:** `6bfd55f59698` (for `bridge_latency.py` and `rimbridge_lineup.py`; verified via `selftest_validate_before_destroys.py` PASS)
- **Live check owed:** `LIVE CHECK OWED: python.exe src/RimMandrake/Utils/bridge_latency.py -n 5 --label quicktest-check` (safe read/dryRun mode on a disposable map).
- **Live check result (2026-12-02, ArchSmall):** PASS. Exit 0. Four classes, 5 samples each, no failed reply: ping median 1.08 ms, get_game_info 1.87 ms, get_cell_info 2.17 ms, designator dryRun 6.03 ms. The workload was named (10 colonists, 31 pawns, tick 559).

---

## Consolidated `LIVE CHECK OWED` List

All four ran on 2026-12-02 on ArchSmall: 4 PASS. The result of each is beside its finding above.

1. Finding 16 (`northstar_driver/preflight.py`):
   `LIVE CHECK OWED: python.exe src/RimMandrake/Utils/rimbridge_client.py --yes-i-know-this-is-live --call jawa/list_things --json '{"rect":"0,0,10,10"}' && python.exe -c "import sys; sys.path.insert(0,'src/RimMandrake/Utils'); from northstar_driver import preflight, session; s=session.FastSession(focus=False); s.connect(); print([c.as_dict() for c in (preflight.check_paused(s), preflight.check_area_clear(s,'0,0,10,10'))])"`
2. Finding 25 (`bridgetools/load_session.py`):
   `LIVE CHECK OWED: python.exe src/RimMandrake/bridgetools/load_session.py --phase any --settle 0`
3. Finding 11 (`Utils/scene.py`):
   `LIVE CHECK OWED: python.exe src/RimMandrake/Utils/scene.py end-session <free_game>`
4. Finding 26 (`Utils/bridge_latency.py`):
   `LIVE CHECK OWED: python.exe src/RimMandrake/Utils/bridge_latency.py -n 5 --label quicktest-check`
