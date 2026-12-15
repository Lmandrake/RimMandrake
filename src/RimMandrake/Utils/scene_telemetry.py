#!/usr/bin/env python3
"""scene_telemetry.py - one telemetry record per live scene run, written by the program, and the faults printed as they happen.

Page: design/specs/2026-12-15-scene-telemetry/boundary.md (promises and tests). Selftest: selftest_scene_telemetry.py.
Line RIMMANDRAKE_BUILD_THE_THREE_FAST_DIAGNOSIS_RULES_INTO_THE.

The bridge client's one funnel (rimbridge_client.RimBridge.call) calls `note` after every call, so no route skips it.
A run is the window between `begin(scene)` and `end()`; a process that calls the bridge with no `begin` is one run.

    import scene_telemetry as ST
    ST.begin("sc_shock_floor_live", mod="GimmeSomeSlack")
    ... the scene's bridge calls ...
    ST.check_staged(call, [{"name": "floor", "def": "RM_ShockFloor", "cell": [120, 88]}])   # one read; a miss is a STAGING fault
    ST.check_needs(call, ["Thing_Human123"])     # food and mood of the staged pawns; starving or breaking is SITE
    ST.fault("the floor read dead 2 ticks after the load", "MOD", reading={"live": 0, "total": 4})
    path = ST.end()

    python3 src/RimMandrake/Utils/scene_telemetry.py show <file.json>      the record and its reading, in lines
    python3 src/RimMandrake/Utils/scene_telemetry.py last <Game>           the newest record of a game on this machine
"""
import json
import os
import re
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

LOAD_TOOLS = frozenset(("rimworld/load_game", "rimworld/load_game_ready", "rimworld/start_debug_game",
                        "rimworld/start_debug_game_ready", "rimworld/go_to_main_menu", "rimworld/save_game"))
CLOCK_TOOLS = frozenset(("rimworld/step_game_ticks", "jawa/step_game_ticks", "jawa/safe_advance", "jawa/run_until",
                         "jawa/scene_slice", "jawa/time_set_ticks"))
SPEED_TOOLS = frozenset(("rimworld/pause_game", "rimworld/set_time_speed", "jawa/set_game_speed"))
CAPTURE_WORDS = ("screenshot", "capture", "_shot", "frame_grab")
STEPS = ("load", "stage", "wait", "read", "capture", "other")
FAULT_CLASSES = ("MOD", "STAGING", "INSTRUMENT", "HARNESS", "TIMING", "SITE", "SCENE")
TEST_KINDS = {"STAGING": "staging", "INSTRUMENT": "instrument", "HARNESS": "harness", "TIMING": "timing",
              "SITE": "site", "SCENE": "staging"}
TEST_FAULT, NO_TEST_FAULT, CANNOT_TELL = "TEST FAULT", "NO TEST FAULT SEEN", "CANNOT TELL"
# budget: danger=a record per scene run with no bound fills the data disk (about 4 KB a record, 10 runs a minute in a
# budget: dense proof); ends no work: the oldest records of the port folder are removed past it
KEEP_RECORDS = 400
# budget: danger=a polling loop that fails every call floods the run's output and hides the first fault; ends no work:
# budget: past it the lines are counted, and the record keeps every failure
PRINT_LINES = 40
# budget: danger=a Player.log that grew by gigabytes in one run (an exception every tick) would be read whole at the
# budget: run's end; ends no work: only the last LOG_READ_MAX bytes are read and the record says the read was cut
LOG_READ_MAX = 4 * 1024 * 1024
ERROR_LINE = re.compile(r"Exception\b|^Error\b|Error in |Config error in |Could not (?:find|resolve|load|execute)")
SKIP_LINE = re.compile(r"^\s+at |^\(Filename:|^UnityEngine\.|^Verse\.Log:")
FAIL_WORDS = ("timeout", "timed out", "deadline")
# hunger: the two reads of a pawn's needs. A pawn_need reply (any action) holds every need after the call; a
# pawn_break_thresholds reply holds the mood and the pawn's own minor break line (traits move it pawn to pawn).
NEED_TOOL, BREAK_TOOL = "jawa/pawn_need", "jawa/pawn_break_thresholds"
NO_BREAK_LINE = ("no mental breaker", "no mood need")     # an animal or a mech: no break line, so nothing is unread
GONE = "No pawn matching"     # JawaBenchPawnTools.FindPawn: no spawned, held or living world pawn has the id (dead or vanished)
# budget: danger=a run that reads the needs of every colonist on a big map puts hundreds of rows in each record; ends no
# work: past it the record keeps the count, and every starving or breaking pawn is kept as a fact
HUNGER_ROWS = 50

PLAYER_LOG = None            # a test puts a path here; else rimbridge_client's candidates, best first
_RUN = None                  # the open run
_SEQ = [0]
_now = time.time


