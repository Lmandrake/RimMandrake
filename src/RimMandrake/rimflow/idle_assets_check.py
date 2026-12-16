#!/usr/bin/env python3
"""idle_assets_check.py: find an asset idle beside eligible work, or work that waits on a Conductor act, and wake the
Conductor window with it (RIMMANDRAKE_BUILD_THE_HALF_HOUR_IDLE_ASSETS_CHECK_THAT_WAKES). No model, no tokens.

WHY. On 2026-12-05 three workers ended between 4:10 PM and 4:43 PM PST with acts for the Conductor (switch FlowWorks
on, lift the game-work pause, decide Graffiti's blind round). The Conductor window had restarted at 4:30 PM, nothing
woke it, Archmagi's load sat under its line, and the owner saw it first.

Page: design/specs/2026-12-05-idle-assets-wake/boundary.md (the finding kinds, the sources, the limits).

    python3 src/RimMandrake/rimflow/idle_assets_check.py read    the findings now; writes nothing. Exit 0 nothing found,
                                                                 1 found, 2 could not look, 3 failed
    python3 src/RimMandrake/rimflow/idle_assets_check.py tick    rm-idle-assets.timer's call: read, keep the streaks,
                                                                 post each finding that stood two readings to the window
    python3 src/RimMandrake/rimflow/idle_assets_check.py show    the restart wake's line and the last reading's lines
"""
import datetime as dt
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# budget: danger=a stopped tick's old reading shown as now; ends no work: a view's freshness (conductor_stops.READING_STALE_S)
STALE_S = 3 * 3600
# budget: danger=a dead timer's last reading shown to a fresh window as now; ends no work: two firings of the 30 min timer
WAKE_STALE_S = 3600
DUE_READINGS = 2           # a finding is posted at its second reading in a row: one reading alone is often a tick in flight
CMD = "python3 src/RimMandrake/rimflow/idle_assets_check.py"
RULING = "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS"
PAUSES = (("game", "game-work", r"game[- ]work",
           'python3 src/RimMandrake/rimflow/list_dispatch.py pause game off --why "<the item it waited on closed>"'),
          ("review", "code review", r"code[- ]review",
           'python3 src/RimMandrake/rimflow/list_dispatch.py pause off --why "<the item it waited on closed>"'))
CITED = re.compile(r"(?<![A-Za-z0-9_])[A-Z][A-Z0-9_]{7,}(?![A-Za-z0-9_])")
ADVANCE = re.compile(r"maturation\.py advance \S+ --to \S+ --conductor-decision \"[^\"]*\"")
WHOLE_JOB_UNIT = re.compile(r"rm-(codex|gemini)-job-[A-Za-z0-9_.-]+")
PROVIDER_MOVE = re.compile(
    r"\b(?:moves?|moved|moving|shifts?|shifted|shifting|goes|going|runs?|running|builds?|building|"
    r"sent|send|sending|handed|routed|switched)\b[^.;\n]{0,40}?\b(?:to|on|onto)\s+(gemini|codex)\b",
    re.I,
)
# An off whose words name a wait on HIM (an interactive design pass, his walk, his pick): no act of the Conductor clears
# it, so it is listed under what only he can give, never an off_ready finding. Danger: at 9:27 AM PST 2026-12-15 the check
# woke the Conductor to switch ColdStorage on while its off said "needs interactive design pass with user"
# (RIMMANDRAKE_IDLE_ASSETS_CHECK_PY_FORM_ERROR_9_27_AM). Read only on an off that carries his words (`said`).
HIS_WAIT = re.compile(
    r"\binteractive\b[^.;\n]{0,40}?\b(?:pass|session|sitting|review|walk)\b"
    r"|\b(?:his|the (?:user|owner)'s)\s+(?:walk|pick|look|sitting|answer|choice|design pass)\b"
    r"|\bwait(?:s|ing)?\s+(?:on|for)\s+(?:him|the (?:user|owner))\b",
    re.I,
)
CONV_LINE = re.compile(r"^([A-Za-z0-9_]+)\s+Stage\s+(3|4\+5|6)\s+\([^)]+\)\s+DIVERGING\b")


