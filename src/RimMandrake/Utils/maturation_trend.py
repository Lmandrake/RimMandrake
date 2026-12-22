#!/usr/bin/env python3
"""maturation_trend.py: tickets by hour for the last five days, from the rimflow ledger. No model, no tokens.

Item RIMMANDRAKE_REDRAW_NONMOD_PAGE_HALF_SLEEK_SUMMARY_NOT_LOG_BARF. The owner, 2026-11-23: "of the tickets NOT held
(due to staleness, old mods, etc), not many are waiting, being worked, and have been completed as a function of hour for
the past five days would be a great start. ... waiting(mod), waiting(non-mod), opened(mod), opened(non-mod),
closed(mod), closed(non-mod)". Boundary page: design/specs/2026-11-23-ticket-trend-graph/boundary.md. Tests:
selftest_maturation_trend.py.

hours() folds the ledger once through rimflow's own model.replay and looks at every open ticket at the end of each clock
hour (Pacific); given the page's one rule (classify_item), it classes only the tickets active in the five-day window
from their final state after that single fold. ops() lays the graph out as drawing primitives; svg() and the phone page
each draw those primitives.
"""
import datetime as dt
import glob
import html
import os
import re
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
import game_names  # noqa: E402
import item_identity  # noqa: E402
from list_pipeline import epoch  # noqa: E402  a time from a number or an ISO text; None when it has none
from list_shape import own_by_kind  # noqa: E402  the one rule of a ticket that is its holder's own by what it is

PAC = ZoneInfo("America/Los_Angeles")
UNM = "UNMEASURED"
HOURS = 120          # five days of clock hours, as he asked
DAY = 86400
# A ticket nobody filed, took up or ran in this many days is left out as stale. Danger: the old backlog hides the week's
# change. Evidence: 2026-11-23, over 600 of 1,174 open non-mod tickets had no act in seven days.
# budget: danger=the old backlog hides the week's change; ends no work: the trend leaves the ticket out
STALE_DAYS = 7
CLASSES = ("nonmod", "mod")
GROUPS = ("held", "oldmod", "later", "parked", "stale", "paused", "owed", "handstop")
GROUP_WORDS = {"held": "on a mod you hold or stopped", "oldmod": "on an old mod (not in the mod pipeline)",
               "later": "for a later version", "parked": "parked (blocked, or a date not come)",
               "stale": "stale (not filed or worked in %d days)" % STALE_DAYS,
               "paused": "game work held by your game work pause",
               "owed": "the Conductor's own (an owed item, or its direct line marked mine or taken by a run)",
               "handstop": "stopped, and only a hand ends the stop (chain stop, close refused, check too heavy)"}
# The lane's rows whose stop only a hand ends (list_dispatch: chain_stop, close_refused, adopt_too_heavy).
HAND_STOPS = ("chain_stop", "close_refused", "adopt_too_heavy")
# The acts that keep a ticket from being stale. A note, a re-homing or a program's re-check is not one: sweeps write
# those onto hundreds of old tickets at once.
WORK_ACTS = ("file", "spawn", "claim", "start", "implemented", "finding", "shape", "effect", "block", "unblock", "wait",
             "unwait", "verify", "reclaim")
PROGRAM_SEATS = ("RUNNER", "DISPATCHER")