def _out_dir():
    if "RM_SCENE_TELEMETRY_DIR" in os.environ:
        return os.environ["RM_SCENE_TELEMETRY_DIR"]
    script = os.path.basename(sys.argv[0]) if sys.argv else ""
    if script.startswith("selftest"):
        return ""            # a selftest's calls are played by a fake: they would read as a live scene run
    import rmpaths
    return (rmpaths.rm_win if os.name == "nt" else rmpaths.rm_str)("scratch", "scene_telemetry")


def _say(line):
    try:
        print("[scene-telemetry] " + line, file=sys.stderr, flush=True)
    except Exception:  # noqa: BLE001 - a print is never a crash
        pass


def _commit():
    """-> the repo's HEAD, read from .git files (no git process: a git through wsl.exe timed out 4 of 4, FlowWorks
    2026-12-15), or None."""
    try:
        root = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
        git = os.path.join(root, ".git")
        if os.path.isfile(git):
            with open(git, encoding="utf-8") as f:
                git = os.path.join(root, f.read().split(":", 1)[1].strip())
        with open(os.path.join(git, "HEAD"), encoding="utf-8") as f:
            head = f.read().strip()
        if not head.startswith("ref:"):
            return head
        ref = head.split(" ", 1)[1].strip()
        path = os.path.join(git, ref)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                return f.read().strip()
        with open(os.path.join(git, "packed-refs"), encoding="utf-8") as f:
            for line in f:
                if line.rstrip().endswith(" " + ref):
                    return line.split(" ", 1)[0]
    except (OSError, IndexError):
        return None
    return None


_LOG_FOUND = []   # the Player.log path, once found: a search costs about 43 ms, once per scene run


def _log_path():
    if PLAYER_LOG is not None:
        return PLAYER_LOG
    if _LOG_FOUND:
        return _LOG_FOUND[0]
    try:
        import rimbridge_client as RC
        for p in RC._player_log_candidates():
            if p and os.path.isfile(p):
                _LOG_FOUND.append(p)
                return p
    except Exception:  # noqa: BLE001 - a log that cannot be found is UNREAD in the record
        return None
    return None


def _size(path):
    try:
        return os.path.getsize(path)
    except (OSError, TypeError):
        return None


def kind_of(tool, read_only):
    if tool in LOAD_TOOLS:
        return "load"
    if tool in CLOCK_TOOLS or tool in SPEED_TOOLS:
        return "wait"
    if any(w in tool for w in CAPTURE_WORDS):
        return "capture"
    return "read" if read_only else "stage"


def _reply(out):
    if isinstance(out, dict) and out.get("content"):
        try:
            return json.loads(out["content"][0]["text"])
        except Exception:  # noqa: BLE001
            return out
    return out if isinstance(out, dict) else {}


def _tick_pause(tool, params, d, outcome):
    """-> (tick or None, ticks advanced or None, paused or None, speed or None) that one reply and its call say."""
    st = d.get("state") if isinstance(d.get("state"), dict) else {}
    tick = None
    for v in (d.get("tickTo"), d.get("tick"), st.get("tick"), d.get("ticksGame")):
        if type(v) is int:
            tick = v
            break
    adv = None
    if type(d.get("tickFrom")) is int and type(d.get("tickTo")) is int:
        adv = d["tickTo"] - d["tickFrom"]
    paused = None
    for v in (d.get("paused"), st.get("paused")):
        if isinstance(v, bool):
            paused = v
            break
    if outcome != "ok":
        return tick, adv, paused, None
    speed = None
    if tool == "rimworld/pause_game":
        paused = True if paused is None else paused
        speed = "Paused"
    elif tool in ("rimworld/set_time_speed", "jawa/set_game_speed"):
        speed = str((params or {}).get("speed") or (params or {}).get("value") or "?")
        paused = speed.lower() in ("paused", "0", "pause") if paused is None else paused
    elif tool in ("jawa/safe_advance", "rimworld/step_game_ticks", "jawa/step_game_ticks"):
        paused = True if paused is None else paused      # these step the clock with the game paused
        speed = "stepped"
    return tick, adv, paused, speed


