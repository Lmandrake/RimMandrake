#!/usr/bin/env python3
"""site_watch.py - the quiet reading of a live game, taken by the shared bridge client and judged in one place.

Line RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED. Page: design/RimMandrake/quiet_enforcement_2026-12-14.md
(its §3 holds the promises and their tests). Selftest: selftest_site_watch.py.

The danger it guards (measured 2026-12-14): a dormant mechanoid cluster that map generation put on a fresh quicktest map
stood in 35 keeper saves of ExplosiveKnockback, because the script that staged them called the bridge client directly and
no reading was asked. Fleshbeast and mechanoid lords stood on map 0 of Ignition's range saves and on three extra maps of
LeaningScrub's, because the range census read the current map only. Taking the reading was each script's choice.

How it closes the hole:
  * TAKE. rimbridge_client.RimBridge.call (the funnel that every route passes through) calls `after_call` after every
    load or new game, after every clock advance that moved the clock SAMPLE_TICKS or more past the last reading, and when
    real time stops (pause, speed). `after_call` takes one census (`jawa/site_census`: every map in one read-only call; on
    a companion without it, the current map through `jawa/quiet_site action=read` + `jawa/list_pawns`, and every other
    map is named UNREAD) and appends it to this machine's journal for the game's port. It never raises and never changes
    the game: a census that cannot be read is journalled as unread, never as quiet. A client asks a companion for
    `jawa/site_census` once: after "not found" each later reading of that client goes to the fallback. A run of
    `jawa/run_until` is read from its replies' ticks, each SAMPLE_TICKS; on a companion without `jawa/site_census` a live
    run is not read, because the companion refuses the fallback's read while a run is live (RUN_ACTIVE).
  * JUDGE. `judge(readings, declared)` is the one decider: it lists every breach (a hostile pawn, asleep, dormant, fogged or
    downed included; a manhunter; a hostile lord; a fire; a downed or mental colonist; a game condition other than the
    calm's forced weather), each with its map and cell, minus what the scene's contract declares.
  * GATE. `gate(outcome, judgement, ...)` turns a would-be pass or fail into SITE (a breach) or into could-not-look (no
    complete reading). It never spends a trial. scene_judge and walk_stage call it.

The storyteller and the incident queue are part of the reading: a storyteller that is not held (on) and a queued incident
are breaches too (kinds `storyteller` and `incident`), because either one can put an interferer on the map between two
readings. A save cannot show them (DebugSettings is not saved), so the quiet scan of saved maps classes them HELD; a live
reading reads them.

    python3 src/RimMandrake/Utils/site_watch.py show <Game> [--since <unix>] [--until <unix>]   the journal, judged
"""
import json
import os
import re
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

LOAD_TOOLS = ("rimworld/load_game", "rimworld/load_game_ready", "rimworld/start_debug_game",
              "rimworld/start_debug_game_ready")
CLOCK_TOOLS = ("rimworld/step_game_ticks", "jawa/step_game_ticks", "jawa/safe_advance", "jawa/run_until",
               "jawa/scene_slice", "jawa/time_set_ticks")
REALTIME_TOOLS = ("rimworld/pause_game", "rimworld/set_time_speed", "jawa/set_game_speed")
CENSUS_TOOL = "jawa/site_census"
# The tools whose reply names a run's stage and the game's tick: the tick, not a count in the call, says how far it moved.
RUN_TOOLS = ("jawa/run_until", "jawa/scene_slice")
# A clock advance under this many ticks since the last reading takes none: a frame loop of 1-tick steps would otherwise
# double its bridge calls. A breach that starts inside the gap is read at the next reading or at the verdict's reading.
SAMPLE_TICKS = 60
# The journal is cut to its newest half when it passes this size: one reading is about 1 KB, so this keeps weeks.
JOURNAL_MAX_BYTES = 20 * 1024 * 1024

HOSTILE_KINDS = ("hostile", "dormant", "fogged", "manhunter")
KINDS = HOSTILE_KINDS + ("lord", "threat", "fire", "downed", "mental", "condition", "storyteller", "incident")

