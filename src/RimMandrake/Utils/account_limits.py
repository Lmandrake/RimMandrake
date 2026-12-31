#!/usr/bin/env python3
"""account_limits.py: each limit in force now on what we may spend of each account, from the live stores. No model call.

    ./acct limits            one line for each account and limit; `no limit` for an account with none
    ./acct limits --json     the same for a program (the Ops screen reads it)
    ./acct limits --check    asks the gate itself (`./acct can-use`) for every kind of work on every account, and names each refusal
                             that this reading does not show; exit 1 when there is one

The user, 2026-12-30: "They are vital when they're needed, but they tend to outlive their usefulness and need retirement."
So each limit says what it is, who set it, when, and when it ends, and OLD when it stands longer than OLD_DAYS or has no end.

A limit that refuses work now names the kinds that it refuses (`refuses`, of control.JOB_KINDS) and the short words of its sign
(`sign`: ART ONLY, NO NEW WORK; the words are in sign_words.py), and both come from the gate's own answer (account_plan.meter_answer,
can_use), asked for each kind. A refusal that none of the limits here explains is a limit of its own with the gate's words
(refused_unnamed), so a new kind of rule shows by itself. A leave line whose step keeps its share for some kinds of work (`reserve_for`) carries them as `for`.
`live`: which account each machine starts new runs on. `machines` and `holds`: rimflow/machine_limits.py.

Sources, each read at the call: the account plan (its leave lines, holds and pins), history.jsonl beside it (who set a line, and
when), the switches of the control store (`./pipe off all ...`, with or without --provider), and the last notice of each other
machine. A source that cannot be read is named under `could_not_look`, for the accounts it speaks of; it is never "no limit".
What is no limit: a meter account's line at 0.
Exit: 0 read whole; 2 a source could not be read; 1 (--check) the gate refuses work and no limit here says so.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import account_plan as AP  # noqa: E402
import sign_words as W  # noqa: E402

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


def limit(what, who, at, ends, source, now, kept_for=None, sign=None, refuses=()):
    out = {"what": what, "who": who or "unknown", "set_at": at, "ends": ends, "source": source,
           "old": ends is None or (at is not None and now - at > OLD_DAYS * 86400)}
    if kept_for:
        out["for"] = list(kept_for)
    if sign:
        out["sign"] = sign
    if refuses:
        out["refuses"] = list(refuses)
    return out


def sign_of(refused, word):
    """-> the words of a sign: `word` when every kind of work is refused, else the kinds that still go (ART ONLY), or the one kind
    or two that do not (NO DESIGN) when most go."""
    left = [k for k in AP.job_kinds() if k not in refused]
    if not left:
        return word
    return W.none_of(refused) if len(refused) < len(left) else W.only(left)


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


def _reopens(plan, a, env, line, left):
    """The first moment after now when the leave line of account a falls under its level (a line schedule), else its next reset."""
    now, rs = env.now, env.first_reset_after(a, env.now)
    t = now + AP.LOAN_SCAN_S
    while rs is not None and t < rs:
        rl = AP.rule_of(plan, a, AP.Env(t, env.left, env.reset, entry=env.entry_left))
        if rl is not None and rl["line"] < left:
            return t
        t += AP.LOAN_SCAN_S
    return rs


def line_limits(plan, a, f, env, hist):
    """-> the limits that the plan's leave line puts on account a now: the share it keeps, and the work that it refuses at this level."""
    now, kind, every = env.now, plan["accounts"][a]["kind"], list(AP.job_kinds())
    rl = AP.rule_of(plan, a, env)
    if rl is None:
        steps = [s for s in plan["steps"] if s["use"] == a]
        if not steps:
            return [limit("closed: no step of the plan uses it", None, None, None, "./acct plan", now, sign=W.CLOSED, refuses=every)]
        opens = _changes(plan, a, env, now)
        who, at = set_by(hist, steps[-1])
        return [limit("closed to us now", who, at, opens, "./acct plan, step %s" % steps[-1]["name"], now, sign=W.CLOSED, refuses=every)]
    s = plan["steps"][AP.find_step(plan, rl["step"])]
    who, at = set_by(hist, s)
    source, kept, left = "./acct plan, step %s" % s["name"], rl.get("reserve_for"), env.left(a)
    read = (AP.readings_of(f).get(a) or (f.get("codex") if a == "codex" else None) or {}).get("ok")
    if not read:
        refused = []        # the gate answers COULD NOT LOOK, and no line refuses at a level that nobody read
    elif kind == "claude":
        refused = every if left <= rl["line"] else []
    else:
        refused = [k for k in every if AP.can_use(plan, f, a, kind=k)[0] == AP.NO]
    out = []
    floor = plan["numbers"]["floor_pct"] if kind == "claude" else 0
    if rl["line"] > floor:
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
        out.append(limit(what, who, at, min(ends) if ends else None, source, now, kept,
                         sign=W.only(kept) if kept and not refused else None))
    if refused:
        out.append(limit("%s%% left, at or under its %s%% line: no new %s" % (
            AP.g(left), AP.g(rl["line"]), "run" if len(refused) == len(every) else "/".join(refused) + " work"),
            who, None, _reopens(plan, a, env, rl["line"], left), source, now, refuses=refused,
            sign=sign_of(refused, W.NO_NEW_WORK if rl["line"] > floor else W.USED_UP)))
    return out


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
            "%s only" % "/".join(only) if only else "stopped", who, at, r["until"], "./pipe show, act %s" % r["act"], now,
            sign=sign_of([k for k in AP.job_kinds() if k not in only], W.STOPPED), refuses=[k for k in AP.job_kinds() if k not in only])))
    return out


