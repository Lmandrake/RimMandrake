"""modcheck.suite -- L4a: the scenario layer, per
design/RimMandrake/mod_validation_runner_spec.md (owner-designed sitting
2026-09-12) and design/RimMandrake/bridge_library_design.md.

    from modcheck import Suite

    suite = Suite("RM_PitTraps")

    @suite.chain("pit_capture")
    def pit_capture(t):
        t.clear_area(size=40)
        pits = t.spawn("RM_PitDigSite_Shallow_Bare", count=3, at="line")
        raider = t.spawn_pawn("Pirate", hostile=True, beyond=pits)
        with t.component("falls_in", toggle=None, beyond_toggle=True):
            t.walk_over(raider, pits)
            t.wait_ticks(600)
            t.expect_in_cell_of(raider, "RM_PitDigSite_Shallow_Bare")
            t.screenshot()
        # teardown is automatic: the runner's Session.sweep() runs at chain end

RULES THIS MODULE ENFORCES

- **Build-up and tear-down are absolute** (spec §1b): a chain's `fn(t)` runs
  against a fresh `rimdrive.Session`; the runner sweeps it at chain end AND
  on an uncaught exception, then re-reads the area to confirm it's empty.
  This module does not own the Session lifecycle (the runner does) -- it
  owns what happens to the CHAIN's bookkeeping when a component fails.
- **A failing component files a finding and the run continues** (spec §1):
  `component()` catches an exception raised inside its `with` block,
  records the component FAIL, and marks the chain `upstream_failed`. It
  does not re-raise -- the chain function's remaining `with t.component()`
  blocks execute normally, but every `TestContext` verb short-circuits to a
  no-op once `upstream_failed` is set (see `_guard`), so nothing further
  actually touches the game. Their component records UNMEASURED (upstream
  failed), never PASS or FAIL (spec: "never pass or fail"). This achieves
  the spec's semantics without fighting Python's `with`-statement, which
  has no clean way to skip a block's body from outside it.
- **UNVERIFIED is not silent** (rimdrive.verify's rule, inherited): a
  component whose evidence contains an UNVERIFIED write reports
  `PASS(UNVERIFIED n)`, never a clean PASS.
- **Checkpoints are debug-mode only** (spec, owner addendum 2026-09-12):
  `t.checkpoint(name)` is a no-op in smoke mode and dumps full local state
  (things/pawns in the test area, ticksGame) plus a screenshot in debug
  mode. `--debug` additionally implies halt-on-fail, which is the RUNNER's
  concern (it stops calling further chains), not this module's.
"""
import re
import sys
import time

import preconditions as _PC

PASS, FAIL, UNMEASURED = "PASS", "FAIL", "UNMEASURED"
# A row skipped by a targeted PREFIX run (focused_testing_plan_2026-10-25 option A) or by the raid pause.
# `Component.execution` says "not_run" beside it.
NOT_RUN = "NOT_RUN"
RAID_PAUSED = "PAUSED: raid tests wait for the tools"      # raid_pause.WORD (the selftest compares the two)


def _kv_in_line(line, field, value):
    """`field=value` as a whole token: `n=1` does not match `n=12`, `subn=1` or `n=1.5` (a bare substring did)."""
    return re.search(r"(?<![\w.])%s=%s(?![\w]|\.\d)" % (re.escape(str(field)), re.escape(str(value))), line) is not None


class StopAfter(BaseException):
    """Raised when the last row a targeted prefix run asked for has recorded (TestContext.stop_after). A BaseException
    so a chain's own `except Exception` cannot swallow it; it unwinds the chain through its `finally` teardown, so no
    raw `session.call` or subprocess after that row runs. Deliberately NOT the `upstream_failed` latch: the latch
    records later rows UNMEASURED and leaves raw calls running. The runner catches it and writes the tail NOT_RUN."""


class RowDone(BaseException):
    """`raise RowDone` ends the CURRENT `with t.component(...)` row early, exactly as if its body had run to the end;
    the chain goes on to its next row. A `return` there leaves the whole chain function, so every later row is never
    recorded, live or in the offline probe (VALIDATION_ROWRETURN_AUDIT_CHAINS_CUT_SHORT; row_return_lint.py finds
    them). A BaseException so a row's own `except Exception` cannot swallow it. It sets no verdict: latch UNMEASURED
    first (the mod's `_unmeasured`) when the early end means the row could not measure."""


class ExpectationFailed(Exception):
    """A `t.expect_*` read-back did not match what the component asserted."""


# Exceptions that say the script or the wire broke, never that the mod misbehaved (`assert` and ExpectationFailed still
# FAIL). Same line as northstar_driver.bars.run_bar; rimdrive's SessionError is matched by name in `_is_harness_error`.
HARNESS_ERRORS = (ConnectionError, TimeoutError, OSError, KeyError, IndexError, TypeError, AttributeError, NameError)


# rimbridge_client's refusals before a call is sent (the same five scene_world.py counts as refused-before-sent): no
# answer came from the mod. Matched by name, as SessionError is. Steve1 2026-12-15: a game lock that passed to another
# run mid-chain read FAIL "DriverHeldError: refusing jawa/mod_settings_field" (selftest_suite_driver_held_unmeasured).
REFUSED_BEFORE_SENT = ("DriverHeldError", "DeadlineError", "UnknownParameterError", "RetiredToolError",
                       "IndeterminateError")


def _is_harness_error(exc_type):
    return (issubclass(exc_type, HARNESS_ERRORS) or exc_type.__name__ == "SessionError"
            or exc_type.__name__ in REFUSED_BEFORE_SENT)


class Precondition(Exception):
    """A component's setup came from outside the script -- refused, not
    warned about (spec §1: 'a component whose preconditions came from
    outside the script is a lint error')."""


class Component(object):
    """One `with t.component(...):` block's record. Appended to
    `TestContext.components` by `component()`'s context manager on exit."""

    def __init__(self, name, toggle, beyond_toggle, shows=None):
        self.name = name
        self.toggle = toggle
        self.beyond_toggle = beyond_toggle
        # must-show ids from the mod's walk `## north star` section that this
        # component's screenshots are evidence for. State assertions cannot see
        # appearance; `shows` is the only wiring between intent and evidence.
        self.shows = list(shows or ())
        self.evidence = []          # list of {"call": ..., "result": ...}
        self.unverified = 0
        self.screenshots = []
        # Ordered frame sequences from capture_frames(): [{"paths", "ticks"}].
        # A `(change)` must-show line is judged on the last one (spec §4b).
        self.sequences = []
        self.checkpoints = []
        self.verdict = None         # PASS / FAIL / UNMEASURED / NOT_RUN
        self.execution = "ran"      # "ran" | "not_run": execution state beside the verdict, never folded into it
        self.detail = ""
        self.surprises = None       # watch.SurpriseAbort.summary() when a detector ended the component
        # focused_testing_plan option B, fields beside the verdict (never folded into it):
        # freshness: "fresh" (measured by this run or a result at the current mod hash), "reused@<file>" / "reusable@<file>"
        # (modcheck.reuse: an older result whose runtime + test manifest and DLL still match).
        self.freshness = "fresh"
        # validity (plan §3.1): None = not judged; "valid"; "invalid" = the measurement could not be trusted (re-run it,
        # never score it). suspected_cause MOD/SITE/HARNESS/UNKNOWN with cause_confidence low/medium/high; `lead` keeps
        # the withdrawn FAIL's detail -- an invalid row is never erased as noise.
        self.validity = None
        self.suspected_cause = None
        self.cause_confidence = None
        self.lead = None
        # rule 4 of a live scene (lean-live-visits design.md): the row whose fault left this row unread, never a FAIL
        self.spoiled_by = None
        self.independent = False

    def as_dict(self):
        verdict = self.verdict
        if verdict == PASS and self.unverified:
            verdict = "PASS(UNVERIFIED %d)" % self.unverified
        return {
            "name": self.name, "toggle": self.toggle,
            "beyond_toggle": self.beyond_toggle, "verdict": verdict, "execution": self.execution,
            "detail": self.detail, "evidence": self.evidence,
            "screenshots": self.screenshots, "sequences": self.sequences,
            "checkpoints": self.checkpoints,
            "shows": list(self.shows),
            "surprises": self.surprises,
            "freshness": self.freshness, "validity": self.validity, "suspected_cause": self.suspected_cause,
            "cause_confidence": self.cause_confidence, "lead": self.lead,
            "spoiled_by": self.spoiled_by, "independent": self.independent,
        }