QUIET, BREACH, UNREAD = "QUIET", "BREACH", "UNREAD"


# ------------------------------------------------------------------------------------------------ the journal
def journal_dir():
    if os.environ.get("RM_SITE_WATCH_DIR"):
        return os.environ["RM_SITE_WATCH_DIR"]
    import rmpaths
    return (rmpaths.rm_win if os.name == "nt" else rmpaths.rm_str)("scratch", "site_watch")


def journal_path(port):
    return os.path.join(journal_dir(), "port_%s.jsonl" % int(port))


def port_of(game):
    """A game's name (ArchBig, Steve1, ...) -> its bridge port on this machine."""
    import game_instance
    return game_instance.port(game)


def append(port, reading):
    path = journal_path(port)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        if os.path.getsize(path) > JOURNAL_MAX_BYTES:
            with open(path, "rb") as f:
                f.seek(-(JOURNAL_MAX_BYTES // 2), os.SEEK_END)
                tail = f.read()
            tail = tail[tail.find(b"\n") + 1:]
            with open(path + ".cut", "wb") as f:
                f.write(tail)
            os.replace(path + ".cut", path)
    except OSError:
        pass
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(reading, sort_keys=True) + "\n")


def window(port, since=None, until=None):
    """-> the readings journalled for `port` with since <= at <= until (unix seconds; None is open)."""
    out = []
    try:
        f = open(journal_path(port), encoding="utf-8")
    except FileNotFoundError:
        return out
    with f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            at = r.get("at")
            if not isinstance(at, (int, float)):
                continue
            if (since is None or at >= since) and (until is None or at <= until):
                out.append(r)
    return out


# ------------------------------------------------------------------------------------------------ the census
def _d(reply):
    if isinstance(reply, dict) and reply.get("content"):
        try:
            return json.loads(reply["content"][0]["text"])
        except (ValueError, KeyError, IndexError, TypeError):
            return reply
    return reply if isinstance(reply, dict) else {"success": False, "message": str(reply)[:300]}  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line


_PAWN_TEXT = re.compile(r"^(?P<id>\S+) (?P<kind>\S+) \((?P<faction>[^)]*)\) at (?P<x>-?\d+),(?P<z>-?\d+)")


def _absent(message):
    """True when the companion said that it has no jawa/site_census (the live words: "Tool 'jawa/site_census' not found")."""
    m = str(message)
    return CENSUS_TOOL in m and ("not found" in m or "unknown tool" in m)


def census(call, trigger="", tick_hint=None, watch=None):
    """call(tool, params) -> reply. -> one reading (a dict). Never raises: what could not be read is in `unread`.
    watch: the client's Watch. A companion that said it has no jawa/site_census is not asked again by that client (DirectSun's
    range rehearse asked ArchBig 1,275 times, 2026-12-14); its readings keep the first refusal in census_refused."""
    reading = {"at": time.time(), "trigger": trigger, "pid": os.getpid(),
               "script": os.path.basename(sys.argv[0]) if sys.argv else "", "maps": [], "unread": []}
    if watch is not None and watch.no_census:
        reading["census_refused"] = watch.no_census
        return _fallback(call, reading)
    try:
        r = _d(call(CENSUS_TOOL, {}))
    except Exception as e:  # noqa: BLE001  (an absent tool raises in some clients)
        r = {"success": False, "message": "%s: %s" % (type(e).__name__, e)}
    if watch is not None and r.get("success") is not True and _absent(r.get("message") or r.get("error") or r):
        watch.no_census = "asked once for this client: %s" % str(r.get("message") or r.get("error") or r)[:240]  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line
    if r.get("success") is True and isinstance(r.get("maps"), list):
        reading.update(source=CENSUS_TOOL, tick=r.get("ticksGame"), storyteller=r.get("storyteller"),
                       queued=r.get("queued"), calm=r.get("calm"), maps=r["maps"])
        reading["unread"] += ["census row: %s" % e for e in r.get("readErrors") or []]
        return reading
    reading["census_refused"] = str(r.get("message") or r.get("error") or r)[:300]  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line
    return _fallback(call, reading)


def _fallback(call, reading):
    """A companion without jawa/site_census: the current map, read through the calm's reader and the pawn list."""
    reading["source"] = "fallback"
    try:
        q = _d(call("jawa/quiet_site", {"action": "read"}))
        if not isinstance(q.get("controls"), list):
            raise ValueError(str(q.get("message") or q)[:300])  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line
        ctl = {c.get("name"): c for c in q["controls"] if isinstance(c, dict)}
        m = {"id": q.get("mapId"), "current": True, "hostiles": [], "lords": [], "colonists": [], "conditions": []}
        for t in (ctl.get("hostiles") or {}).get("things") or []:
            g = _PAWN_TEXT.match(str(t))
            if not g:
                reading["unread"].append("hostile row not parsed: %s" % str(t)[:120])  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line
                continue
            fac = g.group("faction")
            m["hostiles"].append({"id": g.group("id"), "def": g.group("kind"), "kind": g.group("kind"),
                                  "faction": None if fac == "no faction" else fac, "x": int(g.group("x")),
                                  "z": int(g.group("z")), "dormant": None, "fogged": None, "lord": None})
        m["hostilesTotal"] = len(m["hostiles"])
        fires = [str(t) for t in (ctl.get("fires") or {}).get("things") or []]
        m["fires"], m["fireCells"] = len(fires), [f.replace("fire at ", "") for f in fires[:20]]
        m["conditions"] = [{"def": str(t), "forcedWeather": False} for t in (ctl.get("game_conditions") or {}).get("things") or []]
        m["threats"] = [{"id": str(t).split(" ")[0], "def": None, "x": None, "z": None, "faction": None}
                        for t in (ctl.get("threat_structures") or {}).get("things") or []]
        for name in ("hostiles", "fires", "game_conditions", "threat_structures"):
            if (ctl.get(name) or {}).get("status") == "COULD_NOT_READ":
                reading["unread"].append("%s: %s" % (name, (ctl.get(name) or {}).get("detail")))
        st = ctl.get("storyteller") or {}
        reading["storyteller"] = None if st.get("status") == "COULD_NOT_READ" else st.get("status") == "NOT_CALM"
        qd = re.search(r"(\d+) queued", str((ctl.get("incident_queue") or ctl.get("queue") or {}).get("detail") or ""))
        reading["queued"] = int(qd.group(1)) if qd else None
        reading["tick"] = q.get("ticksGame")
        reading["calm"] = q.get("calm")
        p = _d(call("jawa/list_pawns", {"faction": "player"}))
        if not isinstance(p.get("pawns"), list):
            reading["unread"].append("colonists: %s" % str(p.get("message") or p)[:200])  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line
        else:
            m["colonists"] = [{"id": x.get("id"), "x": x.get("x"), "z": x.get("z"), "downed": bool(x.get("downed")),
                               "mental": x.get("mentalState")} for x in p["pawns"]
                              if isinstance(x, dict) and x.get("intelligence") == "Humanlike"
                              and (x.get("downed") or x.get("mentalState"))]
        reading["maps"] = [m]
        info = _d(call("rimworld/get_game_info", {}))
        n = info.get("mapCount")
        if not isinstance(n, int):
            reading["unread"].append("the map count: %s" % str(info)[:160])  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line
        elif n > 1:
            reading["unread"].append("%d other map(s): the companion has no %s, and the fallback reads the current map "
                                     "only (deploy the companion: bridgetools/build.py --apply)" % (n - 1, CENSUS_TOOL))
    except Exception as e:  # noqa: BLE001
        reading["unread"].append("the fallback census: %s: %s" % (type(e).__name__, str(e)[:300]))  # cut-ok: a failed reply's opening names its cause; each journal reading stays one short line
    return reading


# ------------------------------------------------------------------------------------------------ the decider
def findings(reading):
    """-> [{kind, what, map, x, z, id, def, faction}] for one reading: every thing that can act on a test by itself,
    a storyteller that is on and a queued incident included."""
    rows = []
    if reading.get("storyteller"):
        rows.append({"kind": "storyteller", "id": None, "def": None, "faction": None, "map": None, "x": None, "z": None,
                     "what": "the storyteller was on (not held): it can fire an incident between two readings"})
    if reading.get("queued"):
        rows.append({"kind": "incident", "id": None, "def": None, "faction": None, "map": None, "x": None, "z": None,
                     "what": "%s incident(s) queued in the storyteller's incident queue" % reading["queued"]})
    for m in reading.get("maps") or []:
        mid = m.get("id")
        for h in m.get("hostiles") or []:
            fac = h.get("faction")
            mental = str(h.get("mental") or "")
            if h.get("dormant"):
                kind = "dormant"
            elif h.get("fogged"):
                kind = "fogged"
            elif fac is None or mental.startswith("Manhunter"):
                kind = "manhunter"
            else:
                kind = "hostile"
            notes = [w for w, on in (("asleep or dormant", h.get("dormant")), ("in fog", h.get("fogged")),
                                     ("downed", h.get("downed"))) if on]
            rows.append({"kind": kind, "id": h.get("id"), "def": h.get("def"), "faction": fac, "map": mid,
                         "x": h.get("x"), "z": h.get("z"),
                         "what": "%s %s of %s%s%s" % (h.get("def"), h.get("id"), fac or "no faction",
                                                      " (%s)" % ", ".join(notes) if notes else "",
                                                      ", lord %s" % h["lord"] if h.get("lord") else "")})
        more = (m.get("hostilesTotal") or 0) - len(m.get("hostiles") or [])
        if more > 0:
            rows.append({"kind": "hostile", "id": None, "def": None, "faction": None, "map": mid, "x": None, "z": None,
                         "what": "%d more hostile pawn(s) beyond the census's row cap" % more})
        for l in m.get("lords") or []:
            rows.append({"kind": "lord", "id": None, "def": l.get("job"), "faction": l.get("faction"), "map": mid,
                         "x": None, "z": None, "what": "a lord of hostile %s (%s) with %s pawn(s)"
                         % (l.get("faction"), l.get("job"), l.get("pawns"))})
        for b in m.get("threats") or []:
            flags = [w for w in ("turret", "spawner", "dormant", "causer") if b.get(w)]
            rows.append({"kind": "threat", "id": b.get("id"), "def": b.get("def"), "faction": b.get("faction"), "map": mid,
                         "x": b.get("x"), "z": b.get("z"), "what": "threat structure %s %s of %s%s" % (
                             b.get("def"), b.get("id"), b.get("faction"), " (%s)" % ", ".join(flags) if flags else "")})
        if m.get("fires"):
            cells = m.get("fireCells") or []
            x, z = (int(v) for v in cells[0].split(",")) if cells else (None, None)
            rows.append({"kind": "fire", "id": None, "def": "Fire", "faction": None, "map": mid, "x": x, "z": z,
                         "count": m["fires"], "cells": list(cells),
                         "what": "%d fire(s), first at %s" % (m["fires"], ", ".join(cells[:5]) or "unread cells")})
        for c in m.get("colonists") or []:
            kind = "downed" if c.get("downed") else "mental"
            rows.append({"kind": kind, "id": c.get("id"), "def": None, "faction": None, "map": mid, "x": c.get("x"),
                         "z": c.get("z"), "what": "colonist %s %s" % (c.get("id"), "downed" if c.get("downed")
                                                                       else "in mental state %s" % c.get("mental"))})
        for c in m.get("conditions") or []:
            if not c.get("forcedWeather"):
                rows.append({"kind": "condition", "id": None, "def": c.get("def"), "faction": None, "map": mid,
                             "x": None, "z": None, "what": "game condition %s" % c.get("def")})
    return rows


def _family(kind):
    return "hostile" if kind in HOSTILE_KINDS else kind


def check_declared(declared):
    """-> [why a declaration is malformed]. A declaration names a kind, optionally a def, id or faction, and its why."""
    out = []
    for d in declared or ():
        if not isinstance(d, dict):
            out.append("a declaration is an object: %r" % (d,))
            continue
        if d.get("kind") not in KINDS:
            out.append("declared kind %r is none of %s" % (d.get("kind"), ", ".join(KINDS)))
        if len(str(d.get("why") or "").split()) < 3:
            out.append("declared %s has no why (three words at least: what the scene needs it for)" % d.get("kind"))
    return out


def excused(row, declared):
    """-> the declaration that excuses `row`, or None. A declared `hostile` excuses each hostile family kind (dormant,
    fogged, manhunter) and its lord; a def, id or faction narrows it to that thing."""
    for d in declared or ():
        if not isinstance(d, dict):
            continue
        dk = d.get("kind")
        if not (dk == row["kind"] or _family(dk) == _family(row["kind"]) or (dk == "hostile" and row["kind"] == "lord")):
            continue
        if d.get("id") and d["id"] != row.get("id"):
            continue
        if d.get("def") and d["def"] != row.get("def") and row["kind"] != "lord":
            continue
        if d.get("faction") and d["faction"] != row.get("faction"):
            continue
        return d
    return None


# What a walk's site may hold (judge's `declared`): walk_stage takes every capture paused and refuses a tick that moved,
# so no incident can fire between the reading and the pictures. Every other interferer is a breach.
WALK_DECLARED = (
    {"kind": "storyteller", "why": "the user's walk save plays with its storyteller; the captures are taken paused"},
    {"kind": "incident", "why": "the user's walk save keeps its queue; the captures are taken paused, tick unmoved"},
)


def judge(readings, declared=()):
    """The one decider. -> {state: QUIET|BREACH|UNREAD, breaches, excused, unread, readings, held (the storyteller and
    queue readings, for the judge's packet)}.
    BREACH: an undeclared interferer in any reading. UNREAD (no breach): no reading, or a reading that could not see all."""
    bad = check_declared(declared)
    if bad:
        raise ValueError("; ".join(bad))
    breaches, excuse, unread, seen = [], [], [], set()
    held = {"storyteller_on": [], "queued": []}
    for r in readings:
        for u in r.get("unread") or []:
            unread.append("%s (reading at %s, %s)" % (u, r.get("tick"), r.get("trigger")))
        if not r.get("maps") and not r.get("unread"):
            unread.append("a reading with no map (at %s, %s)" % (r.get("at"), r.get("trigger")))
        if r.get("storyteller") is None:
            unread.append("the storyteller switch (reading at %s, %s)" % (r.get("tick"), r.get("trigger")))
        if r.get("storyteller"):
            held["storyteller_on"].append(r.get("tick"))
        if r.get("queued") is None:
            unread.append("the incident queue (reading at %s, %s)" % (r.get("tick"), r.get("trigger")))
        elif r.get("queued"):
            held["queued"].append(r.get("queued"))
        for row in findings(r):
            key = (row["kind"], row.get("id") or row["what"], row.get("map"))
            if key in seen:
                continue
            seen.add(key)
            row = dict(row, tick=r.get("tick"), trigger=r.get("trigger"))
            d = excused(row, declared)
            (excuse if d else breaches).append(dict(row, declared=d.get("why")) if d else row)
    if not readings:
        unread.append("no quiet reading was taken in the window")
    state = BREACH if breaches else (UNREAD if unread else QUIET)
    return {"state": state, "breaches": breaches, "excused": excuse, "unread": unread, "readings": len(readings),
            "held": held}


def gate(outcome, judgement, decides=("PASS", "FAIL"), site="SITE", unread="UNMEASURED"):
    """-> (outcome, why). A would-be `decides` outcome becomes `site` on a breach and `unread` when the reading is not
    complete; every other outcome stands. Never a pass, never a fail, never a spent trial for a breach."""
    if outcome not in decides:
        return outcome, None
    if judgement["state"] == BREACH:
        return site, "the site was not quiet: " + "; ".join(lines(judgement["breaches"])[:8])
    if judgement["state"] == UNREAD:
        return unread, "the quiet reading is not complete: " + "; ".join(judgement["unread"][:4])
    return outcome, None


def lines(rows):
    return ["%s: %s, map %s%s" % (r["kind"], r["what"], r.get("map"),
                                  ", cell %s,%s" % (r["x"], r["z"]) if r.get("x") is not None else "") for r in rows]


def gate_row(row, now=None, reader=None):
    """A live row (maturation.py live-row / visit-row) that claims PASS or FAIL. The recorder, not the row's writer, reads
    the quiet reading: the journal of the row's game from `run_started` (unix seconds: when the run began) to now.
    -> (row, refusal). refusal is a string when the row cannot be written as it stands (no run_started); otherwise the row
    carries `site` (the judged reading) and `site_checked`, and a breach or an incomplete reading turns its verdict to
    UNMEASURED with class SITE (breach, `site_breach` true: no trial spent) or outcome COULD NOT LOOK (unread)."""
    r = dict(row)
    if str(r.get("verdict") or "").upper() not in ("PASS", "FAIL"):
        return r, None
    since = r.get("run_started")
    if not isinstance(since, (int, float)) or isinstance(since, bool):
        return r, ("a PASS or FAIL row needs run_started (unix seconds, when the run began): the recorder reads the "
                   "game's quiet readings from then to now (site_watch.py). path to pass: add \"run_started\": <time.time() "
                   "at the start of the run> to the row")
    now = time.time() if now is None else now
    try:
        readings = (reader or (lambda g, a, b: window(port_of(g), a, b)))(r.get("game"), since, now)
        j = judge(readings, r.get("declared") or [])
    except Exception as e:  # noqa: BLE001  (another machine's game, an unreadable journal, a bad declaration)
        j = {"state": UNREAD, "breaches": [], "excused": [], "unread": ["%s: %s" % (type(e).__name__, e)],
             "readings": 0, "held": {}}
    r["site"] = {"source": "site_watch", "state": j["state"], "readings": j["readings"], "since": since, "until": now,
                 "breaches": lines(j["breaches"]), "excused": lines(j["excused"]), "unread": j["unread"][:10]}
    r["site_checked"] = j["state"] != UNREAD
    if j["state"] == BREACH:
        r.update(verdict="UNMEASURED", outcome="ENVIRONMENT FAULT", site_breach=True, was_verdict=row.get("verdict"),
                 spoiled_by="site_watch: %s (recorded in row.site)" % "; ".join(r["site"]["breaches"]),
                 **{"class": "SITE"})
    elif j["state"] == UNREAD:
        r.update(verdict="UNMEASURED", outcome="COULD NOT LOOK", was_verdict=row.get("verdict"))
    return r, None


def quiet_fixture(tick=1, at=None):
    """A complete quiet reading of one map: what a selftest's fake journal holds for a site that was quiet."""
    return {"at": time.time() if at is None else at, "trigger": "fixture", "tick": tick, "source": CENSUS_TOOL,
            "storyteller": False, "queued": 0, "calm": True, "unread": [],
            "maps": [{"id": 0, "current": True, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
                      "colonists": [], "fires": 0, "fireCells": [], "conditions": []}]}


# ------------------------------------------------------------------------------------------------ the client's hook
def _tick(v):
    """-> the game tick as an int, or None. The companion writes a run's ticks as doubles (JawaBenchHandsCore.cs:
    (double)run.EndTick) and the census writes ints: a check for int alone read every run reply as tickless, so each one
    took a reading (Steve1, 2026-12-14: 2,405 readings in 478 s)."""
    if type(v) is int:
        return v
    if type(v) is float and v.is_integer():
        return int(v)
    return None


class Watch(object):
    """Per client: when the last reading was taken, and how many ticks have run since."""

    def __init__(self):
        self.ticks_since = 0
        self.last = None
        self.last_tick = None       # the game tick of the last reading, when it was read
        self.closed_run = None      # the last run whose closing reply was weighed: its repeated status reads take none
        self.no_census = None       # the companion's refusal of jawa/site_census: set, it is not asked again

    def wants(self, tool, params, reply=None):
        p = params or {}
        if tool in LOAD_TOOLS:
            return True
        if tool in REALTIME_TOOLS:
            return True
        if tool not in CLOCK_TOOLS:
            return False
        if tool in ("jawa/safe_advance",) and p.get("action", "start") not in ("start", None):
            return False
        if tool in RUN_TOOLS:
            d = _d(reply) if reply is not None else {}
            stage, tick = d.get("stage"), _tick(d.get("tick"))
            if stage is not None and tick is not None:
                if stage != "closed" and self.no_census:
                    return False            # the fallback's jawa/quiet_site read is refused while a run is live
                if stage == "closed":
                    if d.get("run") is not None and d.get("run") == self.closed_run:
                        return False
                    self.closed_run = d.get("run")
                return self.last_tick is None or abs(tick - self.last_tick) >= SAMPLE_TICKS
        n = p.get("ticks")
        if type(n) is not int:
            return True                     # a run to a condition, or an unknown count: read after it
        self.ticks_since += n
        return self.ticks_since >= SAMPLE_TICKS


def after_call(client, tool, params, reply):
    """Called by RimBridge.call after `tool` answered. Takes a reading when the call loaded a map or moved the clock, and
    journals it for the client's port. Never raises; returns the reading or None."""
    try:
        w = getattr(client, "_site_watch", None)
        if w is None:
            w = client._site_watch = Watch()
        if not w.wants(tool, params, reply):
            return None
        if _d(reply).get("success") is False and tool in LOAD_TOOLS:
            return None                     # no map was made or loaded
        w.ticks_since = 0
        reading = take(client, trigger=tool)
        w.last = reading
        tick = _tick(reading.get("tick"))
        if tick is None and tool in RUN_TOOLS:
            tick = _tick(_d(reply).get("tick"))
        w.last_tick = tick
        return reading
    except Exception:  # noqa: BLE001  (the watch must never break a call that worked)
        return None


def journal_on():
    """The journal is written where the real bridge is reached: python.exe on Windows (WSL2 is NAT-mode and reaches no
    game). A WSL selftest that fakes a RimBridge must never write a reading into a real game's journal, as for
    rimbridge_client.EVIDENCE_LOG. RM_SITE_WATCH_DIR names a journal anywhere (the selftest's own folder)."""
    return os.name == "nt" or bool(os.environ.get("RM_SITE_WATCH_DIR"))


def take(client, trigger="asked"):
    """Take one reading now through `client` (a RimBridge) and journal it. -> the reading."""
    w = getattr(client, "_site_watch", None)
    if w is None:
        w = client._site_watch = Watch()
    reading = census(lambda t, p: client._call_one(t, p, check=False), trigger=trigger, watch=w)
    reading["endpoint"] = "%s:%s" % (getattr(client, "host", "?"), getattr(client, "port", "?"))
    if journal_on():
        try:
            append(client.port, reading)
        except OSError as e:
            reading["unread"].append("the journal could not be written: %s" % e)
    return reading


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("game")
    s.add_argument("--since", type=float)
    s.add_argument("--until", type=float)
    a = ap.parse_args(argv)
    rows = window(port_of(a.game), a.since, a.until)
    j = judge(rows)
    print("%s: %d reading(s); %s" % (a.game, j["readings"], j["state"]))
    for line in lines(j["breaches"]):
        print("  BREACH " + line)
    for u in j["unread"]:
        print("  UNREAD " + u)
    if j["held"]["storyteller_on"]:
        print("  held: the storyteller was ON at tick(s) %s" % j["held"]["storyteller_on"][:10])
    return 0 if j["state"] == QUIET else (1 if j["state"] == BREACH else 2)


if __name__ == "__main__":
    sys.exit(main())