class Run(object):
    def __init__(self, scene, mod=None, game=None, port=None, implicit=False):
        _SEQ[0] += 1
        self.scene, self.mod, self.game, self.port, self.implicit = scene, mod, game, port, implicit
        self.started = _now()
        self.n = _SEQ[0]
        self.calls = []          # [t0, t1, tool, kind, outcome, tick, adv, paused, speed, why]
        self.faults, self.staged, self.speeds = [], [], []
        self.mods = None
        self.mods_asked = False
        self.needs = {}          # pawn id -> the newest reading of its food and mood
        try:
            self.stored = bool(_out_dir())
        except Exception:  # noqa: BLE001
            self.stored = False
        self.printed = 0
        self.commit = _commit()
        self.log = _log_path()
        self.log_from = _size(self.log)
        self.ended = None

    # ---- feed
    def add(self, tool, params, read_only, t0, t1, out=None, exc=None):
        d = _reply(out) if exc is None else {}
        outcome, why = "ok", None
        if exc is not None:
            text = "%s: %s" % (type(exc).__name__, exc)
            outcome = "timeout" if any(w in text.lower() for w in FAIL_WORDS) or "Timeout" in type(exc).__name__ else "error"
            why = text
        elif isinstance(d, dict) and d.get("success") is False:
            said = d.get("message") or d.get("error") or d.get("refused") or d.get("why")
            outcome, why = "refused", str(said) if said else json.dumps(d, default=str)[:300]  # cut-ok: a reply with no reason field: its shape is the reading; bridge_calls.jsonl keeps the call
        tick, adv, paused, speed = _tick_pause(tool, params, d if isinstance(d, dict) else {}, outcome)
        self.calls.append([t0, t1, tool, kind_of(tool, read_only), outcome, tick, adv, paused, speed, why])
        if speed is not None:
            self.speeds.append([round(t0 - self.started, 3), speed])
        if tool == "rimworld/get_mod_configuration_status" and isinstance(d, dict) and d.get("activeMods"):
            self.mods = _mods(d)
        if tool in (NEED_TOOL, BREAK_TOOL) and exc is None and isinstance(d, dict) and (params or {}).get("pawn"):
            self.take_needs(tool, params["pawn"], d, t0)
        if outcome != "ok":
            self._print("CALL %s %s at +%.1fs: %s" % (outcome.upper(), tool, t0 - self.started, why))

    def take_needs(self, tool, pawn, d, t, why=None):
        """Keep the newest food and mood reading of one pawn from a pawn_need or pawn_break_thresholds reply (why: the
        read failed). A pawn that turns starving or breaking prints one line at once; the reading decides at the end from
        the newest reading, so a pawn the harness fed before the test acted reads fed."""
        row = self.needs.setdefault(str(pawn), {"pawn": str(pawn)})
        was = (row.get("starving"), row.get("breaking"))
        at = round(t - self.started, 3) if isinstance(t, (int, float)) else None
        tick = d.get("ticksGame") if type(d.get("ticksGame")) is int else None
        if why is not None:
            if "food_pct" not in row and "food" not in row and tool == NEED_TOOL:
                row["unread"] = why
            elif tool == BREAK_TOOL and "break_minor" not in row:
                row["break"] = "UNREAD: " + why
            return row
        if tool == NEED_TOOL and d.get("success") is False and str(d.get("message") or "").startswith(GONE):
            # a pawn that died or was vanished: it can neither starve nor break, so it is no unread fact
            row.update(gone=str(d["message"])[:120], starving=False, breaking=False)  # cut-ok: FindPawn's message; the call is in bridge_calls.jsonl
            row.pop("unread", None)
            row.pop("break", None)
        elif tool == NEED_TOOL and isinstance(d.get("needs"), list):
            levels = {n.get("need"): n for n in d["needs"] if isinstance(n, dict)}
            food = levels.get("Food")
            if food is None:
                row.update(food="none", starving=False)      # the pawn has no Food need: it cannot starve
            else:
                pct, level = food.get("pct"), food.get("level")
                num = [v for v in (pct, level) if isinstance(v, (int, float)) and not isinstance(v, bool)]
                if num:
                    row.update(food_pct=pct, food_level=level, starving=min(num) <= 0)   # Need_Food: Starving at CurLevel 0
                    row.pop("food", None)
            mood = levels.get("Mood")
            if mood is not None and isinstance(mood.get("level"), (int, float)):
                row["mood"] = mood["level"]
                if isinstance(row.get("break_minor"), (int, float)):
                    row["breaking"] = mood["level"] < row["break_minor"]
            if "food_pct" in row or row.get("food") == "none":
                row.pop("unread", None)
            row.update(needs_at_s=at, needs_tick=tick)
        elif tool == BREAK_TOOL:
            if d.get("success") is True and isinstance(d.get("thresholdMinor"), (int, float)):
                mood = d.get("curMood") if isinstance(d.get("curMood"), (int, float)) else row.get("mood")
                row.update(mood=mood, break_minor=d["thresholdMinor"], break_at_s=at)
                row["breaking"] = bool(d.get("minorIsImminent") or d.get("majorIsImminent") or d.get("extremeIsImminent")
                                       or (isinstance(mood, (int, float)) and mood < d["thresholdMinor"]))
                row.pop("break", None)
            else:
                said = str(d.get("message") or d.get("error") or "")
                if any(w in said for w in NO_BREAK_LINE):
                    row.update({"break": "n/a", "breaking": False})
                elif "break_minor" not in row:
                    row["break"] = "UNREAD: " + (said or "no thresholds in the reply")
        if row.get("starving") and not was[0]:
            self._print("HUNGER pawn %s starving (Food %s) at +%.1fs" % (pawn, row.get("food_pct"), at or 0))
        if row.get("breaking") and not was[1]:
            self._print("HUNGER pawn %s breaking (mood %s under its minor break line %s) at +%.1fs"
                        % (pawn, row.get("mood"), row.get("break_minor"), at or 0))
        return row

    def _hunger(self):
        if not self.needs:
            return {"state": "UNREAD", "why": "no pawn's needs were read in this run (check_needs, or a jawa/pawn_need "
                                              "reply through the bridge client)"}
        rows = [self.needs[k] for k in sorted(self.needs)]
        unread = []
        for r in rows:
            if "unread" in r:
                unread.append("%s: %s" % (r["pawn"], r["unread"]))
            elif isinstance(r.get("break"), str) and r["break"].startswith("UNREAD:"):
                unread.append("%s: %s" % (r["pawn"], r["break"]))
        read = [r for r in rows if "unread" not in r and not (
            isinstance(r.get("break"), str) and r["break"].startswith("UNREAD:") and "food_pct" not in r and "food" not in r)]
        return {"state": "READ" if read else "UNREAD", "why": None if read else "every needs read failed",
                "pawns": rows[:HUNGER_ROWS], "pawns_total": len(rows),  # cut-ok: the first rows and the count; the lists below keep every starving and breaking pawn
                "starving": [r["pawn"] for r in rows if r.get("starving")],
                "breaking": [r["pawn"] for r in rows if r.get("breaking")],
                "unread": unread}

    def _print(self, line):
        self.printed += 1
        if self.printed <= PRINT_LINES:
            _say("%s | %s" % (self.scene, line))
        elif self.printed == PRINT_LINES + 1:
            _say("%s | more lines are kept in the record only" % self.scene)

    def fault(self, reason, klass, reading=None, say=True):
        """say=False: the caller printed the fault line itself (scene_range._record_fault)."""
        klass = klass if klass in FAULT_CLASSES else "HARNESS"
        row = {"at_s": round(_now() - self.started, 3), "class": klass, "why": str(reason)}
        if reading is not None:
            row["reading"] = reading
        self.faults.append(row)
        # rule 1: the fault and its reason are printed when they happen, never only with the record at the end
        if say:
            _say("FAULT %s | %s at +%.1fs: %s%s" % (self.scene, klass, row["at_s"], row["why"],
                                                     (" | reading: " + json.dumps(reading, default=str)[:400]) if reading is not None else ""))  # cut-ok: a printed line; the record keeps the reading whole
        return row

    # ---- the record
    def record(self, outcome=None, site=None, log=None):
        self.ended = self.ended or _now()
        steps = {k: {"calls": 0, "wall_s": 0.0, "ticks": 0, "ticks_unread": 0} for k in STEPS}
        paused_s = running_s = unknown_s = 0.0
        reads = {"paused": 0, "running": 0, "unknown": 0}
        state = None
        last = self.started
        first_tick = last_tick = None
        for t0, t1, tool, kind, outcome_, tick, adv, paused, speed, why in sorted(self.calls, key=lambda c: c[0]):
            s = steps[kind]
            s["calls"] += 1
            s["wall_s"] += max(0.0, t1 - t0)
            if tool in CLOCK_TOOLS:
                if adv is None:
                    s["ticks_unread"] += 1
                else:
                    s["ticks"] += adv
            gap = max(0.0, t0 - last)
            busy = 0.0 if tool in CLOCK_TOOLS else max(0.0, t1 - t0)   # inside a clock call the game is stepped, not waiting
            for span in (gap, busy):
                if state is True:
                    paused_s += span
                elif state is False:
                    running_s += span
                else:
                    unknown_s += span
            if kind == "read":
                reads["paused" if state is True else "running" if state is False else "unknown"] += 1
            if paused is not None:
                state = paused
            if tick is not None:
                first_tick = tick if first_tick is None else first_tick
                last_tick = tick
            last = max(last, t1)
        tail = max(0.0, self.ended - last)
        if state is True:
            paused_s += tail
        elif state is False:
            running_s += tail
        else:
            unknown_s += tail
        for s in steps.values():
            s["wall_s"] = round(s["wall_s"], 3)
        failed = [{"at_s": round(c[0] - self.started, 3), "tool": c[2], "outcome": c[4], "why": c[9]}
                  for c in self.calls if c[4] != "ok"]
        rec = {
            "schema": 1, "scene": self.scene, "mod": self.mod, "implicit": self.implicit,
            "script": os.path.basename(sys.argv[0]) if sys.argv else "", "argv": [a[:80] for a in sys.argv[1:8]],
            "game": self.game or os.environ.get("RM_GAME_INSTANCE"), "port": self.port, "pid": os.getpid(),
            "unit": os.environ.get("RM_DETACHED_UNIT"),
            "started": round(self.started, 3), "ended": round(self.ended, 3), "wall_s": round(self.ended - self.started, 3),
            "commit": self.commit, "mods": self.mods or {"state": "UNREAD", "why": "no mod-list reply in this run"},
            "steps": steps,
            "ticks": {"first": first_tick, "last": last_tick,
                      "advanced": (last_tick - first_tick) if first_tick is not None and last_tick is not None else None},
            "speeds": self.speeds[:50],
            "paused_polling_s": round(paused_s, 3), "running_s": round(running_s, 3), "unknown_pause_s": round(unknown_s, 3),
            "reads_by_pause": reads,
            "calls": len(self.calls), "calls_failed": failed[:100], "calls_failed_total": len(failed),  # cut-ok: the first 100 rows and the count; bridge_calls.jsonl keeps every call
            "staged": self.staged,
            "site": site if site is not None else {"state": "UNREAD", "why": "no port"},
            "hunger": self._hunger(),
            "log_errors": log if log is not None else {"state": "UNREAD", "why": "no Player.log found"},
            "faults": self.faults, "first_fault": self.faults[0] if self.faults else None,
            "outcome": outcome,
        }
        rec["reading"] = reading(rec)
        return rec


