#!/usr/bin/env python3
"""visit_first.py: a mod at in-game acceptance with a visit owed runs that visit before old-ticket work.

Item RIMMANDRAKE_RUN_OWED_VISIT_BEFORE_OLD_TICKETS_WAITED_DAY; page design/specs/2026-11-28-visit-first/boundary.md;
selftest selftest_visit_first.py. Why: from about 6 PM PST 2026-11-27 FlowWorks stood at Stage 6 with visit 14 owed,
and 12 work-bundle sessions on old FlowWorks tickets ran one after another; the visit never started.

    mod_state(root, mod) -> the mod's window: locked version, stage, visit, owed, and the facts that class a ticket
    side(iid, st, items, events_by_id, prose_of, road_back) -> {"side": on|off|unread, "why"}
    gate(ids, st, items, events_by_id, prose_of, road_back) -> {"hold", "held": {id: why}, "on", "off", "unread"}

    visit_first.py show <Mod>                       the window and the side of each open ticket of the mod
    visit_first.py on-path <ID> --why "..."         the Conductor puts one ticket on the path (a ledger note)
    visit_first.py replay <Mod> [--json]            read-only: when the visit would have started under the rule
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
WINDOW_STAGES = ("in_game", "pre_human", "his_walk")
ON_PATH_MARK = "ON PATH:"
WALK_SIDE = "from his walk"     # the words that start a walk ticket's side (maturation_autonomy._walk_prep)
PASS_WORDS = ("PASS", "SUCCESS")
CLOSED = ("done", "dropped", "superseded")
ON_PATH_CMD = "python3 src/RimMandrake/rimflow/visit_first.py on-path %s --why \"...\""
ID_RX = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}\b")


class Unreadable(Exception):
    """A file of the mod that exists and cannot be read: the reading is could-not-look, never "no window"."""


def _g(o, k, default=None):
    return o.get(k, default) if isinstance(o, dict) else getattr(o, k, default)


def _epoch(v):
    """An ISO time, a date or a unix number -> unix seconds, or None."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if not isinstance(v, str) or not v.strip():
        return None
    import datetime as dt
    s = v.strip().replace("Z", "+00:00")
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.timestamp()


def _json(p):
    """-> the JSON at p, or None when there is no file. Raises Unreadable when it exists and cannot be read."""
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise Unreadable("%s: %s: %s" % (os.path.relpath(p, REPO) if p.startswith(REPO) else p, type(e).__name__, e))


def _jsonl(p):
    out = []
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    continue        # one torn row is no reading of the others
    except FileNotFoundError:
        return []
    except OSError as e:
        raise Unreadable("%s: %s" % (p, e))
    return out


def _has_exit(summary_path):
    try:
        with open(summary_path, encoding="utf-8", errors="replace") as f:
            return any(re.match(r"^##\s+Exit\b", ln) for ln in f)
    except FileNotFoundError:
        return False
    except OSError as e:
        raise Unreadable("%s: %s" % (summary_path, e))


def _row_passed(r):
    return str(r.get("verdict") or "").upper() in PASS_WORDS or str(r.get("outcome") or "").upper() in PASS_WORDS


def red_deciders(vdir, tt, locked_ids):
    """-> {test id: why} for the tests that decide a locked bar and whose newest reading is not PASS. An offline test
    reads runs_today.result; an in-game check reads its newest row in the order the rows were made, as the stage reads
    them (build_match._visit_rows): the rows of the earlier Design Versions, then for each visit k, the early rows of
    visit k (`before_visit` k), then visit k's own rows. A spoiled row (COULD NOT LOOK, an apparatus or environment
    fault) never replaces a real one (live_kinds.later)."""
    tests = (tt or {}).get("tests") or {}
    deciders = set()
    for b in (tt or {}).get("bars") or []:
        if isinstance(b, dict) and b.get("id") in locked_ids:
            deciders |= {str(x) for x in b.get("decides") or []}
    # the rows the stage reads, the mod's earlier Design Versions first (build_match.carried_rows): a PASS of 0.2.0 that
    # Stage 6 of 0.3.0 carries is no red decider here either
    import build_match as BM
    vdir = os.path.abspath(vdir)
    mod = os.path.basename(os.path.dirname(vdir))
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(vdir))))
    newest = {str(t): r for t, r in BM.carried_rows(root, mod).items() if t and isinstance(r, dict)}
    out = {}
    for t in sorted(deciders):
        x = tests.get(t)
        if not isinstance(x, dict):
            continue        # a decider the table does not hold is the table's flaw, read by maturation, not a red row
        if str(x.get("kind", "")).startswith("live"):
            r = newest.get(t)
            if r is None:
                out[t] = "never run"
            elif not _row_passed(r):
                out[t] = "newest row %s" % (r.get("outcome") or r.get("verdict") or "with no verdict")
        else:
            res = str(((x.get("runs_today") or {}).get("result")) or "")
            if res.upper() not in PASS_WORDS:
                out[t] = "runs_today %s" % (res or "never run")
    return out


