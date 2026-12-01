<!-- Source: Work Desktop read-only audit, 2026-12-01 01:45 AM PST, subagent c3872d95-3023-46bb-bddc-51eca7e7e770 (parent 347e25ee-32c3-4c4c-bf8c-10491d828bf8) -->

# Bridge Python Driver & Scene Library Audit (8 Files)

Line-by-line bug audit of the 8 Bridge driver & scene Python files in `/Users/mandrake/dev/RimMandrake`, cross-checked against `rimbridge_client.py`, `rimdrive/session.py`, `scene_world.py`, `scene_hands.py`, `scene_names.py`, `scene_stations.py`, `game_instance.py`, `deploy_custom_mods.py`, `tool_schemas.json`, and the C# Bridge tools in `src/RimMandrake/bridgetools/JawaBench.BridgeTools/`.

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py`

### Orphaned C# `jawa/session` on open/close failure, and `end_session` cannot recover it — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:561-566` (`Session._arm`):
    ```python
    r = self._look(hands.SESSION, action="open", driver=self.id, **args)
    if r.get("success") is not True:
        raise Fault(r.get("refused") or "SESSION_NOT_OPENED", ...)
    self._insession = True
    ```
    Unlike `self._calmed = True` (line 541, explicitly set *before* the call for lost replies) and `self._recorded = True` (line 558), `self._insession` is set *after* `action="open"` returns.
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:646-649` (`Session._put_back`):
    ```python
    if self._insession:
        step("arm", end_session)
    if self._recorded:
        step("arm", forget)
    ```
    If `end_session` raises `Fault` (caught by `step()`), `forget()` still runs and sets `RM_SCENE_STATE["session"] = None`, erasing the driver identity while the C# `jawa/session` stays `open`/`closing`.
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:1327-1350` (`end_session`):
    ```python
    d = s._get_state()
    rec = d["session"]
    if rec is None:
        print("%s: no session is open" % name)
        return 0
    ...
    if hands.SESSION in s._tools:
        r = s._look(hands.SESSION, action="abort", driver=rec.get("id"))
        did.append("the game's session: %s" % ("aborted" if r.get("success") is True else r.get("refused") or r.get("message")))
    ...
    d["session"] = None
    s._set_state(d)
    return 0
    ```
    1. When `d["session"] is None`, `end_session` never queries `jawa/session action="state"` (unlike `_identify:393-396` and `_take:943-944`), even though `_identify:399-402` explicitly tells the user to run `scene.py end-session <game>` when a C# session is open with no `RM_SCENE_STATE`.
    2. When `d["session"]` is present, `end_session` ignores `r.get("success")` on `action="abort"`, does **not** wait for `stage == "closing"` to drain to `"aborted"` (`JawaBenchHandsCore.cs:414` always returns `stage = "closing"` and finishes on a later `Frame()` after `Drained()`), unconditionally clears `RM_SCENE_STATE["session"] = None`, and exits `0` (even if `abort` or `quiet_site release` failed).
    3. In `finally:` (lines 1347-1350), `s.bridge.close()` is not wrapped in `try/except OSError`, so a close error skips `W.lock_release(letter)` and leaks the driver lock.
- **Concrete failure scenario:** A `ReplyLost` hits `jawa/session action="open"` during `scene.open` (or `end_session` times out during `s.close()`). `_put_back` clears `RM_SCENE_STATE["session"]` while C# `Core.Cur` stays open for 600 s. The next `scene.open()` refuses `SESSION_OPEN` and advises `scene.py end-session <game>`; running `end-session` prints `no session is open` and exits `0`, leaving the game blocked until the 600 s lease expires. Even when `RM_SCENE_STATE` is intact, running `end-session` followed immediately by `scene.open()` hits `SESSION_OPEN` (`stage == "closing"`) because `end-session` did not wait for drain.
- **Rationale:** Breaks live session teardown and the documented recovery CLI, wedging the game instance for up to 10 minutes or returning false exit 0.