def _mods(d):
    rows = sorted((r for r in d.get("activeMods") or [] if isinstance(r, dict)),
                  key=lambda r: r.get("activeLoadOrder") if type(r.get("activeLoadOrder")) is int else 10 ** 6)
    return {"state": "READ", "session_hash": d.get("loadedSessionHash"),
            "packages": [str(r.get("packageId") or "").lower() for r in rows]}


# ------------------------------------------------------------------------------------------------ the program's reading
def reading(rec):
    """The program's fault reading of one record. -> {"state", "kind", "facts", "unread"}. Pure.

    TEST FAULT: a fact of the record says the test, not the mod, made or hid the result: a staged thing missing from its
    cell (staging), a fault the scene classed STAGING/INSTRUMENT/HARNESS/TIMING/SITE/SCENE, a call that failed or timed out
    (harness or timing), a site breach (site). NO TEST FAULT SEEN: every fact a diagnosis needs was read and none says so.
    CANNOT TELL: no fact says test fault, and a fact the diagnosis needs could not be read (named in `unread`)."""
    facts = []
    for s in rec.get("staged") or []:
        if not s.get("found"):
            facts.append({"key": "staged_missing:%s" % s.get("name"), "kind": "staging",
                          "what": "staged %s (%s) not found at %s" % (s.get("name"), s.get("def"), s.get("cell"))})
    for f in rec.get("faults") or []:
        if f.get("class") in TEST_KINDS:
            facts.append({"key": "fault:%s" % f["class"].lower(), "kind": TEST_KINDS[f["class"]], "what": f.get("why")})
    for c in rec.get("calls_failed") or []:
        if c.get("outcome") in ("error", "timeout"):
            facts.append({"key": "call_%s:%s" % (c["outcome"], c.get("tool")),
                          "kind": "timing" if c["outcome"] == "timeout" else "harness",
                          "what": "%s %s: %s" % (c.get("tool"), c["outcome"], c.get("why"))})
    hunger = rec.get("hunger") or {}
    for p in hunger.get("starving") or []:
        facts.append({"key": "hunger:starving:%s" % p, "kind": "site",
                      "what": "pawn %s is starving (Food at 0): hunger, not the mod, can move what it does" % p})
    for p in hunger.get("breaking") or []:
        facts.append({"key": "hunger:breaking:%s" % p, "kind": "site",
                      "what": "pawn %s has its mood under its minor mental break line: a break can take it off the test" % p})
    site = rec.get("site") or {}
    for b in site.get("breaches") or []:
        facts.append({"key": "site:%s" % (b.split(" ", 1)[0] if isinstance(b, str) else "breach"), "kind": "site",
                      "what": b})
    unread = []
    if (site.get("state") or "UNREAD") == "UNREAD":
        unread.append("site: " + str(site.get("why") or "the quiet reading was not taken"))
    logs = rec.get("log_errors") or {}
    if logs.get("state") == "UNREAD":
        unread.append("log: " + str(logs.get("why")))
    for u in hunger.get("unread") or []:
        unread.append("hunger: " + str(u))
    if (rec.get("mods") or {}).get("state") == "UNREAD":
        unread.append("mods: " + str((rec.get("mods") or {}).get("why")))
    if facts:
        kinds = sorted({f["kind"] for f in facts})
        return {"state": TEST_FAULT, "kind": kinds[0] if len(kinds) == 1 else ",".join(kinds), "facts": facts[:20],
                "unread": unread}
    if unread:
        return {"state": CANNOT_TELL, "kind": None, "facts": [], "unread": unread}
    return {"state": NO_TEST_FAULT, "kind": None, "facts": [], "unread": [],
            "log_errors_seen": (logs.get("count") or 0)}