class Blind(object):
    """A source that could not be read, with its cause. Never read as "nothing idle"."""

    def __init__(self, cause):
        self.cause = str(cause)

    def __repr__(self):
        return "Blind(%r)" % self.cause


def _one(x, n=300):
    s = " ".join(str(x or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"  # cut-ok: a line names its source; the whole text is in the source


def _epoch(v):
    """ISO time or epoch -> epoch, or None when it cannot be read."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    try:
        t = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()


def _pac(t):
    try:
        import zoneinfo
        return dt.datetime.fromtimestamp(t, zoneinfo.ZoneInfo("America/Los_Angeles")).strftime("%-I:%M %p %Z")
    except Exception:  # noqa: BLE001
        return "UNMEASURED time"


# ---- the finding kinds: pure over the sources -----------------------------------------------------------------------

class _Src(object):
    """The sources of one reading: each blind source is named once in `blind`."""

    def __init__(self, src, now):
        self.src, self.now, self.blind, self._seen = src, now, [], set()

    def blind_one(self, name, cause):
        if name not in self._seen:
            self._seen.add(name)
            self.blind.append((name, _one(cause, 400)))

    def get(self, name):
        v = self.src.get(name)
        if v is None:
            self.blind_one(name, "it returned no reading")
            return None
        if isinstance(v, Blind):
            self.blind_one(name, v.cause)
            return None
        return v

    def reading(self, name):
        """A tick's reading: None (blind) when it carries no time or is older than STALE_S."""
        rd = self.get(name)
        if rd is None:
            return None
        at = rd.get("at") if isinstance(rd, dict) else None
        if not isinstance(at, (int, float)):
            self.blind_one(name, "the reading carries no time")
            return None
        if self.now - at > STALE_S:
            self.blind_one(name, "the reading is %d min old" % ((self.now - at) // 60))
            return None
        return rd

    def condition(self, name, reader, arg, scope):
        try:
            answer = reader(arg)
        except (Exception, SystemExit) as e:
            answer = Blind("%s: %s" % (type(e).__name__, e))
        if isinstance(answer, Blind):
            ok, reading = None, answer.cause
        elif answer is None:
            ok, reading = None, "it returned no reading"
        else:
            ok, reading = answer
        if ok is None:
            self.blind_one(name, "%s: %s" % (scope, reading))
        return ok, reading


def _finding(kind, subject, sources, idle, waits, act):
    return {"key": None, "kind": kind, "subject": subject, "sources": list(sources), "idle": idle, "waits": waits,
            "act": act, "line": "%s %s: waits: %s | idle: %s | smallest act: %s" % (kind, subject, waits, idle, act)}


def _end_of(row):
    import pipe_off_end as POE
    return POE._end_of(row)


def _spaced_mod(mod):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(mod or ""))


def _moved_provider(row):
    """-> 'gemini' or 'codex' when a control switch moved the mod's build to that provider, else None."""
    extra_raw = row.get("extra")
    extra = None
    if isinstance(extra_raw, dict):
        extra = extra_raw
    elif isinstance(extra_raw, str) and extra_raw.strip().startswith("{"):
        try:
            parsed = json.loads(extra_raw)
            if isinstance(parsed, dict):
                extra = parsed
        except ValueError:
            extra = None
    if isinstance(extra, dict):
        prov = str(extra.get("provider") or "").strip().lower()
        if prov in ("gemini", "codex"):
            return prov
    text = " ".join(str(x) for x in (row.get("why"), row.get("said")) if x)
    m = PROVIDER_MOVE.search(text)
    return m.group(1).lower() if m else None


def _ticket_is_mod_build(iid, it, mod):
    """True when ticket `iid` (with optional ledger item `it`) is open build work for `mod`."""
    if not iid or not mod:
        return False
    if it is not None:
        if not getattr(it, "open", True):
            return False
        home = getattr(it, "home", None)
        if isinstance(home, dict) and isinstance(home.get("home"), str):
            h = home["home"]
            if h.startswith("mod:"):
                return h[4:].lower() == mod.lower() and home.get("group") != "art"
            if h != "unplaced":
                return False
    toks = [t for t in re.split(r"[^A-Za-z0-9]+", str(iid).upper()) if t]
    m_up = re.sub(r"[^A-Za-z0-9]+", "", str(mod)).upper()
    if len(toks) >= 3 and toks[1] in ("AUTOBUILD", "BUILD") and toks[2] == m_up:
        return True
    if it is not None:
        title = str(getattr(it, "title", "") or "").strip()
        spaced = _spaced_mod(mod)
        names = [re.escape(mod)]
        if spaced != mod:
            names.append(re.escape(spaced).replace(r"\ ", r"[ \t]+"))
        pat = r"^(?:build\s+)?(?:%s)(?=$|[\s:(])" % "|".join(names)
        if re.match(pat, title, re.I):
            return True
    return False


def _parse_whole_jobs(raw, S):
    """-> (live_runs, unread_cause). Marks `whole_jobs` blind when unreadable or when a host errored."""
    if raw is None:
        cause = next((c for name, c in S.blind if name == "whole_jobs"), "it returned no reading")
        return [], cause
    if isinstance(raw, (list, tuple)):
        rows, errors = list(raw), {}
    elif isinstance(raw, dict):
        rows = raw.get("runs")
        errors = raw.get("errors")
        if not isinstance(rows, list) or (errors is not None and not isinstance(errors, dict)):
            cause = "the whole-job reading has an unexpected shape"
            S.blind_one("whole_jobs", cause)
            return [], cause
    else:
        cause = "the whole-job reading has an unexpected shape"
        S.blind_one("whole_jobs", cause)
        return [], cause
    live = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        unit = str(r.get("unit") or "")
        iid = str(r.get("item") or "").strip()
        if r.get("status") == "running" and r.get("ended") is None and iid and WHOLE_JOB_UNIT.fullmatch(unit):
            live.append(r)
    unread = None
    if errors:
        unread = "; ".join("%s: %s" % (k, _one(v, 160)) for k, v in sorted(errors.items()))
        S.blind_one("whole_jobs", unread)
    return live, unread


def _live_whole_job_for_mod(mod, live_runs, items):
    for r in live_runs:
        iid = str(r.get("item") or "").strip()
        it = items.get(iid) if isinstance(items, dict) else None
        if _ticket_is_mod_build(iid, it, mod):
            return r
    return None


def _is_stage_build_ticket(iid, it, mod):
    """True when ticket `iid` is specifically a Stage 3 / autobuild ticket for `mod`."""
    toks = [t for t in re.split(r"[^A-Za-z0-9]+", str(iid).upper()) if t]
    m_up = re.sub(r"[^A-Za-z0-9]+", "", str(mod)).upper()
    if len(toks) >= 3 and toks[1] == "AUTOBUILD" and toks[2] == m_up:
        return True
    if it is not None:
        title = str(getattr(it, "title", "") or "").strip()
        spaced = _spaced_mod(mod)
        names = [re.escape(mod)]
        if spaced != mod:
            names.append(re.escape(spaced).replace(r"\ ", r"[ \t]+"))
        if re.match(r"^(?:%s)\s+Stage\s+3\b" % "|".join(names), title, re.I):
            return True
    return False


def _open_build_ticket_for_mod(mod, items):
    if not isinstance(items, dict):
        return None
    for iid in sorted(items):
        it = items[iid]
        if getattr(it, "open", True) and _is_stage_build_ticket(iid, it, mod):
            return iid
    return None


def findings(src, now):
    """-> {"findings": [finding], "blind": [(source, cause)], "quiet": why or None}. Pure over `src` (the readers'
    answers; see read_sources). A finding: key, kind, subject, sources, idle, waits, act, line. "his": the offs that wait
    on him (HIS_WAIT), each kind, subject, line: listed under what only he can give, never a finding, never posted."""
    S = _Src(src, now)
    out = []
    his_waits = []
    account = S.get("account")
    if isinstance(account, (list, tuple)) and len(account) == 2 and not account[0]:
        return {"findings": [], "blind": S.blind, "quiet": "the account gate refuses, so no work could start "
                "(every account at its leave line, or the switching plan drains): %s" % _one(account[1])}
    assets = S.get("assets")
    lane = S.reading("lane")
    asset_lines = list(assets) if isinstance(assets, (list, tuple)) else ["the assets could not be read"]
    if lane is not None:
        machine = (lane.get("machines") or {}).get("SteveDesktop")
        if machine:
            asset_lines.append("SteveDesktop lane room: %s of %s lane slots live" % (
                machine.get("live"), machine.get("max_live")))
    idle = "; ".join(asset_lines) or "none read as idle"

    switches = S.get("switches")
    owner_mods = None if switches is None else {
        s["scope"][4:] for s in switches if s.get("layer") == "owner" and str(s.get("scope")).startswith("mod:")}
    world = S.get("world")
    world_items = getattr(world, "items", None) if world is not None else None
    live_whole_jobs, wj_unread = _parse_whole_jobs(S.get("whole_jobs"), S)

    # idle_room: the Workshop lane's own reading of startable tickets beside a free lane slot
    if lane is not None:
        ir = lane.get("idle_room")
        if isinstance(ir, dict) and (ir.get("n") or 0) > 0:
            f = _finding("idle_room", "Workshop lane", ["lane"],
                         "free lane slot(s) on %s; %s" % (", ".join(ir.get("free") or []) or "UNMEASURED", idle),
                         "%d startable ticket(s) for over %d min: %s" % (ir["n"], ir.get("minutes") or 0, ", ".join(
                             "%s (%s)" % (t.get("item"), t.get("gate")) for t in (ir.get("tickets") or [])[:5])),
                         "read `python3 src/RimMandrake/rimflow/list_dispatch.py status`, repair the gate that it names, "
                         "or start one now: `list_dispatch.py tick --apply --only <ID>`")
            f["key"] = "idle_room:%s" % (ir.get("key") or "+".join(ir.get("free") or []))
            out.append(f)

    mat = S.reading("maturation")
    if mat is not None and owner_mods is not None:
        mods = mat.get("mods") if isinstance(mat.get("mods"), dict) else {}
        # idle_owed: a mod's owed offline build idle past the Maturation tick's alarm line
        for m in mat.get("idle_owed_mods") or []:
            if m in owner_mods:
                continue
            r = mods.get(m) or {}
            f = _finding("idle_owed", m, ["maturation", "switches"], idle,
                         "%s's owed offline build has sat idle %s min (alarm line %s min): %s" % (
                             m, r.get("idle_min", "UNMEASURED"), mat.get("idle_alarm_min"), _one(r.get("why"), 200)),
                         "`./pipe why %s`, then repair the gate that it names (a pipeline defect)" % m)
            f["key"] = "idle_owed:%s" % m
            out.append(f)
        # needs_conductor: a stage that brings the Conductor in
        for text in mat.get("needs_conductor") or []:
            raw = str(text)
            cm = CONV_LINE.match(raw)
            if cm:
                m, dec = cm.group(1), "diverging:" + cm.group(2)
            else:
                m = raw.split(":", 1)[0].strip()
                dec = (mods.get(m) or {}).get("decision") or "need"
            if m in owner_mods:
                continue
            cmd = ADVANCE.search(raw)
            f = _finding("needs_conductor", m, ["maturation", "switches"], "%s waits at stage %s; %s" % (
                m, (mods.get(m) or {}).get("stage") or "UNMEASURED", idle), _one(raw, 600),
                "decide, then `python3 src/RimMandrake/rimflow/%s`" % cmd.group(0) if cmd else
                "read `./pipe why %s` and make the call that it names" % m)
            f["key"] = "needs_conductor:%s:%s" % (m, dec)
            out.append(f)

    if switches is not None:
        end_check = S.get("end_check")
        readiness = S.get("readiness")
        for s in switches:
            if s.get("layer") != "control":
                continue
            scope = str(s.get("scope"))
            short = scope[4:] if scope.startswith("mod:") else scope
            if scope.startswith("mod:") and short in owner_mods:
                continue
            end = _end_of(s)
            his = (" The off carries his words: “%s”; the Conductor reads them against the state now."
                   % _one(s.get("said"), 300)) if s.get("said") else ""
            if isinstance(end, dict) and end.get("kind") in ("closed", "ready", "cmd"):
                if end_check is None:
                    continue
                ok, reading = S.condition("end_check", end_check, end, scope)
                if ok:
                    import pipe_off_end as POE
                    f = _finding("off_end_holds", scope, ["switches", "end_check"], idle,
                                 "%s is off (%s) and its end condition %s reads %s; the Maturation tick's sweep lifts such "
                                 "an off, and this one stands.%s" % (scope, _one(s.get("why"), 200), POE.text_of(end),
                                                                     reading, his),
                                 "`./pipe on %s --per-ruling %s --why \"its end condition %s reads true\"`, and see why "
                                 "the tick's sweep did not lift it" % (short, RULING, POE.text_of(end)))
                    f["key"] = "off_end:%s:%s" % (scope, s.get("act"))
                    out.append(f)
                continue
            if end is not None or not scope.startswith("mod:"):
                continue
            if readiness is None:
                continue
            ok, reading = S.condition("readiness", readiness, short, scope)
            if ok:
                if _live_whole_job_for_mod(short, live_whole_jobs, world_items) is not None:
                    continue
                wait = HIS_WAIT.search("%s %s" % (s.get("said") or "", s.get("why") or "")) if s.get("said") else None
                if wait:
                    his_waits.append({"kind": "waits_on_him", "subject": scope, "line": (
                        "waits_on_him %s: only he can give %s; the off (act %s: %s) carries his words: “%s”. Its "
                        "readiness list reads READY (%s); this is not an idle asset, and no act of the Conductor's "
                        "clears it" % (scope, wait.group(0), s.get("act"), _one(s.get("why"), 200),
                                       _one(s.get("said"), 300), reading))})
                    continue
                unm = (" Whole-job runs: UNMEASURED (%s)." % wj_unread) if wj_unread else ""
                prov = _moved_provider(s)
                if prov:
                    ticket = _open_build_ticket_for_mod(short, world_items) or "<build-ticket>"
                    act = ("send %s's build to %s: `python3 src/RimMandrake/rimflow/work_router.py send %s "
                           "--provider %s` (keep %s off so the tick starts no Claude builder)"
                           % (short, prov.capitalize(), ticket, prov, short))
                else:
                    act = ("`./pipe on %s --per-ruling %s --why \"<its readiness list reads READY; the off's words "
                           "hold no more>\"`" % (short, RULING))
                f = _finding("off_ready", scope, ["switches", "readiness", "whole_jobs"], idle,
                             "%s is off (act %s: %s) and its newest readiness list reads READY (%s).%s%s" % (
                                 short, s.get("act"), _one(s.get("why"), 240), reading, his, unm),
                             act)
                f["key"] = "off_ready:%s:%s" % (scope, s.get("act"))
                out.append(f)

    pauses = S.get("pauses")
    if pauses is not None and world is not None:
        items = getattr(world, "items", None) or {}
        for name, label, rx, act in PAUSES:
            p = pauses.get(name)
            if isinstance(p, Blind) or not isinstance(p, dict):
                S.blind_one("pauses", "the %s pause: %s" % (label, p.cause if isinstance(p, Blind) else "no reading"))
                continue
            if not p.get("on"):
                continue
            since = _epoch(p.get("since"))
            pre = re.compile(r"before the %s pause lifts" % rx, re.I)
            linked = {i for i in CITED.findall(str(p.get("reason") or "")) if i in items}
            for it in items.values():
                made = _epoch(getattr(it, "created_at", None))
                if pre.search(getattr(it, "title", None) or "") and (since is None or (made is not None and made >= since)):
                    linked.add(it.id)
            if not linked or any(getattr(items[i], "open", True) for i in linked):
                continue
            f = _finding("pause_work_ended", name, ["pauses", "world"], idle,
                         "the %s pause is on (since %s; its reason: %s) and every item it waits on has closed: %s" % (
                             label, p.get("since") or "UNMEASURED", _one(p.get("reason"), 200),
                             ", ".join("%s (%s)" % (i, getattr(items[i], "state", "?")) for i in sorted(linked))),
                         "lift it, or name what it still waits on: `%s`" % act)
            f["key"] = "pause_work_ended:%s:%s" % (name, "+".join(sorted(linked)))
            out.append(f)
    if world is not None:
        for it in sorted((getattr(world, "items", None) or {}).values(), key=lambda i: i.id):
            if getattr(it, "kind", None) != "owed" or getattr(it, "owner", None) != "BENCH" or not getattr(it, "open", 0):
                continue
            wu = getattr(it, "wait_until", None)
            e = _epoch(wu) if wu else None
            if e is None or e > now:
                continue
            f = _finding("owed_fired", it.id, ["world"], idle,
                         "the Conductor's owed act %s waited until %s, and that time has passed: %s" % (
                             it.id, wu, _one(getattr(it, "title", ""), 200)),
                         "`rimflow show %s`, then do the act or name its new wait" % it.id)
            f["key"] = "owed_fired:%s:%s" % (it.id, wu)
            out.append(f)
    return {"findings": out, "blind": S.blind, "quiet": None, "his": his_waits}


def verdict_lines(res):
    """-> the lines of one reading; the last is FOUND n, NOTHING FOUND, COULD NOT LOOK or FAILED."""
    if res.get("failed"):
        return ["FAILED: the check itself broke (%s)" % res["failed"]]
    lines = [f["line"] for f in res["findings"]]
    lines += ["only he can give: " + h["line"] for h in res.get("his") or []]
    lines += ["could not look: %s (%s)" % b for b in res["blind"]]
    if res["findings"]:
        lines.append("FOUND %d%s" % (len(res["findings"]), " (and %d source(s) could not look)" % len(res["blind"])
                                     if res["blind"] else ""))
    elif res.get("quiet"):
        lines.append("NOTHING FOUND: %s" % res["quiet"])
    elif res["blind"]:
        lines.append("COULD NOT LOOK: %s; nothing found in the rest" % ", ".join(b[0] for b in res["blind"]))
    else:
        lines.append("NOTHING FOUND")
    return lines


def answer_rc(res):
    if res.get("failed"):
        return 3
    if res["findings"]:
        return 1
    if res["blind"] and not res.get("quiet"):
        return 2
    return 0


# ---- the readers ----------------------------------------------------------------------------------------------------

def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _lane():
    import conductor_stops as CS
    return _read_json(CS.reading_path())


def _maturation():
    import maturation_dispatch as MD
    return _read_json(os.path.join(MD.sdir(), "reading.json"))


def _switches():
    import control as C
    return [dict(r) for r in C.switches()]


def _world():
    import fleet_mods
    return fleet_mods.ledger()[1]


def _pauses():
    import list_dispatch as LD
    out = {}
    for name, fn in (("game", LD._game_pause_setting), ("review", LD._pause_setting)):
        try:
            out[name] = fn()
        except Exception as e:  # noqa: BLE001 - a pause that cannot be read is never off
            out[name] = Blind("%s: %s" % (type(e).__name__, e))
    return out


def _account():
    import list_dispatch as LD
    return LD.account_gate()


def _assets():
    """-> lines: this machine's load against its line (machine_line) and its free games (game_lock)."""
    import machine_line as ML
    import game_lock as GL
    import game_names
    out = []
    r = ML.read_local()
    if "could_not_look" in r:
        out.append("this machine's load: COULD NOT LOOK (%s)" % r["could_not_look"])
    else:
        line, _per, why = ML.line_of(r["cores"])
        import socket
        out.append("%s: load %s %s its line %s" % (socket.gethostname(), ML.per_cpu_text(max(r["load1"], r["load5"]), r["cores"]),
                                                   "under" if line and max(r["load1"], r["load5"]) < line else
                                                   "at or over" if line else "against", "%g" % line if line else why))
    for q in GL.query_all():
        if q.get("state") == "FREE":
            out.append("%s: FREE" % game_names.show(q.get("game")))
    return out


def _whole_jobs():
    import whole_jobs as WJ
    rows, errors = WJ.fleet_runs(since=time.time())
    live = [r for r in rows if isinstance(r, dict) and r.get("status") == "running" and r.get("ended") is None]
    return {"runs": live, "errors": dict(errors) if isinstance(errors, dict) else {}}


def _held():
    """-> the one line of the held reading (held_idle.summary): which held game does no bridge work. Read only; it is
    printed in the record, never a finding (design/specs/2026-12-13-held-game-use/boundary.md)."""
    import held_idle
    return held_idle.summary()


def held_lines(src):
    """-> [the held games line] when the reading has the `held` source, else []. A source that could not be read says so."""
    h = (src or {}).get("held")
    if h is None:
        return []
    if isinstance(h, Blind):
        return ["held games: COULD NOT LOOK (%s)" % h.cause]
    return [_one(h, 600)]


READERS = {"lane": _lane, "maturation": _maturation, "switches": _switches, "world": _world, "pauses": _pauses,
           "account": _account, "assets": _assets, "whole_jobs": _whole_jobs, "held": _held}


def read_sources(readers=None):
    """-> the sources of one reading: each reader's answer, or Blind(cause). readiness and end_check are the readers of
    pipe_off_end, bound to this reading's ledger."""
    import pipe_off_end as POE
    src = {}
    for name, fn in (readers or READERS).items():
        try:
            v = fn()
            src[name] = Blind("it returned no reading") if v is None else v
        except BaseException as e:  # noqa: BLE001 - SystemExit too: a reader that ends did not answer
            src[name] = Blind("%s: %s" % (type(e).__name__, _one(e, 300)))
    items = None if isinstance(src.get("world"), Blind) else getattr(src.get("world"), "items", None)
    # one git status and one git log for every control-off mod's readiness lists, not two per list file
    # (18 git processes, 1.7 s for 9 lists on 2026-12-16; list_dispatch.readiness_texts primes the same way)
    offs = src.get("switches") if isinstance(src.get("switches"), list) else []
    mods = {str(s.get("scope"))[4:] for s in offs if s.get("layer") == "control" and str(s.get("scope")).startswith("mod:")}
    lists = [POE.readiness_files(m, POE.CONCEPTS) for m in sorted(mods)]
    POE.prime_git_times([p for files in lists if len(files) > 1 for p in files])
    src["readiness"] = lambda mod: POE.check({"kind": "ready", "mod": mod})
    src["end_check"] = lambda end: POE.check(end, items=items)
    return src


# ---- the streaks, the delivery, the state file ----------------------------------------------------------------------

def state_root():
    d = os.environ.get("RM_IDLE_ASSETS_DIR")
    if d:
        return d
    import doorbell
    return os.path.join(doorbell.state_dir(), "idle_assets")


def _state_path(root):
    return os.path.join(root, "state.json")


def load_state(root):
    try:
        st = _read_json(_state_path(root))
    except (OSError, ValueError):
        return {}
    return st if isinstance(st, dict) else {}


def save_state(root, st):
    os.makedirs(root, exist_ok=True)
    p = _state_path(root)
    tmp = "%s.tmp.%d" % (p, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1, sort_keys=True)
    os.replace(tmp, p)


def step(state, res, now):
    """-> (new findings block, due keys). A finding counts one more reading; one absent from a reading whose sources
    were all read is cleared; one whose source could not be read keeps its streak. Due: at its DUE_READINGS-th reading
    in a row and not yet delivered since it last appeared. Pure."""
    old = state.get("findings") if isinstance(state.get("findings"), dict) else {}
    blind = {b[0] for b in res.get("blind") or []}
    cur = {f["key"]: f for f in res.get("findings") or []}
    new = {}
    for k, f in cur.items():
        o = old.get(k) if isinstance(old.get(k), dict) else {}
        new[k] = {"n": int(o.get("n") or 0) + 1, "first": o.get("first", now), "last": now,
                  "delivered": o.get("delivered"), "kind": f["kind"], "subject": f["subject"], "sources": f["sources"],
                  "line": f["line"]}
    if not res.get("quiet"):
        for k, o in old.items():
            if k not in cur and isinstance(o, dict) and blind & set(o.get("sources") or []):
                new[k] = o
    due = [k for k in cur if new[k]["n"] >= DUE_READINGS and not new[k].get("delivered")]
    return new, due


def due_text(state_findings, due, now):
    return "\n".join(["%d finding(s) stood for %d readings in a row (read at %s); each names the idle thing, the work "
                      "that waits and the smallest act. Read them all again with `%s read`." % (
                          len(due), DUE_READINGS, _pac(now), CMD)] + ["- " + state_findings[k]["line"] for k in due])


def post_to_window(text, keys, now=None, root=None, alive=None):
    """Post through the run-end wake (run_end_wake.post): -> the pending path, or None when no live Conductor window
    is armed (then nothing is marked delivered, and the next reading tries again)."""
    import run_end_wake as W
    now = time.time() if now is None else now
    return W.post("idle-assets-%d" % int(now), "found", None, owed="", root=root, alive=alive, now=now,
                  report={"status": "value", "text": text, "why": ""}, kind=W.FINDINGS_KIND)


def tick(sources=None, now=None, root=None, post=None):
    """One firing: read, keep the streaks, post the due findings. -> (rc, lines): rc 3 when the check failed, else 0."""
    now = time.time() if now is None else now
    root = root or state_root()
    src = None
    try:
        src = read_sources() if sources is None else sources
        res = findings(src, now)
    except Exception as e:  # noqa: BLE001 - FAILED is its own answer, never "nothing found"
        res = {"failed": "%s: %s" % (type(e).__name__, _one(e, 400)), "findings": [], "blind": []}
    lines = held_lines(src) + verdict_lines(res)
    verdict = lines[-1]
    st = load_state(root)
    if res.get("failed"):
        st["last"] = {"at": now, "verdict": lines[-1], "answer": "failed", "subjects": [], "lines": lines}
        save_state(root, st)
        return 3, lines
    new, due = step(st, res, now)
    told = None
    if due:
        try:
            told = (post or post_to_window)(due_text(new, due, now), due, now=now)
        except Exception as e:  # noqa: BLE001 - a post that fails is tried again at the next reading
            lines.append("the post to the window failed (%s: %s); the next reading tries again" % (type(e).__name__, e))
        if told:
            for k in due:
                new[k]["delivered"] = now
        lines.append("posted %d due finding(s) to the Conductor window: %s" % (len(due), told) if told else
                     "%d finding(s) due, no live Conductor window took them; the next reading tries again" % len(due))
    answer = {3: "failed", 1: "found", 2: "could_not_look", 0: "nothing_found"}[answer_rc(res)]
    st.update(findings=new, last={"at": now, "verdict": verdict, "answer": answer,
                                  "subjects": ["%s %s" % (f["kind"], f["subject"]) for f in res["findings"]],
                                  "blind": [b[0] for b in res["blind"]], "lines": lines})
    save_state(root, st)
    return 0, lines


def wake_line(root=None, now=None):
    """-> one line for a fresh window's wake (seat_restart.py wake): the last reading's findings, nothing found, or
    could not look, with the time of that reading; STALE when it is older than WAKE_STALE_S."""
    now = time.time() if now is None else now
    root = root or state_root()
    last = load_state(root).get("last")
    if not isinstance(last, dict) or not isinstance(last.get("at"), (int, float)):
        return ("== IDLE ASSETS: could not look (no reading in %s; is rm-idle-assets.timer firing?): run `%s read`"
                % (_state_path(root), CMD))
    head = "== IDLE ASSETS at %s%s: " % (_pac(last["at"]), " STALE (%d min old; is rm-idle-assets.timer firing?)" % (
        (now - last["at"]) // 60) if now - last["at"] > WAKE_STALE_S else "")
    subj = last.get("subjects") or []
    if subj:
        body = "%d finding(s): %s; read them whole with `%s read`" % (len(subj), "; ".join(subj), CMD)
    elif last.get("answer") == "nothing_found":
        body = "nothing found"
    elif last.get("answer") == "could_not_look":
        body = "could not look (%s); nothing found in the rest: `%s read`" % (", ".join(last.get("blind") or []), CMD)
    else:
        body = "the last reading FAILED (%s): `%s read`" % (_one(last.get("verdict"), 200), CMD)
    return head + body


def main(argv=None, sources=None, now=None):
    argv = sys.argv[1:] if argv is None else argv
    cmd = argv[0] if argv else ""
    if cmd == "read":
        src = None
        try:
            src = read_sources() if sources is None else sources
            res = findings(src, time.time() if now is None else now)
        except Exception as e:  # noqa: BLE001
            res = {"failed": "%s: %s" % (type(e).__name__, _one(e, 400)), "findings": [], "blind": []}
        print("\n".join(held_lines(src) + verdict_lines(res)))
        return answer_rc(res)
    if cmd == "tick":
        rc, lines = tick(sources=sources, now=now)
        print("\n".join(lines))
        return rc
    if cmd == "show":
        print(wake_line(now=now))
        for ln in (load_state(state_root()).get("last") or {}).get("lines") or []:
            print("  " + ln)
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