def fast_adds(root):
    """-> {mod: {ids}} from one reading of the global fast-add directory."""
    out = {}
    for p in glob.glob(os.path.join(root, "infrastructure", "state", "fast_adds", "*.json")):
        fa = _json(p)
        if isinstance(fa, dict) and fa.get("mod") and fa.get("id"):
            out.setdefault(fa["mod"], set()).add(str(fa["id"]))
    return out


def mod_state(root, mod, now=None, fast_adds_fn=None):
    """-> {"mod", "window": bool, "why", "version", "stage", "visit", "owed", "owed_since", "last_walk_end", "lock_at",
    "roots", "walk_named", "red", "fast_adds", "id_rx"}. No version folder, a version not locked or a stage outside
    the window is window False with its why. Raises Unreadable when a file that exists cannot be read."""
    vdir = os.path.join(root, "design", "concepts", mod, "version")
    out = {"mod": mod, "window": False, "why": "", "version": None, "stage": None, "visit": None, "owed": False,
           "owed_since": None, "last_walk_end": None, "lock_at": None, "roots": set(), "walk_named": set(), "red": {},
           "fast_adds": set(), "next_named": set(), "id_rx": None, "walk_roots": set(), "checks": set(),
           "driver_rx": None}
    v = _json(os.path.join(vdir, "VERSION.json"))
    if not isinstance(v, dict):
        return dict(out, why="%s has no version (VERSION.json)" % mod)
    out["version"] = v.get("version")
    if v.get("state") != "locked":
        return dict(out, why="%s %s is not locked (%s)" % (mod, v.get("version"), v.get("state")))
    rec = _json(os.path.join(vdir, "stage_record.json"))
    if not isinstance(rec, dict):
        return dict(out, why="%s has no stage record" % mod)
    out["stage"] = rec.get("stage")
    moves = [m for m in rec.get("moves") or [] if isinstance(m, dict)]
    out["lock_at"] = _epoch(v.get("locked_on"))
    ends = [_epoch(m.get("at")) for m in moves if m.get("from") == "his_walk"]
    ends = [e for e in ends if e is not None]
    out["last_walk_end"] = max(ends) if ends else None
    ins = [m for m in moves if m.get("to") == "in_game"]
    out["visit"] = max(1, len(ins)) if out["stage"] == "in_game" else len(ins) if ins else None
    if rec.get("version") not in (None, v.get("version")) or out["stage"] not in WINDOW_STAGES:
        return dict(out, why="%s stands at %s, outside the window (in-game visit to his walk)" % (mod, out["stage"]))
    out["window"] = True
    if out["stage"] == "in_game":
        n = out["visit"]
        out["owed"] = not _has_exit(os.path.join(vdir, "in_game", "visit_%d" % n, "SUMMARY.md"))
        out["owed_since"] = _epoch(ins[-1].get("at")) if ins else _epoch(rec.get("since"))
    out["roots"] = {str(m["item"]) for m in moves if m.get("item")}
    out["walk_roots"] = {str(m["item"]) for m in moves if m.get("item") and m.get("from") == "his_walk"}
    for p in glob.glob(os.path.join(vdir, "walk_brief", "walk_*_result.md")):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                out["walk_named"] |= set(ID_RX.findall(f.read()))
        except OSError as e:
            raise Unreadable("%s: %s" % (p, e))
    for p in glob.glob(os.path.join(vdir, "next_version", "*.md")):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                out["next_named"] |= set(ID_RX.findall(f.read()))
        except OSError as e:
            raise Unreadable("%s: %s" % (p, e))
    tt = _json(os.path.join(vdir, "test_table.json"))
    lb = _json(os.path.join(vdir, "locked_bars.json"))
    out["red"] = red_deciders(vdir, tt, set(lb.get("ids") or []) if isinstance(lb, dict) else set())
    out["checks"] = {str(t) for t, x in ((tt or {}).get("tests") or {}).items()
                     if isinstance(x, dict) and str(x.get("kind", "")).startswith("live")}
    out["fast_adds"] = (fast_adds_fn or (lambda: fast_adds(root)))().get(mod, set())
    word = re.sub(r"[^A-Z0-9]", "", mod.upper())
    out["id_rx"] = re.compile(r"(?:^|_)(?:DRIVE_%s_IN_GAME|STEWARD_%s|ROUTE_%s|CONFIRM_%s)(?:_|$)" % ((word,) * 4))
    out["driver_rx"] = re.compile(r"(?:^|_)DRIVE_%s_IN_GAME(?:_|$)" % word)
    out["walk_rx"] = re.compile(r"(?:^|_)ROUTE_%s_WALK(?:_|$)" % word)
    return out