### `_put_back` aborts all remaining cleanup if `put_back_stations` raises uncaught exception types — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:597-601, 644-661` (`Session._put_back`):
    ```python
    def step(phase, fn):
        try:
            out.append((phase, fn()))
        except (Fault, Refused, CallFailed, ReplyLost, OSError) as e:
            out.append((phase, "NOT PUT BACK: %s: %s" % ...))
    ...
    if self._stations and self.bridge is not None:
        step("stage", lambda: names.put_back_stations(self))
    ```
  - Cross-reference: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene_names.py:634, 637` calls `ST.Stage.from_json(text)` (which raises `scene_stations.Refused`, defined as `class Refused(Exception)` at `scene_stations.py:24` — **not** a subclass of `scene_core.Refused` — or `ValueError`/`KeyError`) and `next(x for x in stage.stations if x["id"] == sid)` (which raises `StopIteration`).
- **Concrete failure scenario:** A session takes a station, and before `close()` the live stage file is corrupted, truncated, or replaced by another load. `put_back_stations` is the *first* step of `_put_back` and raises `scene_stations.Refused`/`ValueError`/`StopIteration`, which `step()` does not catch. `_put_back` exits immediately, skipping `end_session`, `forget`, `uncalm`, `bridge.close()`, and `unlock` (leaking the driver lock, C# session, calm lease, and socket). In `Session.__exit__` (`scene.py:699`, which only catches `Fault`), this also masks the body's original exception.
- **Rationale:** Violates guaranteed teardown/unlock on exception and leaks every game and host lock.

### Raw `CallFailed` / `ReplyLost` escape `s.run`, `_wait`, `s.state`, `s.cancel_run`, `_take`, and `end_session` without receipts — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:571, 575, 959, 961`: `RunUntil(self._call, self.id)` and `Slice(self._call)` wrap `self._call` (raises raw `CallFailed`/`ReplyLost`), not `self._look` (converts to `Fault("COULD_NOT_LOOK")`).
  - Unwrapped call sites: `scene.py:912` (`_wait`: `self.hand.cancel(request)`), `scene.py:797` (`_play`: `self.hand.live()`), `scene.py:736` (`state`: `self.hand.live()`), `scene.py:742, 744` (`cancel_run`), `scene.py:937, 962, 964, 977` (`_take` / `_found_run`: `self.bridge.tools()`, `live()`, `cancel()`), `scene.py:1323` (`end_session`: `s.bridge.tools()`).
  - Contrast with `scene.py:792-794` (`Session.run` only catches `Fault` to write the receipt), `scene.py:1267-1273` (`accept` only catches `SystemExit`, `Fault`, `Refused`), and `scene.py:1428-1433` (`main` only catches `Refused`, `Fault`).
- **Concrete failure scenario:** RimWorld hangs mid-run; `_wait` sees no tick progress for `STALL_S` (60 s) and calls `self.hand.cancel(request)` at line 912. Because the game is hung, `cancel` times out and raises `ReplyLost`. `Session.run`'s `except Fault:` is bypassed: **no receipt is written** to `receipts.jsonl`, and `scene.py accept` crashes with an unhandled traceback (exit `1` instead of exit `2` `COULD_NOT_LOOK`), skipping the post-run tree check.
- **Rationale:** Breaks receipt accounting and exit-code semantics on the exact stall/disconnect failure path `_wait` exists to handle.

