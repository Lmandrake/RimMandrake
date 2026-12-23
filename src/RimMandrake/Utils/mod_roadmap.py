#!/usr/bin/env python3
"""mod_roadmap.py: the public page of every mod, one sortable table (the user's order, 2026-12-22 9:12 PM PST).

The plan (order, one line, kind) is hand-edited in mod_roadmap.json. Every figure is read from the HanSolo runs of both
machines by mod_roadmap_read.py. rm-public-monitors rebuilds and uploads the page on its own timer (public_monitors.py
calls refresh()); a failed build keeps the old page, whose own "Updated" time then shows its age.
Boundary page: design/specs/2026-12-18-public-monitors/boundary.md, section "The mod roadmap".

    mod_roadmap.py            write the page into the public monitors folder (the timer uploads that folder)
    mod_roadmap.py --push     also upload it now and read it back; exit 1 when the public copy is not this one
    mod_roadmap.py --out F    write to F only
"""
import argparse, datetime, glob, html, json, os, re, statistics, subprocess, sys, time, urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mod_roadmap_read as R  # noqa: E402

SRC = os.path.dirname(os.path.dirname(HERE))
STATE = "/mnt/d/ClaudeWork/rimmandrake/public_monitors"
SITE = os.path.join(STATE, "site", "roadmap.html")
DEST = "myrandus:myrandus.com/monitors/roadmap.html"
URL = "https://www.myrandus.com/monitors/roadmap.html"
PT = ZoneInfo("America/Los_Angeles")

# Pipeline order: the Stage column sorts by it. (key, word, what it means)
STAGES = [("later", "Later", "planned, no run yet"), ("next", "Next", "next in line, no run yet"),
          ("paused", "Paused", "has a run; nothing works on it and no walk is ready"),
          ("building", "Building", "a builder works on it now"),
          ("review", "In review", "a reviewer who did not build it tests it now"),
          ("walk", "Walk ready", "the builder has finished; it waits for the owner's walk"),
          ("done", "Done", "the owner accepted it")]
WORD = {k: w for k, w, _ in STAGES}
RANK = {k: i for i, (k, _, _) in enumerate(STAGES)}
LEFT = ("stage", "needs", "now", "verdict", "last")     # sorted as numbers, read as words: they stand on the left
SAID = {"fix asked": ("fix asked", 1), "walked": ("walked", 2), "passed": ("passed", 3), "accepted": ("passed", 3)}

COLS = [ # key, header, group, kind of value (n number, t text), what it says
    ("mod", "Mod", "", "t", "click a row for its bars and its reviews"),
    ("plan", "Plan", "", "n", "place in the plan"),
    ("stage", "Stage", "", "n", "sorts from Later to Done"),
    ("needs", "Needs you", "", "n", "a walk or a question that waits for the owner"),
    ("now", "Running", "", "n", "how long the session that runs now has been going"),
    ("bars", "Passing/all", "Bars", "n", "solid: a reviewer saw it pass. After the plus: the builder says it works"),
    ("failing", "Failing", "Bars", "n", "after the plus: failed its last review, and the builder says it is fixed"),
    ("untested", "Untested", "Bars", "n", ""),
    ("open", "Open", "Faults", "n", "faults not closed. After the plus: the builder closed them, no reviewer has looked since"),
    ("latest", "Latest", "Faults", "n", "faults the latest finished review found"),
    ("mean", "Per review", "Faults", "n", "mean faults per finished review, and each review's count, oldest first"),
    ("reviews", "Reviews", "Faults", "n", "finished review runs"),
    ("seen", "Reviewed", "Version", "t", "the version that the latest finished review looked at"),
    ("version", "Newest", "Version", "t", "the version the newest build states"),
    ("walks", "Walks", "Owner", "n", "walks the owner has ended with a verdict"),
    ("verdict", "Verdict", "Owner", "n", "what the owner said after the last walk; sorts from 'fix asked' to 'passed'"),
    ("sessions", "Sessions", "Cost", "n", "builder and reviewers together"),
    ("hours", "Hours", "Cost", "n", "builder and reviewers together"),
    ("tokens", "Tokens", "Cost", "n", "weighted tokens, builder and reviewers together"),
    ("last", "Last active", "", "n", "a time today, else the day; Pacific"),
    ("kind", "Kind", "", "t", ""),
]