def visit_started(st, items, events_by_id):
    """True when the owed visit has started: a ledger item of the mod's visit driver (DRIVE_<MOD>_IN_GAME...) was filed
    at or after the move that opened the visit. Read once per mod reading and ledger (st["_started"])."""
    cached = st.get("_started")
    if isinstance(cached, tuple) and len(cached) == 3 and cached[0] is events_by_id and cached[1] is items:
        return cached[2]
    t0, rx, got = st.get("owed_since"), st.get("driver_rx"), False
    if rx is not None and isinstance(t0, (int, float)) and isinstance(events_by_id, dict):
        for iid in items:
            if not rx.search(str(iid)):
                continue
            ts = [_epoch(e.get("ts")) for e in events_by_id.get(iid) or [] if e.get("event") in ("file", "spawn")]
            if any(t is not None and t >= t0 for t in ts):
                got = True
                break
    st["_started"] = (events_by_id, items, got)
    return got


def reads_visit(st, text):
    """-> the visit number when the text says its work starts when the owed visit ends ("When <Mod> in-game visit N
    ends", "after visit N ends"), else None."""
    n = st.get("visit")
    if not st.get("owed") or not n:
        return None
    if re.search(r"\b(?:when|after|once)\b[^.:;]{0,60}?\bvisit %d\b[^.:;]{0,20}?\b(?:ends|has ended|is over|closes)\b"
                 % int(n), text, re.I):
        return n
    return None


def cannot_start(it, now=None, switch=None, owner=True):
    """-> why no run can start on the ledger item `it` now, or None. A ticket that cannot start never holds the owed
    visit, and no layer launches a fixer on it: an owed item (kind owed, the act of the seat it names), a dated wait
    still ahead, a `./pipe off item:<ID>` switch (switch: {id: why}), and, with owner, a ticket routed to him (needs
    owner). The tick's road-back fixer reads it with owner False: an owner item still gets its one fixer (the judge's
    look before his pick, selftest_visit_wait_cited_items)."""
    if it is None:
        return None
    now = time.time() if now is None else now
    iid = _g(it, "id")
    if _g(it, "kind") == "owed":
        return "an owed act of seat %s: no run starts on it" % (_g(it, "owner") or "unknown")
    import list_shape as LS
    own = LS.filer_owns(it)     # the direct line and the window claim (boundary 2026-12-05-direct-line)
    if own:
        return own
    if _g(it, "direct"):
        return "an open direct line: the list lane starts it once, on the short path; no visit or fixer starts on it"
    w = _epoch(_g(it, "wait_until"))
    if w is not None and w > now:
        return "in a dated wait until %s (%s)" % (_pac(w), _g(it, "wait_reason") or "no reason written")
    if switch and iid in switch:
        return "switched off by pipe: %s" % switch[iid]
    if owner and _g(it, "needs") == "owner":
        return "routed to him (needs owner): no run does his act"
    return None


def add_switches(st, switches_fn=None):
    """st with st["switches"], the live `pipe off item:` switches, for the real callers (show, the lane's Waits, the
    bundle restart). A store that cannot be read gives none, said in st["switches_unread"]: every launch still reads the
    store itself and refuses on it."""
    if isinstance(st, dict) and st.get("window") and "switches" not in st:
        try:
            st["switches"] = (switches_fn or item_switches)()
        except Unreadable as e:
            st["switches"], st["switches_unread"] = {}, str(e)
    return st


def item_switches():
    """-> {id: why} for every live `./pipe off item:<ID>` switch (control.py's store). Raises Unreadable when the store
    cannot be read."""
    import control as C
    try:
        rows = C.switches()
    except C.Unreadable as e:
        raise Unreadable("the control store: %s" % e)
    out = {}
    for r in rows:
        sc = str(r.get("scope") or "")
        if sc.startswith("item:") and r.get("layer") in ("control", "owner"):
            out[sc[5:]] = "act %s at %s: %s" % (r.get("act"), r.get("at_pacific"), _one(r.get("why")))
    return out