### `scene.open` and `scene.attach` execute `s._finish(rec)` outside cleanup `try/except`, leaking all resources on error — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:161-176` (`open`): `s.receipt = s._finish(rec, ...)` at line 175 runs *after* the `try/except BaseException` block that calls `s._put_back()`.
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:1303-1311` (`attach`): `s.receipt = s._finish(rec)` at line 1310 likewise sits outside `try/except BaseException`.
- **Concrete failure scenario:** Inside `s._finish(rec)`, `self.run_dir` resolves `rmpaths` (which raises `RmDataRootUnset` if misconfigured), calls `os.makedirs`, writes `run.json` and `receipts.jsonl`, and makes a bridge call (`jawa/session action="state"`). Any `OSError`, `RmDataRootUnset`, or `KeyboardInterrupt` here aborts before `open()`/`attach()` returns `s` to the caller's `with` statement, so neither `_put_back()` nor `__exit__()` ever runs — leaking the driver lock, C# session, calm lease, `RM_SCENE_STATE`, and bridge socket.
- **Rationale:** Guarantees resource/lock leakage on disk/env/interrupt faults during session open.

### `_wait` swallows `UNKNOWN_REQUEST` (`None`) via `or row`, spinning 60 s instead of failing immediately — **LOW/NO-IMPACT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:902-912`: `row = self._ask(request) or row`.
- **Concrete failure scenario:** If `jawa/run_until action="status"` returns `UNKNOWN_REQUEST` mid-run (e.g., session reset/game reload), `RunUntil.find` returns `None`, which `or row` discards. `_wait` keeps polling with the stale `row` for `STALL_S` (60 s) before calling `cancel` (which then fails `UNKNOWN_REQUEST`).
- **Rationale:** Eventually fails cleanly after 60 s rather than producing a false green, so latency/diagnostic cost only.

### `Session.raw` drops its receipt if post-call `self._status()` raises `Fault` — **LOW/NO-IMPACT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:1031-1033`: `out = Reply(r); self._status(); out.receipt = self._finish(rec)`.
- **Concrete failure scenario:** A mutating `s.raw(...)` succeeds on the game (e.g., triggers a crash/disconnect), then `self._status()` raises `Fault("COULD_NOT_LOOK")`. Unlike lines 1025 and 1029, `self._finish(rec)` is skipped, so the executed raw call is missing from `receipts.jsonl`.
- **Rationale:** Only triggers when the bridge dies between the raw call reply and the immediate status read; `EXPLORED` was already stamped in `RM_SCENE_STATE`.

### `_calm` early `success is not True` check makes `repaired`/`could_not_look`/`verdict` handling unreachable on failure — **LOW/NO-IMPACT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:543-552` vs `JawaBenchQuietSiteTools.cs:192` (`success = a == "read" || (rep.IsCalm && errors.Count == 0)`) and `JawaBenchCalmCore.cs:49` (`IsCalm => Verdict == VCalm`).
- **Concrete failure scenario:** When `jawa/quiet_site action=calm clear=True` partially repairs/vanishes things on the map and then one control still reads `NOT_CALM` or `COULD_NOT_READ`, C# returns `success: false`. Line 543 raises `Fault("NOT_CALM")` with `done=()` before line 545 (`p["did"] += repaired`), so `PhaseReport` prints `calm refused nothing changed` even though calm mutated the map, and lines 550-552 are dead code.
- **Rationale:** Still fails closed and still calls `uncalm()` (`self._calmed = True` at line 541); only misreports `done`/diagnostics.

### Minor state leaks in `scene.py` (`_settle` `None == None`, stale `_deviation` on failed close, `LAUNCH` not fully reset) — **LOW/NO-IMPACT**
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:524`: `same = same + 1 if ready and st.get("tick") == last else (1 if ready else 0)` treats `None == None` as identical ticks if `get_bridge_status` omits `tick`.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:604, 617, 276-285`: `end_session` sets `self._insession = False` before calling `hands.SESSION action=how`; if `end_session` fails before line 617, `_finish` skips refreshing deviation and records the stale pre-close `self._deviation` instead of `DEVIATION_UNREADABLE`.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:1260-1261, 1277`: `accept()` sets `mode`, `plant`, `game`, `commit`, `script`, `overlay`, `rands` in global `LAUNCH`, but `finally:` only resets `LAUNCH["game"] = None`, leaking `overlay`/`rands`/`plant` to any later in-process `scene.open()`/`s.run()` call that doesn't go through `accept()`.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py:944, 954-964, 979`: If `attach` encounters `jawa/session` in `stage == "closing"`, it skips `action="take"` (`_insession` stays `False`) and falls back to `hands.Slice`, missing the dead session's `lastRun` in `_found_run`.

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/transport.py`

### Pipelined `TimedTransport.call_many` does not discard `self.rb.abandoned` replies, causing permanent TCP stream desync — **SIGNIFICANT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/transport.py:122-127`:
  ```python
  while len(got) < len(ids):
      msg = self.rb._recv_raw()
      if msg.get("type") == "event":
          self.rb.events.append(msg)
          continue
      got[msg.get("id")] = msg
  ```
  Compare with `rimbridge_client.py:1278-1286` (which explicitly checks `msg.get("id") in self.abandoned` and discards late replies) and `transport.py:130-132` (which adds timed-out batch IDs to `self.rb.abandoned`).