class _Shot(object):
    n = 0       # process-wide screenshot counter, part of every rect shot's fileName


class _ReportingSession(object):
    """The chain's session while Suite.preconditions is on: EVERY call -- bridge_call, the verbs (clear_area, spawn, wait_ticks'
    clock steps, set_setting) and a script's own t.session.call -- reports its reply to the chain's Preconditions, so no call
    path can slip past the rule. `_answer=True` (accepted only here) marks a reply that is the measurement itself."""

    def __init__(self, session, pre):
        self.__dict__["_s"], self.__dict__["_pre"] = session, pre

    def __getattr__(self, k):
        return getattr(self._s, k)

    def __setattr__(self, k, v):
        setattr(self._s, k, v)

    def call(self, tool, _answer=False, **kw):
        try:
            r = self._s.call(tool, **kw)
        except Exception as ex:
            self._pre.fault(tool, "raised %r" % ex)
            raise
        return self._pre.reply(tool, kw, r, answer=_answer)


_UNREADABLE_SETTING = object()


class _SettingsTrackingSession(object):
    """The chain's session for EVERY chain: a Mod Settings write that reaches the game through any path -- set_setting,
    t.bridge_call, a script's own t.session.call wrapper -- first records the field's prior value on the context, so
    Suite.chain's finally can put the player's value back even when a component failed or a script threw before its own
    restore (PROOF_SCENE_RESTORE_LEAK sweep 2026-10-26: ~60 validation.py wrote settings outside any finally)."""

    def __init__(self, session, ctx):
        self.__dict__["_s"], self.__dict__["_ctx"] = session, ctx

    def __getattr__(self, k):
        return getattr(self._s, k)

    def __setattr__(self, k, v):
        setattr(self._s, k, v)

    def call(self, tool, *a, **kw):
        if tool == "jawa/mod_settings_field" and kw.get("action") == "set" and kw.get("field") \
                and kw.get("typeName"):
            self._ctx.remember_settings(kw["typeName"], [kw["field"]], session=self._s, key=kw.get("key"))
        elif tool == "jawa/mod_settings_fields" and kw.get("setField") and kw.get("typeName"):
            self._ctx.remember_settings(kw["typeName"], [kw["setField"]], session=self._s)   # its one set, same as above
        return self._s.call(tool, *a, **kw)