# ------------------------------------------------------------------------------------------------- the public check

def forbidden():
    """-> [(what, regex)] a public page may never hold. Machine names come from HanSolo's own list too, so a new machine
    is covered without an edit here."""
    names = ["Archmagi", "Monolith", "Nomad", "SteveDesktop", "Veilhearth", "ArchBig", "ArchSmall"]
    try:
        sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("HANSOLO_HOME") or "~/hansolo"), "harness"))
        import fleet
        names += [str(m[k]) for m in fleet.load_machines() for k in ("name", "hostname")]
    except (ImportError, SystemExit):
        pass
    return [("a file path", re.compile(r"(?<![\w<])(?:/(?:home|mnt|tmp|etc|usr|var|root)/|~/|[A-Za-z]:\\|\\\\\w)|"
                                       r"\b[\w-]+/[\w./-]+\.(?:md|py|json|cs|xml|png|rws|sh)\b")),
            ("a machine or game name", re.compile(r"\b(?:%s|Steve ?[123])\b" % "|".join(sorted(set(names))), re.I)),
            ("a person or account name", re.compile(r"\b(?:lukas\w*|luke|steven?\w*|mandrake|lmandrake)\b", re.I)),
            ("an address", re.compile(r"[\w.+-]+@[\w-]+\.\w+|\b\d{1,3}(?:\.\d{1,3}){3}\b|\blocalhost\b|:\d{4,5}\b")),
            ("money", re.compile(r"[$€£]\s?\d")),
            ("a run's folder name", re.compile(r"\b\d{8}T\d{6}Z\b"))]


def leaks(page):
    """-> ["what: the text found"] for everything on the page that may not be public. The whole file is read, script
    and attributes too, because the public can read them."""
    text = html.unescape(page)
    return ["%s: %r" % (what, m.group(0)) for what, rx in forbidden() for m in rx.finditer(text)]


def public(text):
    """A text from a record, or a stand-in when it holds something that may not be public (one bad title must not keep
    the whole page from being published)."""
    return "(title not shown)" if leaks(text) else text


# ------------------------------------------------------------------------------------------------------ the figures

class V:
    """One cell. Four different answers: a figure (0 too); none yet (a dash); not applicable (blank); could not read
    (a question mark that carries its cause). Only a figure has a sort value, so the other three always sort last."""

    def __init__(self, show, sort=None, tip="", floor=False, cls="", total=None):
        self.show, self.sort, self.tip, self.floor, self.cls, self.total = show, sort, tip, floor, cls, total


def none(tip):
    return V("—", tip=tip, cls="z")


def blank(tip=""):
    return V("", tip=tip)


def unread(cause):
    return V("?", tip="Could not read: " + cause, cls="q")


def num(n, tip="", hot=False):
    return V(str(n), n, tip, cls="hot" if hot and n else "")


def plus(n, more, tip, hot=False):
    """A count, then "+m": m more that rest on the builder's word alone. The plus never changes which count is higher."""
    return V("%s%s" % (n, "<b>+%d</b>" % more if more else ""), round(n + min(more, 999) / 1000.0, 3) if more else n, tip,
             cls="hot" if hot and n else "", total="%d,%d" % (n, more))


def clock(t, day=True):
    return datetime.datetime.fromtimestamp(t, PT).strftime("%b %-d, %-I:%M %p" if day else "%-I:%M %p")


def day_or_time(t, now):
    d = [datetime.datetime.fromtimestamp(x, PT) for x in (t, now)]
    return clock(t, day=False) if d[0].date() == d[1].date() else d[0].strftime("%b %-d")


def tokens_text(n):
    return "%.1fM" % (n / 1e6) if n >= 5e4 else "%.2fM" % (n / 1e6)