def _one(s, n=160):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 3] + "..."


def _chain(iid, items):
    """-> [iid, its cause, the cause's cause, ...]: each id once (a loop ends the walk)."""
    seen, out, cur = set(), [], iid
    while cur and cur not in seen:
        seen.add(cur)
        out.append(cur)
        cur = _g(items.get(cur), "caused_by")
    return out


def side(iid, st, items, events_by_id, prose_of, road_back=(), now=None):
    """-> {"side": "on" | "off" | "unread", "why"} for one ticket of the mod, by the page's rules in its order."""
    evs = events_by_id.get(iid) if isinstance(events_by_id, dict) else None
    if evs is None and events_by_id is None:
        return {"side": "unread", "why": "its ledger events could not be read"}
    evs = evs or []
    for e in reversed(evs):
        if e.get("event") == "note" and str(e.get("text") or "").startswith(ON_PATH_MARK):
            return {"side": "on", "why": "the Conductor put it on the path: %s" % str(e["text"])[len(ON_PATH_MARK):].strip()}
    if iid in st.get("next_named", ()):
        return {"side": "off", "why": "the next-version list of %s names it (version/next_version/)" % st["mod"]}
    no = cannot_start(items.get(iid), now, st.get("switches"))
    if no:
        return {"side": "wait", "why": "%s; it holds no visit" % no}
    title = _g(items.get(iid), "title")
    title = title if isinstance(title, str) else ""      # an item with no title says nothing of a visit
    rv = reads_visit(st, title)
    if rv:
        return {"side": "wait", "why": "it reads the result of in-game visit %s: it starts after that visit ends, and "
                                       "holds no visit" % rv}
    if iid in set(road_back or ()):
        return {"side": "on", "why": "the stage record's road back holds it open"}
    if iid in st["fast_adds"]:
        return {"side": "on", "why": "it is a fast add of %s" % st["mod"]}
    walk = None
    for a in _chain(iid, items):
        wr = st.get("walk_rx")
        if a in st.get("walk_roots", ()) or (wr is not None and wr.search(a)):
            walk = walk or (a, "a walk's move of the stage record names %s" % a)
        elif a in st["roots"] or (st["id_rx"] and st["id_rx"].search(a)):
            how = "a move of the stage record names %s" % a if a in st["roots"] else "%s is a visit or steward run" % a
            return {"side": "on", "why": "filed by a visit or a steward (%s)" % (
                how if a == iid else "its cause chain reaches %s: %s" % (a, how))}
        elif a in st["walk_named"]:
            walk = walk or (a, "a walk result names %s" % a)
    since = st["last_walk_end"] if st["last_walk_end"] is not None else st["lock_at"]
    for e in evs:
        if e.get("ownerSaid") or e.get("byCard"):
            t = _epoch(e.get("ts"))
            if since is None or (t is not None and t > since):
                return {"side": "on", "why": "it carries his %s of %s, after his last walk" % (
                    "words" if e.get("ownerSaid") else "card", e.get("ts"))}
    prose = prose_of(iid)
    if prose is None:
        return {"side": "unread", "why": "its prose could not be read"}
    text = " ".join(str(x or "") for x in (_g(items.get(iid), "title"), prose))
    for t, why in sorted(st["red"].items()):
        if re.search(r"(?<![\w])%s(?![\w])" % re.escape(t), text):
            return {"side": "on", "why": "it names %s, a check that decides a locked bar and is not PASS (%s)" % (t, why)}
    if walk:
        a, how = walk
        src = how if a == iid else "its cause chain reaches %s: %s" % (a, how)
        for t in sorted(st.get("checks") or ()):
            if re.search(r"(?<![\w])%s(?![\w])" % re.escape(t), text):
                return {"side": "on", "why": "from his walk (%s), and it names %s, a check of the visit: the visit must "
                                             "see its result" % (src, t)}
        if st.get("owed") and not visit_started(st, items, events_by_id):
            return {"side": "wait", "why": "from his walk: before his walk, after the visit starts (%s); no check of "
                                           "in-game visit %s reads what it changes, so it holds no visit" % (
                                               src, st.get("visit"))}
        return {"side": "on", "why": "from his walk: before his walk (%s); %s" % (
            src, "the visit has started" if st.get("owed") else "%s stands at %s" % (st["mod"], st["stage"]))}
    return {"side": "off", "why": "it decides no bar of %s %s" % (st["mod"], st["version"])}