def held_mods():
    """The mods held or stopped in the control store, of either layer: his owner holds and every live `pipe off <Mod>`
    (a Temporary Stop or a standing hold). Nothing starts a ticket on such a mod by program, so it does not wait.
    Raises when it cannot be read."""
    rf = os.path.join(REPO, "src", "RimMandrake", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import mod_owner_hold as MOH
    return set(MOH.load())


def old_mods(page_mods, root=REPO):
    """Every mod folder with an About.xml that is not on the page."""
    return sorted({os.path.basename(os.path.dirname(os.path.dirname(p)))
                   for p in glob.glob(os.path.join(root, "src", "*", "*", "About", "About.xml"))} - set(page_mods))


def names_old_mod(iid, title, tokens):
    """Whether an id or a title holds an old mod's whole name (`tokens`: the squashed upper-case names)."""
    for words in ([w for w in str(iid or "").upper().split("_") if w],
                  re.findall(r"[A-Z0-9]+", str(title or "").upper())):
        for n in (1, 2, 3):
            for i in range(len(words) - n + 1):
                if "".join(words[i:i + n]) in tokens:
                    return True
    return False


# ---- the replay ---------------------------------------------------------------------------------------------------

class _Shadow(dict):
    """What hours() keeps of one ticket: state, open, target, block, wait, lease, last work act."""


def _snap(it, prev, t, acted):
    ls = it.lease if isinstance(it.lease, dict) else {}
    return _Shadow(open=bool(it.open), target=it.target, blocked=bool(it.blocked), kind=getattr(it, "kind", None),
                   bkind=it.blocked_kind or ("item" if it.blocked_on else "other"), bon=it.blocked_on,
                   wait=epoch(it.wait_until) if it.wait_until else None, waits=bool(it.wait_until),
                   lease=None if (not ls or ls.get("released")) else epoch(ls.get("expires")),
                   owns=bool(own_by_kind(it)),
                   act=t if (acted or prev is None) else prev["act"])


def left_out(s, klass, mod, old, held, t, is_open, lane=None):
    """-> the group a ticket is left out under at time t, or None (it counts). First match wins, in GROUPS order.
    lane: a callable -> "paused" | "handstop" | None, the lane's present reading of this ticket (lane_group), asked
    last (it may read the ticket's prose)."""
    if mod is not None and mod in held:
        return "held"
    if old:
        return "oldmod"
    if s["target"] not in (None, "v1"):
        return "later"
    if s["waits"] and (s["wait"] is None or s["wait"] > t):
        return "parked"
    if s["blocked"] and not (s["bkind"] == "item" and s["bon"] and not is_open(s["bon"])):
        return "parked"
    if t - s["act"] > STALE_DAYS * DAY:
        return "stale"
    g = lane() if lane is not None else None
    if g == "paused":
        return g
    if s.get("owns"):          # list_shape.own_by_kind: kind owed, or a direct line marked mine or taken by a run
        return "owed"
    return g


def lane_group(iid, row, item, shared=None):
    """-> "paused" | "handstop" | None: the lane's present reading of one open ticket (boundary waiting-counts-only-
    what-could-start-now). row: its row of the lane's tick (list_dispatch reading.json `items`), or None when the tick
    lists it not; item: the ticket now (model.Item) or None. A row decides: `off` with the game pause's words is
    paused, a hand stop (HAND_STOPS) is handstop, any other row none. With no row, list_dispatch._game_paused, the one
    rule, reads the ticket; a ticket that rule could not read is not left out (it counts as waiting). shared: a dict that
    one hours() call passes to every ticket, so the game work pause and the mod folder list are read once, not once for
    each ticket (a failed read is shared too)."""
    import list_dispatch as LD
    if isinstance(row, dict) and row.get("decision"):
        d, why = row["decision"], str(row.get("why") or "")
        if d == "off" and why.startswith(LD.GAME_PAUSE_PREFIX):
            return "paused"
        return "handstop" if d in HAND_STOPS else None
    if item is None:
        return None

    shared = {} if shared is None else shared

    def mw(x=item):
        import model
        import mod_work as MW
        if "mods" not in shared:
            try:
                shared["mods"] = MW.mods()
            except Exception as e:  # noqa: BLE001 - kept so that each ticket meets the same failure, as before
                shared["mods"] = e
        if isinstance(shared["mods"], Exception):
            raise shared["mods"]
        return MW.reading(x, shared["mods"], model.ITEMS)
    why, _cnl = LD._game_paused(iid, LD.work_of(item, mw), shared.setdefault("pauses", {}))
    return "paused" if why else None


def hours(evs, now, mods, classify, run_mods=(), runs=None, held=(), old=(), replay=None, n=HOURS, classify_item=None,
          lane_rows=None):
    """-> {"t0", "ends": [epoch], "waiting"/"opened"/"closed": {class: [int]}, "worked": [int] or UNMEASURED,
    "out": {class: {group: n}} now, "flow_out": {"opened": n, "closed": n}, "unclassed": n, "open": n, "mismatch": n,
    "where": {iid: (class, "waiting" | "worked" | a group of GROUPS)} now, "waiting_ids": {class: [iid]} now}.

    evs: the ledger (model.read()); classify(iid, title, mods, run_mods) -> "mod" | "nonmod" | "unclassed"
    (maturation_nonmod.classify, the page's one rule); runs: [(item, start, end or None)] or None when the run records
    could not be read; held: the mods he holds; old: names of mods not on the page. classify_item(iid, item) -> (class,
    mod or None): the page's one rule (maturation_nonmod.page_classifier), read once on each ticket's state now; when it
    is given, `classify` is not called (one-ticket-one-class-in-graph-and-block). lane_rows: {id: row} of the lane's
    newest tick, or None (not read): a ticket the lane reads paused or stopped by a hand is left out at every hour
    (lane_group; waiting-counts-only-what-could-start-now)."""
    if replay is None:
        import model
        replay = model.replay
    top = now - (now % 3600)                  # Pacific is a whole number of hours off UTC
    t0 = top - n * 3600
    ends = [t0 + 3600 * (k + 1) for k in range(n)] + [now]          # the last bin is the hour in progress
    tokens = {o.upper().replace("_", "") for o in old}
    mods, held, run_mods = list(mods), set(held), set(run_mods)
    sh, kl, info = {}, {}, {}

    def to_come(e):
        t = epoch(e.get("ts"))
        return t is not None and t > now

    B = len(ends)
    waiting = {c: [0] * B for c in CLASSES}
    opened, closed = ({c: [0] * B for c in CLASSES} for _ in range(2))
    worked = [0] * B
    flow_out = {"opened": 0, "closed": 0}
    spans = {}
    if runs is not None:
        for iid, a, z in runs:
            spans.setdefault(iid, []).append((a, z))

    evs_now = [e for e in evs if not to_come(e)]
    open_ids, first_title = set(), {}
    bin_worked = [[] for _ in range(B - 1)]
    bin_maybe_wait = [[] for _ in range(B - 1)]
    flows = []

    def is_open(iid):
        s = sh.get(iid)
        return s is None or s["open"]         # a blocker never filed here cannot be read as closed

    def in_work(iid, s, t):
        if s["lease"] is not None and s["lease"] > t:
            return True
        return any(a <= t and (z is None or z > t) for a, z in spans.get(iid, ()))

    def mid_group(s, t):
        if s["target"] not in (None, "v1"):
            return "later"
        if s["waits"] and (s["wait"] is None or s["wait"] > t):
            return "parked"
        if s["blocked"] and not (s["bkind"] == "item" and s["bon"] and not is_open(s["bon"])):
            return "parked"
        if t - s["act"] > STALE_DAYS * DAY:
            return "stale"
        return None

    def record_bin(b):
        t = ends[b]
        w_list, m_list = bin_worked[b], bin_maybe_wait[b]
        for iid in open_ids:
            s = sh[iid]
            if in_work(iid, s, t):
                w_list.append(iid)
            elif mid_group(s, t) is None and not s.get("owns"):
                m_list.append(iid)

    cur = [0]

    def observe(ev, world, ok):
        t = epoch(ev.get("ts"))
        if t is None or t > now:
            return
        while cur[0] < B - 1 and t >= ends[cur[0]]:
            record_bin(cur[0])
            cur[0] += 1
        iid = ev.get("name") if ev.get("event") == "spawn" else ev.get("id")
        it = world.items.get(iid)
        if it is None:
            return
        prev = sh.get(iid)
        acted = ok and ev.get("event") in WORK_ACTS and ev.get("seat") not in PROGRAM_SEATS
        s = _snap(it, prev, t, acted)
        if prev is not None and not prev["open"] and s["open"]:
            s["act"] = t                      # a reopening is an act, whoever did it
        if iid not in first_title:
            first_title[iid] = it.title
        sh[iid] = s
        if s["open"]:
            open_ids.add(iid)
        else:
            open_ids.discard(iid)
        was = prev is not None and prev["open"]
        if was == s["open"] or t < t0:
            return
        if s["open"]:
            # judged without its block or wait: a ticket filed and parked at once was still opened
            flows.append(("open", cur[0], iid, mid_group(dict(s, blocked=False, waits=False), t),
                          bool(s.get("owns"))))
        elif in_work(iid, prev, t):
            flows.append(("close_work", cur[0], iid, None, False))
        else:
            flows.append(("close", cur[0], iid, mid_group(prev, t), bool(prev.get("owns"))))

    world = replay(evs_now, observe=observe)
    while cur[0] < B - 1:
        record_bin(cur[0])
        cur[0] += 1

    now_items = world.items
    lanes, lane_shared = {}, {}

    def lane_of(iid):
        if lane_rows is None:
            return None
        if iid not in lanes:
            lanes[iid] = lane_group(iid, lane_rows.get(iid), now_items.get(iid), lane_shared)
        return lanes[iid]

    def klass(iid):
        if iid not in kl:
            it = now_items.get(iid)
            if classify_item is not None and it is not None:
                (kl[iid], mod), title = classify_item(iid, it), it.title
            else:
                title = first_title.get(iid, it.title if it is not None else "")
                kl[iid], mod = classify(iid, title, mods, run_mods), None
            if kl[iid] == "mod" and mod is None:
                mod = item_identity.item_mod(iid, mods, title)
            # a ticket that mod_work places in a mod that is not on the page is on an old mod
            info[iid] = (mod, (kl[iid] == "nonmod" and names_old_mod(iid, title, tokens))
                         or (kl[iid] == "mod" and mod is not None and mod not in mods))
        return kl[iid]

    def finish_group(iid, mg, is_owed):
        mod, old_flag = info[iid]
        if mod is not None and mod in held:
            return "held"
        if old_flag:
            return "oldmod"
        if mg is not None:
            return mg
        g = lane_of(iid)
        if g == "paused":
            return g
        if is_owed:
            return "owed"
        return g

    def out_of(iid, s, t):
        return left_out(s, kl[iid], info[iid][0], info[iid][1], held, t, is_open, lambda: lane_of(iid))

    for kind, b, iid, mg, is_owed in flows:
        k = klass(iid)
        if k not in CLASSES:
            continue
        if kind == "open":
            g = finish_group(iid, mg, is_owed)
            if g:
                flow_out["opened"] += 1
            else:
                opened[k][b] += 1
        elif kind == "close_work":
            closed[k][b] += 1
        else:
            g = finish_group(iid, mg, is_owed)
            if g:
                flow_out["closed"] += 1
            else:
                closed[k][b] += 1

    for b in range(B - 1):
        for iid in bin_worked[b]:
            if klass(iid) in CLASSES:
                worked[b] += 1
        for iid in bin_maybe_wait[b]:
            k = klass(iid)
            if k in CLASSES and finish_group(iid, None, False) is None:
                waiting[k][b] += 1

    t_last = ends[B - 1]
    last_grp = {c: {g: 0 for g in GROUPS} for c in CLASSES}
    where = {}
    for iid in open_ids:
        k = klass(iid)
        if k not in CLASSES:
            continue
        s = sh[iid]
        if in_work(iid, s, t_last):
            worked[B - 1] += 1
            where[iid] = (k, "worked")
            continue
        g = out_of(iid, s, t_last)
        if g:
            last_grp[k][g] += 1
        else:
            waiting[k][B - 1] += 1
        where[iid] = (k, g or "waiting")

    op = {i for i, x in world.items.items() if x.open}
    mine = set(open_ids)
    return {"t0": t0, "ends": ends, "waiting": waiting, "opened": opened, "closed": closed,
            "worked": UNM if runs is None else worked, "out": last_grp, "flow_out": flow_out, "open": len(op),
            "where": where, "waiting_ids": {c: sorted(i for i, (k, p) in where.items() if k == c and p == "waiting")
                                            for c in CLASSES},
            "unclassed": sum(1 for i in mine if klass(i) not in CLASSES), "mismatch": len(op ^ mine), "now": now}


def run_spans(records, live):
    """-> [(item, start, end or None)] of the run records; a run that ended with no end time is dropped (unknown)."""
    if records is None:
        return None
    out = []
    for r in records:
        a, z = r.get("at"), r.get("ended")
        if not isinstance(a, (int, float)) or not r.get("item"):
            continue
        if isinstance(z, (int, float)):
            out.append((r["item"], a, z))
        elif live(r):
            out.append((r["item"], a, None))
    return out


def safe(evs, now, mods, classify, run_mods, records, live, cause=None, root=REPO, classify_item=None, lane_rows=None):
    """hours(), or {"state": "blind" | "failed", "cause"}: could not look and failed never read as a count."""
    if evs is None:
        return {"state": "blind", "cause": cause or "the ledger was not read"}
    try:
        d = hours(evs, now, mods, classify, run_mods, run_spans(records, live), held_mods(), old_mods(mods, root),
                  classify_item=classify_item, lane_rows=lane_rows)
        d["state"] = "ok"
        return d
    except Exception as e:      # noqa: BLE001
        return {"state": "failed", "cause": "%s: %s" % (e.__class__.__name__, e)}


# ---- words ----------------------------------------------------------------------------------------------------------

NAME = {"nonmod": "non-mod", "mod": "mod"}


def _moved(x):
    return "up %d" % x if x > 0 else "down %d" % -x if x < 0 else "level"


def headline(d):
    """What is ready to start first, when the page gives it (`d["ready"]`, maturation_nonmod.work_groups); then gaining or
    losing. The waiting count is named for what it is, never as work to do (headline-never-reads-as-ready)."""
    x = {c: d["waiting"][c][-1] - d["waiting"][c][0] for c in CLASSES}
    now = sum(d["waiting"][c][-1] for c in CLASSES)
    r = d.get("ready")
    lead = ""
    if isinstance(r, dict):
        lead = "Ready to start now: %s (Workshop Pipeline tickets%s). " % (
            r.get("count"), ", the tick of %s" % r["at"] if r.get("at") else "")
    return "%s%d open tickets nobody is on (not left out), %s in five days: %s" % (lead, now, _moved(sum(x.values())), ", ".join(
        "%s %d (%s)" % (NAME[c], d["waiting"][c][-1], _moved(x[c])) for c in CLASSES))


def split_lines(d):
    """-> two lines beside the graph (waiting-non-mod-count-shows-its-split, graph-says-what-it-leaves-out-of-the-block):
    the graph's waiting non-mod tickets split by the non-mod block's groups (`d["ready"]["groups"]`,
    maturation_nonmod.ready_word), in the block's order; then which of the block's tickets the graph leaves out, by
    reason. No groups read: UNMEASURED with the cause."""
    w = d["waiting"]["nonmod"][-1]
    where = d.get("where") or {}
    head = "The non-mod %d, by why each has not started" % w
    gs = (d.get("ready") or {}).get("groups") if isinstance(d.get("ready"), dict) else None
    if not isinstance(gs, list):
        cause = (d.get("ready") or {}).get("cause") if isinstance(d.get("ready"), dict) else None
        why = "UNMEASURED: the block's groups could not be read (%s)" % (cause or "not given")
        return [head + ": " + why + ".", "What the graph leaves out of the block below: " + why + "."]
    group_of = {i: g_["key"] for g_ in gs for i in g_["ids"]}
    waiting = [i for i, (k, p) in where.items() if k == "nonmod" and p == "waiting"]
    parts = []
    for g_ in gs:
        n = sum(1 for i in waiting if group_of.get(i) == g_["key"])
        if n:
            parts.append("%d %s" % (n, g_["label"]))
    lone = sum(1 for i in waiting if i not in group_of)
    if lone:
        parts.append("%d in no group of the block below" % lone)
    first = "%s: %s." % (head, " · ".join(parts) if parts else "none waits")
    block_ids = list(group_of)
    held = sum(1 for i in block_ids if where.get(i) == ("nonmod", "waiting"))
    why = {}
    for i in block_ids:
        p = where.get(i)
        if p == ("nonmod", "waiting"):
            continue
        k = ("being worked" if p[1] == "worked" else GROUP_WORDS[p[1]]) if p and p[0] == "nonmod" else \
            "that the block counts and the graph does not"
        why[k] = why.get(k, 0) + 1
    order = ["being worked"] + [GROUP_WORDS[k] for k in GROUPS] + ["that the block counts and the graph does not"]
    out = " · ".join("%d %s" % (why[k], k) for k in order if why.get(k))
    first_g = gs[0] if gs else None           # the block's first group: ready to start now
    gone = sum(1 for i in (first_g or {}).get("ids", ()) if where.get(i) != ("nonmod", "waiting"))
    second = "The block below counts %d open non-mod tickets; this line holds %d of them and leaves out %d%s%s." % (
        len(block_ids), held, len(block_ids) - held, " (%d of them %s)" % (gone, first_g["label"]) if gone else "",
        (": " + out) if out else "")
    if lone:
        second += " Also on this line: %d that the graph counts and the block does not." % lone
    return [first, second]


def flow_words(d):
    return " · ".join("%s: %d opened, %d closed" % (NAME[c], sum(d["opened"][c]), sum(d["closed"][c])) for c in CLASSES)


def out_total(d):
    return sum(sum(v.values()) for v in d["out"].values())


def rule_lines(d):
    g = {k: sum(d["out"][c][k] for c in CLASSES) for k in GROUPS}
    moved = []
    for c in CLASSES:
        x = d["waiting"][c][-1] - d["waiting"][c][0]
        moved.append("%s %+d in all, %+d from opened and closed" % (
            NAME[c], x, sum(d["opened"][c][1:]) - sum(d["closed"][c][1:])))
    L = ["Waiting here = open, nobody on it, and not left out; the Workshop Pipeline's Waiting stage is a part of it. It also moves "
         "when a ticket goes stale, is parked, is taken up or comes back: %s." % "; ".join(moved),
         "Left out now: %d of %d open tickets. " % (out_total(d), d["open"])
         + " · ".join("%d %s" % (g[k], GROUP_WORDS[k]) for k in GROUPS) + ".",
         "Mod = the non-mod block's one rule: the ticket's id or title names a mod on this page, a run of a mod's stage "
         "recorded that mod, or its home or every path it names is one mod's (mod_work); a ticket that the lane launched a "
         "run on is not mod work. "
         "Could not class: %d (in no line)." % d["unclassed"],
         "Closed = done, dropped or superseded. Also in five days, on left-out tickets and not drawn: %d opened, %d closed. "
         "The last hour is still running." % (d["flow_out"]["opened"], d["flow_out"]["closed"])]
    if d["mismatch"]:
        L.append("The hourly replay and the ledger disagree on %d tickets: read the graph with care." % d["mismatch"])
    return L


# ---- the drawing ------------------------------------------------------------------------------------------------------

BG, CARD, EDGE, TEXT, DIM, FAINT = "#171310", "#211b16", "#4a3d2e", "#efe7d9", "#b5a993", "#8f8470"
COL = {"nonmod": "#e0803a", "mod": "#62b0a4"}
MUTED = {"nonmod": "#b98a63", "mod": "#8fa9a2"}      # the closed bars
WORKED = "#e6c34e"


def nice(m):
    """A round axis top at or above m."""
    for s in (4, 5, 8, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120, 150, 200, 250, 300, 400, 500, 600, 800, 1000):
        if m <= s:
            return s
    return int(m * 1.1)


def ops(d, w=1040, fs=1.0):
    """-> (height, [primitive]): ("r", x, y, w, h, fill) · ("l", [(x, y)], colour, width, dash) · ("t", x, y, text, size,
    fill, bold, anchor). fs scales the type (the phone page draws about 2.6 times larger)."""
    P = []
    f = lambda k: k * fs      # noqa: E731
    small = fs > 1.5
    x0, x1 = f(40 if not small else 32), w - f(96 if not small else 84)
    n = len(d["ends"])
    X = lambda k: x0 + (x1 - x0) * k / float(n)                      # noqa: E731
    y = f(8)

    def text(x, yy, s, size=10.5, fill=DIM, bold=False, anchor="start"):
        P.append(("t", x, yy, s, f(size), fill, bold, anchor))

    def days(top, bot, labels):
        for k in range(n):
            t = dt.datetime.fromtimestamp(d["t0"] + 3600 * k, PAC)
            if t.hour == 0:
                P.append(("l", [(X(k), top), (X(k), bot)], EDGE, 1, None))
                if labels and X(k) + f(52) < x1 + f(20):
                    text(X(k) + f(3), bot + f(13), t.strftime("%a") if small else t.strftime("%a %b ") + str(t.day), 10.5, DIM)

    def grid(top, bot, hi, sign=1):
        for v in ((hi, hi // 2, 0) if sign else ()):
            yy = bot - (bot - top) * v / float(hi)
            P.append(("l", [(x0, yy), (x1, yy)], EDGE if v else FAINT, 1, None if not v else "2 4"))
            text(x0 - f(5), yy + f(3.5), str(v), 10, DIM, anchor="end")

    # panel 1: waiting
    hi = nice(max(max(d["waiting"][c]) for c in CLASSES) or 1)
    text(f(8), y + f(12), "WAITING at the end of each hour (tickets)", 11, TEXT, True)
    top, bot = y + f(26), y + f(26) + f(130)
    days(top, bot, False)
    grid(top, bot, hi)
    ends = []
    for c in CLASSES:
        pts = [(X(k + 1), bot - (bot - top) * v / float(hi)) for k, v in enumerate(d["waiting"][c])]
        P.append(("l", pts, COL[c], 2.4 * min(fs, 1.8), None))
        ends.append([pts[-1][1], c])
    ends.sort()
    if len(ends) == 2 and ends[1][0] - ends[0][0] < f(15):
        mid = (ends[0][0] + ends[1][0]) / 2
        ends[0][0], ends[1][0] = mid - f(7.5), mid + f(7.5)
    for yy, c in ends:
        text(x1 + f(6), yy + f(4), "%s %d" % (NAME[c], d["waiting"][c][-1]), 11.5, COL[c], True)
    y = bot + f(20)
    # panel 2: being worked (a thin strip of its own: single digits beside hundreds)
    text(f(8), y + f(12), "BEING WORKED" if small else "BEING WORKED at the end of each hour, mod and non-mod together", 11, TEXT, True)
    top, bot = y + f(24), y + f(24) + f(40)
    days(top, bot, False)
    if d["worked"] == UNM:
        text(x0, (top + bot) / 2, "UNMEASURED: the run records could not be read", 11, TEXT)
    else:
        hi = nice(max(d["worked"]) or 1)
        for v in (hi, 0):
            yy = bot - (bot - top) * v / float(hi)
            P.append(("l", [(x0, yy), (x1, yy)], EDGE if v else FAINT, 1, None if not v else "2 4"))
            text(x0 - f(5), yy + f(3.5), str(v), 10, DIM, anchor="end")
        for k, v in enumerate(d["worked"]):
            if v:
                hgt = (bot - top) * v / float(hi)
                P.append(("r", X(k) + 0.5, bot - hgt, max(1, X(k + 1) - X(k) - 1), hgt, WORKED))
        text(x1 + f(6), bot - f(6), "%d now" % d["worked"][-1], 11.5, WORKED, True)
    y = bot + f(20)
    # panels 3 and 4: opened up, closed down; one panel per class on one shared scale
    hu = nice(max([max(d["opened"][c]) for c in CLASSES] + [1]))
    hd = nice(max([max(d["closed"][c]) for c in CLASSES] + [1]))
    for c in CLASSES:
        text(f(8), y + f(12), ("%s: opened up, closed down" if small else "%s: OPENED (up) and CLOSED (down) in each hour "
                               "(tickets, one scale for both panels)") % NAME[c].upper(), 11, TEXT, True)
        top, hgt = y + f(24), f(112)
        bot = top + hgt
        s = hgt / float(hu + hd)
        zero = top + hu * s
        days(top, bot, c == CLASSES[-1])
        for v in (hu, -hd):
            P.append(("l", [(x0, zero - v * s), (x1, zero - v * s)], EDGE, 1, "2 4"))
            text(x0 - f(5), zero - v * s + f(3.5), str(abs(v)), 10, DIM, anchor="end")
        text(x0 - f(5), zero + f(3.5), "0", 10, DIM, anchor="end")
        for k in range(n):
            wd = max(1, X(k + 1) - X(k) - 1)
            if d["opened"][c][k]:
                P.append(("r", X(k) + 0.5, zero - d["opened"][c][k] * s, wd, d["opened"][c][k] * s, COL[c]))
            if d["closed"][c][k]:
                P.append(("r", X(k) + 0.5, zero, wd, d["closed"][c][k] * s, MUTED[c]))
        P.append(("l", [(x0, zero), (x1, zero)], TEXT, 1, None))
        text(x1 + f(6), zero - f(8), "%d opened" % sum(d["opened"][c]), 11.5, COL[c], True)
        text(x1 + f(6), zero + f(17), "%d closed" % sum(d["closed"][c]), 11.5, MUTED[c], True)
        y = bot + f(18)
    return bot + f(22), P


def esc(s):
    return html.escape(str(s), quote=True)


def svg(d, font="'Segoe UI',Helvetica,Arial,sans-serif"):
    """The graph as one line of SVG with no blank line in it (Typora)."""
    h, P = ops(d)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 %d" width="100%%" role="img" aria-label="%s" '
           'style="max-width:1040px;font-family:%s">' % (h, esc("Tickets by hour, five days. %s. %s." % (
               headline(d), flow_words(d))), font), '<rect width="1040" height="%d" rx="10" fill="%s"/>' % (h, BG)]
    for p in P:
        if p[0] == "r":
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % p[1:])
        elif p[0] == "l":
            out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%.1f"%s/>' % (
                " ".join("%.1f,%.1f" % q for q in p[1]), p[2], p[3], ' stroke-dasharray="%s"' % p[4] if p[4] else ""))
        else:
            out.append('<text x="%.1f" y="%.1f" font-size="%.1f" fill="%s"%s%s>%s</text>' % (
                p[1], p[2], p[4], p[5], ' font-weight="700"' if p[6] else "",
                ' text-anchor="%s"' % p[7] if p[7] != "start" else "", esc(p[3])))
    return "".join(out) + "</svg>"