- **Concrete failure scenario:** Any earlier `call()` or `call_many()` times out on the socket, placing `rid_old` in `self.rb.abandoned`. The next pipelined `call_many` sends `N` requests (`ids = [rid_1 .. rid_N]`). `rid_old`'s late reply arrives on the wire; `call_many` stores `got[rid_old] = msg`, incrementing `len(got)` for an abandoned ID, and exits the loop **one reply early**. The last request `rid_N` gets `RuntimeError("no response for ...")`, its real reply remains unread on the TCP stream, and `rid_N` is **not** added to `self.rb.abandoned`. The very next `rb.call()` reads `rid_N`'s reply and permanently fails with `RimBridgeError("unexpected response id ...")`.
- **Rationale:** Real protocol/framing desync that poisons the persistent socket for the rest of the session whenever pipelining (`--pipeline`) is enabled after a timeout.

### Pipelined `call_many` raises instead of returning per-call exceptions — **LOW/NO-IMPACT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/transport.py:85, 91-97` vs `101-105, 128-133`.
- **Concrete failure scenario:** Docstring promises `calls -> [result | Exception]`, which serial mode honors (`try/except Exception` per call), but pipelined mode raises `RetiredToolError`, `UnknownParameterError`, or `RimBridgeError` directly out of `call_many`.
- **Rationale:** API inconsistency only affecting opt-in `--pipeline` callers expecting exception items in the return list.

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/session.py`

### `FastSession._open` caches `self._transport` across `_reconnect`, reusing dirty `RimBridge.buf`, stale `abandoned`, and stale bridge token — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/session.py:26-37`:
    ```python
    def _open(self):
        if self._transport is None:
            ...
            self._transport = TimedTransport(RimBridge(host, port, token, timeout=240.0),
                                             pipeline=self._pipeline)
        self._rb = self._transport.__enter__()
        self.tools = {t.get("name") for t in self._rb.list_tools()}
    ```
  - Cross-reference: `rimdrive/session.py:167-172` (`_reconnect` calls `self._disconnect(); self._open()`), and `rimbridge_client.py:1144-1158` (`RimBridge.close()` sets `self.sock = None` but **never clears `self.buf` or `self.abandoned`**).
- **Concrete failure scenario:** A live `FastSession` hits a socket error (`_RECONNECTABLE`) mid-frame and enters `_reconnect()`. Because `self._transport` is not `None`, `FastSession._open()` reuses the exact same `RimBridge` object:
  1. Leftover partial bytes in `self._transport.rb.buf` from the dead socket are prepended to the new connection's `session/hello` welcome frame, triggering `_malformed()` and immediately killing the fresh socket.
  2. If RimWorld restarted with a new token in `Player.log`, `resolve_endpoint()` is never called again, so reconnect fails authentication forever with the stale token.
  3. Also at `session.py:53`, `FastSession.timing` accesses `self._transport.log.summary()` without checking `self._transport is None`, raising `AttributeError` if queried after a failed `_open()`.
- **Rationale:** Directly breaks `rimdrive.Session`'s reconnect recovery mechanism whenever `FastSession` reconnects after a drop or restart.