def wait_words(st):
    """The plain words of the waiting state (line 4)."""
    v = ("in-game visit %s owed since %s" % (st["visit"], _pac(st["owed_since"])) if st.get("owed") else
         "%s stands at %s" % (st["mod"], st["stage"]))
    return "waits for the walk of %s %s: it decides no bar of the locked version (%s)" % (st["mod"], st["version"], v)


def _pac(t):
    if not isinstance(t, (int, float)):
        return "an unknown time"
    try:
        import zoneinfo
        import datetime as dt
        return dt.datetime.fromtimestamp(t, zoneinfo.ZoneInfo("America/Los_Angeles")).strftime(
            "%Y-%m-%d %-I:%M %p %Z")
    except Exception:       # noqa: BLE001
        return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(t))


def gate(ids, st, items, events_by_id, prose_of, road_back=(), now=None):
    """-> {"hold": bool, "held": {id: why}, "sides": {id: side}, "on": [], "off": [], "unread": [], "wait": []} over
    the open tickets `ids` of one mod. In the window with no on-path ticket among `ids`, every off-path and unread
    ticket is held (line 1); with one, they ride along (line 2); outside the window nothing is held (line 3). A ticket
    that waits (side wait: it cannot start, it reads the visit's result, or it is a walk ticket before the visit starts)
    is held in the window with its own reason, opens no path, and holds no visit."""
    ids = [i for i in ids if _g(items.get(i), "state") not in CLOSED]
    sides = {i: side(i, st, items, events_by_id, prose_of, road_back, now) for i in ids} if st.get("window") else {}
    on = [i for i in ids if (sides.get(i) or {}).get("side") == "on"]
    off = [i for i in ids if (sides.get(i) or {}).get("side") == "off"]
    unread = [i for i in ids if (sides.get(i) or {}).get("side") == "unread"]
    wait = [i for i in ids if (sides.get(i) or {}).get("side") == "wait"]
    hold = bool(st.get("window")) and not on
    held = {i: sides[i]["why"] for i in wait}
    if hold:
        for i in off:
            held[i] = "%s; on the path: `%s`" % (wait_words(st), ON_PATH_CMD % i)
        for i in unread:
            held[i] = "could not look whether it is on the path (%s), so it waits and holds no visit; %s; on the path: " \
                      "`%s`" % (sides[i]["why"], wait_words(st), ON_PATH_CMD % i)
    return {"hold": hold, "held": held, "sides": sides, "on": on, "off": off, "unread": unread, "wait": wait}


class Waits(object):
    """The lane's reader: why an open ticket of a mod waits for the walk, or None. The mod's window and the ledger are
    read once per tick. An off-path ticket in the window waits, whether or not an on-path one is open: the lane never
    starts it for itself, and in a run on an on-path fix it rides along (line 4)."""

    def __init__(self, items, root=REPO, ledger_fn=None, prose_of=None, road_back_fn=None):
        self.items, self.root = items, root
        self._ledger, self._prose, self._rb = ledger_fn or ledger, prose_of, road_back_fn or road_back
        self._st, self._by, self._rbs = {}, False, {}
        self._shared = {}

    def _once(self, key, read):
        """Share global values (or their unread cause) only for this tick's Waits instance."""
        if key not in self._shared:
            try:
                self._shared[key] = read()
            except Unreadable as e:
                self._shared[key] = e
        value = self._shared[key]
        if isinstance(value, Unreadable):
            raise value
        return value

    def of(self, mod, iid):
        if mod not in self._st:
            try:
                self._st[mod] = add_switches(
                    mod_state(self.root, mod, fast_adds_fn=lambda: self._once("fast_adds", lambda: fast_adds(self.root))),
                    switches_fn=lambda: self._once("switches", item_switches))
            except Unreadable as e:
                self._st[mod] = {"unread": str(e)}
        st = self._st[mod]
        if st.get("unread"):
            return "could not look whether it is on the path of %s's owed visit (%s), so it waits and holds no " \
                   "visit; on the path: `%s`" % (mod, st["unread"], ON_PATH_CMD % iid)
        if not st["window"]:
            return None
        if self._by is False:
            try:
                self._by = self._ledger()[1]
            except Exception:       # noqa: BLE001  each ticket then reads unread, said on its row
                self._by = None
        if self._prose is None:
            self._prose = prose_reader()
        if mod not in self._rbs:
            self._rbs[mod] = self._rb(mod)
        g = gate([iid], st, self.items, self._by, self._prose, self._rbs[mod])
        sd = g["sides"].get(iid) or {}
        if sd.get("side") == "off":
            return "%s; it may ride along in a run on an on-path fix; on the path: `%s`" % (wait_words(st), ON_PATH_CMD % iid)
        if sd.get("side") == "unread":
            return "could not look whether it is on the path (%s), so it waits and holds no visit; %s; on the path: " \
                   "`%s`" % (sd["why"], wait_words(st), ON_PATH_CMD % iid)
        if sd.get("side") == "wait":
            return "%s (%s %s, the visit goes first)" % (sd["why"], st["mod"], st["version"])
        return None


