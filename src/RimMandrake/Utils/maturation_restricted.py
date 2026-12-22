#!/usr/bin/env python3
"""maturation_restricted.py: the "Restricted now" section, the first section of MATURATION_NOW.

The owner, about 3:40 PM PST 2026-11-29: "Please add a section to maturation now that explicitly says what is currently
disabled succinctly so I am aware there is a restriction in place along with for how long and why." Item
RIMMANDRAKE_SHOW_DISABLED_NOW_ON_PIPELINE_PAGE_HE_LEARNS_LATE; page
design/specs/2026-11-29-restricted-now-section/boundary.md; tests selftest_maturation_restricted.py.

One line for each switch, hold, pause or narrowed setting that stops or narrows work in either pipeline at the moment
the page is built: what, since when, until when, why (his words in quotes when it has them), and the one command that
lifts it. Each source is read through the code that already reads it. A source that cannot be read prints `could not
look`, never an empty list. The section reads only; it prints no account percent and no spend figure.

    python3 src/RimMandrake/Utils/maturation_restricted.py      print the section (Markdown) from the live stores
"""
import datetime as dt
import html
import json
import os
import re
import socket
import subprocess
import sys
import time
from zoneinfo import ZoneInfo
from pathlib import Path

_SETTINGS_MODULE = str(Path(__file__).resolve().parent.parent / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from settings_source import settings_path  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.abspath(os.path.join(HERE, "..", "rimflow"))
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

TITLE = "Restricted now"
PAC = ZoneInfo("America/Los_Angeles")
PIPELINE, MACHINE, STAGE, MOD, ITEM = range(5)      # reach, widest first: the order of the lines
GROUP_OVER = 5          # more than this many single-item restrictions of one kind become one count line (his brief)
DETAIL = "MATURATION_DETAIL"
UNTIL_LIFT = "until someone lifts it"
import time_budget  # noqa: E402
# budget: danger=a hung systemd bus would hold the page build at the one `systemctl --user list-timers` read; the
# budget: shared call class (time_budget.CALL_S); a hang reads could not look for the timers
SYSTEMCTL_TIMEOUT_S = time_budget.CALL_S
LANE_JSON = os.path.join(RIMFLOW, "list_dispatch.json")
MATURATION_JSON = os.path.join(RIMFLOW, "maturation_dispatch.json")
RED_JSON = os.path.join(RIMFLOW, "red_dispatch.json")
SCHEDULE_JSON = os.path.join(RIMFLOW, "dispatcher_schedule.json")
RAID_JSON = os.path.join(RIMFLOW, "raid_pause.json")


class CouldNotLook(Exception):
    """The source's store could not be read; the text says why."""


# ---- small pure helpers ---------------------------------------------------------------------------------------------

def _one(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def sentence(s, n=200):
    """The first sentence of a reason, cut to n characters."""
    s = " ".join(str(s or "").split())
    m = re.search(r"(?<=[.!?])\s+(?=[A-Z(\"'])", s)
    return _one(s[: m.start()] if m else s, n)


def stamp(v):
    """An epoch, an ISO time or a YYYY-MM-DD date -> (epoch, date_only) or (None, False)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v), False
    s = str(v or "").strip()
    if not s:
        return None, False
    if re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        d = dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=PAC)
        return d.timestamp(), True
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None, False
    return (d if d.tzinfo else d.replace(tzinfo=PAC)).timestamp(), False


def clock(t, now, date_only=False):
    """A Pacific time for a reader: '6:25 AM PST' today, 'Nov 27 9:47 AM PST' another day, 'Nov 27' for a date."""
    d, n = dt.datetime.fromtimestamp(t, PAC), dt.datetime.fromtimestamp(now, PAC)
    if date_only:
        return "%s %d" % (d.strftime("%b"), d.day)
    hm = "%d:%s %s %s" % (int(d.strftime("%I")), d.strftime("%M"), d.strftime("%p"), d.tzname())
    return hm if d.date() == n.date() else "%s %d %s" % (d.strftime("%b"), d.day, hm)


def age(s):
    s = max(0, s)
    return "%d min" % (s // 60) if s < 3600 else "%d h" % (s // 3600) if s < 48 * 3600 else "%d d" % (s // 86400)


def since_text(r, now):
    if r.get("since_text"):
        return r["since_text"]
    t, date_only = stamp(r.get("since"))
    if t is None:
        return "since: not recorded"
    return "since %s, %s" % (clock(t, now, date_only), age(now - t))


def until_text(v, now):
    """'until <Pacific time>' for a time; the words as given otherwise."""
    t, date_only = stamp(v)
    if t is not None:
        return "until %s" % clock(t, now, date_only)
    return str(v or UNTIL_LIFT)


def why_text(r):
    if r.get("said"):
        return 'why: "%s"' % _one(r["said"], 240)
    return "why: %s" % (sentence(r.get("why")) or "no reason written")


def line(r, now):
    """The five parts of one restriction, in order (each-line-holds-five-parts-in-order)."""
    return "%s · %s · %s · %s · lift: `%s`" % (r["what"], since_text(r, now), until_text(r.get("until"), now),
                                              why_text(r), (r.get("lift") or "none named").replace("`", ""))


def title_of(items, iid):
    it = (items or {}).get(iid)
    t = getattr(it, "title", None) if it is not None and not isinstance(it, dict) else (it or {}).get("title")
    return _one(t, 90) if t else None


def _json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s: %s: %s" % (os.path.basename(path), type(e).__name__, e))


def _dig(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


# ---- the sources: each reader -> a list of rows; CouldNotLook when its store cannot be read ------------------------

def _scope_row(scope, items):
    """-> (reach, kind, what, lift) of a control-store scope."""
    import game_names
    kind, _, name = scope.partition(":")
    pipe = './pipe on %s --why "..."'
    if scope == "all":
        return PIPELINE, None, "Every pipeline run is switched off (the `all` switch): nothing new starts", pipe % "all"
    if kind == "game":
        g = game_names.show(name)
        return MACHINE, None, "Game %s is switched off: no run starts on it" % g, pipe % ("game:" + g)
    if kind == "stage":
        return STAGE, None, "Stage %s is switched off for every mod" % name, pipe % scope
    if kind == "family":
        return STAGE, None, "Launch family %s is switched off" % name, pipe % scope
    if kind == "role":
        return STAGE, None, "Role %s is switched off" % name, pipe % scope
    if kind == "mod":
        return MOD, None, "Mod %s is switched off" % name, pipe % scope
    if kind == "item":
        t = title_of(items, name)
        what = ("Ticket “%s” (%s) is switched off" % (t, name)) if t else "One ticket is switched off (%s)" % name
        return ITEM, "tickets switched off", what, pipe % scope
    if kind == "unit":
        return ITEM, "runs switched off", "One run unit is switched off (%s)" % name, pipe % scope
    return STAGE, None, "Scope %s is switched off" % scope, pipe % scope


def _condition_text(end):
    k = end.get("kind")
    if k == "closed":
        return "until ticket %s closes" % end.get("item")
    if k == "ready":
        return "until %s's readiness list reads READY" % end.get("mod")
    if k == "cmd":
        return "until `%s` exits 0" % _one(end.get("cmd"), 80)
    return "until: its end condition cannot be read (%s)" % _one(end.get("cause"), 80)


def _end_text(row, now):
    import pipe_off_end as POE
    import temporary_stop as TS
    end = POE._end_of(row)
    condition = _condition_text(end) if isinstance(end, dict) else None
    if TS.kind(row) != "temporary":
        return condition or until_text(row["until"], now)
    rec = TS._extra(row)["temporary_stop"]
    expiry = "ages out " + clock(rec["ages_out_at"], now)
    if condition:
        return "%s (or earlier if the stop %s)" % (condition, expiry)
    expected = rec.get("expected_end")
    if expected and expected != TS.NOT_STATED:
        return "until lifted or the stop %s (expected end: %s)" % (expiry, expected)
    return "until lifted or the stop %s" % expiry


def read_control(ctx):
    """The control store: every live switch (`./pipe show`), his holds on mods included (the owner layer)."""
    import control as C
    p = ctx.get("control_db")
    try:
        rows = C.switches(p=p, now=ctx["now"])
    except C.Unreadable as e:
        raise CouldNotLook("the control store: %s" % e)
    by = {}
    for s in rows:
        by.setdefault(s["scope"], []).append(s)
    out = []
    for scope, ss in by.items():
        reach, kind, what, lift = _scope_row(scope, ctx.get("items"))
        owner = [s for s in ss if s["layer"] == "owner"]
        ctl = [s for s in ss if s["layer"] != "owner"]
        lifts, said, why = [], None, None
        if owner:
            m = scope.partition(":")[2] or scope
            what = ("Mod %s is held by the owner" % m) + (" and switched off" if ctl else "")
            lifts.append('python3 src/RimMandrake/rimflow/mod_owner_hold.py lift %s --said "<his words>"' % m)
            said = owner[0]["said"]
            why = owner[0]["why"]
        if ctl:
            lifts.append(lift)
            said = said or ctl[0]["said"]
            why = why or ctl[0]["why"]
            if scope.startswith("mod:") and '"design_ok"' in str(ctl[0]["extra"] or ""):
                what += " (its design text still runs)"
        ts = []
        for s in ss:
            a = C._q("SELECT ts FROM acts WHERE id=?", (s["act"],), p=p, one=True) if s["act"] else None
            if a is not None and a["ts"] is not None:
                ts.append(float(a["ts"]))
        until = _end_text(ctl[0], ctx["now"]) if ctl else UNTIL_LIFT
        if owner and ctl:
            until = "%s (owner hold), control switch off %s" % (UNTIL_LIFT, until)
        out.append({"reach": reach, "kind": kind, "what": what, "since": min(ts) if ts else None, "until": until,
                    "said": said, "why": why, "lift": " and ".join(lifts)})
    return out


def read_hold_file(ctx):
    """Owner holds live in the control store (read by read_control). An explicit ctx['hold_file'] is still checked."""
    explicit = ctx.get("hold_file")
    if not explicit:
        return []
    import control as C
    import mod_owner_hold as MOH
    try:
        holds = MOH.load_file(explicit)
    except MOH.Unreadable as e:
        raise CouldNotLook(str(e))
    try:
        stored = {s["scope"][4:] for s in C.switches(p=ctx.get("control_db"), now=ctx["now"])
                  if s["layer"] == "owner" and s["scope"].startswith("mod:")}
    except C.Unreadable as e:
        raise CouldNotLook("the control store, to tell its holds from the file's: %s" % e)
    return [{"reach": MOD, "what": "Mod %s is held by the owner" % m, "since": h.get("date"), "until": UNTIL_LIFT,
             "said": h.get("said"), "lift": 'python3 src/RimMandrake/rimflow/mod_owner_hold.py lift %s --said "<his words>"' % m}
            for m, h in sorted(holds.items()) if m not in stored]


def read_games(ctx):
    """His OWNER hold on a game (game_lock.query_all); a `pipe off game:` switch is the control store's line."""
    import game_lock
    import game_names
    q = ctx.get("games") or (lambda: game_lock.query_all(pipe=False))
    out = []
    for r in q():
        g = game_names.show(r.get("game"))
        if r.get("state") == "UNKNOWN":
            out.append({"cnl": "game %s: %s" % (g, _one(r.get("cause"), 160))})
        elif r.get("state") == "HIS_HOLD" and r.get("owner_hold"):
            out.append({"reach": MACHINE, "what": "Game %s is under his OWNER hold: no agent drives it" % g,
                        "since": r.get("since"), "until": "until 45 min after his last deliberate act on it",
                        "why": "his look: %s" % _one(r.get("purpose") or "no purpose written", 120),
                        "lift": "./bridge free"})
    return out


def read_lane_pauses(ctx):
    """The ticket lane's code review pause and game work pause (from the control store, or ctx['lane_json'])."""
    import control as C
    import list_dispatch as LD
    explicit = ctx.get("lane_json")
    path = settings_path(explicit) if explicit else None
    try:
        cr = LD._pause_setting(path)
        gw = LD._game_pause_setting(path)
    except (OSError, ValueError, C.Unreadable, C.Refused) as e:
        raise CouldNotLook("%s: %s: %s" % (os.path.basename(path) if path else "control store", type(e).__name__, e))
    out = []
    if cr and cr["on"]:
        out.append({"reach": STAGE, "what": "Code review tickets do not start in the ticket lane (the code review pause)",
                    "since": cr.get("since"), "until": cr.get("until") or UNTIL_LIFT, "said": cr.get("said"),
                    "why": cr.get("reason"),
                    "lift": 'python3 src/RimMandrake/rimflow/list_dispatch.py pause off --why "..."'})
    if gw and gw["on"]:
        out.append({"reach": STAGE, "what": "Game work does not start in the ticket lane, except for %s (the game work "
                    "pause)" % (", ".join(gw.get("advancing_mods") or []) or "no mod"),
                    "since": gw.get("since"), "until": gw.get("until") or UNTIL_LIFT, "said": gw.get("said"),
                    "why": gw.get("reason"), "lift": LD.GAME_LIFT})
    return out


def read_lane_settings(ctx):
    """Ticket lane settings: the lane or the Codex lane switched off, and each setting that a dated act narrowed."""
    import control as C
    import list_dispatch as LD
    explicit = ctx.get("lane_json")
    if explicit:
        path = settings_path(explicit)
        raw = _json(path)
        if not isinstance(raw, dict):
            raise CouldNotLook("%s holds no object" % os.path.basename(path))
    else:
        try:
            raw = LD.load_cfg()
        except (OSError, ValueError, C.Unreadable, C.Refused) as e:
            raise CouldNotLook("control store: %s: %s" % (type(e).__name__, e))
    out, f = [], "src/RimMandrake/rimflow/list_dispatch.json"
    if raw.get("enabled") is False:
        out.append({"reach": PIPELINE, "what": "The ticket lane (the Workshop Pipeline) is switched off: it starts no run",
                    "until": UNTIL_LIFT, "why": raw.get("_enabled_why"),
                    "lift": './pipe set ticket_lane.enabled true --why "..."'})
    if _dig(raw, "codex_lane.enabled") is False:
        lift = ("set `codex_lane.enabled` true in %s, then ./publish it" % f if explicit
                else './pipe set ticket_lane.codex_lane.enabled true --why "..."')
        out.append({"reach": STAGE, "what": "The Codex lane is switched off: no ticket goes to Codex", "until": UNTIL_LIFT,
                    "why": None, "lift": lift})
    for n in raw.get("narrowed") or []:
        if _dig(raw, n["setting"]) != n["now"]:
            continue        # the setting is back (or moved on): the narrowing no longer stands
        out.append({"reach": {"machine": MACHINE, "stage": STAGE, "pipeline": PIPELINE}.get(n.get("reach"), STAGE),
                    "what": n["what"], "since": n.get("since"), "until": n.get("until") or UNTIL_LIFT,
                    "said": n.get("said"), "why": n.get("why"),
                    "lift": "set `%s` back to %s in %s, then ./publish it" % (n["setting"], json.dumps(n["usual"]), f)})
    return out


def read_load(ctx):
    """The machine load line of the lane (machine_load_per_core, load_line from the control store) against the load now."""
    import control as C
    import game_names
    import list_dispatch as LD
    explicit = ctx.get("lane_json")
    if explicit:
        raw = _json(settings_path(explicit))
    else:
        try:
            raw = LD.load_cfg()
        except (OSError, ValueError, C.Unreadable, C.Refused) as e:
            raise CouldNotLook("control store: %s: %s" % (type(e).__name__, e))
    try:
        if ctx.get("load"):
            l1, l5, ncpu = ctx["load"]()
        else:
            import machine_line         # the one load reader (guarded under the door's flag)
            l1, l5, _l15 = machine_line.loadavg()
            ncpu = os.cpu_count()
    except OSError as e:
        raise CouldNotLook("the load average: %s" % e)
    hi, host = max(l1, l5), game_names.show_machine(ctx.get("host") or socket.gethostname())
    per, ln = raw.get("machine_load_per_core"), raw.get("load_line")
    if isinstance(per, (int, float)) and ncpu and hi >= per * ncpu:
        return [{"reach": MACHINE, "what": "%s starts no lane run: its load is over the machine line" % host,
                 "since_text": "since: read now", "until": "until its load falls under the line",
                 "why": "launches into an overloaded machine make every check time out", "lift":
                 "none: it lifts when the load falls (the line is `ticket_lane.machine_load_per_core` in `./pipe settings`)"}]
    if isinstance(ln, (int, float)) and hi >= ln:
        return [{"reach": MACHINE, "what": "%s starts no lane run past the lane's own slots: its load is over the lane's "
                 "line" % host, "since_text": "since: read now", "until": "until its load falls under the line",
                 "why": "at a high load timing tests read false reds", "lift":
                 "none: it lifts when the load falls (the line is `ticket_lane.load_line` in `./pipe settings`)"}]
    return []


def read_host_switch(ctx):
    """Machines switched to pipeline work only (host_work_switch.py)."""
    import host_work_switch as H
    try:
        rows = H.load(ctx.get("host_switch_file"))
    except H.Unreadable as e:
        raise CouldNotLook(str(e))
    return [{"reach": MACHINE, "what": "%s takes pipeline work only: no mod work" % H.SHOW.get(k, k),
             "since": r.get("date"), "until": UNTIL_LIFT, "said": r.get("said"), "why": r.get("why"),
             "lift": H.LIFT % H.SHOW.get(k, k)} for k, r in sorted(rows.items())]


def read_accounts(ctx):
    """The account plan: the actuator's notice (a stop, a drain, the last account) and the plan's holds."""
    import account_plan as AP
    import codex_lane as CL
    now = ctx["now"]
    notice = ctx["notice"] if "notice" in ctx else AP.read_json(AP.notice_dir() / "notice.json")
    room, why = CL.room(notice, now)
    if room == CL.COULD_NOT_LOOK:
        raise CouldNotLook("the account plan's notice: %s" % why)
    out, acc = [], notice.get("account") or "the live account"
    status = "none: it ends at a reset or a switch (`./acct status` shows which)"
    if notice.get("state") == "stop":
        out.append({"reach": PIPELINE, "what": "The whole fleet is stopped: no Claude account has room",
                    "since": notice.get("since"), "until": notice.get("reset_at") or "until an account resets",
                    "why": notice.get("message"), "lift": status})
    elif AP.notice_refusal(notice, now):
        out.append({"reach": PIPELINE, "what": "No new run starts on the account %s%s" % (
            acc, ": it is at its leave line" if notice.get("account_end") else ": it is draining"),
            "since": notice.get("since"), "until": "until the switch to another account, or its reset",
            "why": notice.get("message"), "lift": status})
    elif room == CL.SHORT:
        out.append({"reach": PIPELINE, "what": "Only one Claude account has room (%s): at its leave line the fleet stops "
                    "until a reset, and meanwhile the Codex lane takes the test-proven tickets" % acc,
                    "since": notice.get("since"), "until": "until another account resets",
                    "why": "the account plan reads: no account can take over", "lift": status})
    plan = ctx["plan"] if "plan" in ctx else AP.plan_in_force()[0]
    if not isinstance(plan, dict):
        raise CouldNotLook("the account plan could not be read")
    for h in AP.active(plan.get("holds") or [], now):
        out.append({"reach": PIPELINE, "what": "Account switching is held: the account plan acts on nothing",
                    "since": h.get("at"), "until": h.get("ends") or UNTIL_LIFT, "why": h.get("why"),
                    "lift": "./acct release"})
    return out


def read_raid(ctx):
    """The raid test pause (raid_pause.py)."""
    import raid_pause as RP
    explicit = ctx.get("raid_json")
    if explicit:
        path = settings_path(explicit)
        s = RP.switch(path)
    else:
        path = settings_path(RAID_JSON)
        s = RP.switch()
    if s["unreadable"]:
        raise CouldNotLook("%s (it reads as paused)" % s["unreadable"])
    if not s["paused"]:
        return []
    raw = _json(path)
    return [{"reach": STAGE, "what": "Raid tests do not start (the raid test pause)",
             "since": s.get("since") or None,
             "until": raw.get("until") or "until the Bridge 2 scene library holds a raid still", "why": s["why"],
             "lift": raw.get("lift") or 'python3 src/RimMandrake/rimflow/raid_pause.py lift --why "..."'}]


def _listing():
    r = subprocess.run(["systemctl", "--user", "list-timers", "--all", "--no-legend", "--no-pager"], capture_output=True,
                       text=True, timeout=SYSTEMCTL_TIMEOUT_S, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise CouldNotLook("systemctl list-timers exit %d: %s" % (r.returncode, _one(r.stderr, 160)))
    return r.stdout


def read_timers(ctx):
    """Timers stopped by `timers_guard.py pause` (a pending timer-resume-* unit) or `hold`."""
    import timers_guard as TG
    try:
        text = (ctx.get("timer_listing") or _listing)()
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("systemctl list-timers: %s" % e)
    pauses, out = TG.load_pauses(), []
    for ln in (text or "").splitlines():
        w = ln.split()
        units = [x for x in w if x.startswith(TG.RESUME_PREFIX) and x.endswith(".timer")]
        if not units or not TG.still_pending(w) or not isinstance(pauses.get(units[0]), list):
            continue
        names = pauses[units[0]]
        m = re.search(r"(\d{8}-\d{6})", units[0])
        since = dt.datetime.strptime(m.group(1), "%Y%m%d-%H%M%S").replace(tzinfo=PAC).timestamp() if m else None
        nxt = " ".join(w[:4])
        out.append({"reach": PIPELINE, "what": "%d timer%s stopped: %s" % (len(names), "" if len(names) == 1 else "s",
                    _one(", ".join(names), 160)), "since": since, "until": "until %s (its restart, %s)" % (nxt, units[0]),
                    "why": "a timers_guard pause", "lift": "systemctl --user start %s" % " ".join(names)})
    for name, rec in sorted(TG.load_held().items()):
        out.append({"reach": PIPELINE, "what": "Timer %s is stopped (a hold)" % name, "since": rec.get("at"),
                    "until": "until its condition %s stops waiting" % rec.get("until"), "why": rec.get("why"),
                    "lift": "systemctl --user start %s (and drop its row in timers_held.json)" % name})
    return out


def read_roles(ctx):
    """The Dispatcher's scheduled roles: an enabled role whose off file exists (CONDUCTOR_OFF is the Conductor's)."""
    import control as C
    import dispatcher as D
    import role_launch as RL
    explicit = ctx.get("schedule_json")
    if explicit:
        raw = _json(settings_path(explicit))
    else:
        try:
            raw = D.load_schedule()
        except (OSError, ValueError, C.Unreadable, C.Refused, D.ScheduleInvalid) as e:
            raise CouldNotLook("control store: %s: %s" % (type(e).__name__, e))
    out = []
    for role in raw.get("roles") or []:
        if not role.get("enabled") or not role.get("off_file"):
            continue
        p = ctx.get("wsl_path", RL.wsl_path)(role["off_file"])
        v = RL.off_switch(p)
        if v is None:
            continue
        out.append({"reach": PIPELINE, "what": "The Dispatcher starts no scheduled %s run (its off file)" % role["name"],
                    "since": os.path.getmtime(p) if os.path.exists(p) else None, "until": "until the file is deleted",
                    "why": v or "no reason written in the file", "lift": "rm '%s'" % p})
    return out


def read_dispatcher_pause(ctx):
    """The Dispatcher's stop-everything file, PAUSE, in its state folder (dispatcher.paused_now)."""
    import dispatcher as D
    import doorbell
    why = D.paused_now()
    if why is None:
        return []
    p = os.path.join(doorbell.state_dir(), "PAUSE")
    return [{"reach": PIPELINE, "what": "The Dispatcher stops everything (its PAUSE file)",
             "since": os.path.getmtime(p) if os.path.exists(p) else None, "until": "until the file is deleted",
             "why": why, "lift": "rm '%s'" % p}]


STAGE_SWITCHES = (("enabled", PIPELINE, "The Maturation Pipeline's tick launches nothing"),
                  ("blind_enabled", STAGE, "Stages 4 and 5 (the blind challenge) launch nothing"),
                  ("ingame_enabled", STAGE, "Stage 6 (in-game acceptance) launches nothing"),
                  ("steward_enabled", STAGE, "The steward of each mod launches nothing"))


def read_stage_switches(ctx):
    """Maturation Pipeline enabled flags (control store + maturation_dispatch.json) and red_dispatch.json's."""
    import control as C
    import maturation_dispatch as MD
    out = []
    explicit_mj = ctx.get("maturation_json")
    if explicit_mj:
        mj = settings_path(explicit_mj)
        raw = _json(mj)
        mj_label = os.path.basename(mj)
    else:
        try:
            raw = MD.load_cfg()
        except (OSError, ValueError, C.Unreadable, C.Refused) as e:
            raise CouldNotLook("control store: %s: %s" % (type(e).__name__, e))
        mj_label = "maturation_dispatch.json"
    for key, reach, what in STAGE_SWITCHES:
        if raw.get(key) is False:
            lift = ('./pipe set mod_pipeline.%s true --why "..."' % key if not explicit_mj
                    else "set `%s` true in src/RimMandrake/rimflow/%s, then ./publish it" % (key, mj_label))
            out.append({"reach": reach, "what": what, "until": UNTIL_LIFT, "why": raw.get("_%s_why" % key),
                        "lift": lift})
    explicit_rj = ctx.get("red_json")
    if explicit_rj:
        rj = settings_path(explicit_rj)
        red_raw = _json(rj)
        red_lift = "set `enabled` true in src/RimMandrake/rimflow/%s, then ./publish it" % os.path.basename(rj)
    else:
        import red_dispatch as RD
        try:
            red_raw = RD.load_cfg()
        except (OSError, ValueError, C.Unreadable, C.Refused) as e:
            raise CouldNotLook("control store: %s: %s" % (type(e).__name__, e))
        red_lift = './pipe set red_dispatch.enabled true --why "..."'
    if red_raw.get("enabled") is False:
        out.append({"reach": STAGE, "what": "The red dispatcher (nightly red tests) launches nothing", "until": UNTIL_LIFT,
                    "why": None, "lift": red_lift})
    return out


def read_readiness(ctx):
    """An advancing mod, not held, not switched off and not resting at `passed`, whose readiness list does not read
    READY (it runs no stage forward: CLAUDE.md, No mod runs forward on a broken pipeline)."""
    import control as C
    import list_dispatch as LD
    import pipe_off_end as POE
    import work_bundle as WB
    try:
        texts = LD.readiness_texts(ctx.get("concepts_root"))
        off = {s["scope"][4:] for s in C.switches(p=ctx.get("control_db"), now=ctx["now"]) if s["scope"].startswith("mod:")}
        mods = (C.known_mods(advancing_only=True) if os.environ.get("RM_CONTROL_MODS") is not None
                else C.advancing_mods(p=ctx.get("control_db")))
    except (OSError, UnicodeDecodeError, C.Unreadable, C.Refused) as e:
        raise CouldNotLook("the readiness lists: %s: %s" % (type(e).__name__, e))
    out, root = [], ctx.get("concepts_root") or POE.CONCEPTS
    for mod in mods:
        if mod in off or LD._held(mod):
            continue
        rec = os.path.join(root, mod, "version", "stage_record.json")
        if os.path.exists(rec):
            sr = _json(rec)
            if not isinstance(sr, dict):
                raise CouldNotLook("%s's stage record holds no object" % mod)
            if sr.get("stage") == "passed":
                continue        # its version passed: the mod rests and runs no stage, READY or not
        text = texts.get(mod)
        if text is not None and POE.READY_RX.search(text):
            continue
        if text is None:
            what, lift = ("Mod %s is switched on but has no readiness list, so it runs no stage forward" % mod,
                          "none: write its readiness list (it lifts when the list reads READY)")
        else:
            n = sum(1 for m in WB.readiness_blocks({mod: text}).values() if m == mod)
            what = "Mod %s is switched on but its readiness list does not read READY (%d BLOCKS ticket%s): it runs no " \
                   "stage forward" % (mod, n, "" if n == 1 else "s")
            lift = "none: close the BLOCKS tickets; it lifts when the list reads READY"
        out.append({"reach": MOD, "what": what, "until": "until its readiness list reads READY",
                    "why": "no mod runs forward on a broken pipeline (CLAUDE.md)", "lift": lift})
    return out


SOURCES = (
    ("the control store (./pipe show)", read_control),
    ("the owner's mod holds (mod_owner_hold.json)", read_hold_file),
    ("the games (game_lock.py)", read_games),
    ("the ticket lane's pauses (list_dispatch.json)", read_lane_pauses),
    ("the ticket lane's settings (list_dispatch.json)", read_lane_settings),
    ("the machine load line", read_load),
    ("the host work switch (host_work_switch.py)", read_host_switch),
    ("the account plan (./acct)", read_accounts),
    ("the raid test pause (raid_pause.py)", read_raid),
    ("the paused timers (timers_guard.py)", read_timers),
    ("the Dispatcher's role off files (CONDUCTOR_OFF and others)", read_roles),
    ("the Dispatcher's PAUSE file", read_dispatcher_pause),
    ("the stage switches (maturation_dispatch.json, red_dispatch.json)", read_stage_switches),
    ("the readiness lists", read_readiness),
)


def read_all(ctx, sources=SOURCES):
    """-> [{source, state: read|could_not_look|failed, rows, cause, ms}]. Never raises."""
    out = []
    for name, fn in sources:
        t0 = time.perf_counter()
        r = {"source": name, "rows": [], "cause": None}
        try:
            r["rows"] = list(fn(ctx))
            r["state"] = "read"
        except CouldNotLook as e:
            r.update(state="could_not_look", cause=str(e))
        except Exception as e:  # noqa: BLE001 - a reader that fails reads failed, with its error (four answers)
            r.update(state="failed", cause="%s: %s" % (type(e).__name__, e))
        r["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        out.append(r)
    return out


def default_ctx(now, items=None):
    return {"now": now, "items": items}


# ---- the pure builder and its renderers -------------------------------------------------------------------------------

def section(readings, now):
    """-> {lines, fold, full, counts}: lines for MATURATION_NOW, fold (the single items behind a count line), full (every
    line, for MATURATION_DETAIL). Pure."""
    cnl, rows = [], []
    for r in readings:
        if r["state"] == "could_not_look":
            cnl.append("could not look: %s: %s" % (r["source"], _one(r["cause"], 220)))
        elif r["state"] == "failed":
            cnl.append("could not look: %s: failed: %s" % (r["source"], _one(r["cause"], 220)))
        for x in r["rows"]:
            if "cnl" in x:
                cnl.append("could not look: %s: %s" % (r["source"], x["cnl"]))
            else:
                rows.append(x)
    rows.sort(key=lambda x: (x["reach"], stamp(x.get("since"))[0] or 0.0, x["what"]))
    full = cnl + [line(x, now) for x in rows]
    kinds = {}
    for x in rows:
        if x["reach"] == ITEM and x.get("kind"):
            kinds.setdefault(x["kind"], []).append(x)
    grouped = {k for k, v in kinds.items() if len(v) > GROUP_OVER}
    lines, fold, done = list(cnl), [], set()
    for x in rows:
        k = x.get("kind") if x["reach"] == ITEM else None
        if k not in grouped:
            lines.append(line(x, now))
            continue
        fold.append(line(x, now))
        if k in done:
            continue
        done.add(k)
        g = kinds[k]
        oldest = min((stamp(y.get("since"))[0] for y in g if stamp(y.get("since"))[0] is not None), default=None)
        lines.append(line({"what": "%d %s" % (len(g), k), "since": oldest, "until": "until someone lifts each",
                           "why": "%d separate acts; each is in the list below the section" % len(g),
                           "lift": './pipe on item:<ID> --why "..." for each'}, now))
    n = len(readings)
    if not lines:
        lines = ["Nothing is restricted (%d sources read at %s)" % (n, clock(now, now))]
        full = list(lines)
    return {"lines": lines, "fold": fold, "full": full,
            "counts": {"sources": n, "restrictions": len(rows), "could_not_look": len(cnl)}}


def md_lines(sec, full=False):
    """-> the section as Markdown lines (MATURATION_NOW; full=True for MATURATION_DETAIL)."""
    out = ["## " + TITLE, ""] + ["- " + x for x in (sec["full"] if full else sec["lines"])]
    if sec["fold"] and not full:
        out.append("- The %d single items behind the count line%s are listed in full on %s." % (
            len(sec["fold"]), "" if len(sec["fold"]) == 1 else "s", DETAIL))
    return out + [""]


def _code(s):
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(s, quote=False))


def html_block(sec, full=False):
    """-> the section as one HTML block, its fold a <details> below the list."""
    lis = "".join("<li>%s</li>" % _code(x) for x in (sec["full"] if full else sec["lines"]))
    fold = ""
    if sec["fold"] and not full:
        fold = "<details><summary>The %d single items behind the count line</summary><ul>%s</ul></details>" % (
            len(sec["fold"]), "".join("<li>%s</li>" % _code(x) for x in sec["fold"]))
    return "<h2>%s</h2><ul>%s</ul>%s" % (html.escape(TITLE), lis, fold)


def off_section(cause):
    """The section when the page reads no live store (--no-live)."""
    return {"lines": ["could not look: every source: %s" % cause], "fold": [], "full": ["could not look: every source: %s" % cause],
            "counts": {"sources": 0, "restrictions": 0, "could_not_look": 1}}


def main():
    now = time.time()
    rd = read_all(default_ctx(now))
    print("\n".join(md_lines(section(rd, now), full=True)))
    for r in rd:
        print("  %-62s %-15s %6.1f ms" % (r["source"], r["state"], r["ms"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