### `FastSession.call_many` bypasses `_keep_log_alive` and reconnect handling — **LOW/NO-IMPACT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/session.py:47-49`: `self.calls += len(calls); return self._rb.call_many(calls)`.
- **Concrete failure scenario:** If a socket drops on item 1 of a serial `call_many` batch, `TimedTransport.call_many` catches the error into the result list and never triggers `self._reconnect()`, so items 2..N all fail on the closed socket.
- **Rationale:** Callers still receive the `Exception` objects (no false green), so impact is degraded recovery rather than silent pass.

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py`

### `live_session.py` treats `deploy_custom_mods.py --apply` exit code `1` as SUCCESS, silently running tests against stale/undeployed mods — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py:150-156`:
    ```python
    rc, out = sh(argv, timeout=600)
    tail = [l for l in out.splitlines() if l.strip()][-1:] or [""]
    if rc not in (0, 1):
        sys.exit("[3 deploy] %s failed:\n%s" % (" ".join(argv[2:]), out[-600:]))
    say("3 deploy", "%s -> %s" % (" ".join(argv[2:4]), tail[0].strip()[:100]))
    ```
  - Cross-reference: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/deploy_custom_mods.py:703, 714, 724, 729, 758, 768, 836, 1076, 1186`: in `--apply` mode, **every** failure exits with code `1` — unknown mod (`sys.exit("...")`), held game refusal, compose failure, uncopied leftover drift (`return 1 if any_leftover else 0`), or any uncaught exception (`sys.exit(f"...: {exc}")`).
- **Concrete failure scenario:** A deploy fails (misspelled `--deploy-mod`, held game, compose error, locked DLL leaving `any_leftover=True`, or crash). `deploy_custom_mods.py` exits `1`. Because `1 in (0, 1)`, `live_session.py` treats step 3 as successful, launches RimWorld, and runs the full north-star test suite against the stale/undeployed mod.
- **Rationale:** Textbook silent-failure / false-green bug on the main live deployment path.

### `launch_and_wait` bypasses `game_instance.launch()` holds/Steam checks for game `a`; `stop_game` misses `game_instance.Refused` and ignores `taskkill` failure — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py:100-104`:
    ```python
    else:
        try:
            game_instance.fire_a()
        except (game_instance.Refused, game_instance.Blind) as e:
            sys.exit("[4 launch] %s" % e)
    ```
    Calling `fire_a()` directly instead of `game_instance.launch()` bypasses both `hold_refusal("a")` (`pipe off game:a`) and `_steam_running()` (`game_instance.py:976-980`).
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py:59-70`:
    ```python
    try:
        game_instance.stop()
    except game_instance.Blind as e:
        sys.exit("[1 stop] %s (nothing stopped)" % e)
    ```
    Does not catch `game_instance.Refused` (unhandled traceback on game hold/bridge refusal) and ignores the `(rc, text)` return value of `game_instance.stop()`, spinning 90 s when `taskkill` fails immediately.
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py:136-138`: calls `cli.py bridge who` without `game_instance.bridge_host_args(game_instance.current())`, so on SteveDesktop game `a` it checks Archmagi's bridge lock instead of SteveDesktop's (`game_instance.py:529-542`).
- **Concrete failure scenario:** Running `live_session.py` on ArchBig while `pipe off game:a` is active (with game already down) skips `stop_game` and launches ArchBig right past the owner's per-game hold; or running on SteveDesktop game `a` is wrongly blocked/allowed based on Archmagi's bridge holder.
- **Rationale:** Violates the `pipe off game:<g>` safety guard and breaks multi-host bridge hold checks.