# ------------------------------------------------------------------------------------------------ site and log at the end
def _site_window(port, since, until):
    """-> the judged site_watch readings of the window, read from the journal's tail (the journal holds weeks)."""
    if port is None:
        return {"state": "UNREAD", "why": "no port"}
    try:
        import site_watch as SW
        path = SW.journal_path(port)
        rows = []
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            end = f.tell()
            pos, buf = end, b""
            while pos > 0:
                step = min(256 * 1024, pos)
                pos -= step
                f.seek(pos)
                buf = f.read(step) + buf
                lines = buf.split(b"\n")
                buf = lines[0]
                whole = lines[1:] if pos > 0 else lines      # at the file's start the first piece is a whole line
                done = False
                for line in reversed(whole):
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    at = r.get("at")
                    if not isinstance(at, (int, float)):
                        continue
                    if at < since:
                        done = True
                        break
                    if at <= until:
                        rows.append(r)
                if done:
                    break
        rows.reverse()
        if not rows:
            return {"state": "UNREAD", "why": "the site journal holds no reading in this run's window"}
        j = SW.judge(rows, ())
        return {"state": j["state"], "readings": len(rows), "breaches": SW.lines(j["breaches"])[:20],
                "unread": j["unread"][:5], "first_tick": rows[0].get("tick"), "last_tick": rows[-1].get("tick")}
    except FileNotFoundError:
        return {"state": "UNREAD", "why": "no site journal for port %s on this machine" % port}
    except Exception as exc:  # noqa: BLE001 - a reading that cannot be taken is UNREAD, never quiet
        return {"state": "UNREAD", "why": "%s: %s" % (type(exc).__name__, exc)}


