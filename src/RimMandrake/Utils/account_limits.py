#!/usr/bin/env python3
"""account_limits.py: each limit in force now on what we may spend of each account, from the live stores. No model call.

    ./acct limits            one line for each account and limit; `no limit` for an account with none
    ./acct limits --json     the same for a program (the Ops screen reads it)

The user, 2026-12-30: "They are vital when they're needed, but they tend to outlive their usefulness and need retirement."
So each limit says what it is, who set it, when, and when it ends, and OLD when it stands longer than OLD_DAYS or has no end.

A leave line whose step says what its share is kept for (`why` begins `for <word>`) carries that word as `for`.
Sources, each read at the call: the account plan (its leave lines, holds and pins), history.jsonl beside it (who set a line, and
when), and the switches of the control store (`./pipe off all ...`, with or without --provider). A source that cannot be read is
named under `could_not_look`, for the accounts it speaks of; it is never "no limit".
What is no limit: a Claude line at the plan's floor (numbers.floor_pct: at 0% every window and run on the account errors), and a
meter account's line at 0.
Exit: 0 read whole; 2 a source could not be read.
"""
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import account_plan as AP  # noqa: E402

OLD_DAYS = 7
PROVIDER_ACCOUNTS = {"codex": ["codex"], "gemini": ["agy"], "agy": ["agy"]}      # any other name is a Claude one (accounts_of)
LINE_FIELDS = ("use", "leave", "schedule", "when", "until")


def accounts_of(plan, provider):
    """The accounts that a switch on `provider` holds; no provider: every account."""
    if not provider:
        return list(plan["accounts"])
    return PROVIDER_ACCOUNTS.get(str(provider).lower()) or AP.claude_accounts(plan)


def _def(plan, name):
    s = next((s for s in (plan or {}).get("steps", []) if s["name"] == name), None)
    return None if s is None else [float(s[k]) if AP.is_num(s.get(k)) else s.get(k) for k in LINE_FIELDS]


def set_by(hist, step):
    """-> (who, when set) of a step's line as it stands: the last change that gave it this line. An undo or a restore brings an
    older word back and sets nothing itself. (None, None): the history does not say."""
    now = _def({"steps": [step]}, step["name"])
    for h in reversed(hist):
        if h.get("undoes") or str(h.get("cmd", "")).startswith("restore"):
            continue
        if _def(h.get("after"), step["name"]) == now and _def(h.get("before"), step["name"]) != now:
            return ("Lukas" if h.get("owner_said") or h.get("by_card") else "agent"), AP.stamp(h["at"])
    return None, None


def number_set_by(hist, path):
    """-> (who, when set) of one number of the plan, as set_by()."""
    now = None
    for h in reversed(hist):
        if h.get("after"):
            now = AP.dig(h["after"]["numbers"], path)
            break
    for h in reversed(hist):
        if h.get("undoes") or str(h.get("cmd", "")).startswith("restore"):
            continue
        if AP.dig((h.get("after") or {}).get("numbers") or {}, path) == now and AP.dig((h.get("before") or {}).get("numbers") or {}, path) != now:
            return ("Lukas" if h.get("owner_said") or h.get("by_card") else "agent"), AP.stamp(h["at"])
    return None, None


def added_by(hist, kind, key, entry):
    """-> who added this hold or pin (`kind` of the plan, told apart by the `key` fields): the last change that put it
    there. An undo or a restore brings it back and adds nothing itself. None: the history does not say."""
    def has(p):
        return any(all(x.get(k) == entry.get(k) for k in key) for x in (p or {}).get(kind) or [])
    for h in reversed(hist):
        if h.get("undoes") or str(h.get("cmd", "")).startswith("restore"):
            continue
        if has(h.get("after")) and not has(h.get("before")):
            return "Lukas" if h.get("owner_said") or h.get("by_card") else "agent"
    return None


def limit(what, who, at, ends, source, now, kept_for=None):
    out = {"what": what, "who": who or "unknown", "set_at": at, "ends": ends, "source": source,
           "old": ends is None or (at is not None and now - at > OLD_DAYS * 86400)}
    if kept_for:
        out["for"] = kept_for
    return out


def kept_for(step):
    """-> the one word that says what a step's leave line keeps its share for, or None. The word is the plan's: a step whose
    `why` begins `for <word>` (./acct step set agy why="for audio: ...") says it; the Ops screen prints it beside RES."""
    m = re.match(r"\s*for\s+([A-Za-z][A-Za-z0-9_-]*)", str(step.get("why") or ""), re.I)
    return m.group(1).lower() if m else None


def _changes(plan, a, env, now):
    """The first moment after now when a step gives account a a line again, looked for to one week past its next reset (a
    window may open only there); None. Past a reset, the next one is a week later."""
    rs = env.first_reset_after(a, now)
    stop = (now if rs is None else rs) + AP.WEEK
    t = now + AP.LOAN_SCAN_S
    while t < stop:
        if AP.rule_of(plan, a, AP.Env(t, env.left, lambda x, t=t: env.first_reset_after(x, t))) is not None:
            return t
        t += AP.LOAN_SCAN_S
    return None