def lives(plan, f, notice_of=None):
    """-> {machine: {"account": the account that its new runs start on} or {"why": why nobody knows}}: this machine by its own
    reading, each other machine of the plan by the last notice that reached it (account_plan.machine_lines reads the same)."""
    notice_of = notice_of or (lambda m: AP.read_json(AP.plan_dir() / ("machine.%s.json" % m)))
    out = {AP.GN.show_machine(AP.GN.machine()): {"account": f["live"]} if f.get("live") else {
        "why": f.get("live_why") or "the switcher gave no status"}}
    for m in plan.get("machines") or {}:
        n = notice_of(m)
        ok = AP.fresh_record(n, f["now"]) and n.get("account")
        out[AP.GN.show_machine(m)] = {"account": n["account"], "notice": n} if ok else {
            "why": str(n.get("message")) if isinstance(n, dict) and n.get("could_not_look") else "no notice reached it in the last %d min" % (
                AP.NOTICE_FRESH_S // 60)}
    return out


def gate_refusals(plan, f, a, live):
    """-> [(kinds, the gate's words, where)]: the work on account a that the launch gate refuses now. A meter account's gate is asked
    for each kind. A Claude account's is asked on each machine that is on it; on one that no machine is on nothing starts, and
    `live` says that."""
    if plan["accounts"][a]["kind"] == "meter":
        said = {}
        for k in AP.job_kinds():
            rc, text = AP.meter_answer(a, f["now"], plan=plan, kind=k, door=AP.door_of(k), f=f)
            if rc == AP.NO:
                said.setdefault(text, []).append(k)
        return [(ks, text, None) for text, ks in said.items()]
    out = []
    for m, x in live.items():
        if x.get("account") != a:
            continue
        rc, text = AP.can_use(plan, {**AP.machine_facts(f, a), "notice": x["notice"]} if "notice" in x else f, a)
        if rc == AP.NO:
            out.append((list(AP.job_kinds()), text, m))
    return out


def refused_unnamed(plan, f, a, rows, live):
    """-> a limit for each refusal of the gate that no limit of `rows` explains, with the gate's own words. Danger: a rule of a new
    kind refuses work, and the screen shows an open account (2026-12-30: Gemini's audio reserve stood in a note of the plan)."""
    named = {k for r in rows for k in r.get("refuses", ())}
    out = []
    for ks, text, where in gate_refusals(plan, f, a, live):
        new = [k for k in ks if k not in named]
        if new:
            text = " ".join(re.sub(r"^NO: ", "", text).split())
            out.append(limit("no new run%s: %s" % (" on " + where if where else "", text), None, None, None,
                             "the launch gate, ./acct can-use %s" % a, f["now"], sign=sign_of(new, W.NO_NEW_WORK), refuses=new))
            out[-1]["old"] = False      # what the gate says now ends when it says something else
    return out


def used_up(row, now):
    """-> the limits of the provider on a Claude account that is not used up by the week: its 5-hour window, and a model's own week."""
    out, every = [], list(AP.job_kinds())
    reset = AP.closed_short_window(row, now)
    if reset is not None:
        out.append(limit("its 5-hour window is used up", "Anthropic", None, reset, "the account's meter", now, sign=W.FIVE_HOURS, refuses=every))
    for model, w in sorted(((row or {}).get("model_weeks") or {}).items()):
        left, ends = (w or {}).get("pct_left"), AP.stamp((w or {}).get("resets_at"))
        if AP.is_num(left) and left <= 0 and ends is not None and ends > now:
            out.append(limit("its week of %s is used up" % model, "Anthropic", None, ends, "the account's meter", now, sign=W.model_used_up(model)))
    return out


def gather(plan, f, hist=None, read_stops=stops, notice_of=None):
    """-> {"at", "kinds", "live": {machine: {"account"} or {"why"}}, "accounts": {account: [limit]}, "could_not_look": {account: [cause]}}."""
    now, env = f["now"], AP.frame_env(f)
    hist = AP.history() if hist is None else hist
    out = {a: [] for a in plan["accounts"] if a != "jpl-genai"}
    blind = {a: [] for a in out}
    for a in out:
        try:
            out[a] += line_limits(plan, a, f, env, hist)
        except Exception as e:  # noqa: BLE001  a limit that could not be read is said, never "no limit"
            blind[a].append("the leave line: %s: %s" % (type(e).__name__, e))
    N = plan["numbers"]
    stop_at = max(N["account_end"]["emergency_pct"], N["floor_pct"])        # every Claude process is stopped there and the switch goes
    who, at = number_set_by(hist, "account_end.emergency_pct")
    for a in AP.claude_accounts(plan):
        rl = AP.rule_of(plan, a, env)
        if rl is not None and not AP.AE.has_emergency(rl["line"], N["account_end"]):
            continue
        out[a].append(limit("runs stop at %s%%" % AP.g(stop_at), who, at, None, "./acct plan, numbers.account_end.emergency_pct", now))
        out[a][-1]["old"] = out[a][-1]["old"] and stop_at > N["floor_pct"]      # the floor is the plan's own, and no old limit
    for a in AP.claude_accounts(plan):
        out[a] += used_up((f.get("rows") or {}).get(a), now)
    for h in AP.active(plan["holds"], now):
        for a in AP.claude_accounts(plan):
            out[a].append(limit("no switch by itself", added_by(hist, "holds", ("id", "at"), h), AP.stamp(h.get("at")),
                                AP.stamp(h["ends"]), "./acct plan, hold %s" % h["id"], now, sign=W.NO_ACCOUNT_SWITCH))
    for p in AP.active(plan["pins"], now):
        out[p["account"]].append(limit("pinned: we stay on it", added_by(hist, "pins", ("account", "at"), p),
                                       AP.stamp(p.get("at")), AP.stamp(p["ends"]), "./acct plan, pin", now, sign=W.KEPT_IN_USE))
    try:
        for accounts, got in read_stops(plan, now):
            for a in accounts:
                if a in out:
                    out[a].append(got)
    except Exception as e:  # noqa: BLE001
        for a in blind:
            blind[a].append("the stops of the control store: %s: %s" % (type(e).__name__, e))
    live = lives(plan, f, notice_of)
    for a in out:
        try:
            out[a] += refused_unnamed(plan, f, a, out[a], live)
        except Exception as e:  # noqa: BLE001
            blind[a].append("the launch gate: %s: %s" % (type(e).__name__, e))
    return {"at": now, "kinds": list(AP.job_kinds()), "live": {m: {k: v for k, v in x.items() if k != "notice"} for m, x in live.items()},
            "accounts": out, "could_not_look": {a: b for a, b in blind.items() if b}}


def text(got):
    out = []

    def row(name, r):
        out.append("%-8s %s%s; set by %s%s; %s%s  (%s)" % (
            name, "[%s] " % r["sign"] if r.get("sign") else "", r["what"], r["who"], " " + AP.pacific(r["set_at"]) if r.get("set_at") else "",
            "ends " + AP.pacific(r["ends"]) if r["ends"] else "no end", "; OLD" if r["old"] else "", r["source"]))
    for a, rows in got["accounts"].items():
        for r in rows:
            row(a, r)
        for why in got["could_not_look"].get(a, []):
            out.append("%-8s COULD NOT LOOK: %s" % (a, why))
        if not rows and a not in got["could_not_look"]:
            out.append("%-8s no limit" % a)
    for m, x in got.get("live", {}).items():
        out.append("%-8s new runs start on %s" % (m, x["account"] if "account" in x else "COULD NOT LOOK: " + x["why"]))
    for m, x in got.get("machines", {}).items():
        for r in x["limits"]:
            row(m, r)
        out += ["%-8s COULD NOT LOOK: %s" % (m, why) for why in x["could_not_look"]]
        if not x["limits"] and not x["could_not_look"]:
            out.append("%-8s no limit" % m)
    for r in got.get("holds", {}).get("rows", []):
        row(r["scope"], r)
    if got.get("holds", {}).get("could_not_look"):
        out.append("holds    COULD NOT LOOK: %s" % got["holds"]["could_not_look"])
    return "\n".join(out)


# budget: danger=a hung gate holds the check, which then says nothing; longest=0.46s (ten asks, four of them read Codex's meter,
# budget: 2026-12-30); evidence=a cut ask is a gate that gave no answer, and the check names it
DOOR_S = 60


def door(a, kind):
    """The gate as a launcher asks it: `./acct can-use <a> --kind <kind>`, in a process of its own. -> (exit, its words)."""
    try:
        r = subprocess.run([sys.executable, str(HERE / "account_plan.py"), "can-use", a, "--kind", kind], capture_output=True, text=True, timeout=DOOR_S)
    except subprocess.TimeoutExpired:
        return 124, "no answer in %d s" % DOOR_S
    return r.returncode, (r.stdout + r.stderr).strip()


def unshown(got, plan, ask=door):
    """-> each refusal of the gate that the reading `got` does not show, in words, and each sign that sign_words.fault refuses.
    Not shown: a kind of work on a meter account, or a Claude account, where no limit names that kind. An account that no machine is on is shown as that by `live`."""
    out = ["a sign on %s: %s" % (a, W.fault(r["sign"])) for a, rows in got["accounts"].items() for r in rows if r.get("sign") and W.fault(r["sign"])]
    out += ["a sign on %s: %s" % (m, W.fault(r["sign"])) for m, x in (got.get("machines") or {}).items()
            for r in (x.get("limits") or ()) if r.get("sign") and W.fault(r["sign"])]
    on = {x.get("account") for x in got["live"].values()}
    here = got["live"][AP.GN.show_machine(AP.GN.machine())].get("account")
    for a, rows in got["accounts"].items():
        meter = plan["accounts"][a]["kind"] == "meter"
        if not meter and (a not in on or a != here):        # another machine's gate reads its notice, which only it holds
            continue
        for k in got["kinds"] if meter else got["kinds"][:1]:
            rc, said = ask(a, k)
            if rc == AP.NO and not any(k in r.get("refuses", ()) and r.get("sign") for r in rows):
                out.append("%s, %s work: the gate says \"%s\" and no limit shows it" % (a, k, said))
            elif rc not in (AP.OK, AP.NO, AP.COULD_NOT_LOOK):
                out.append("%s, %s work: the gate gave no answer (exit %d: %s)" % (a, k, rc, " ".join(said.split())))
    return out


def main(plan, f, as_json=False, check=False):
    got = gather(plan, f)
    import machine_limits
    got.update(machine_limits.every(plan, f["now"]))
    if check:
        bad = unshown(got, plan)
        print("\n".join(bad) if bad else "each refusal of the gate now has its limit: %d accounts, kinds of work %s" % (
            len(got["accounts"]), ", ".join(got["kinds"])))
        return AP.NO if bad else AP.OK
    print(json.dumps(got) if as_json else text(got))
    blind = got["could_not_look"] or got["holds"]["could_not_look"] or any(m["could_not_look"] for m in got["machines"].values())
    return AP.COULD_NOT_LOOK if blind else AP.OK