def span(sec):
    m = int(sec // 60)
    return "%d min" % m if m < 60 else "%d h %02d" % (m // 60, m % 60)


def cost(runs, now):
    """-> {sessions, sec, sec_read, sec_floor, tokens, tokens_floor, read, why} summed over the runs' sessions."""
    c = {"sessions": 0, "sec": 0, "sec_read": 0, "sec_floor": False, "tokens": 0, "tokens_floor": False, "read": 0, "why": set()}
    for r in runs:
        for s in r["sessions"]:
            c["sessions"] += 1
            end = s["end"] or (now if s["live"] else None)
            if s["start"] is not None and end is not None:
                c["sec"] += max(0, end - s["start"])
                c["sec_read"] += 1
            else:
                c["sec_floor"] = True
            if s.get("tokens") is not None:
                c["tokens"] += s["tokens"]
                c["read"] += 1
                if s.get("floor"):
                    c["tokens_floor"] = True
                    c["why"].add("the helpers of some sessions left no count")
            else:
                c["tokens_floor"] = True
                c["why"].add("some sessions left no count" if s.get("why") != "a model with no price" else s["why"])
    return c


def bar_states(builder, reviews):
    """-> [(n, title, state)]: 'checked' (the last reviewer who tried it saw it pass), 'claimed' (the builder says it
    works, no reviewer has seen that), 'refixed' (it failed its last review, and the builder says it works now), 'failing', 'untested', 'aside'. A reviewer's red stands until the builder writes
    his bar list again after that review; then his word is a claim. title None: a bar the build added, with no title."""
    word = {}
    for r in sorted(reviews, key=lambda r: r["stamp"]):
        ended = max([s["end"] or 0 for s in r["sessions"]], default=0)
        for n, title, st in r["bars"]:
            if st in ("passing", "failing", "working"):
                word[n] = (st, ended)
    out = []
    for n, title, mine in builder["bars"]:
        his, at = word.get(n, (None, 0))
        if mine == "aside":
            st = "aside"
        elif mine == "failing":
            st = "failing"
        elif his == "passing":
            st = "checked"
        elif his == "failing" and (builder["bars_at"] or 0) < at:
            st = "failing"
        elif mine in ("passing", "working"):
            st = "refixed" if his == "failing" else "claimed"
        else:
            st = "failing" if his == "failing" else "untested"
        out.append((n, public(title) if title else None, st))
    return out


def bars_cell(states):
    k = {s: sum(1 for b in states if b[2] == s) for s in ("checked", "claimed", "refixed", "failing", "untested")}
    y = sum(k.values())
    if not y:
        return none("all bars set aside"), k
    seg = "".join("<i class=%s style='width:%.1f%%'></i>" % (s, 100.0 * k[s] / y) for s in k if k[s])
    said = k["claimed"] + k["refixed"]
    text = "%d%s<s>/%d</s>" % (k["checked"], "<b>+%d</b>" % said if said else "", y)
    return V("<span class=bar>%s</span><span class=xy>%s</span>" % (seg, text),
             round((k["checked"] + said / 1000.0) / y, 6),
             "%d seen passing by a reviewer, %d more on the builder's word, %d failing, %d untested, of %d"
             % (k["checked"], said, k["failing"], k["untested"], y),
             total="%d,%d,%d,%d" % (k["checked"], k["claimed"], k["refixed"], y)), k


def row_of(spec, facts, verdicts, now, most=1):
    """One mod's record from the runs -> {cells, stage, running, needs, detail}. spec: the plan's entry. most: the
    highest fault count of any review on the page, the one scale of every row's small bars."""
    name, pitch, kind, state, run_mod, folders = spec["mod"]
    runs = [r for r in facts["runs"].values() if run_mod and r["mod"] == run_mod]
    builders = sorted((r for r in runs if not r["suffix"]), key=lambda r: r["stamp"])
    reviews = sorted((r for r in runs if r["suffix"]), key=lambda r: r["stamp"])
    shown = "<b class=name>%s</b>" % html.escape(name)
    c = {"plan": num(spec["n"]), "kind": V(html.escape(kind), kind)}
    note = pitch + (" " + state + "." if state else "")
    if spec["with"]:
        shown += " <span class=with>with %s</span>" % html.escape(spec["with"])
    c["mod"] = V("%s<small>%s</small>" % (shown, html.escape(note)), name.lower().removeprefix("the "))
    d = {"note": note, "bars": [], "reviews": [], "walks": [], "cost": None, "causes": [], "with": spec["with"]}

    if not builders:
        c["stage"] = V("<span class='st %s'>%s</span>" % (spec["no_run"], WORD[spec["no_run"]]), RANK[spec["no_run"]])
        bars = next((facts["concepts"][k] for k in [run_mod] + folders if k in facts["concepts"]), None)
        if bars:
            d["bars"] = [(n, public(t), "untested") for n, t, _ in bars]
            c["bars"] = V("—<s>/%d</s>" % len(bars), tip="the bars are written; no run has started")
        c["version"] = src_version(folders)
        return {"cells": c, "stage": spec["no_run"], "running": False, "needs": 0, "detail": d}

    b = builders[-1]
    done_reviews = [r for r in reviews if r["live"] is False and r["faults"] is not None]
    busy_b, busy_r = [r for r in builders if r["live"]], [r for r in reviews if r["live"]]
    lost_b, lost_r = [r for r in builders if r["live"] is None], [r for r in reviews if r["live"] is None]
    lost = lost_b + lost_r
    sorted_words = verdicts.get(run_mod, {})
    walks = [(R.epoch(v), sorted_words.get(v, "walked")) for v in b["verdicts"]]
    ask = max(b["requests"], default=0)
    accepted = bool(walks) and walks[-1][1] == "accepted"
    asked = bool(ask) and ask > (walks[-1][0] if walks else 0) and not accepted
    if busy_r or lost_r:
        stage = "review"
    elif busy_b or lost_b:
        stage = "building"
    elif accepted:
        stage = "done"
    elif asked and b["done"]:
        stage = "walk"
    elif walks and walks[-1][1] == "passed" and b["done"]:
        stage = "done"
    else:
        stage = "paused"
    c["stage"] = V("<span class='st %s'>%s</span>" % (stage, WORD[stage]), RANK[stage])
    v = version_in(b, folders + [run_mod])
    c["version"] = V(html.escape(v), v) if v else none("the build states no version yet")

    live = busy_b + busy_r
    if live:
        first = min(s["start"] for r in live for s in r["sessions"] if s["live"] and s["start"]) \
            if any(s["live"] and s["start"] for r in live for s in r["sessions"]) else now
        c["now"] = V("<span class=dot></span>" + span(now - first), int(now - first),
                     ("a reviewer" if busy_r else "a builder") + " works on it now")
    elif lost:
        c["now"] = unread("the machine that ran it last did not answer")
    else:
        c["now"] = none("nothing works on it now")

    if spec["with"]:   # the figures stand once, in the row of the mod it is built with
        for k in ("bars", "failing", "untested", "reviews", "latest", "mean", "open", "seen", "walks", "verdict", "sessions",
                  "hours", "tokens", "needs", "last"):
            c[k] = blank("counted in the row of " + spec["with"])
        return {"cells": c, "stage": stage, "running": False, "needs": 0, "detail": d}

    failing = 0
    if b["bars"]:
        d["bars"] = states = bar_states(b, done_reviews)
        c["bars"], k = bars_cell(states)
        failing = k["failing"]
        c["failing"] = plus(failing, k["refixed"], "%d failed the last review, and the builder says they work now" % k["refixed"]
                            if k["refixed"] else "", hot=True)
        c["untested"] = num(k["untested"])
        if any(x[2] == "unreadable" for x in b["bars"]):
            d["causes"].append("the state of some bars is written in words this page does not know; they count as untested")
    else:
        for k in ("bars", "failing", "untested"):
            c[k] = unread(b["bars_why"] or "no list of bars")

    counts = [len(r["faults"]) for r in done_reviews]
    c["reviews"] = num(len(counts))
    last = done_reviews[-1] if done_reviews else None
    if last:
        c["latest"] = num(counts[-1], "review of " + clock(R.epoch(last["stamp"])))
        spark = "".join("<i style='height:%dpx'></i>" % max(1, round(16 * n / most)) for n in counts)
        mean = statistics.mean(counts)
        c["mean"] = V("<span class=spark>%s</span>%.1f" % (spark, mean), round(mean, 3),
                      "each review, oldest first: " + ", ".join(map(str, counts)), total="%d,%d" % (sum(counts), len(counts)))
        v = version_in(last, folders + [run_mod])
        c["seen"] = V(html.escape(v), v) if v else none("the review states no version")
    else:
        c["latest"] = c["mean"] = c["seen"] = none("no finished review yet")
    open_, more = R.open_faults(b.get("ledger") or {"why": "no fault list"}, last)
    if open_ is not None:
        c["open"] = plus(open_, more, "the builder closed %d of the latest review's faults; no reviewer has looked since" % more
                         if more else "", hot=True)
    else:
        c["open"] = unread(more) if more else none("no fault has been listed yet")

    questions = b["questions"] and (b["questions_at"] or 0) > (b["answered_at"] or 0)   # no count: answers are written in many shapes
    said = "questions are written for the owner, and no answer came after them"
    if stage == "walk":   # what he should know before he walks stands under the word
        know = ["%d failing" % failing] * bool(failing) + ["%d open" % (open_ or 0)] * bool(open_) + \
               ["not reviewed"] * (not last) + ["questions"] * bool(questions)
        needs, c["needs"] = 3, V("<span class=need>Walk</span>" + ("<small>%s</small>" % ", ".join(know) if know else ""),
                                 3.5 if questions else 3, "a walk is ready" + ("; " + said if questions else ""))
    elif questions and stage != "done":
        needs, c["needs"] = 2, V("Questions", 2, said)
    elif asked and stage in ("building", "review"):
        needs, c["needs"] = 0, V("<span class=soon>Walk soon</span>", 1, "a walk is written up; the work still goes on")
    else:
        needs, c["needs"] = 0, none("nothing waits for the owner")

    c["walks"] = num(len(walks))
    if walks:
        word, rank = SAID[walks[-1][1]]
        c["verdict"] = V("<span class='vd %s'>%s</span>" % (word.split()[0], word), rank, "walk of " + clock(walks[-1][0]))
    else:
        c["verdict"] = none("no walk yet")

    whole, own, rev = cost(runs, now), cost(builders, now), cost(reviews, now)
    c["sessions"] = num(whole["sessions"], "%d of the builder, %d of reviewers" % (own["sessions"], rev["sessions"]))
    if whole["sec_read"]:
        c["hours"] = V(("≥" if whole["sec_floor"] else "") + "%.1f" % (whole["sec"] / 3600), round(whole["sec"] / 3600, 3),
                       "at least: some sessions have no end on record" if whole["sec_floor"] else "", whole["sec_floor"])
    elif whole["sessions"]:
        c["hours"] = unread("some sessions have no end on record")
    else:
        c["hours"] = none("no session yet")
    if whole["read"]:
        c["tokens"] = V(("≥" if whole["tokens_floor"] else "") + tokens_text(whole["tokens"]), whole["tokens"],
                        "at least: " + "; ".join(sorted(whole["why"])) if whole["tokens_floor"] else "", whole["tokens_floor"])
    else:
        c["tokens"] = unread("; ".join(sorted(whole["why"])) or "no session yet")
    seen = [t for r in runs for s in r["sessions"] for t in (s["end"], s.get("wrote"), s["start"]) if t]
    c["last"] = V(day_or_time(max(seen), now), int(max(seen)), clock(max(seen))) if seen else none("no session yet")
    d["cost"] = (own, rev)
    d["reviews"] = [(R.epoch(r["stamp"]), version_in(r, folders + [run_mod]),
                     None if r["live"] is True else "?" if r["live"] is None or r["faults"] is None else len(r["faults"]),
                     sum(1 for x in r["bars"] if x[2] == "passing"), sum(1 for x in r["bars"] if x[2] == "failing"),
                     len(r["bars"]), cost([r], now)) for r in reviews]
    d["walks"] = walks
    d["causes"] += [col + ": " + c[k].tip.removeprefix("Could not read: ") for k, col, *_ in COLS
                    if k in c and c[k].show == "?"]
    return {"cells": c, "stage": stage, "running": bool(live), "needs": needs, "detail": d}


def version_in(run, folders):
    return next((v for v in (run["versions"].get(f) for f in folders) if v and re.fullmatch(r"[\w.+-]{1,20}", v)), None)


def src_version(folders):
    for f in folders:
        for p in glob.glob(os.path.join(SRC, "*", f, "About", "About.xml")):
            m = re.search(r"<modVersion>\s*([\w.+-]{1,20})\s*<", R.read(p) or "")
            if m:
                return V(m.group(1), m.group(1), "the version in the shared code; no run yet")
    return blank()


# ---------------------------------------------------------------------------------------------------------- the page

def ranges(ns):
    """[82, 83, 84, 90] -> "82–84, 90"."""
    out = []
    for n in sorted(ns):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else "%d–%d" % (a, b) for a, b in out)


def detail_html(row, name):
    d, E = row["detail"], html.escape
    out = ["<div class=dt><h3>%s</h3><p>%s</p>" % (E(name), E(d["note"]))]
    if d["with"]:
        out.append("<p class=m>Built in one run with %s. Its bars, faults and cost stand in that row.</p></div>" % E(d["with"]))
        return "".join(out)
    if d["reviews"]:
        out.append("<h4>Reviews</h4><table class=in><tr><th>Date<th>Version<th class=n>Faults<th class=n>Passing<th class=n>Failing"
                   "<th class=n>Hours<th class=n>Tokens</tr>")
        for t, v, n, ok, bad, y, k in reversed(d["reviews"]):
            hrs = (("≥" if k["sec_floor"] else "") + "%.1f" % (k["sec"] / 3600)) if k["sec_read"] else ("?" if k["sessions"] else "—")
            out.append("<tr><td>%s<td>%s<td class=n>%s<td class=n>%s<td class=n>%s<td class=n>%s<td class=n>%s</tr>" % (
                clock(t), E(v or "—"), "running" if n is None else n, "—" if n is None else "%d/%d" % (ok, y),
                "—" if n is None else bad, hrs,
                ("≥" if k["tokens_floor"] else "") + tokens_text(k["tokens"]) if k["read"] else "?"))
        out.append("</table>")
    if d["walks"]:
        out.append("<h4>Walks</h4><p>%s</p>" % " · ".join("%s: %s" % (clock(t), E(SAID[w][0])) for t, w in d["walks"]))
    if d["cost"]:
        out.append("<h4>Cost</h4><p>%s</p>" % " · ".join(
            "%s: %d session%s, %s hours, %s tokens" % (
                who, k["sessions"], "" if k["sessions"] == 1 else "s",
                (("≥" if k["sec_floor"] else "") + "%.1f" % (k["sec"] / 3600)) if k["sec_read"] else "?",
                (("≥" if k["tokens_floor"] else "") + tokens_text(k["tokens"])) if k["read"] else "?")
            for who, k in (("Building", d["cost"][0]), ("Reviews", d["cost"][1])) if k["sessions"]))
    if d["causes"]:
        out.append("<h4>Could not read</h4><p>%s</p>" % E("; ".join(d["causes"])))
    if d["bars"]:
        words = {"checked": "passing, seen by a reviewer", "claimed": "works, on the builder's word",
                 "refixed": "failed its last review; the builder says it is fixed", "failing": "failing",
                 "untested": "untested", "aside": "set aside by the owner"}
        order = [s for s in ("failing", "refixed", "untested", "claimed", "checked", "aside") if any(b[2] == s for b in d["bars"])]
        out.append("<h4>Bars</h4>")
        for s in order:
            mine = [b for b in d["bars"] if b[2] == s]
            added = [n for n, t, _ in mine if not t]
            out.append("<h5><i class=%s></i>%s <span>%d</span></h5><ol>%s</ol>%s" % (
                s, words[s], len(mine), "".join("<li value=%d>%s</li>" % (n, E(t)) for n, t, _ in mine if t),
                "<p class=add>Added during the build, with no title: %s</p>" % ranges(added) if added else ""))
    if not (d["bars"] or d["reviews"]):
        out.append("<p class=m>No run and no list of bars yet.</p>")
    return "".join(out) + "</div>"


def cell_html(key, v, kind):
    a = [" class='%s'" % " ".join(x for x in (key, "n" if kind == "n" and key not in LEFT else "",
                                             v.cls) if x)]
    if v.sort is not None:
        a.append(' data-v="%s"' % html.escape(str(v.sort)))
    if v.floor:
        a.append(" data-f")
    if v.total:
        a.append(' data-t="%s"' % v.total)
    if v.tip:
        a.append(' title="%s"' % html.escape(v.tip))
    return "<td%s>%s</td>" % ("".join(a), v.show)


def specs(plan):
    out = []
    for g in plan["groups"]:
        for m in g["mods"]:
            out.append({"mod": m, "n": len(out) + 1, "no_run": g["no_run"], "with": plan["with"].get(m[0])})
    return out


KEY = "".join("<i class=%s></i>%s" % x for x in (
    ("checked", "a reviewer saw it pass"), ("claimed", "the builder says it works"),
    ("refixed", "failed, the builder says fixed"), ("failing", "failing"), ("untested", "untested")))


def folders_here():
    return {f.split(os.sep)[-3] for f in glob.glob(os.path.join(SRC, "*", "*", "About", "About.xml"))}


def render(plan, facts, now):
    """-> (page, rows). rows: [(name, row)] in plan order."""
    E, rows = html.escape, []
    most = max([len(r["faults"]) for r in facts["runs"].values() if r["faults"]], default=1)
    for s in specs(plan):
        rows.append((s["mod"][0], row_of(s, facts, plan["verdicts"], now, most)))
    body, details = [], []
    for i, (name, r) in enumerate(rows):
        tds = "".join(cell_html(k, r["cells"].get(k) or blank(), t) for k, _, _, t, _ in COLS)
        body.append("<tr data-i=%d data-s=%s%s%s>%s</tr>" % (i, r["stage"], " data-run" if r["running"] else "",
                                                           " data-need" if r["needs"] >= 2 else "", tds))
        details.append(detail_html(r, name))
    n = {k: sum(1 for _, r in rows if r["stage"] == k) for k in RANK}
    chips = [("active", "In play", len(rows) - n["later"], "every mod with a run, and the next in line"),
             ("needs", "Needs you", sum(1 for _, r in rows if r["needs"] >= 2), "a walk is ready or a question is written"),
             ("running", "Running now", sum(1 for _, r in rows if r["running"]), "a builder or a reviewer works on it now; a mod built with another is not counted again")]
    chips += [(k, w, n[k], tip) for k, w, tip in reversed(STAGES) if n[k]] + [("all", "All mods", len(rows), "")]
    nav = "".join("<button type=button data-c=%s title=\"%s\"><b>%d</b>%s</button>" % (k, E(t), c, w) for k, w, c, t in chips)
    groups, last = [], None
    for k, _, g, _, _ in COLS:
        if groups and g == last and g:
            groups[-1][1] += 1
        else:
            groups.append([g, 1])
        last = g
    first = "".join("<th colspan=%d%s>%s</th>" % (c, " class=g" if g else "", g) for g, c in groups)
    heads = "".join("<th scope=col class=%s data-k=%s data-n=%s title=\"%s\"><button type=button>%s</button></th>"
                    % (k, k, t, E(tip), E(h)) for k, h, _, t, tip in COLS)
    sums = "".join("<td class='%s%s' data-k=%s></td>" % (k, " n" if t == "n" and k not in LEFT else "", k)
                   for k, _, _, t, _ in COLS)
    placed = {f for g in plan["groups"] for m in g["mods"] for f in m[5]} | set(plan["not_scheduled"]["folders"])
    have = folders_here()
    lost = sorted(have - placed)
    foot = []
    mods = {s["mod"][4] for s in specs(plan)}
    extra = {}
    for r in facts["runs"].values():
        if r["mod"] not in mods:
            extra.setdefault(r["mod"], []).append(r)
    if extra:
        k = cost([r for rs in extra.values() for r in rs], now)
        foot.append("Work that belongs to no single mod is not in the table: %s (%d sessions, %.1f hours, %s%s tokens)." % (
            E(", ".join(plan["runs_of_no_mod"].get(m, m) for m in sorted(extra))), k["sessions"], k["sec"] / 3600,
            "≥" if k["tokens_floor"] else "", tokens_text(k["tokens"])))
    if lost:
        foot.append("In the code but not placed in the plan yet: %s." % E(", ".join(lost)))
    foot.append("%s that are no mods of the plan: %d." % (E(plan["not_scheduled"]["title"]),
                                                          sum(1 for f in plan["not_scheduled"]["folders"] if f in have)))
    old = [a for a in facts["unread"]]
    warn = ""
    if old:
        ages = [a for a in old if a is not None]
        warn = "<p class=warn>One of the machines did not answer; its figures are %s.</p>" % (
            "from %s" % clock(now - max(ages)) if ages else "missing")
    page = PAGE
    for a, v in (("@@STAMP@@", clock(now)), ("@@GEN@@", str(int(now))), ("@@WARN@@", warn), ("@@KEY@@", KEY), ("@@NAV@@", nav), ("@@G@@", first),
                 ("@@H@@", heads), ("@@T@@", sums), ("@@ROWS@@", "\n".join(body)), ("@@NC@@", str(len(COLS))),
                 ("@@FOOT@@", "".join("<p>%s</p>" % f for f in foot)),
                 ("@@DET@@", "".join("<template id=d%d>%s</template>\n" % (i, x) for i, x in enumerate(details)))):
        page = page.replace(a, v)
    return page, rows


with open(os.path.join(HERE, "mod_roadmap.html"), encoding="utf-8") as _fh:
    PAGE = _fh.read()


def refresh(out=SITE, state_dir=STATE, now=None):
    """Read, build, check, write. -> (page, the lines worth telling). Raises when the page may not be published; the old
    page then stays where it is."""
    now = now or time.time()
    with open(os.path.join(HERE, "mod_roadmap.json"), encoding="utf-8") as fh:
        plan = json.load(fh)
    facts = R.gather(state_dir)
    page, rows = render(plan, facts, now)
    import public_monitors   # its untracked-project filter: one that cannot load raises, and nothing is written
    bad = leaks(page) + [what for _, what in public_monitors.leaks(page)]
    if bad:
        raise ValueError("the page holds what may not be public: " + "; ".join(sorted(set(bad))[:8]))
    if not any(r["running"] or r["detail"]["reviews"] for _, r in rows):
        raise ValueError("no mod shows a run: the runs were not read")
    say = ["%s: the walk verdict %s is not sorted in mod_roadmap.json" % (r["mod"], v) for r in facts["runs"].values()
           if not r["suffix"] for v in r["verdicts"] if v not in plan["verdicts"].get(r["mod"], {})]
    known = {s["mod"][4] for s in specs(plan)} | set(plan["runs_of_no_mod"])
    say += ["run %s belongs to no mod of mod_roadmap.json" % m for m in sorted({r["mod"] for r in facts["runs"].values()} - known)]
    with open(out + ".tmp", "w", encoding="utf-8") as f:
        f.write(page)
    os.replace(out + ".tmp", out)
    return page, say


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--push", action="store_true")
    a.add_argument("--out", default=SITE)
    o = a.parse_args()
    try:
        page, say = refresh(o.out)
    except (ValueError, RuntimeError) as e:
        print("NOT BUILT, the old page stays: %s" % e)
        return 1
    print("wrote %s" % o.out)
    for s in say:
        print("note: " + s)
    if o.push:
        r = subprocess.run(["rsync", "-t", "--chmod=F644", o.out, DEST], capture_output=True, text=True, timeout=300)  # danger: a dead ssh never ends
        if r.returncode:
            print("COULD NOT PUSH: rsync exit %d %s" % (r.returncode, r.stderr.strip()))
            return 1
        gen = re.search(r'data-gen="\d+"', page).group(0)
        req = urllib.request.Request(URL + "?t=%d" % time.time(), headers={"User-Agent": "Mozilla/5.0"})
        ok = gen in urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
        print(("published, read back: " if ok else "PUBLIC COPY IS NOT THIS PAGE: ") + URL)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