### Minor fragility in `live_session.py` (`deployed/config` dir creation, `a.extra.split()`, timeout log loss) — **LOW/NO-IMPACT**
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py:142-145`: `shutil.copy(MODSCONFIG, pre)` without `os.makedirs(os.path.dirname(pre), exist_ok=True)` raises `FileNotFoundError` if `deployed/config/` does not exist yet.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/live_session.py:167-172`: `a.extra.split()` splits quoted arguments with spaces (instead of `shlex.split`), and `sh(argv, timeout=7000)` lets `subprocess.TimeoutExpired` escape before line 172 writes the captured output to `Transient/northstar/`.

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py`

### `check_area_clear` reads wrong field `defName` instead of C# `jawa/list_things`'s `def`, and ignores `isCompleteList` truncation — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py:378-388`:
    ```python
    r, err = _safe(s.call, "jawa/list_things", rect=rect)
    ...
    stray = [t.get("defName") for t in r["things"] if t.get("defName") not in allow_defs]
    if stray or p["pawns"]:
        return Check("area_clear", FAIL, "%d thing(s) %s, %d pawn(s) inside %s" % (
            len(stray), sorted(set(stray))[:6], len(p["pawns"]), rect))
    ```
  - Cross-reference: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` (`ThingListRow`):
    ```csharp
    return new { id = thing.ThingID, def = thing.def.defName, label = ... };
    ```
    The C# key is `"def"`, **not** `"defName"`. Offline tests missed this because `transport.py:253` (`MockGame`) emits both `"defName"` and `"def"`.
- **Concrete failure scenario:**
  1. On any live bridge call, `t.get("defName")` is always `None`. If `allow_defs` is non-empty, every allowed thing fails `None not in allow_defs`, causing a false `FAIL` reporting `[None]`.
  2. Any stray thing reports `[None]` instead of its actual defName.
  3. `r.get("isCompleteList")` (default `limit=200`) is never checked; once `def` is read properly, a rect with >200 allowed things plus stray things past index 200 silently returns `PASS`.
- **Rationale:** Direct schema mismatch with live C# tool breaking both `allow_defs` filtering and diagnostic output, plus truncation blind spot.

### `check_paused` checks only a 150 ms tick delta and never reads `paused` flag — silent false-green PASS on unpaused slow/lagging games — **SIGNIFICANT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py:26, 93-106`:
  ```python
  REQUIRED_TOOLS = ("rimbridge/get_bridge_status", "rimworld/get_game_info",
                    "rimworld/pause_game", "jawa/map_info")
  ...
  def check_paused(s, fix=False, settle=0.15):
      def probe():
          a = _ticks(s)
          time.sleep(settle)
          b = _ticks(s)
          return a, b
      ...
      if a == b:
          return Check("paused", PASS, "ticksGame frozen at %s over two reads" % a)
  ```
  `rimbridge/get_bridge_status` is listed in `REQUIRED_TOOLS` but never called anywhere in `preflight.py`.
- **Concrete failure scenario:** The game is **unpaused** on a heavy mod list (or during a GC/frame hitch where 1 tick takes >150 ms, or while a force-pause modal temporarily halts ticks). Two `get_game_info` reads 150 ms apart see `a == b`. `check_paused(s, fix=True)` returns `PASS` without ever calling `rimworld/pause_game` or verifying `state.paused is True`, letting the test run on a live ticking clock.
- **Rationale:** Silent false-green PASS on an unpaused game, defeating the preflight pause guard.

### `check_deployed` ignores stale/deleted extra files in `deployed_dir` and turns mutually unreadable files into `PASS` — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py:298-299, 366`:
    ```python
    except OSError:
        out[rel] = None
    ...
    diff = sorted(k for k in a if a.get(k) != b.get(k))
    ```