def _log_window(path, start):
    if path is None or start is None:
        return {"state": "UNREAD", "why": "no Player.log found" if path is None else "Player.log size unread at the start"}
    try:
        size = os.path.getsize(path)
        if size < start:
            return {"state": "UNREAD", "why": "Player.log was replaced during the run (the game restarted)"}
        cut = size - start > LOG_READ_MAX
        with open(path, "rb") as f:
            f.seek(max(start, size - LOG_READ_MAX))
            text = f.read().decode("utf-8", "replace")
        lines = [ln for ln in text.splitlines() if ERROR_LINE.search(ln) and not SKIP_LINE.search(ln)]
        return {"state": "READ", "count": len(lines), "first": [ln[:300] for ln in lines[:10]], "bytes": size - start,  # cut-ok: a pointer view; the lines stand whole in Player.log at `path`
                "cut": cut, "path": path, "from_byte": start}
    except OSError as exc:
        return {"state": "UNREAD", "why": "%s: %s" % (type(exc).__name__, exc)}


# ------------------------------------------------------------------------------------------------ the API
def current():
    return _RUN


def begin(scene, mod=None, game=None, port=None):
    """Open a run (an open run is ended and written first). -> the Run."""
    global _RUN
    if _RUN is not None:
        end()
    _RUN = Run(str(scene), mod=mod, game=game, port=port)
    _say("RUN %s begins" % _RUN.scene)
    return _RUN


def _implicit_name():
    named = os.environ.get("RM_SCENE_TELEMETRY_SCENE", "").strip()
    if named:
        return named
    script = os.path.basename(sys.argv[0]) if sys.argv else "process"
    return " ".join([script] + [a for a in sys.argv[1:5]])[:160]  # cut-ok: a run's display name; the record keeps argv


MODS_TOOL = "rimworld/get_mod_configuration_status"
_IN_MODS_READ = [False]


def _read_mods(client):
    """One read of the loaded mod list per run, after its first call that is not a load (a call during a load could
    wait the bridge's whole call limit). The read goes through the funnel, so it is counted as a read of the run."""
    run = _RUN
    if run is None or run.mods is not None or run.mods_asked or client is None or not callable(getattr(client, "call", None)):
        return
    if not run.stored:
        return              # a run whose record is not kept (a selftest's fake client) is never sent a call of its own
    run.mods_asked = True
    _IN_MODS_READ[0] = True
    try:
        client.call(MODS_TOOL, {})
    except Exception as exc:  # noqa: BLE001 - an unread list is UNREAD in the record, never a crash
        run.mods = {"state": "UNREAD", "why": "%s: %s" % (type(exc).__name__, exc)}
    finally:
        _IN_MODS_READ[0] = False
    if run.mods is None:
        run.mods = {"state": "UNREAD", "why": "the mod-list reply held no active mods"}


def note(tool, params, read_only, t0, t1, out=None, exc=None, client=None):
    """The funnel's hook. Never raises."""
    global _RUN
    try:
        if _RUN is None:
            _RUN = Run(_implicit_name(), port=getattr(client, "port", None), implicit=True)
        if _RUN.port is None:
            _RUN.port = getattr(client, "port", None)
        _RUN.add(tool, params, read_only, t0, t1, out=out, exc=exc)
        if (not _IN_MODS_READ[0] and exc is None and tool not in LOAD_TOOLS and tool != MODS_TOOL
                and os.environ.get("RM_SCENE_TELEMETRY_MODS", "1") != "0"):
            _read_mods(client)
    except Exception:  # noqa: BLE001 - telemetry never breaks a bridge call
        pass


def fault(reason, klass, reading=None):
    """Print a fault with its reason now (rule 1), and keep it for the record. -> the row, or None with no run."""
    global _RUN
    try:
        if _RUN is None:
            _RUN = Run(_implicit_name(), implicit=True)
        return _RUN.fault(reason, klass, reading)
    except Exception:  # noqa: BLE001
        return None