# ---- the ledger readers (the callers' fakes replace these) ----------------------------------------------------------

def events_by_id(evs):
    """-> {id: [its events, in order]} of these ledger events."""
    by = {}
    for e in evs:
        if e.get("id"):
            by.setdefault(e["id"], []).append(e)
    return by


def ledger():
    """-> (items, events_by_id) from the real ledger."""
    import model as LM
    evs = LM.read()
    return LM.replay(evs).items, events_by_id(evs)


def prose_reader():
    import mod_work as MW

    def read(iid):
        p, cause = MW.prose_of(iid)
        return None if cause else p
    return read


def mod_tickets(mod, items):
    """-> the open ticket ids whose home is `mod` (mod_work.reading)."""
    import mod_work as MW
    ms = MW.mods()
    out = []
    for i, it in sorted(items.items()):
        if _g(it, "state") in CLOSED:
            continue
        r = MW.reading(it, ms)
        if isinstance(r, dict) and r.get("mod") == mod:
            out.append(i)
    return out


def road_back(mod):
    """-> the ids the stage record's road back holds open. Raises when the hold cannot be read: each caller says
    could-not-look (work_bundle.visit_reading raises the restart; the lane's row says it), never an empty road back."""
    import work_bundle as WB
    return set(WB.road_back_ids(mod))


# ---- the command line -----------------------------------------------------------------------------------------------

def cmd_show(o):
    st = add_switches(mod_state(REPO, o.mod))
    items, by = ledger()
    ids = mod_tickets(o.mod, items)
    g = gate(ids, st, items, by, prose_reader(), road_back(o.mod) if st["window"] else ())
    print("%s: window %s (%s), stage %s, visit %s, owed %s since %s" % (
        o.mod, st["window"], st["why"] or "in the window", st["stage"], st["visit"], st["owed"], _pac(st["owed_since"])))
    print("hold: %s; on the path %d, waits %d, off %d, cannot class %d" % (
        g["hold"], len(g["on"]), len(g["wait"]), len(g["off"]), len(g["unread"])))
    for i in ids:
        s = g["sides"].get(i) or {"side": "-", "why": st["why"]}
        print("  %-6s %-64s %s" % (s["side"], i, s["why"]))
    return 0


def cmd_on_path(o):
    text = "%s %s" % (ON_PATH_MARK, o.why)
    argv = [sys.executable, os.path.join(HERE, "cli.py"), "note", o.id, "--text", text, "--seat", o.seat,
            "--why", o.why] + (["--per-ruling", o.per_ruling] if o.per_ruling else []) + ["--publish"]
    if o.dry_run:
        print(" ".join(argv))
        return 0
    import time_budget as TB
    return subprocess.run(argv, stdin=subprocess.DEVNULL, timeout=TB.LAUNCH_S).returncode   # hang guard (class launch)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("mod")
    p = sub.add_parser("on-path", help="put one ticket on the path (the Conductor's act)")
    p.add_argument("id")
    p.add_argument("--why", required=True)
    p.add_argument("--seat", default=os.environ.get("RM_SEAT") or "BENCH")
    p.add_argument("--per-ruling", default="RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS")
    p.add_argument("--dry-run", action="store_true")
    r = sub.add_parser("replay", help="read-only: when the owed visit would have started under the rule")
    r.add_argument("mod")
    r.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    if o.cmd == "show":
        return cmd_show(o)
    if o.cmd == "on-path":
        return cmd_on_path(o)
    return cmd_replay(o)


# ---- the replay (read-only) -----------------------------------------------------------------------------------------