class TestContext(object):
    """The `t` a chain function receives. Wraps a `rimdrive.Session` with the
    verb vocabulary v1 (spec §2). Every verb calls `self._guard()` first --
    once a component in this chain has failed, every later verb in the same
    chain is a no-op (see module docstring).

    `anchor` is the fixed (x, z) the test area is built around -- a chain
    creates every element of the state it tests (spec §1b), so it needs a
    stable, arbitrary point to build at. `debug` toggles checkpoint capture.
    """

    def __init__(self, session, anchor=(500, 500), debug=False,
                 on_finding=None, watch=None):
        self.session = session
        self.anchor = anchor
        self.debug = debug
        # `watch` (modcheck.watch.Watch) is the situational envelope: bland map, tick budget, detector
        # sweeps, surprise evidence. None keeps every verb exactly as it was before it existed.
        self.watch = watch
        self.fixture_ids = set()  # pawns this chain spawned, declared to the safe_advance stop rule (see _declare_fixture)
        self.upstream_failed = False
        self.upstream_reason = "upstream failed -- this chain's state is meaningless"
        # what set the latch: "fail" (a valid FAIL: the game answered, only the claim was wrong, so a row declared
        # independent still runs) or "unknown" (a harness error, a surprise, an UNMEASURED row: the state is not known);
        # and the row that set it (each later unread row names it as spoiled_by)
        self.latch_kind = None
        self.latched_by = None
        # TARGETED PREFIX (option A): the row ids still to record before the chain stops (StopAfter). None = run the
        # whole chain, the old behaviour.
        self.stop_after = None
        # VALIDITY CHECKS (option B, plan §3.1): callables (ctx, component) -> None or (reason, cause, confidence), run when
        # a component would end FAIL, before _on_finding publishes. A hit makes the row UNMEASURED/invalid with the FAIL kept
        # as its `lead`. Empty = the old behaviour. modcheck.validity.default_checks() is what `run --validity` arms.
        self.validity_checks = []
        self.components = []
        self._current = None
        # records made outside any component (chain setup: a site load and its quiet-profile receipt), kept for the
        # chain's sheet entry instead of dropped (RIMMANDRAKE_READ_WHY_STEVE_SICKLY_SWEEP_FINDS_NONE_SAVES_SAY_TWO)
        self.setup_records = []
        self._on_finding = on_finding or (lambda component: None)
        # action receipts (contract.spawn_receipt): requested vs ACTUAL kinds and ids of every pawn spawn this
        # context made, the actual kind READ BACK from an independent list_pawns (E5: a substituted spawn).
        self.receipts = []
        # The unwatched wait tops up LOW colonists' Food before each chunk, the same policy Watch applies per chunk
        # (bland_world.feed_colonists, floor 0.25): LIVE 2026-10-16 Cauldron, two chains ended UNMEASURED because a
        # map colonist went Starving and the safe_advance vitals latch stopped the clock. A suite that MEASURES
        # hunger sets `t.feed = False`. `fed` is the evidence (one id per top-up).
        self.feed = True
        self.fed = []
        # PRECONDITIONS (opt-in: Suite.preconditions = True): the chain and each component are scopes; a bridge_call reply that
        # refused or did not take withholds the PASS/FAIL of every component that ends after it in that scope (UNMEASURED,
        # no finding). None = the old behaviour, exactly.
        self.pre = None
        # LOG MARK (mark_log): None = never marked (a bare TestContext, the old behaviour); a dict = the weight of every
        # log text already in the buffer when the chain began; False = the mark was attempted and unreadable.
        self._log_base = None
        # SETTINGS RESTORE (lesson skills/live-debugging-proof-harness/references/classifying-and-learning.md): (type_name, field) -> the value the
        # field held BEFORE this chain first set it (read back via action="get"). Suite.chain's wrapper writes every one
        # back in its finally (_restore_touched_settings), so a component that fails between `set False` and `set True`
        # -- after which _guard() makes the second set a no-op -- never leaves the setting flipped for later chains, and
        # what comes back is the player's value, not a hard-coded default.
        self._touched_settings = {}

    def mark_log(self):
        """Remember what `jawa/drain_log` already holds, so expect_log_contains counts only lines written AFTER this
        point (a stale line from an earlier chain or run must not pass a row). The runner calls it once per chain."""
        try:
            r = self.session.call("jawa/drain_log", limit=2000) or {}
            rows = r.get("messages")
            if r.get("success") is False or rows is None:
                self._log_base = False
                return
            base = {}
            for m in rows:
                base[m.get("text", "")] = base.get(m.get("text", ""), 0) + max(1, int(m.get("repeats") or 1))
            self._log_base = base
        except Exception:                                      # noqa: BLE001 - upkeep; the expectation reports it
            self._log_base = False

    def _feed_low_colonists(self):
        if not self.feed or self.session is None:
            return
        try:
            import bland_world  # noqa: E402 - modcheck dir is on sys.path wherever suite is importable
            got = bland_world.feed_colonists(self.session)
        except Exception as ex:                                  # noqa: BLE001 - upkeep, never a verdict
            self._record("feed_colonists failed: %s" % ex, None)
            return
        if got:
            self.fed.extend(got)
            self._record("fed low colonists %s" % got, got)

    # ----------------------------------------------------------- guard
    def _guard(self):
        """True if this verb should actually run. False means: do nothing,
        touch nothing, return None -- the chain is past its point of
        meaningful state (spec: 'state is now meaningless')."""
        return not self.upstream_failed

    # --------------------------------------------------------- component
    def component(self, name, toggle=None, beyond_toggle=False, shows=None, independent=False):
        """independent=True: this row's claim does not depend on an earlier row's result. After an earlier row FAILED
        (a valid measurement), it still runs and is scored; after a harness fault, a surprise or an UNMEASURED row it is
        UNMEASURED like every other row, because the game's state is not known (selftest_suite_independent_rows)."""
        return _ComponentCtx(self, name, toggle, beyond_toggle, shows, independent=independent)

    # ------------------------------------------------------------ setup
    def clear_area(self, size=40):
        """The whole test area, cleared. A chain builds every element of the
        state it tests (spec §1b) -- this is always step one."""
        if not self._guard():
            return None
        x, z = self.anchor
        half = size // 2
        rect = "%d,%d,%d,%d" % (x - half, z - half, size, size)
        r = self.session.call("jawa/destroy_batch", rects=rect, categories="All")
        self._record("clear_area(%d)" % size, r)
        removed = self._clear_pawns(rect)
        if removed:
            self._record("clear_area(%d) removed pawns %s" % (size, removed), removed)
        return r

    def _clear_pawns(self, rect):
        """Take every living pawn in `rect` off the map BY ID: jawa/destroy_batch categories=All never removes pawns
        (DESTROY_BATCH_NEVER_KILLS_PAWNS_1; MODCHECK_CLEARAREA_FIX_PAWNS_STILL_LOITER), so a wild animal, a raider or
        an earlier chain's leftover stood in the 'cleared' area. Removal is Destroy(Vanish) through
        jawa/pawn_force_incapacitate (no corpse, no death action), falling back to a bullet only when the vanish does
        not read back -- the Cauldron _remove_pawn rule. Kept: the site's own colonists (a humanlike player pawn this
        chain did not spawn -- vanishing them can end the colony; helpers.settle_bystanders tends them) and any id in
        `self._bystanders`. A chain's own fixtures ARE removed. Upkeep, never a verdict: an unreadable listing is
        recorded and nothing is removed. Returns {"vanished": [...], "shot": [...]} or {} when nothing was touched."""
        lp = self.session.call("jawa/list_pawns", rect=rect, limit=500)
        if not isinstance(lp, dict) or not isinstance(lp.get("pawns"), list):
            self._record("clear_area pawns unreadable: %s" % str(lp)[:160], lp)
            return {}
        if lp.get("truncated"):
            self._record("clear_area pawn listing truncated (%s beyond the limit)" % lp.get("truncated"), lp)
        keep = set(getattr(self, "_bystanders", ()) or ())
        rx, rz, rw, rh = (int(v) for v in rect.split(","))
        out = {"vanished": [], "shot": []}
        for p in lp["pawns"]:
            if not isinstance(p, dict):
                continue
            pid = p.get("id")
            if not pid or p.get("dead") or p.get("spawned") is False or pid in keep:
                continue
            # the rect is re-checked here: a row with no readable cell, or one outside the rect (a list_pawns that
            # ignored `rect`), is never removed on faith
            px, pz = p.get("x"), p.get("z")
            if not (isinstance(px, (int, float)) and isinstance(pz, (int, float))
                    and rx <= px < rx + rw and rz <= pz < rz + rh):
                continue
            if (p.get("isPlayer") and p.get("intelligence") == "Humanlike"
                    and pid not in self.fixture_ids):
                continue
            v = self.session.call("jawa/pawn_force_incapacitate", pawn=pid, action="vanish")
            if isinstance(v, dict) and v.get("destroyedAfter") is True:
                out["vanished"].append(pid)
                continue
            self.session.call("jawa/damage", damageDef="Bullet", amount=5000, thingId=pid, allowColonists=True)
            out["shot"].append(pid)     # not read back: the row says only that it was SHOT, not that it is gone
        return out if (out["vanished"] or out["shot"]) else {}

    def spawn(self, defName, count=1, at="line"):
        """Spawn `count` of `defName` near the anchor, tracked for teardown.
        Returns the list of (x, z) cells spawned into."""
        if not self._guard():
            return []
        x0, z0 = self.anchor
        cells = [(x0 + i * 2, z0) for i in range(count)] if at == "line" else \
                [(x0, z0)] * count
        ops = ";".join("%s:%d,%d" % (defName, x, z) for x, z in cells)
        r = self.session.call("jawa/spawn_batch", ops=ops)
        for x, z in cells:
            still = self.session.things_at(x, z)
            if defName in still:
                # spawn_batch does not hand back per-cell ids; litter is
                # tracked by CELL for things, which destroy_batch clears by
                # rect regardless of id (see rimdrive.Session.sweep).
                self.session.track("thing", "%s@%d,%d" % (defName, x, z),
                                   x=x, z=z)
        self._record("spawn %s x%d at %s" % (defName, count, at), r)
        return cells

    def spawn_pawn(self, kindDef, hostile=False, beyond=None):
        """Spawn one pawn of `kindDef`. Placed one cell past the furthest
        `beyond` cell along whichever axis they spread on, or at the anchor
        if `beyond` is empty."""
        if not self._guard():
            return None
        x, z = self._past(beyond) if beyond else self.anchor
        faction = "hostile" if hostile else "player"
        r = self.session.call("jawa/spawn_pawn", kindDef=kindDef, x=x, z=z,
                              faction=faction, count=1)
        row = ((r or {}).get("pawns") or [{}])[0]
        pid = row.get("id")
        if pid:
            self.session.track("pawn", pid, x=x, z=z)
            self._declare_fixture(pid, row.get("name"))   # the TEST made it: not a surprise
        self._record("spawn_pawn %s hostile=%s" % (kindDef, hostile), r)
        self._receipt("jawa/spawn_pawn", kindDef, r)
        return pid

    def _receipt(self, tool, kind, r):
        """Record a spawn receipt; a mismatch is written into the component's evidence where it will be read."""
        import contract  # noqa: E402  (modcheck package, same dir)
        try:
            rows = (self.session.call("jawa/list_pawns", limit=500) or {}).get("pawns") or []
        except Exception:                                       # noqa: BLE001 - an unreadable map is a receipt gap
            rows = []
        rc = contract.spawn_receipt("A%d" % (len(self.receipts) + 1), tool, kind, r, rows)
        self.receipts.append(rc)
        if self.watch is not None and isinstance(getattr(self.watch, "receipts", None), list):
            self.watch.receipts.append(rc)
        if rc["mismatch"] or rc["missingOnReadBack"]:
            self._record("RECEIPT %s" % "; ".join(contract.receipt_problems([rc])), rc)
        return rc

    @staticmethod
    def _past(cells):
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        if max(xs) - min(xs) >= max(zs) - min(zs):
            return max(xs) + 3, zs[0]
        return xs[0], max(zs) + 3

    # -------------------------------------------------------------- act
    def walk_over(self, pawn_id, cells, wait_ticks=600):
        if not self._guard():
            return None
        tx, tz = cells[-1] if cells else self.anchor
        r = self.session.call("jawa/order_pawn", pawnId=pawn_id, x=tx, z=tz,
                              waitTicks=wait_ticks)
        self._record("walk_over %s -> (%d,%d)" % (pawn_id, tx, tz), r)
        if self.watch is not None:
            self.watch.charge_verb("walk_over")
        return r

    def order_to(self, pawn_id, dest, wait_ticks=1200):
        if not self._guard():
            return None
        if dest == "map-edge":
            x, z = self.anchor[0] + 200, self.anchor[1]
        else:
            x, z = dest
        r = self.session.call("jawa/order_pawn", pawnId=pawn_id, x=x, z=z,
                              waitTicks=wait_ticks)
        self._record("order_to %s -> %s" % (pawn_id, dest), r)
        if self.watch is not None:
            self.watch.charge_verb("order_to")
        return r

    def wait_ticks(self, n, _chunk=2000):
        """Advance the game clock by `n` REAL ticks, verified.

        🔴 `rimworld/step_game_ticks` silently truncates well below the ticks
        requested under load -- measured 600-2800 ticks per call, degrading
        with mod-list size, not a fixed constant
        (skills/rimbridge/references/silent-failures.md). It still reports
        outer `Success:true` and an inner "Advanced N game tick(s)" message
        for whatever N it actually managed, which reads exactly like success
        if the real clock isn't checked. A single un-looped call here (the
        prior behavior) is exactly why several modcheck suites read RED
        against a mechanism that never got the wall-clock time it needed --
        `Antiquities.wait_ticks(95000)` and `ShipMemory`'s 600-tick wait were
        both trusting this call's own report instead of the real clock.

        Ground truth is `ticksGame`, read independently before/after each
        call via `Session._ticks()` (the same instrument `paused()` verifies
        with) -- never the call's own reported tick count or a running
        Python counter. Loops in bounded chunks (each sized to complete
        cleanly rather than truncate) until the real clock has advanced by
        `n`, and raises rather than returning a result nothing after it can
        trust if the clock stalls."""
        if not self._guard():
            return None
        if self.watch is not None:
            # budgeted, chunked, swept every chunk; may raise watch.SurpriseAbort (component -> UNMEASURED)
            r = self.watch.wait(self, n)
            self._record("wait_ticks(%d) [watched] -> %d tick(s)" % (n, r["advanced"]), r)
            return r
        start = self.session._ticks()
        max_calls = max(30, (n // 300) + 20)
        last = None
        calls = 0
        advanced = 0
        while advanced < n and calls < max_calls:
            step = min(_chunk, n - advanced)
            self._feed_low_colonists()      # BEFORE the chunk: the vitals latch stops mid-chunk, not after it
            # WATCH_WAIT_WIRE_SMALL_STEPS: jawa/safe_advance when the companion has it (interruptible, stopped by the
            # vitals latch -> clockgate.GovernorStop, a surprise abort = UNMEASURED); else the legacy step tool.
            import clockgate  # noqa: E402 - modcheck dir is on sys.path wherever suite is importable
            executed = clockgate.advance_chunk(self.session, step)
            r = {"success": True, "executed": executed}
            calls += 1
            last = r
            now = self.session._ticks()
            if start is None or now is None:
                # Can't verify independently (e.g. off the map screen): never loop blind, and never report the
                # wait as done (returning here ran one chunk of n and let the next expect read a young world).
                self._record("wait_ticks(%d) [unverifiable clock]" % n, r)
                if self.pre is not None:
                    self.pre.fault("wait_ticks(%d)" % n, "clock unverifiable: no tick read before/after the wait")
                raise ExpectationFailed("UNMEASURED: wait_ticks(%d) could not read the clock, so at most one %d-tick "
                                        "chunk ran and nothing checked after it is evidence (HARNESS)" % (n, step))
            new_advanced = now - start
            if new_advanced <= advanced:
                # A call that reported completion but moved nothing is a
                # stalled clock, not a slow one -- stop burning calls.
                advanced = new_advanced
                break
            advanced = new_advanced
        self._record("wait_ticks(%d) -> %d real tick(s) over %d call(s)"
                     % (n, advanced, calls), last)
        if advanced < n:
            if self.pre is not None:          # the clock did not move: the bench's, never the mod's (withheld, no finding)
                self.pre.fault("wait_ticks(%d)" % n, "only %d real tick(s) advanced" % advanced)
            raise ExpectationFailed(
                "wait_ticks(%d) only advanced %d real game tick(s) over %d "
                "call(s) before giving up -- rimworld/step_game_ticks "
                "silently truncates under load (silent-failures.md); the "
                "game clock never reached the requested point, so nothing "
                "checked after this call is meaningful evidence." % (n, advanced, calls))
        return last

    def set_setting(self, type_name, values, persist=False):
        """Flip a mod's Mod Settings field(s) for the duration of THIS live
        session -- `jawa/mod_settings_field` (BRIDGE_STATIC_SETTINGS_FIELDS_1:
        resolves the field as STATIC first, falling back to INSTANCE; our
        own mods' settings classes are almost all `public static`, which
        `rimworld/update_mod_settings` could never reach at all).
        `type_name` is the settings class's `Type.FullName`
        (e.g. `"RimMandrake.Pits.PitsSettings"`), not a mod packageId. The
        tool never calls `ModSettings.Write()` -- a static-field write is
        never serialized to `ModSettings.xml` in the first place, so
        `persist=True` is refused rather than silently ignored. Verified
        via an independent read-back (`action="get"`), never the setter's
        own echoed `valueAfter`."""
        if not self._guard():
            return None
        if persist:
            raise ValueError(
                "jawa/mod_settings_field never persists to ModSettings.xml "
                "-- persist=True is not supported")
        self.remember_settings(type_name, list(values))
        for field, value in values.items():
            r = self.session.call("jawa/mod_settings_field", typeName=type_name,
                                  action="set", field=field, value=str(value))
            if not (r or {}).get("success"):
                raise ExpectationFailed(
                    "mod_settings_field(set, %s.%s=%r) failed: %s"
                    % (type_name, field, value, r))
        settings = {}
        for field in values:
            got = self.session.call("jawa/mod_settings_field", typeName=type_name,
                                    action="get", field=field)
            settings[field] = (got or {}).get("value")
        def _same(got, want):
            # a float field reads back as '3' where the script wrote 3.0 (2026-10-03): compare numbers as numbers
            if got == str(want):
                return True
            if got is None and str(want) == "":
                return True        # an empty string setting reads back null (Greentide crossBiomeBiomeList 2026-10-07)
            if isinstance(got, str) and got.lower() in ("true", "false") and got.lower() == str(want).lower():
                return True        # a bool reads back 'True' where a script wrote 'true' (ShipShields 2026-10-07)
            try:
                return abs(float(got) - float(want)) < 1e-6
            except (TypeError, ValueError):
                return False
        ok = all(_same(settings.get(k), v) for k, v in values.items())
        self._record("set_setting(%s, %s)" % (type_name, values), ok)
        if not ok:
            raise ExpectationFailed(
                "mod_settings_field(%s, %s) did not take -- read back %s"
                % (type_name, values, settings))
        return ok

    def remember_settings(self, type_name, fields, session=None, key=None):
        """Record each field's CURRENT value (once per chain) so Suite.chain's finally writes it back. set_setting and
        every jawa/mod_settings_field set inside a chain call this on their own; call it yourself before anything that
        rewrites settings another way (a proof's Settings("reset") static call), naming the fields it touches."""
        s = session if session is not None else self.session
        if s is None or not hasattr(self, "_touched_settings"):
            return
        for field in fields:
            slot = (type_name, field) if key is None else (type_name, field, key)
            if slot in self._touched_settings:
                continue
            call_kw = {"typeName": type_name, "action": "get", "field": field}
            if key is not None:
                call_kw["key"] = key
            try:
                prior = s.call("jawa/mod_settings_field", **call_kw)
            except Exception:                                    # noqa: BLE001 - an unreadable prior is left alone
                prior = None
            ok = isinstance(prior, dict) and prior.get("success", True) is not False \
                and ("value" in prior or prior.get("success") is True)
            if ok and key is not None and prior.get("present") is False:
                # an absent dictionary entry has no remove action on mod_settings_field; never write "" into it
                self._touched_settings[slot] = _UNREADABLE_SETTING
            elif ok:
                val = prior.get("value")
                # the bridge returns null or drops "value" for an empty string setting (Greentide / Pyrelands live)
                self._touched_settings[slot] = "" if val is None else val
            else:
                self._touched_settings[slot] = _UNREADABLE_SETTING

    def _restore_touched_settings(self):
        """Write every field set_setting touched back to the value it held before the chain first set it. Runs from
        Suite.chain's finally, so it ignores _guard() (a failed component must not skip it) and never raises: a restore
        that fails is printed and recorded, never a verdict. A field whose prior value was unreadable is left alone."""
        touched, self._touched_settings = self._touched_settings, {}
        if self.session is None:
            return []
        out = []
        for slot, prior in reversed(list(touched.items())):
            type_name, field = slot[0], slot[1]
            key = slot[2] if len(slot) > 2 else None
            label = field if key is None else "%s[%s]" % (field, key)
            if prior is _UNREADABLE_SETTING or prior is None:
                out.append((type_name, label, None, "prior unreadable: left as set"))
                continue
            call_kw = {"typeName": type_name, "action": "set", "field": field, "value": str(prior)}
            if key is not None:
                call_kw["key"] = key
            try:
                r = self.session.call("jawa/mod_settings_field", **call_kw)
                ok = bool((r or {}).get("success"))
            except Exception as ex:                              # noqa: BLE001 - restoring never masks the verdict
                r, ok = "%s: %s" % (type(ex).__name__, ex), False
            out.append((type_name, label, prior, ok))
            if not ok:
                print("[modcheck] SETTING RESTORE FAILED %s.%s -> %r: %r" % (type_name, label, prior, r),
                      file=sys.stderr, flush=True)
        try:
            self._record("restore_touched_settings %s" % [(f, p) for _, f, p, _ in out],
                         all(o[3] is True for o in out))
        except Exception:                                        # noqa: BLE001 - no current component is fine
            pass
        return out

    def ensure_faction(self, def_name):
        """Make sure a live Faction instance of `def_name` exists in this
        world, creating one via `jawa/faction_create` if not.

        🔴 Several suites assumed a vanilla FactionDef with
        `requiredCountAtGameStart > 0` (Pirate, most often) is therefore
        GUARANTEED to have a live instance in any generated world -- false
        on this project's own mandated all-DLC test environment.
        `jawa/faction_create`'s own C# docstring names the deterministic
        cause: Biotech's `PirateWaster` declares `replacesFaction` at
        vanilla `Pirate` with `requiredCountAtGameStart` above zero, so
        `FactionGenerator.InitializeFactions` skips generating `Pirate`
        outright whenever Biotech is active -- and CLAUDE.md's standing
        rule is that every test mod list carries all five expansions, no
        ablation. So a quicktest world here never has a live `Pirate`
        faction on its own, ever, by construction (measured live
        2026-09-13 against both Aftermath's and RimProperty's suites,
        independently, same failure). Tolerates the tool's "already
        exists" refusal as success."""
        if not self._guard():
            return None
        r = self.session.call("jawa/faction_create", defName=def_name, dryRun=False)
        self._record("ensure_faction(%s)" % def_name, r)
        # the tool's refusal carries existingCount under `details` (load 13: read at the top level it was never seen,
        # so a world that already HAD the faction failed every suite that ensures one)
        if (r or {}).get("success") or (r or {}).get("existingCount") \
                or ((r or {}).get("details") or {}).get("existingCount"):
            return r
        raise ExpectationFailed(
            "jawa/faction_create(defName=%r) could not ensure a live faction "
            "instance exists: %r" % (def_name, r))

    def bridge_call(self, tool, **params):
        """The escape valve. A mutation through here still owes its own
        `expect_*` afterward -- this does not pay a read-back for you."""
        answer = params.pop("_answer", False)    # the reply IS the measurement: the caller judges it (preconditions)
        if not self._guard():
            return None
        if isinstance(self.session, _ReportingSession):
            r = self.session.call(tool, _answer=answer, **params)
        else:
            r = self.session.call(tool, **params)
        self._record("bridge_call %s" % tool, r)
        if tool == "jawa/spawn_pawn":
            # a pawn the test spawns through the escape valve is as much its own fixture as one made
            # by spawn_pawn(): its injuries and its teardown death are not surprises (MEASURED live)
            for row in (r or {}).get("pawns") or []:
                if row.get("id"):
                    self._declare_fixture(row["id"], row.get("name"))
        if self.watch is not None:
            self.watch.charge_verb("bridge_call:%s" % tool)
        if tool == "jawa/spawn_pawn":
            self._receipt(tool, params.get("kindDef"), r)
        return r

    def _declare_fixture(self, pid, name=None):
        """A pawn the TEST spawned. With a watch it is the watch's fixture (which declares it to clockgate); WITHOUT one
        it is still declared to clockgate's safe_advance stop rule. MODCHECK_SITE_FIX_RAIDS_KILL_THE_RUN: both live
        FlowWorks runs of 2026-10-24 ran `modcheck run FlowWorks` with no --situational, so no Watch existed and the
        fix that declared fixtures only through Watch.expect_fixture never ran: every own-Pirate arrival still stopped
        safe_advance (run4: declared=False on every hostile_arrival). The runner withdraws these at the suite's end."""
        self.fixture_ids.add(pid)
        if self.watch is not None:
            self.watch.expect_fixture(pid, name)
        else:
            import clockgate  # noqa: E402 - modcheck dir is on sys.path wherever suite is importable
            clockgate.declare_fixture(pid)

    def expect(self, kind, matcher, until_tick=None, max_count=None):
        """Declare something THIS chain causes on purpose, so the situational detectors do not call it a
        surprise: a letter (`"letter", {"label_contains": "Wild droid"}`), a hostile
        (`"hostile", {"id": pid}`), a condition, a fire. Only the PRESENCE alarm is suppressed. A no-op
        when no watch is attached, so a script may declare it unconditionally.
        `max_count` BOUNDS it (the per-test contract): `t.expect("condition", {"def": "RM_ForgePulse"}, max_count=1)`
        admits one pulse; a second, or a sibling condition of the same mod, is still reported. Declare by exact
        def/label, never by mod package: the mod under test producing something unapproved is a finding."""
        if self.watch is not None:
            if max_count is None:
                self.watch.expect(kind, matcher, until_tick=until_tick)
            else:
                self.watch.expect(kind, matcher, until_tick=until_tick, max_count=max_count)

    def check_surroundings(self):
        """Sweep the detectors NOW (no game time spent). A script calls this right after a mutation it
        wants proven clean. Returns the hits; raises watch.SurpriseAbort under the abort policy."""
        if not self._guard() or self.watch is None:
            return []
        return self.watch.check()

    # ---------------------------------------------------------- asserts
    def _pawn_pos(self, pawn_id):
        r = self.session.call("jawa/list_pawns", limit=500) or {}
        rows = r.get("pawns")
        if r.get("success") is False or rows is None:
            # an unreadable roster must not read as "the pawn is not there" (expect_pawn_despawned would PASS on it)
            raise ExpectationFailed("jawa/list_pawns unreadable (%s): cannot place pawn %s"
                                    % (str(r.get("message") or r)[:120], pawn_id))
        for p in rows:
            if p.get("id") == pawn_id:
                return p.get("x"), p.get("z")
        if r.get("truncated"):
            raise ExpectationFailed("jawa/list_pawns truncated (%s beyond the limit): pawn %s may be past it"
                                    % (r.get("truncated"), pawn_id))
        return None, None

    def expect_pawn_despawned(self, pawn_id):
        """The pawn no longer appears in `jawa/list_pawns` at all -- the
        correct check for a mod that CONTAINS a pawn (e.g. a trap's
        `innerContainer`, a crate, a vehicle) rather than merely moving it:
        a contained pawn is despawned from the map, so its (x, z) stops
        meaning anything and `expect_in_cell_of` would be the wrong tool
        entirely (see modcheck.suite's `bridge_call` note and the Pits
        pilot's own docstring for why this was learned, not assumed)."""
        if not self._guard():
            return None
        x, z = self._pawn_pos(pawn_id)
        got = x is None
        self._record("expect_pawn_despawned(%s)" % pawn_id, got)
        if not got:
            raise ExpectationFailed(
                "%s is still on the map at (%s,%s), expected despawned/contained"
                % (pawn_id, x, z))
        return got

    def expect_log_contains(self, tag, field=None, value=None, limit=200):
        """Read `jawa/drain_log` for the most recent line containing `tag`
        (a mod's own debug-action log prefix, e.g. '[RMPitsDebug] SCAN_DONE')
        and optionally require `field=value` inside it (a simple
        substring check on '<field>=<value>', matching the
        'key=value key2=value2' shape these debug actions log in). This is
        the read-back channel for any mechanism whose real state lives in a
        C# field with no bridge getter -- see the module docstring on
        writing a component's own debug-action Report line instead of
        inventing a new primitive for every mod."""
        if not self._guard():
            return None
        r = self.session.call("jawa/drain_log", limit=limit, contains=tag)
        rows = [m for m in ((r or {}).get("messages") or [])]
        if self._log_base is False:
            raise ExpectationFailed("UNMEASURED: the log mark taken at chain start was unreadable (jawa/drain_log), so "
                                    "a stale line could not be told from a fresh one (HARNESS)")
        if self._log_base is not None:
            # keep only texts whose total weight grew past the chain-start mark: a line already there is stale
            now = {}
            for m in rows:
                now[m.get("text", "")] = now.get(m.get("text", ""), 0) + max(1, int(m.get("repeats") or 1))
            rows = [m for m in rows if now[m.get("text", "")] > self._log_base.get(m.get("text", ""), 0)]
        msgs = [m.get("text", "") for m in rows]
        line = msgs[-1] if msgs else None
        got = line is not None and (field is None or _kv_in_line(line, field, value))
        self._record("expect_log_contains(%s, %s=%s)" % (tag, field, value), got)
        if not got:
            raise ExpectationFailed(
                "no recent log line matched tag=%r field=%r value=%r "
                "(last matching line: %r)" % (tag, field, value, line))
        return line

    def expect_in_cell_of(self, pawn_id, defName):
        if not self._guard():
            return None
        x, z = self._pawn_pos(pawn_id)
        got = defName in (self.session.things_at(x, z) if x is not None else [])
        self._record("expect_in_cell_of(%s, %s)" % (pawn_id, defName), got)
        if not got:
            raise ExpectationFailed(
                "%s is not in a cell holding %s (at %s,%s)"
                % (pawn_id, defName, x, z))
        return got

    def expect_not_in_cell_of(self, pawn_id, defName):
        if not self._guard():
            return None
        x, z = self._pawn_pos(pawn_id)
        if x is None:
            # gone from the map is not "stands somewhere without it": that would pass on a dead or despawned pawn
            raise ExpectationFailed("UNMEASURED: %s is not on the map, so its cell cannot be read for %s"
                                    % (pawn_id, defName))
        got = defName not in self.session.things_at(x, z)
        self._record("expect_not_in_cell_of(%s, %s)" % (pawn_id, defName), got)
        if not got:
            raise ExpectationFailed(
                "%s IS in a cell holding %s (at %s,%s), expected not to be"
                % (pawn_id, defName, x, z))
        return got

    def expect_reached_past(self, pawn_id, cells):
        """The pawn's position is past the far edge of `cells` along
        whichever axis they spread on -- 'walked through', not 'stopped at'."""
        if not self._guard():
            return None
        px, pz = self._pawn_pos(pawn_id)
        xs = [c[0] for c in cells]
        zs = [c[1] for c in cells]
        along_x = max(xs) - min(xs) >= max(zs) - min(zs)
        vals, pos = (xs, px) if along_x else (zs, pz)
        # the far edge is the end the walk was heading to: a walk toward -x is past min, never max
        got = pos is not None and (pos < min(vals) if vals[-1] < vals[0] else pos > max(vals))
        self._record("expect_reached_past(%s, %d cells)" % (pawn_id, len(cells)), got)
        if not got:
            raise ExpectationFailed(
                "%s did not reach past %s (at %s,%s)" % (pawn_id, cells, px, pz))
        return got

    # ----------------------------------------------------------- evidence
    def screenshot(self, name=None, rect=None, padding=1, ppc=None):
        """`rect=(x, z, w, h)` frames THAT rect (`rimworld/screenshot_cell_rect`)
        instead of the anchor -- a component that must be judged on one subject
        needs the subject in frame, not the anchor. Omitted: unchanged behaviour.
        `ppc=64` (with a rect) captures at that many px per cell, measured on the PNG (play_zoom.py);
        a rect taller than one screen at that zoom is shot in bands and stitched into ONE image."""
        if not self._guard():
            return None
        x, z = self.anchor
        name = name or (self._current.name if self._current else "modcheck")
        if rect and ppc:
            import play_zoom
            if not hasattr(self, "_zoom"):
                self._zoom = play_zoom.Calibration()
            _Shot.n += 1
            path = play_zoom.shoot(self.session, self._zoom, rect, padding, ppc,
                                   "%s_%d_%d" % (name, int(time.time() * 1000), _Shot.n), ExpectationFailed)
            if self._current is not None:
                self._current.screenshots.append(path)
            return path
        path = None
        try:
            self.session.call("jawa/clear_ui")
            if rect:
                rx, rz, rw, rh = rect
                # A unique fileName: without one the tool names the file by the
                # SECOND, so two shots in one second overwrite each other (live
                # 2026-10-01: three spree_wall shots left two files).
                _Shot.n += 1
                r = self.session.call("rimworld/screenshot_cell_rect",
                                      x=rx, z=rz, width=rw, height=rh,
                                      paddingCells=padding,
                                      fileName="%s_%d_%d" % (name, int(time.time() * 1000), _Shot.n))
            else:
                self.session.call("rimworld/jump_camera_to_cell", x=x, z=z)
                r = self.session.call("rimworld/take_screenshot",
                                      fileName="%s_%d" % (name, int(time.time())),
                                      suppressMessage=True)
            path = (r or {}).get("path")
            if rect and not path and "does not fit" in str((r or {}).get("message") or ""):
                path = self._fit_rect_shot(rect, padding, name)
        except Exception:
            path = None
        if not path:
            # The bridge screenshot can return success-and-nothing (spec
            # §2). system_screenshot.py is the OS-level fallback -- see
            # that script's own docstring; imported lazily so an offline
            # selftest never needs pywin32/ctypes on the loader path.
            import os
            import subprocess
            import sys as _sys
            utils = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            out = os.path.join(utils, "..", "..", "..", "Transient", "modcheck",
                               "%s_fallback_%d.bmp" % (name, int(time.time())))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            subprocess.run(["python.exe",
                            os.path.join(utils, "system_screenshot.py"), out],
                           check=False, timeout=120)
            path = out
        if self._current is not None:
            self._current.screenshots.append(path)
        return path

    def _fit_rect_shot(self, rect, padding, name):
        """A rect the cell-rect tool refused as too big for the screen at the current zoom, retaken through play_zoom at
        the px per cell where its width fits one screen (a taller rect is shot in bands and stitched). None when that
        fails too; the caller then falls back as before.
        RIMMANDRAKE_FIT_SUITE_WIDE_RECT_SHOTS_NOT_A_DESKTOP_GRAB (Pyrelands visit 6, 2026-11-22, ArchSmall): every sky
        and whole-map frame was refused at root 24 (one screen 94x50 cells) and replaced by an OS desktop capture, a
        picture of another window. selftest_suite_wide_rect_shot.py holds this."""
        import math
        import play_zoom
        if not hasattr(self, "_zoom"):
            self._zoom = play_zoom.Calibration()
        cal = self._zoom
        p = int(padding or 0)
        try:   # the padding grows the rect only as far as the map edge: off the map the tool refuses (visit 6)
            mi = self.session.call("jawa/map_info") or {}
            sx, sz = int(mi["sizeX"]), int(mi["sizeZ"])
            x0, z0 = max(0, rect[0] - p), max(0, rect[1] - p)
            x1, z1 = min(sx, rect[0] + rect[2] + p), min(sz, rect[1] + rect[3] + p)
            rect, p = (x0, z0, x1 - x0, z1 - z0), 0
        except Exception:   # noqa: BLE001 - no map size: keep the caller's padding, the tool judges it
            pass
        rx, rz, rw, rh = rect
        if cal.k is None:   # learn the window from a small rect that fits at any zoom
            probe = play_zoom._call(self.session, (rx, rz, min(rw, 8), min(rh, 8)), None,
                                    "%s_fitprobe_%d" % (name, int(time.time() * 1000)))
            if not cal.learn(probe):
                return None
        if not (cal.k and cal.wide):
            return None
        ppc = cal.k * cal.wide / (rw + 2 * p + 2 * play_zoom.MARGIN_CELLS + 2)   # the widest px per cell that fits
        ppc = math.floor(ppc * 0.95 * 100) / 100.0
        _Shot.n += 1
        try:
            return play_zoom.shoot(self.session, cal, rect, p, ppc,
                                   "%s_%d_%d" % (name, int(time.time() * 1000), _Shot.n), ExpectationFailed)
        except ExpectationFailed as ex:
            self._record("fit rect shot %s: %s" % (rect, ex), None)
            return None

    def capture_frames(self, n, every_ticks, name=None, rect=None, padding=1):
        """Capture an ORDERED sequence of `n` screenshots, `every_ticks` real
        game ticks apart, as the evidence for a `(change)` must-show line
        (spec §4b). Frame 1 is taken now; the clock advances via
        `wait_ticks` (verified against ticksGame) between frames. The frames
        also land in `screenshots`, and the sequence is recorded with each
        frame's tick offset from the first so the judge sees them in order.

        PROVISIONAL seed (owner 2026-10-01) -- `n` and `every_ticks` are the
        script author's guess per line; no defensible default exists yet.
        Returns the list of frame paths."""
        if not self._guard():
            return []
        if n < 2:
            raise ValueError("capture_frames needs n >= 2 -- one frame cannot "
                             "show change (spec §4b)")
        base = name or (self._current.name if self._current else "modcheck")
        paths, ticks = [], []
        for i in range(n):
            if i:
                self.wait_ticks(every_ticks)
            paths.append(self.screenshot(name="%s_f%d" % (base, i + 1),
                                         rect=rect, padding=padding))
            ticks.append(i * every_ticks)
        if self._current is not None:
            self._current.sequences.append({"paths": paths, "ticks": ticks})
        return paths

    def checkpoint(self, name):
        """No-op in smoke mode. In debug mode, dumps local state so a
        failure can be localised between two checkpoints instead of
        autopsied from the end state (spec, owner addendum 2026-09-12)."""
        if not self.debug or not self._guard():
            return None
        x, z = self.anchor
        state = {
            "name": name,
            "ticksGame": self.session._ticks(),
            "things": self.session.things_at(x, z),
            "pawns": self.session.call("jawa/list_pawns", limit=50).get("pawns"),
        }
        state["screenshot"] = self.screenshot(name="checkpoint_%s" % name)
        if self._current is not None:
            self._current.checkpoints.append(state)
        return state

    # ------------------------------------------------------------- misc
    def _record(self, call, result):
        if self._current is None:
            self.setup_records.append({"call": call, "result": result})
            return
        self._current.evidence.append({"call": call, "result": result})
        from rimdrive import UNVERIFIED
        if result is UNVERIFIED:
            self._current.unverified += 1


class _ComponentCtx(object):
    def __init__(self, ctx, name, toggle, beyond_toggle, shows=None, independent=False):
        self.ctx = ctx
        self.component = Component(name, toggle, beyond_toggle, shows)
        self.component.independent = bool(independent)
        self._lifted = None

    def __enter__(self):
        # an independent row after a valid FAIL: the latch is lifted for this row only, and put back at its end
        if (self.component.independent and getattr(self.ctx, "upstream_failed", False)
                and getattr(self.ctx, "latch_kind", None) == "fail"):
            self._lifted = (self.ctx.upstream_reason, self.ctx.latch_kind, self.ctx.latched_by)
            self.ctx.upstream_failed = False
        # nested components: remember the enclosing row so evidence after the inner row still lands on it
        self._prev = self.ctx._current
        self.ctx._current = self.component
        self._scope = None
        if self.ctx.pre is not None:
            self._scope = self.ctx.pre.scope(self.component.name)
            self._scope.__enter__()
        return self.ctx

    def _withheld(self, verdict, detail):
        """The precondition rule (Suite.preconditions): a PASS/FAIL ended while a fault is pending is UNMEASURED."""
        if self.ctx.pre is None:
            return None
        st, _, det = self.ctx.pre.judge(verdict, "MOD", {"detail": detail})
        if st != UNMEASURED:
            return None
        return "UNMEASURED (a precondition did not hold; %s withheld): %s -- %s" % (
            verdict, "; ".join("%s: %s" % (x["what"], x["why"]) for x in det["unmeasuredBecause"])[:400], str(detail or "")[:200])

    def _invalid(self):
        """The first validity check that says this component's measurement cannot be trusted: (reason, cause, conf), or
        None. A check that raises is evidence, never a verdict."""
        for chk in getattr(self.ctx, "validity_checks", None) or ():
            try:
                hit = chk(self.ctx, self.component)
            except Exception as ex:  # noqa: BLE001
                self.component.evidence.append({"call": "validity %s" % getattr(chk, "__name__", chk),
                                                "result": {"error": "%s: %s" % (type(ex).__name__, ex)}})
                continue
            if hit:
                return hit
        return None

    def __exit__(self, exc_type, exc, tb):
        was_latched = getattr(self.ctx, "upstream_failed", False)
        try:
            return self._exit(exc_type, exc, tb)
        finally:
            if self._scope is not None:
                self._scope.__exit__(None, None, None)
            ctx = self.ctx
            if getattr(ctx, "upstream_failed", False) and not was_latched and getattr(ctx, "latched_by", None) is None:
                # this row set the latch: what kind, and its name for the rows it spoils
                ctx.latched_by = self.component.name
                ctx.latch_kind = "fail" if self.component.verdict == FAIL else "unknown"
            if self._lifted is not None:
                reason, kind, by = self._lifted
                if not ctx.upstream_failed:
                    ctx.upstream_failed = True         # the independent row passed: the chain stays latched as before
                    ctx.upstream_reason, ctx.latch_kind, ctx.latched_by = reason, kind, by
                elif self.component.verdict != FAIL:
                    ctx.latch_kind = "unknown"         # the independent row met a harness fault: nothing more runs
                    ctx.latched_by = ctx.latched_by or by
                else:
                    ctx.upstream_reason, ctx.latch_kind, ctx.latched_by = reason, kind, by

    def _exit(self, exc_type, exc, tb):
        c = self.component
        if exc_type is not None and any(k.__name__ == "RowDone" for k in exc_type.__mro__):
            # an early, normal end of this row: judged as if the body finished. Matched by NAME: `modcheck.suite` and the
            # bare `suite` that modcheck/__init__ imports are two module objects, so a script's RowDone may be the other's.
            exc_type = exc = tb = None
        if exc_type is not None and issubclass(exc_type, StopAfter):
            # a NESTED requested row stopped the chain inside this one: this outer row did not finish, so it is not
            # scored (never a FAIL/finding); it records after its inner rows, so the runner writes it NOT_RUN
            self.ctx._current = self._prev
            return False
        if self.ctx.upstream_failed:
            c.verdict = UNMEASURED
            c.detail = self.ctx.upstream_reason
            c.spoiled_by = getattr(self.ctx, "latched_by", None)
            if RAID_PAUSED in str(c.detail or ""):
                c.verdict, c.execution = NOT_RUN, "not_run"
        elif exc is not None and getattr(exc, "is_surprise_abort", False):
            # A detector (or the harness's own budget/clock guard) ended the run. That is a statement
            # about the ENVIRONMENT, never a verdict on the mod: UNMEASURED, evidence named, no finding.
            c.verdict = UNMEASURED
            c.validity, c.suspected_cause, c.cause_confidence = "invalid", "UNKNOWN", "low"
            c.surprises = exc.summary()
            c.detail = "%s: %s" % (exc.kind, exc)
            if c.surprises["evidence"]:
                c.detail += " [evidence: %s]" % ", ".join(c.surprises["evidence"])
            self.ctx.upstream_failed = True
            self.ctx.upstream_reason = "a surprise ended this chain earlier: " + c.detail[:200]
        elif exc is not None and exc_type is ExpectationFailed and str(exc).startswith("UNMEASURED"):
            # The script itself says it could not measure (e.g. needs a fresh map): that is no finding against the mod.
            c.verdict = UNMEASURED
            c.detail = "%s: %s" % (exc_type.__name__, exc)
            self.ctx.upstream_failed = True
            self.ctx.upstream_reason = "an UNMEASURED component ended this chain earlier: " + c.detail[:200]
        elif exc is not None and RAID_PAUSED in str(exc):
            # raid tests are paused (rimflow/raid_pause.py; owner, 2026-11-23): not run, never a verdict and never a fault
            c.verdict, c.execution = NOT_RUN, "not_run"
            c.detail = str(exc)[:400]
            self.ctx.upstream_failed = True
            self.ctx.upstream_reason = "a paused raid call ended this chain earlier: " + c.detail[:200]
        elif exc is not None and _is_harness_error(exc_type):
            # The script or the transport broke: no answer about the mod came back, so this is no finding against it.
            c.verdict = UNMEASURED
            c.validity, c.suspected_cause, c.cause_confidence = "invalid", "HARNESS", "high"
            c.detail = "UNMEASURED (harness: no answer from the mod): %s: %s" % (exc_type.__name__, exc)
            self.ctx.upstream_failed = True
            self.ctx.upstream_reason = "a harness error ended this chain earlier: " + c.detail[:200]
        elif exc is not None:
            c.detail = "%s: %s" % (exc_type.__name__, exc)
            self.ctx.upstream_failed = True
            why = self._withheld(FAIL, c.detail)
            bad = None if why else self._invalid()
            if why:
                c.verdict, c.detail = UNMEASURED, why
                c.validity, c.suspected_cause, c.cause_confidence = "invalid", "HARNESS", "medium"
                self.ctx.upstream_reason = "an UNMEASURED component ended this chain earlier: " + why[:200]
            elif bad:
                reason, cause, conf = (tuple(bad) + (None, None))[:3]
                c.lead, c.verdict = c.detail, UNMEASURED
                c.validity, c.suspected_cause, c.cause_confidence = "invalid", cause or "UNKNOWN", conf or "low"
                c.detail = "UNMEASURED (invalid: %s; FAIL withheld, kept as lead): %s" % (str(reason)[:300], c.lead[:200])
                self.ctx.upstream_reason = "an invalid measurement ended this chain earlier: " + str(reason)[:200]
            else:
                c.verdict = FAIL
                if getattr(self.ctx, "validity_checks", None):
                    c.validity, c.suspected_cause = "valid", "MOD"
                self.ctx._on_finding(c)
        else:
            why = self._withheld(PASS, c.detail)
            c.verdict, c.detail = (UNMEASURED, why) if why else (PASS, c.detail)
            if why:
                # as an UNMEASURED expectation: the chain's state is no longer known, so later components record UNMEASURED
                self.ctx.upstream_failed = True
                self.ctx.upstream_reason = "an UNMEASURED component ended this chain earlier: " + why[:200]
        self.ctx.components.append(c)
        self.ctx._current = self._prev
        stop = self.ctx.stop_after
        if stop is not None and c.name in stop:
            stop.discard(c.name)
            if not stop:
                raise StopAfter(c.name)
        # Suppress the exception (if any): the CHAIN function continues to
        # its next `with t.component()` block, which will see
        # upstream_failed=True and record UNMEASURED, per spec §1.
        return True


class Suite(object):
    """A named collection of chains for one mod. `chains` preserves
    registration order -- the order components run in, and the order the
    HTML sheet lists them."""

    def __init__(self, name):
        self.name = name
        self.chains = []          # [(name, fn)]
        self.chain_caps = {}      # name -> situational session tick cap override (default: watch.DEFAULT_SESSION_CAP)
        self.offline_chains = set()   # chains that need no game (T0): a targeted live run leaves them out; --full keeps them
        # name -> [glob, ...] relative to the mod dir: files a chain depends on that its source does not name (shared
        # helpers, inherited XML, patches) -- what `modcheck run --changed` maps a changed file through (targeting.changed)
        self.chain_inputs = {}
        self.toggles = []         # Mod Settings toggle names this mod has
        self.biome = None         # bland-world runs: re-tile the map to this BiomeDef for the suite (bland_world.retile)
        self.tile_temperature = None   # ... and optionally set the tile temperature (C), e.g. cold-only flora
        # opt-in (PROOF_VERDICTS_REPAIR_SAME_BUG_EVERY_ROUND): each chain and component is a preconditions scope, so a refused or
        # non-taking bridge_call can never be scored PASS or FAIL (see preconditions.py, TestContext.pre)
        self.preconditions = False

    def chain(self, name, tick_cap=None, offline=False, inputs=None, without_mod=False):
        """`tick_cap`: a chain that legitimately needs more in-game time than the default situational session
        cap (60000) declares its own total here; the watch still sweeps every chunk and caps each wait.
        `offline=True`: the chain touches no game (a Python mirror, the C# SelfTest); a targeted live run skips it
        (it runs at T0, before launch) and only `--full` runs it in the live slot.
        `inputs`: what the chain reads beyond its code and the game (globs relative to the mod dir, plus the
        modcheck/gate.py tokens `?glob`, `@mod_hash`, `@closure:<script>`). The known-good gate keys the chain on them;
        a chain that reads files and declares nothing is never skipped.
        `without_mod=True`: the chain runs on a list WITHOUT this mod (a maker of a save from before the mod); on a kept
        list a run of only such chains does not require the mod's own packageId loaded (runner.keep_want)."""
        def deco(fn):
            suite = self

            def chain_fn(t, _fn=fn, _name=name):
                outer = getattr(t, "session", None)
                if outer is not None and hasattr(t, "_touched_settings"):
                    t.session = _SettingsTrackingSession(outer, t)
                try:
                    if not suite.preconditions or getattr(t, "pre", None) is not None:
                        return _fn(t)
                    t.pre = _PC.Preconditions()
                    raw = t.session
                    if raw is not None:
                        t.session = _ReportingSession(raw, t.pre)
                    try:
                        with t.pre.scope("chain %s" % _name):
                            return _fn(t)
                    finally:
                        t.session, t.pre = raw, None
                finally:
                    if outer is not None and hasattr(t, "_touched_settings"):
                        t.session = outer
                    # every setting this chain set goes back to its PRIOR value, even after a failed component or a throw
                    restore = getattr(t, "_restore_touched_settings", None)
                    if restore is not None:
                        restore()
            chain_fn.__name__, chain_fn.__doc__, chain_fn.__wrapped__ = fn.__name__, fn.__doc__, fn
            self.chains.append((name, chain_fn))
            if tick_cap:
                self.chain_caps[name] = int(tick_cap)
            if offline:
                self.offline_chains.add(name)
            if without_mod:
                self.__dict__.setdefault("without_mod_chains", set()).add(name)
            if inputs is not None:      # inputs=[] is a declaration too: "reads nothing beyond its code" (modcheck/gate.py)
                self.chain_inputs[name] = list(inputs)
            return fn
        return deco

    def components_declared(self):
        """Run every chain fn with a NO-OP recording context (no session, no
        game) to enumerate {"toggle", "beyond_toggle", "shows"} per component,
        for `modcheck.floor.uncovered()` and `floor.uncovered_shows()`. Used by
        lint/floor checks that must not touch a live game to answer 'is the
        floor met' -- including the VISUAL floor, which has to be answerable
        BEFORE a run, since an uncovered must-show line refuses the mod rather
        than failing it."""
        out = []
        probe = _DeclarationProbe()
        for _, fn in self.chains:
            probe.upstream_failed = False
            fn(probe)
            out.extend({"toggle": c.toggle, "beyond_toggle": c.beyond_toggle,
                        "shows": list(c.shows)}
                       for c in probe.components)
            probe.components = []
        return out


class _DeclarationProbe(TestContext):
    """A `TestContext` whose every verb is a pure no-op -- used only to walk
    a chain function's `with t.component(...)` structure for floor/lint
    checks, offline, with no `Session` and no game. Every method that would
    call `self.session` is overridden to do nothing instead."""

    def __init__(self):
        super(_DeclarationProbe, self).__init__(session=None)

    def _guard(self):
        return False   # every verb becomes a no-op; only component() bookkeeping runs