- **Concrete failure scenario:**
  1. An XML Def, Patch, or `.dll` is deleted or renamed in the repo, but the old file remains in RimWorld's `Mods/<Mod>` folder. RimWorld loads every `.xml`/`.dll` in `deployed_dir`, yet because line 366 only iterates over `k in a`, `check_deployed` returns **`PASS: N files identical`** while the game runs stale code/defs!
  2. If a file raises `OSError` in both trees, `a[k]` and `b[k]` are both `None`, so `None != None` is `False` -> silently `PASS`es instead of `UNMEASURED` (and if unreadable only in `mod_dir`, reports `FAIL` instead of `UNMEASURED`).
  3. Line 364: mod-local `DEPLOY_HOLD.txt` neither strips `#` comments nor normalizes `\` nor supports globs (unlike global `DEPLOY_HOLD.txt` at line 319) and leaks an open file handle.
- **Rationale:** Silent false-green PASS when stale/deleted mod files remain deployed and load into RimWorld.

### `check_dev_god` drops measured `dev OFF` `FAIL` to `UNMEASURED` and misclassifies re-read errors; `check_loaded_not_zombie` misclassifies `map_info` transport errors as `FAIL`; `_steam` suffix mismatch in `check_needed_mods` — **SIGNIFICANT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py:130-147` (`check_dev_god`):
    - When `need_dev=True, need_god=True`, if `devModeEnabled` is `False` (`status = FAIL`) and `godMode` is absent from `info`, line 135 immediately returns `Check("dev_god_mode", UNMEASURED, ...)` — discarding the measured `dev OFF` `FAIL`! With `--allow-unmeasured`, preflight proceeds with dev mode measured OFF.
    - Line 142-147: `again, _ = _safe(s.call, "rimworld/get_game_info")` discards the re-read error and reports `FAIL ("re-read says OFF")` when the re-read actually failed (`UNMEASURED`).
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py:64-66` (`check_loaded_not_zombie`):
    `mi, err = _safe(s.call, "jawa/map_info"); if err or ...: return Check("game_loaded", FAIL, ...)` reports a bridge transport error (`err`) as `FAIL` instead of `UNMEASURED`.
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/preflight.py:243-244` (`check_needed_mods`) & `174` (`check_modlist`): does not strip `_steam` suffix from `RunningModsListForReading` IDs (unlike `scene.py:368`), so a Workshop dependency loaded as `<pkg>_steam` fails to match `<pkg>` from `About.xml`.
- **Rationale:** Violates the module's core `FAIL` vs `UNMEASURED` invariant (including downgrading a real `FAIL` to `UNMEASURED`) and causes false mismatches on `_steam` Workshop packageIds.

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/tool_schemas.py`

### `supplement_csharp` only ever unions parameters/required and never prunes deleted params or deleted C# tools (already live-corrupting `tool_schemas.json`) — **SIGNIFICANT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/tool_schemas.py:153-156, 192`:
  ```python
  cur = snap["tools"][name]
  cur["parameters"] = sorted(set(cur["parameters"]) | set(spec["parameters"]))
  cur["required"] = sorted(set(cur["required"]) | set(spec["required"]))
  ```
- **Concrete failure scenario (verified directly on the current repo):**
  - `jawa/safe_advance` in `tool_schemas.json` still lists **7 deleted parameters** (`every`, `mapId`, `on_unknown`, `runKey`, `sample`, `snapshot_on_hit`, `watch`) that no longer exist in `JawaBenchVitalsTools.cs`. `lint_calls.py` silently passes calls using those removed parameter names, which then fail `check_params` (or get silently discarded by the bridge) at live runtime.
  - `jawa/cond_eval` in `tool_schemas.json` still marks `tree` as `required` despite `string tree = null` in `JawaBenchCondProbes.cs:594`.
  - `jawa/cond_watch` was removed from C# yet remains in `tool_schemas.json` indefinitely.
  - Line 192 (`snap["_source"] += ...`) also appends unboundedly on every `--supplement-only` run (line 2 of `tool_schemas.json` is now >10 KB and leaks local agent scratchpad paths).
- **Rationale:** Already causing real schema drift in the committed `tool_schemas.json` and false-green lint passes on deleted parameters.