def _ended_at(ev, since, system):
    """-> the unix time a bundle member got an outcome (close, drop, supersede, refusal, dated wait, re-home), or None."""
    import work_bundle as WB
    t = _epoch(ev.get("ts"))
    if t is None or t < since:
        return None
    e = ev.get("event")
    if e in ("close", "drop", "supersede") or (e == "note" and WB.is_refusal(ev.get("text"))) or e == "wait":
        return t
    if e == "home" and ev.get("home") and ev.get("home") != system:
        return t
    if e == "shape" and any(isinstance(p, dict) and p.get("route") and not p.get("effect") for p in ev.get("parts") or []):
        return t        # a routed split is an outcome (work_bundle.outcomes)
    return None


class _OpenAt(object):
    """An item as it stood at a past restart: open, with today's title and cause (the replay's gate drops no member
    that closed after the restart)."""

    def __init__(self, it):
        self._it = it
        self.state = "proposed"

    def __getattr__(self, k):
        return _g(self._it, k)


def _before(e, t):
    x = _epoch(e.get("ts"))
    return x is not None and x <= t


def replay(mod, bundle_id=None, settle_s=None, records=None, ledger_fn=None, root=REPO, bundle=None):
    """Read-only: when would the owed visit have started under the rule? -> {"opened", "cut", "visit_at", "steps",
    "held_by"}. The visit is owed from the move that opened it. Under the rule a mod bundle is not restarted once none
    of its open members is on the path; the visit starts `settle_s` after the last end of the runs that still change
    the mod (runs placed on it, fast adds and runs whose clone changed it; read from their records). The ticket sides
    are read with today's files (a walk result or fast add written later can move a ticket on the path)."""
    import detached_helper as DH
    import work_bundle as WB
    if settle_s is None:
        import maturation_dispatch as MD
        settle_s = float(MD.load_cfg()["settle_s"])     # the tick's own settle (maturation_dispatch.json)
    st = mod_state(root, mod)
    if st["stage"] != "in_game":
        return {"error": "%s stands at %s, not in_game" % (mod, st["stage"])}
    t0 = st["owed_since"]
    items, by = (ledger_fn or ledger)()
    recs = DH.all_records() if records is None else records
    if bundle is None:
        if bundle_id:
            bundle = WB.store_read(bundle_id)
        else:
            bs = [b for b in WB.all_bundles().values() if isinstance(b, dict) and b.get("system") == "mod:%s" % mod
                  and isinstance(b.get("at"), (int, float)) and b["at"] >= t0 - 86400]
            bundle = max(bs, key=lambda b: b["at"]) if bs else None
    steps, cut = [], None
    rb = road_back(mod)
    if bundle:
        units = sorted(bundle.get("units") or [], key=lambda u: u.get("at") or 0)
        done = {}
        for m in bundle["members"]:
            ts = [x for x in (_ended_at(e, bundle.get("at") or 0, bundle["system"]) for e in by.get(m, [])) if x]
            done[m] = min(ts) if ts else None
        driver_rx = st.get("driver_rx")
        relevant = set(bundle["members"]) | {i for i in by if driver_rx and driver_rx.search(str(i))}
        timed = {i: [(e, _epoch(e.get("ts"))) for e in by.get(i) or []] for i in relevant if i in by}
        read_prose, prose_cache = None, {}

        def cached_prose(iid):
            nonlocal read_prose
            if iid not in prose_cache:
                if read_prose is None:
                    read_prose = prose_reader()
                prose_cache[iid] = read_prose(iid)
            return prose_cache[iid]

        holder = str(bundle.get("launched_by") or "").startswith("maturation_dispatch holder")
        for u in units:
            if u.get("kind") != "restart" and not (u.get("kind") == "launch" and holder):
                continue
            t = u.get("at") or 0
            opened = [m for m in bundle["members"] if done[m] is None or done[m] > t]
            then = {i: [e for e, ts in evs if ts is not None and ts <= t] for i, evs in timed.items()}  # no word written later
            then_items = dict(items, **{m: _OpenAt(items.get(m)) for m in opened})   # open then, whatever its state now
            g = gate(opened, st, then_items, then, cached_prose, rb, now=t)
            step = {"at": t, "unit": u.get("unit"), "open": len(opened), "on": g["on"], "hold": g["hold"],
                    "kind": u.get("kind")}
            if u.get("kind") == "launch":
                # the tick's holder launch on its lead: the repaired rule makes no fixer start on a lead that waits
                lead = bundle.get("lead") or (opened[0] if opened else None)
                ls = (g["sides"].get(lead) or {}) if lead else {}
                step.update(lead=lead, lead_side=ls.get("side"), lead_why=ls.get("why"))
                if ls.get("side") != "on" and not g["on"]:
                    step["hold"] = True
                elif ls.get("side") != "on":
                    step["hold"] = False    # the holder would lead with an on-path member instead
            else:
                step["kind"] = "restart"
            steps.append(step)
            g = dict(g, hold=step["hold"])
            if g["hold"] and cut is None:
                cut = {"at": t, "unit": u.get("unit"), "open": opened}
    cut_at = cut["at"] if cut else None
    bunits = {u.get("unit") for u in bundle.get("units") or []} if bundle else set()
    first = (bundle.get("units") or [{}])[0] if bundle else {}
    live = []
    for r in recs:
        env = r.get("env") or {}
        unit, at, end = r.get("unit"), r.get("at"), r.get("ended")
        if not isinstance(at, (int, float)):
            continue
        placed = env.get("RM_CONTROL_MOD") == mod
        writer = str(r.get("item") or "") in st["fast_adds"] or str(r.get("item") or "") in WRITER_ITEMS.get(mod, ())
        if not (placed or writer) or str(env.get("RM_READ_ONLY") or "") not in ("", "0"):
            continue
        if bundle and unit == first.get("unit") and isinstance(bundle.get("at"), (int, float)):
            at = bundle["at"]       # the tick chose the holder at the bundle's record time, before its unit started
        if unit in bunits and cut_at is not None and at >= cut_at:
            continue        # the rule does not start this restart
        if (end if isinstance(end, (int, float)) else 9e18) < t0:
            continue
        if "DRIVE_" in str(r.get("item") or "") and at >= t0:
            continue        # the visit's own driver
        live.append({"unit": unit, "item": r.get("item"), "at": at, "end": end if isinstance(end, (int, float)) else None})
    t = t0
    held_by = []
    for _ in range(len(live) + 1):
        on = [x for x in live if x["at"] <= t + settle_s and (x["end"] is None or x["end"] > t - settle_s)]
        if not on:
            break
        if any(x["end"] is None for x in on):
            t, held_by = None, [x for x in on if x["end"] is None]
            break
        t = max(x["end"] for x in on) + settle_s
        held_by = on
    return {"opened": t0, "cut": cut, "visit_at": t, "steps": steps, "held_by": held_by,
            "bundle": bundle.get("id") if bundle else None}