def check_staged(call, rows):
    """Look for each staged thing at its cell with one read (jawa/list_things over the rows' bounding rect).
    rows: [{"name", "def", "cell": [x, z]}]. A thing not found is a STAGING fault, printed at once. -> [found rows]."""
    rows = [dict(r) for r in rows or []]
    if not rows:
        return []
    xs = [int(r["cell"][0]) for r in rows]
    zs = [int(r["cell"][1]) for r in rows]
    rect = "%d,%d,%d,%d" % (min(xs), min(zs), max(xs) - min(xs) + 1, max(zs) - min(zs) + 1)
    try:
        out = _reply(call("jawa/list_things", rect=rect, limit=100000))
        things = out.get("things") if isinstance(out, dict) else None
        if not isinstance(things, list):
            raise ValueError("no things list in the reply: %s" % str(out)[:200])  # cut-ok: an error line; the call is in bridge_calls.jsonl
    except Exception as exc:  # noqa: BLE001 - a census that cannot be read is no finding about the staging
        for r in rows:
            r.update(found=None, why="the cell census could not be read: %s: %s" % (type(exc).__name__, exc))
        if _RUN is not None:
            _RUN.staged.extend(rows)
            _RUN.fault("the staged things could not be looked for: %s" % exc, "INSTRUMENT")
        return rows
    at = {}
    for t in things:
        pos = t.get("position") or t.get("pos") or t.get("cell")
        if isinstance(pos, dict):
            key = (pos.get("x"), pos.get("z"))
        elif isinstance(pos, (list, tuple)) and len(pos) >= 2:
            key = (pos[0], pos[-1]) if len(pos) == 2 else (pos[0], pos[2])
        elif isinstance(pos, str) and "," in pos:
            parts = [p.strip(" ()") for p in pos.split(",")]
            key = (int(float(parts[0])), int(float(parts[-1])))
        else:
            key = (t.get("x"), t.get("z"))
        at.setdefault(key, []).append(str(t.get("def") or t.get("defName") or ""))
    for r in rows:
        key = (int(r["cell"][0]), int(r["cell"][1]))
        r["found"] = r.get("def") in at.get(key, [])
        if not r["found"]:
            r["there"] = at.get(key, [])[:8]
    if _RUN is not None:
        _RUN.staged.extend(rows)
        for r in rows:
            if not r["found"]:
                _RUN.fault("staged %s (%s) is not at %s; the cell holds %s" % (r.get("name"), r.get("def"), r["cell"],
                                                                                r.get("there") or "nothing"), "STAGING")
    return rows


def check_needs(call, pawns):
    """Read the food and mood of each staged pawn: one jawa/pawn_need list and one jawa/pawn_break_thresholds read per
    pawn. A starving pawn, or a pawn whose mood is under its own minor break line, reads TEST FAULT (site) at the end and
    prints one line at once; a needs read that fails leaves the pawn UNREAD and the reading CANNOT TELL.
    call(tool, **params) -> reply. pawns: ids (or rows with "id"/"pawn"). -> [the pawns' rows]."""
    out = []
    for p in pawns or []:
        pid = str(p.get("id") or p.get("pawn")) if isinstance(p, dict) else str(p)
        for tool, params in ((NEED_TOOL, {"pawn": pid, "action": "list"}), (BREAK_TOOL, {"pawn": pid})):
            t = _now()
            try:
                d, why = _reply(call(tool, **params)), None
                if tool == NEED_TOOL and not isinstance((d or {}).get("needs"), list):
                    why = "no needs list in the reply: %s" % str(d.get("message") or d)[:200]  # cut-ok: an error line; the call is in bridge_calls.jsonl
            except Exception as exc:  # noqa: BLE001 - a read that fails is UNREAD, never a crash and never fed
                d, why = {}, "%s: %s" % (type(exc).__name__, exc)
            gone = tool == NEED_TOOL and isinstance(d, dict) and str(d.get("message") or "").startswith(GONE)
            if _RUN is not None:
                _RUN.take_needs(tool, pid, d or {}, t, why=None if gone else why)
            if gone:
                break           # a pawn gone from the game has no break line to ask for
        if _RUN is not None:
            out.append(dict(_RUN.needs.get(pid) or {"pawn": pid}))
    return out


def _prune(folder, keep=None):
    """Remove the oldest records (by their run's start in the name) past KEEP_RECORDS; the one just written stays."""
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json") and n != keep)
        for n in names[:max(0, len(names) - (KEEP_RECORDS - 1))]:
            os.remove(os.path.join(folder, n))
    except OSError:
        pass