def line_limit(plan, a, env, hist):
    """-> the limit that the plan's leave line puts on account a now, or None."""
    now, kind = env.now, plan["accounts"][a]["kind"]
    rl = AP.rule_of(plan, a, env)
    if rl is None:
        steps = [s for s in plan["steps"] if s["use"] == a]
        if not steps:
            return None if kind == "meter" else limit("closed: no step of the plan uses it", None, None, None, "./acct plan", now)
        opens = _changes(plan, a, env, now)
        who, at = set_by(hist, steps[-1])
        return limit("closed to us now", who, at, opens, "./acct plan, step %s" % steps[-1]["name"], now)
    if rl["line"] <= (plan["numbers"]["floor_pct"] if kind == "claude" else 0):
        return None
    s = plan["steps"][AP.find_step(plan, rl["step"])]
    who, at = set_by(hist, s)
    ends = [AP.stamp(s.get("ends"))]
    if s.get("ends_at_reset_of") and AP.stamp(s.get("from")) is not None:
        ends.append(env.first_reset_after(s["ends_at_reset_of"], AP.stamp(s["from"])))
    ends = [e for e in ends if e is not None]
    what = "keep %s%%" % AP.g(round(rl["line"]))
    info = rl.get("schedule")
    if info:
        ahead = [(p["pct"], x["at"]) for p, x in zip(AP.schedule_points(s["schedule"])[0], info["points"]) if x["at"] > now]
        low = min(ahead, default=None)
        if low and low[0] < rl["line"]:
            what += ", down to %s%% by %s" % (AP.g(low[0]), AP.datetime.fromtimestamp(low[1], AP.TZ).strftime("%a %-I %p"))
    return limit(what, who, at, min(ends) if ends else None, "./acct plan, step %s" % s["name"], now, kept_for(s))


def stops(plan, now):
    """-> [(accounts, limit)] of the switches of the control store that hold every start, or every start of one provider."""
    C, _S, _SNAP = AP._rimflow_mods()
    conn = C.read()
    try:
        rows = [dict(r) for r in C.blocking(conn, ["all"], now)]
    finally:
        conn.close()
    out = []
    for r in rows:
        ex = C._extra(r)
        only = ex.get("except_kind") or []
        t = ex.get("temporary_stop") or {}
        at = t.get("started_at")
        if at is None:
            m = re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [AP]M", str(r.get("at_pacific") or ""))
            at = time.mktime(time.strptime(m.group(0), "%Y-%m-%d %I:%M:%S %p")) if m else None
        who = "Lukas" if r["layer"] == "owner" or C._said(r) or t.get("stated_by") == "user" else "agent"
        out.append((accounts_of(plan, ex.get("provider")), limit(
            "%s only" % "/".join(only) if only else "stopped", who, at, r["until"], "./pipe show, act %s" % r["act"], now)))
    return out


def gather(plan, f, hist=None, read_stops=stops):
    """-> {"at", "accounts": {account: [limit]}, "could_not_look": {account: [cause]}}."""
    now, env = f["now"], AP.frame_env(f)
    hist = AP.history() if hist is None else hist
    out = {a: [] for a in plan["accounts"] if a != "jpl-genai"}
    blind = {a: [] for a in out}
    for a in out:
        try:
            got = line_limit(plan, a, env, hist)
            if got:
                out[a].append(got)
        except Exception as e:  # noqa: BLE001  a limit that could not be read is said, never "no limit"
            blind[a].append("the leave line: %s: %s" % (type(e).__name__, e))
    N = plan["numbers"]
    if N["account_end"]["emergency_pct"] > N["floor_pct"]:      # every Claude process is paused there and the switch goes
        who, at = number_set_by(hist, "account_end.emergency_pct")
        for a in AP.claude_accounts(plan):
            rl = AP.rule_of(plan, a, env)
            if rl is not None and not AP.AE.has_emergency(rl["line"], N["account_end"]):
                continue
            out[a].append(limit("runs stop at %s%%" % AP.g(N["account_end"]["emergency_pct"]), who, at, None,
                                "./acct plan, numbers.account_end.emergency_pct", now))
    for h in AP.active(plan["holds"], now):
        for a in AP.claude_accounts(plan):
            out[a].append(limit("no switch by itself", added_by(hist, "holds", ("id", "at"), h), AP.stamp(h.get("at")),
                                AP.stamp(h["ends"]), "./acct plan, hold %s" % h["id"], now))
    for p in AP.active(plan["pins"], now):
        out[p["account"]].append(limit("pinned: we stay on it", added_by(hist, "pins", ("account", "at"), p),
                                       AP.stamp(p.get("at")), AP.stamp(p["ends"]), "./acct plan, pin", now))
    try:
        for accounts, got in read_stops(plan, now):
            for a in accounts:
                if a in out:
                    out[a].append(got)
    except Exception as e:  # noqa: BLE001
        for a in blind:
            blind[a].append("the stops of the control store: %s: %s" % (type(e).__name__, e))
    return {"at": now, "accounts": out, "could_not_look": {a: b for a, b in blind.items() if b}}


def text(got):
    out = []
    for a, rows in got["accounts"].items():
        for r in rows:
            out.append("%-7s %s; set by %s%s; %s%s  (%s)" % (
                a, r["what"], r["who"], " " + AP.pacific(r["set_at"]) if r["set_at"] else "",
                "ends " + AP.pacific(r["ends"]) if r["ends"] else "no end", "; OLD" if r["old"] else "", r["source"]))
        for why in got["could_not_look"].get(a, []):
            out.append("%-7s COULD NOT LOOK: %s" % (a, why))
        if not rows and a not in got["could_not_look"]:
            out.append("%-7s no limit" % a)
    return "\n".join(out)


def main(plan, f, as_json=False):
    got = gather(plan, f)
    print(json.dumps(got) if as_json else text(got))
    return AP.COULD_NOT_LOOK if got["could_not_look"] else AP.OK