TITLE = "Tickets by hour, last five days"


def whole_job_lines(d):
    rows = sorted(d.get("whole_live") or [], key=lambda r: (r["host"], r["provider"], r["item"]))
    lines = [f"Work in hand · {r['provider']} on {game_names.show_machine(r['host'])} · {r['item']}" for r in rows]
    lines.extend(f"Whole jobs on {game_names.show_machine(host)} · COULD NOT LOOK ({why})"
                 for host, why in sorted((d.get("whole_errors") or {}).items()))
    return lines


def block(d):
    """The whole section as one line of HTML: the headline, the graph, and what it leaves out."""
    if d.get("state") != "ok":
        word = "COULD NOT LOOK" if d.get("state") == "blind" else "FAILED"
        return ('<div style="background:%s;border-radius:10px;padding:14px 18px;color:%s;font-size:14px"><b>%s:</b> the '
                'graph of tickets by hour was not drawn (%s). Every number in it is UNMEASURED.</div>'
                % (BG, TEXT, word, esc(d.get("cause"))))
    whole = whole_job_lines(d)
    details = ('<div style="line-height:1.5;margin:4px 0">%s</div>' % "<br>".join(map(esc, whole))) if whole else ""
    return ('<div style="background:%s;border-radius:10px;padding:12px 14px;color:%s;font-size:13px">'
            '<div style="font-size:16px;font-weight:600">%s</div><div style="font-size:13.5px;line-height:1.5;margin:4px 0">%s'
            '</div><div style="color:%s;margin:2px 0 8px">In five days, %s.'
            '</div>%s%s<div style="color:%s;font-size:11.5px;line-height:1.5;margin-top:4px">%s</div></div>'
            % (BG, TEXT, esc(headline(d)), "<br>".join(esc(x) for x in split_lines(d)), DIM, esc(flow_words(d)), svg(d), details, DIM,
               "<br>".join(esc(x) for x in rule_lines(d))))