def end(outcome=None):
    """Close the open run and write its record. -> the record's path, or None (no run, no call, or the store is off)."""
    global _RUN
    run, _RUN = _RUN, None
    if run is None:
        return None
    try:
        run.ended = _now()
        if not run.calls and not run.faults:
            return None
        rec = run.record(outcome, site=_site_window(run.port, run.started, run.ended), log=_log_window(run.log, run.log_from))
        r = rec["reading"]
        folder = _out_dir()
        if folder or not run.implicit:
            _say("RUN %s ends in %.1fs: %d calls (%d failed), paused under polling %.1fs, reading %s%s"
                 % (run.scene, rec["wall_s"], rec["calls"], rec["calls_failed_total"], rec["paused_polling_s"], r["state"],
                 (" (%s)" % r["kind"]) if r.get("kind") else (": unread " + "; ".join(r["unread"])) if r["unread"] else ""))
        if not folder:
            run.last_record = rec
            return None
        folder = os.path.join(folder, "port_%s" % (run.port if run.port is not None else "none"))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "%s_%d_%06d.json" % (time.strftime("%Y%m%dT%H%M%S", time.gmtime(run.started)),
                                                       os.getpid(), run.n))
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1, default=str)
        os.replace(tmp, path)
        _prune(folder, keep=os.path.basename(path))
        run.last_record = rec
        return path
    except Exception as exc:  # noqa: BLE001 - a record is never a crash
        _say("the record could not be written: %s: %s" % (type(exc).__name__, exc))
        return None


def _at_exit():
    end()


import atexit  # noqa: E402
atexit.register(_at_exit)


# ------------------------------------------------------------------------------------------------ reading the store
def records_for(port, until=None, store=None):
    """-> the paths of a port's records, newest first, whose run ended at or before `until` (unix seconds)."""
    folder = os.path.join(store or _out_dir() or "", "port_%s" % port)
    try:
        names = sorted((n for n in os.listdir(folder) if n.endswith(".json")), reverse=True)
    except OSError:
        return []
    out = []
    for n in names:
        p = os.path.join(folder, n)
        if until is not None:
            try:
                with open(p, encoding="utf-8") as f:
                    if (json.load(f).get("ended") or 0) > until:
                        continue
            except (OSError, ValueError):
                continue
        out.append(p)
    return out


def for_look(port, scene, until, store=None):
    """The record a live look of `scene` on the game at `port` reads: the newest run of that scene that ended before the
    look, else the newest run on that game (the one that left the scene standing). -> {"match", "path", "record"} or
    {"match": "none", "why"}."""
    paths = records_for(port, until=until, store=store)
    if not paths:
        return {"match": "none", "why": "no scene telemetry record of port %s on this machine" % port}
    newest = None
    for p in paths[:60]:
        try:
            with open(p, encoding="utf-8") as f:
                rec = json.load(f)
        except (OSError, ValueError):
            continue
        newest = newest or (p, rec)
        if scene and (rec.get("scene") == scene or scene in (rec.get("argv") or [])
                      or any(scene in str(a) for a in rec.get("argv") or [])):
            return {"match": "scene", "path": p, "record": rec}
    if newest is None:
        return {"match": "none", "why": "no readable record of port %s" % port}
    return {"match": "last run on this game", "path": newest[0], "record": newest[1]}


def summary_lines(rec):
    r = rec.get("reading") or {}
    out = ["%s on %s: %.1fs, %d calls, %d failed; reading %s%s" % (
        rec.get("scene"), rec.get("game") or rec.get("port"), rec.get("wall_s") or 0, rec.get("calls") or 0,
        rec.get("calls_failed_total") or 0, r.get("state"), (" (%s)" % r["kind"]) if r.get("kind") else "")]
    for k, s in sorted((rec.get("steps") or {}).items()):
        if s.get("calls"):
            out.append("  %-8s %4d calls %8.2fs %8s ticks%s" % (k, s["calls"], s["wall_s"], s["ticks"],
                                                               (" (+%d unread)" % s["ticks_unread"]) if s.get("ticks_unread") else ""))
    out.append("  paused under polling %.2fs, running %.2fs, unknown %.2fs; reads %s" % (
        rec.get("paused_polling_s") or 0, rec.get("running_s") or 0, rec.get("unknown_pause_s") or 0, rec.get("reads_by_pause")))
    for f in r.get("facts") or []:
        out.append("  fact %s: %s" % (f["key"], f["what"]))
    for u in r.get("unread") or []:
        out.append("  unread %s" % u)
    if rec.get("first_fault"):
        out.append("  first fault: %s %s" % (rec["first_fault"]["class"], rec["first_fault"]["why"]))
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    s = sub.add_parser("show")
    s.add_argument("path")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("last")
    s.add_argument("game")
    s.add_argument("--scene")
    a = ap.parse_args(argv)
    if a.verb == "show":
        with open(a.path, encoding="utf-8") as f:
            rec = json.load(f)
    else:
        import site_watch as SW
        got = for_look(SW.port_of(a.game), a.scene, time.time())
        if got["match"] == "none":
            print("could not look: " + got["why"])
            return 2
        print("%s (%s)" % (got["path"], got["match"]))
        rec = got["record"]
    print(json.dumps(rec, indent=1) if getattr(a, "json", False) else "\n".join(summary_lines(rec)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