### `parse_csharp` ignores `[ToolParameter(DefaultValue = ...)]`, C# comments, and char literals in `_split_top` — **LOW/NO-IMPACT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/tool_schemas.py:66-135`.
- **Concrete failure scenario:**
  1. Line 127 strips `[ToolParameter(...)]` *before* line 133 checks `"=" not in part`, ignoring attribute-only defaults that the RimBridge host honors (`JawaBenchHands.cs:654`). **Verified in current repo:** `jawa/flowworks_excavation_drive` parameter `setBodyWaterM` (`[ToolParameter(..., DefaultValue = -1.0)] double setBodyWaterM` in `JawaBenchFlowWorksTools.cs`) is wrongly marked `required` in `tool_schemas.json`, causing false-positive `MISSING_REQUIRED` in `lint_calls.py`.
  2. Neither `//` nor `/* */` comments are stripped before matching `[Tool("...")]` (line 118) or scanning parameter lists, so a commented-out `[Tool("jawa/old")]` produces a phantom tool (and blocks commits via `tool_snapshot_guard.py`), and `)`/`,`/`=` in parameter comments break parsing.
  3. `_split_top` (lines 89-109) skips `"..."` strings but not `'...'` char literals (e.g., `char sep = ','`).
- **Rationale:** Causes false-red on one parameter today (`setBodyWaterM`) and latent parser breaks on comments/char literals rather than silent false-green passes.

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/tool_snapshot_guard.py`

### Pre-commit guard only checks tool NAMES, completely ignoring added/renamed/removed parameters and removed `[Tool]`s — **SIGNIFICANT**
- **Location & quote:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/tool_snapshot_guard.py:29-34, 41-51`:
  ```python
  def missing(cs_texts, snapshot_tools):
      out = []
      for path, text in sorted(cs_texts.items()):
          out += [(name, path) for name in T.parse_csharp(text) if name not in snapshot_tools]
      return sorted(out)
  ```
- **Concrete failure scenario:** A developer adds, renames, or removes a parameter on an existing `[Tool]` in `JawaBench.BridgeTools/*.cs` (or deletes a `[Tool]`) and commits without refreshing `tool_schemas.json`. `tool_snapshot_guard.py --staged` discards `parameters` and `required` from `T.parse_csharp(text)` and returns exit `0` (clean). The stale `tool_schemas.json` lands on main, breaking `lint_calls.py` / `selftest_lint_calls.py` on the nightly run or silently allowing calls with deleted parameter names.
- **Rationale:** Defeats the guard's purpose for all edits to existing C# tools (the most common companion change).

---

## `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/lint_calls.py`

### Rejects RimBridge's valid `RESERVED_ARGS` as `UNDECLARED_PARAM`, flags `params=None` as `UNCHECKED`, and misreports non-bridge `x.call(var)` — **LOW/NO-IMPACT**
- **Locations & quotes:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/lint_calls.py:33, 152-156`:
    `TRANSPORT_KW = {"check"}` omits `rimbridge_client.RESERVED_ARGS = ("expectGameEpoch", "expectMapId", "expectCurrentMapId")` (`rimbridge_client.py:1070-1073, 1406`), which the C# binder accepts on every tool (`JawaBenchCompanionSafety.CheckReserved`).
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/lint_calls.py:127-142`: passing `params=None` or positional `None` (the default of `RimBridge.call(tool, params=None)`) fails `isinstance(d, ast.Dict)` and emits `UNCHECKED`.
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/northstar_driver/lint_calls.py:110-114`: the comment states *"x.call(variable) is overwhelmingly not a bridge call (e.g. subprocess helpers); report only when the name is a clear bridge-call attr or _call"*, yet the code unconditionally emits `UNCHECKED` for any `x.call(var)` (including `subprocess.call(cmd)`).
- **Concrete failure scenario:** A validated script using the bridge's stale-target guard (`expectMapId=...`) or `subprocess.call(cmd)` fails `lint_calls.py` with false-positive `UNDECLARED_PARAM` / `UNCHECKED`.
- **Rationale:** False-red rather than false-green, so fails closed (though it blocks valid use of `RESERVED_ARGS` in linted scripts).