# the runs on owner orders of 2026-11-28 that landed the mod's code with no mod in their launch record (measured from
# their commits; a later run is read by the tick's clone probe, maturation_dispatch.visit_writers)
WRITER_ITEMS = {"FlowWorks": ("RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH",
                              "RIMMANDRAKE_CONNECT_HOSES_AT_TANK_PORT_FIRST_THEN_BEHIND")}


def cmd_replay(o):
    r = replay(o.mod)
    if o.json:
        print(json.dumps(r, indent=1, default=lambda x: sorted(x) if isinstance(x, set) else str(x)))
        return 0
    if r.get("error"):
        print("COULD NOT REPLAY: %s" % r["error"])
        return 2
    print("visit owed since %s; bundle %s" % (_pac(r["opened"]), r["bundle"]))
    for x in r["steps"]:
        if x.get("kind") == "launch":
            print("  holder launch %s at %s on %s (%s: %s): %d open, on the path %s -> %s" % (
                x["unit"], _pac(x["at"]), x.get("lead"), x.get("lead_side"), x.get("lead_why"), x["open"],
                ", ".join(x["on"]) or "none", "a fixer start that the repaired rule would not make (the visit goes "
                "first)" if x["hold"] else "launches"))
            continue
        print("  restart %s at %s: %d open, on the path %s -> %s" % (
            x["unit"], _pac(x["at"]), x["open"], ", ".join(x["on"]) or "none", "NOT STARTED (the visit goes first)"
            if x["hold"] else "restarts"))
    print("the rule cuts the bundle at: %s" % (_pac(r["cut"]["at"]) if r["cut"] else "never"))
    print("the visit would start at: %s" % (_pac(r["visit_at"]) if r["visit_at"] else
                                           "not yet: still live %s" % ", ".join(x["unit"] for x in r["held_by"])))
    for x in r["held_by"]:
        print("  after %s (%s), %s to %s" % (x["unit"], x["item"], _pac(x["at"]), _pac(x["end"]) if x["end"] else "live"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
