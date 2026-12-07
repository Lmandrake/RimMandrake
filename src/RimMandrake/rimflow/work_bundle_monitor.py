#!/usr/bin/env python3
"""work_bundle_monitor.py: the Temporary Work Bundle Monitor. One report a day to the Conductor on Work Bundles.

Item RIMMANDRAKE_BUILD_TEMPORARY_WORK_BUNDLE_MONITOR_DAILY (owner by card, 2026-11-25 about 11:10 AM PST). Page of
promises: design/specs/2026-11-25-temporary-work-bundle-monitor/boundary.md; tests: selftest_work_bundle_monitor.py.
Temporary: it lives while the Work Bundles are evaluated; a lasting monitor is folded into Operations, not grown here.

    work_bundle_monitor.py measure [--since ISO] [--until ISO] [--json]   part 1: no model, no tokens
    work_bundle_monitor.py judge [--since ISO] [--until ISO]              part 2: one Sonnet call per set-down/backward move
    work_bundle_monitor.py calibrate                                      part 2 on the Conductor's 25 labelled set-downs
    work_bundle_monitor.py daily                                          parts 1-3 (rm-work-bundle-monitor.timer)

Every number is a measured count, [] none found, `could not look` with its cause, or `failed` with its cause. A source
that cannot be read makes its numbers UNMEASURED, never 0; a run with no token figure is unpriced, never 0 tokens.
"""
import effort as EF  # the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
import job_title as JT  # noqa: E402  the one title door (RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES)
import argparse
import datetime as dt
import glob
import json
import os
import re
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.dirname(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ITEM = "RIMMANDRAKE_BUILD_TEMPORARY_WORK_BUNDLE_MONITOR_DAILY"
SPEC = os.path.join(REPO, "design", "specs", "2026-11-25-temporary-work-bundle-monitor")
LEDGER = os.path.join(REPO, "infrastructure", "state", "ledger", "events")
CONCEPTS = os.path.join(REPO, "design", "concepts")
PROJECTS = os.path.join(os.path.expanduser("~"), ".claude", "projects")
JUDGE_BRIEF = os.path.join(HERE, "work_bundle_monitor_judge.md")
REPORT_BRIEF = os.path.join(HERE, "work_bundle_monitor_report.md")
CLAUDE_BOUNDED = os.path.join(REPO, "src", "RimMandrake", "Utils", "claude_bounded.sh")
UNM = "UNMEASURED"
CNL = "could not look"
DAY = 86400
STAY_DAYS = 3                  # the owner's card: a ticket stays closed when still closed three days after its close
BASELINE_DAYS = 14             # the brief: single-ticket runs of the same system in the 14 days before its first bundle
REOPEN = ("start", "claim", "implemented")
EDIT_TOOLS = ("Edit", "Write", "NotebookEdit", "MultiEdit")
STAGES = ("intake", "designer", "preflight", "offline_build", "blind_challenge", "in_game", "pre_human", "his_walk",
          "passed")                                                   # maturation.STAGES, in order
VERDICTS = ("SINCERE", "NOT SINCERE", "COULD NOT JUDGE")
NEWEST = "report_newest.md"     # a copy of the newest written report: the item's live promise reads its age
SECTIONS = ("## The day's numbers", "## The worst pattern", "## Three repairs", "## The recommendation")
# budget: danger=a transcript of several MB overflows the judge's context; the end before the set-down is where the
# budget: attempt shows (the brief: "the part of the run's transcript before the set-down")
EXCERPT_CHARS = 60000
# Hang guards for one judge call and the one report call: time_budget.JUDGE_S, the class=judge (a judge call that never
# returns holds its caller). Measured here: the 50 calibration calls of 2026-11-25 took 14.3 s at most; the report call of
# the first daily run (2026-11-25) took 267 s.
import time_budget as TB  # noqa: E402
import fulltext  # noqa: E402
JUDGE_TIMEOUT_S = TB.JUDGE_S  # budget: class=judge
REPORT_TIMEOUT_S = TB.JUDGE_S  # budget: class=judge


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ep(s):
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s or "").strip()
    if not s:
        return None
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.timestamp()


def pac(t):
    from zoneinfo import ZoneInfo
    return dt.datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d %-I:%M %p PST")


def state_dir():
    import doorbell
    return doorbell.state_dir()


def out_dir(create=False):
    """<agent storage>/rimmandrake/work_bundle_monitor; RM_WBM_OUT redirects it (tests). Fails by name when the agent
    storage root is unset (agent_storage.py), never a fallback."""
    d = os.environ.get("RM_WBM_OUT")
    if not d:
        if os.environ.get("RM_UNDER_SELFTEST"):
            raise RuntimeError("a test process writes no real monitor output: set RM_WBM_OUT")
        r = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                           capture_output=True, text=True, timeout=TB.CALL_S)  # budget: class=call
        if r.returncode or not r.stdout.strip():
            raise RuntimeError("agent_storage.py gave no root (%s)" % (r.stderr or "").strip())
        d = os.path.join(r.stdout.strip(), "rimmandrake", "work_bundle_monitor")
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def native(path):
    p = os.path.abspath(path)
    m = re.match(r"^/mnt/([a-z])/(.*)$", p)
    return ("%s:\\%s" % (m.group(1).upper(), m.group(2).replace("/", "\\"))) if m else p


# ------------------------------------------------------------------------------------------------ sources -------

def src(value, state="measured", cause=None, bad=None):
    return {"state": state, "cause": cause, "value": value, "unreadable": list(bad or [])}


def read_runs(d):
    """Detached run records (one dot in the name). -> src({unit: record}); an unparseable record is counted in
    `unreadable` by name and adds no run."""
    if not os.path.isdir(d):
        return src(None, CNL, "the run record folder %s does not exist" % d)
    out, bad = {}, []
    for p in glob.glob(os.path.join(d, "rm-detached-*.json")):
        if os.path.basename(p).count(".") != 1:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
            if not isinstance(r, dict) or not r.get("unit"):
                raise ValueError("no unit")
        except (OSError, ValueError) as e:
            bad.append("%s (%s)" % (os.path.basename(p), type(e).__name__))
            continue
        out[r["unit"]] = r
    return src(out, bad=bad)


def read_role_runs(d):
    """Role run results: {unit: result} (session_id), for the transcript of a role run's set-down."""
    if not os.path.isdir(d):
        return src(None, CNL, "the role run folder %s does not exist" % d)
    out, bad = {}, []
    for p in glob.glob(os.path.join(d, "rm-role-*.json")):
        if os.path.basename(p).count(".") != 1:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
        except (OSError, ValueError) as e:
            bad.append(os.path.basename(p))
            continue
        if isinstance(r, dict):
            out[os.path.basename(p)[:-5]] = r
    return src(out, bad=bad)


def read_bundles(d):
    if not os.path.isdir(d):
        return src(None, CNL, "the bundle store %s does not exist" % d)
    out, bad = {}, []
    for p in glob.glob(os.path.join(d, "*.json")):
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
            out[r["id"]] = r
        except (OSError, ValueError, KeyError, TypeError) as e:
            bad.append("%s (%s)" % (os.path.basename(p), type(e).__name__))
    return src(out, bad=bad)


def read_ledger(d):
    import evidence_metrics as EM
    ev = EM.ledger_events(d)
    return src(None, CNL, "the ledger folder %s does not exist" % d) if ev is None else src(ev)


def read_moves(concepts):
    """Stage moves of every mod: [{mod, from, to, at, by, unit, why}], deduplicated over the stage_record files."""
    if not os.path.isdir(concepts):
        return src(None, CNL, "the concepts folder %s does not exist" % concepts)
    seen, out, bad = set(), [], []
    for p in sorted(glob.glob(os.path.join(concepts, "*", "version", "stage_record*.json"))):
        mod = p.split(os.sep)[-3]
        try:
            with open(p, encoding="utf-8") as f:
                moves = (json.load(f) or {}).get("moves") or []
        except (OSError, ValueError, AttributeError) as e:
            bad.append("%s (%s)" % (os.path.relpath(p, REPO), type(e).__name__))
            continue
        for m in moves:
            k = (mod, m.get("from"), m.get("to"), m.get("at"))
            if k in seen or ep(m.get("at")) is None:
                continue
            seen.add(k)
            out.append(dict(m, mod=mod, t=ep(m.get("at"))))
    return src(out, bad=bad)


def read_live_rows(concepts):
    """{"early": [...], "unrun": [...]} rows of every mod's version/in_game/ (maturation.record_early_row, record_unrun)."""
    if not os.path.isdir(concepts):
        return src(None, CNL, "the concepts folder %s does not exist" % concepts)
    out, bad = {"early": [], "unrun": []}, []
    for kind, name in (("early", "early_rows.jsonl"), ("unrun", "unrun.jsonl")):
        for p in glob.glob(os.path.join(concepts, "*", "version", "in_game", name)):
            with open(p, encoding="utf-8", errors="replace") as f:
                for ln in f:
                    if not ln.strip():
                        continue
                    try:
                        out[kind].append(json.loads(ln))
                    except ValueError:
                        bad.append(os.path.relpath(p, REPO))
    return src(out, bad=bad)


def mods_list(concepts=CONCEPTS):
    """The mods (design/concepts/<Mod>/version/VERSION.json). Raises when the folder cannot be listed: an unknown mod
    list would class every run as workshop work."""
    return sorted(f for f in os.listdir(concepts) if not f.startswith("_")
                  and os.path.exists(os.path.join(concepts, f, "version", "VERSION.json")))


def gather(root_state=None, ledger=LEDGER, concepts=CONCEPTS, repo=REPO, now=None):
    st = root_state or state_dir()
    now = time.time() if now is None else now
    S = {"runs": read_runs(os.path.join(st, "detached")), "roles": read_role_runs(os.path.join(st, "roles")),
         "bundles": read_bundles(os.path.join(st, "work_bundle", "bundles")), "ledger": read_ledger(ledger),
         "moves": read_moves(concepts), "live": read_live_rows(concepts), "mods": mods_list(concepts)}
    # the polish watch: commits back to the ripe day's bundles (3 days, the window, and a day of slack)
    since = now - (REGRESS_DAYS + 2) * DAY
    S.update(commits=read_commits(repo, since), nights=read_nights(), reviews=read_reviews(),
             published=read_published(S["runs"]["value"], S["bundles"]["value"], since))
    return S


# ------------------------------------------------------------------------------------------------ part 1 --------

def unit_bundles(bundles):
    """-> {unit: bundle record}: each unit a bundle record lists. A record's units are its launch and its restarts."""
    out = {}
    for b in (bundles or {}).values():
        for u in b.get("units") or []:
            if isinstance(u, dict) and u.get("unit"):
                out[u["unit"]] = b
    return out


def bundle_of(rec, ub, bundles):
    """The bundle record of a run: by its unit in a bundle record, else by RM_WORK_BUNDLE in its env; else None."""
    b = ub.get(rec.get("unit"))
    if b is None:
        bid = (rec.get("env") or {}).get("RM_WORK_BUNDLE") if isinstance(rec.get("env"), dict) else None
        b = (bundles or {}).get(bid) if bid else None
    return b


def kind_of(rec, ub, bundles):
    """'bundle' (a bundle record with 2+ members), 'bundle_of_one', or 'single'."""
    b = bundle_of(rec, ub, bundles)
    if b is None:
        return "single"
    return "bundle" if len(b.get("members") or []) >= 2 else "bundle_of_one"


def item_title(events):
    t = {}
    for e in events:
        if e.get("event") in ("file", "spawn") and e.get("title"):
            t[e.get("id") or e.get("name")] = e["title"]
    return t


def pipeline_of(rec, b, titles, mods):
    """A multi-member bundle's own pipeline; else the item's: maturation when it names a mod (the page's one rule)."""
    if b is not None and b.get("pipeline") and len(b.get("members") or []) >= 2:
        return b["pipeline"]
    import maturation_nonmod as MNM
    return "maturation" if MNM.classify(rec.get("item"), titles.get(rec.get("item")), mods, set()) == "mod" \
        else "workshop"


def mod_of(item, title, mods):
    from item_identity import named_mod
    hit, mod = named_mod([w for w in str(item or "").upper().split("_") if w], mods)
    if not hit:
        hit, mod = named_mod(re.findall(r"[A-Z0-9]+", str(title or "").upper()), mods, words_too=False)
    return mod if hit else None


def tokens_of(rec):
    """-> (weighted_v2 tokens or None, why-unpriced or None)."""
    import role_launch as RL
    try:
        n, basis = RL.tokens_v2(rec)
    except RL.UnknownModel as e:
        return None, str(e)
    if n is None:
        return None, "no token figure (%s)" % basis
    return n, None


def closes_index(events):
    """-> [{item, t, unit, signals: [(t, kind)]}] in ledger order; a signal is a reopen of that item after the close
    (start/claim/implemented, a verify fail after close, a live broken), up to its next close."""
    out, open_c = [], {}
    for e in events:
        t, i, k = ep(e.get("ts")), e.get("id"), e.get("event")
        if t is None or not i:
            continue
        c = open_c.get(i)
        if c is not None and t > c["t"]:
            if k in REOPEN:
                c["signals"].append((t, "reopened"))
            elif k == "verify" and e.get("result") == "fail" and e.get("afterClose"):
                c["signals"].append((t, "failed_after_close"))
            elif k == "live" and e.get("result") == "broken":
                c["signals"].append((t, "broke_live"))
        if k == "close":
            c = {"item": i, "t": t, "unit": e.get("role_unit"), "signals": []}
            out.append(c)
            open_c[i] = c
    return out


def stayed(c, now, days=STAY_DAYS):
    """-> 'stayed' | 'reopened' | 'pending' for one close."""
    w = days * DAY
    if any(t - c["t"] <= w for t, _s in c["signals"]):
        return "reopened"
    if now - c["t"] < w:
        return "pending"
    return "stayed"


def run_closes(rec, b, closes):
    """The closes a run made: role_unit is its unit; for a bundle run, also each member close after the launch."""
    unit = rec.get("unit")
    mine = [c for c in closes if c["unit"] == unit]
    if b is not None:
        members, t0 = set(b.get("members") or []), b.get("at") or 0
        ids = {id(c) for c in mine}
        mine += [c for c in closes if c["item"] in members and c["t"] >= t0 and id(c) not in ids
                 and (c["unit"] is None or not str(c["unit"]).startswith("rm-detached-") or c["unit"] == unit)]
    return mine


def first_edit_tokens(rec, projects=PROJECTS):
    """-> (weighted_v2 tokens of the main-thread turns before the first Edit/Write tool call, None) | ("no edit", None)
    | (None, cause)."""
    import role_launch as RL
    files = [f for f in RL._transcript_files(rec, projects) if os.sep + "subagents" + os.sep not in f]
    if not files:
        return None, "no transcript for session %s" % rec.get("session")
    per, edited = {}, False
    try:
        with open(files[0], encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if '"assistant"' not in line:
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("type") != "assistant" or e.get("isSidechain"):
                    continue
                m = e.get("message") or {}
                c = m.get("content") if isinstance(m.get("content"), list) else []
                if any(isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in EDIT_TOOLS for b in c):
                    edited = True
                    per.pop(m.get("id"), None)   # its earlier lines (text, thinking) are the editing turn, not before it
                    break
                if isinstance(m.get("usage"), dict) and m.get("id"):
                    per[m["id"]] = (m["usage"], m.get("model"))
    except OSError as e:
        return None, "transcript %s: %s" % (files[0], e)
    if not edited:
        return "no edit", None
    if not per:
        return 0, None
    u = RL._sum_usage(per.values())
    if u is None:
        return None, "a usage field in the transcript is not a whole number"
    try:
        return RL.run_tokens({"modelUsage": u["model_usage"]}), None
    except RL.UnknownModel as e:
        return None, str(e)


ROLE_MARKS = (("You are the worker of work bundle", "bundle worker"), ("Shape list item", "workshop shape"),
              ("You are resumed in your own session", "resumed helper"),
              ("This instruction is from the Conductor", "Conductor's hand brief"))


def role_of(unit, runs):
    """The role of the run that acted: rm-role-<role>; a Maturation stage run by RM_CONTROL_STAGE; else the first mark
    its brief carries (ROLE_MARKS), the first roles/<name>.md it names, its launcher; else 'detached helper'."""
    m = re.match(r"rm-role-([a-z_]+)-\d+", unit or "")
    if m:
        return m.group(1)
    if not unit:
        return "no run (a window)"
    rec = (runs or {}).get(unit) or {}
    env = rec.get("env") if isinstance(rec.get("env"), dict) else {}
    if env.get("RM_CONTROL_STAGE"):
        return "maturation %s" % env["RM_CONTROL_STAGE"]
    for k in ("brief_src", "brief_file"):
        try:
            with open(rec.get(k), encoding="utf-8", errors="replace") as f:
                text = f.read(20000)
        except (OSError, TypeError):
            continue
        for mark, role in ROLE_MARKS:
            if mark in text[:4000]:  # cut-ok: a search window for the role mark in a transcript head, no text is stored from it
                return role
        r = re.search(r"roles/([a-z_]+)\.md", text)
        if r:
            return r.group(1).replace("_", " ")
        break
    if rec.get("next_act_owner"):
        return "launched by %s" % rec["next_act_owner"]
    return "detached helper"


def setdowns(events, t0, t1):
    """-> ([set-down rows], program filings count) in [t0, t1)."""
    rows, prog = [], 0
    for e in events:
        t = ep(e.get("ts"))
        if t is None or not (t0 <= t < t1) or e.get("event") not in ("file", "spawn"):
            continue
        nn = e.get("not_now")
        if not isinstance(nn, dict):
            continue
        if not nn.get("class"):
            prog += 1
            continue
        rows.append({"id": e.get("id") or e.get("name"), "ts": e.get("ts"), "t": t, "class": nn.get("class"),
                     "evidence": nn.get("evidence") or "", "unit": e.get("role_unit") or "", "title": e.get("title") or "",
                     "seat": e.get("seat"), "kind": "set-down"})
    return rows, prog


def move_kind(m):
    try:
        a, b = STAGES.index(m.get("from")), STAGES.index(m.get("to"))
    except ValueError:
        return "unknown"
    return "forward" if b > a else "backward"


def waits_naming_conductor(events, now, t0, t1):
    """Open waits whose reason names the Conductor: open now, and filed in the window."""
    last, closed = {}, set()
    for e in events:
        i, k = e.get("id"), e.get("event")
        if not i:
            continue
        if k == "wait":
            last[i] = e
            closed.discard(i)
        elif k in ("unwait",):
            last.pop(i, None)
        elif k in ("close", "drop", "supersede"):
            closed.add(i)
            last.pop(i, None)
    open_now, new = [], 0
    for i, e in last.items():
        if i in closed or not re.search(r"(?i)conductor", str(e.get("reason") or "")):
            continue
        u = ep(e.get("until"))
        if u is not None and u > now:
            open_now.append(i)
            t = ep(e.get("ts"))
            if t is not None and t0 <= t < t1:
                new += 1
    return sorted(open_now), new


def _ratio(tok, n):
    return round(tok / n) if n else None


def _worst(xs):
    return "reopened" if "reopened" in xs else "pending" if "pending" in xs else "stayed"


def kind_numbers(rows, now):
    """rows: the day's runs of one kind -> runs, tickets closed, tokens, tokens per ticket, the headline and its counts.
    The unit is the TICKET: a ticket closed twice (by one run, or by two runs of the kind) counts once, by its worst
    close (reopened, then pending, then stayed)."""
    priced = [r for r in rows if r["tokens"] is not None]
    tok = sum(r["tokens"] for r in priced)
    by = {}
    for r in priced:
        for c in r["closes"]:
            by.setdefault(c["item"], []).append(stayed(c, now))
    st = {i: _worst(v) for i, v in by.items()}
    n = {k: sum(1 for v in st.values() if v == k) for k in ("stayed", "reopened", "pending")}
    pre = [r["first_edit"] for r in rows if isinstance(r["first_edit"], int)]
    why = {}
    for r in rows:
        if r["tokens"] is None:
            k = re.sub(r"'[^']*'", "'…'", str(r.get("unpriced_why") or "no cause"))[:120]  # cut-ok: a grouping key of causes, shown only as a count line; whole causes stay in the rows
            why[k] = why.get(k, 0) + 1
    return {"runs": len(rows), "priced_runs": len(priced), "unpriced_runs": len(rows) - len(priced),
            "unpriced_why": why, "close_events": sum(len(r["closes"]) for r in rows),
            "tickets_closed": len({c["item"] for r in rows for c in r["closes"]}),
            "tickets_closed_by_priced_runs": len(st), "tokens": tok if priced else UNM,
            "tokens_per_ticket_closed": _ratio(tok, len(st)) if priced else UNM,
            "stayed": n["stayed"], "reopened": n["reopened"], "pending": n["pending"],
            "reopened_tickets": sorted(i for i, v in st.items() if v == "reopened"),
            "tokens_per_ticket_stayed_closed": (_ratio(tok, n["stayed"]) if priced and not n["pending"] else
                                                ("pending" if n["pending"] else UNM)),
            "provisional_tokens_per_unreopened_ticket": _ratio(tok, n["stayed"] + n["pending"]) if priced else UNM,
            "first_edit_median": int(statistics.median(pre)) if pre else (UNM if not rows else "none measured"),
            "first_edit_runs": len(pre), "no_edit_runs": sum(1 for r in rows if r["first_edit"] == "no edit"),
            "first_edit_unmeasured": sum(1 for r in rows if r["first_edit"] is None)}


NOTES = {
    "share": "per pipeline and kind: bundle = a bundle record with 2+ members; bundle_of_one = a bundle record with 1 "
             "member; single = every other detached run. Runs are the detached runs that ENDED in the window. closes = "
             "distinct tickets closed by those runs.",
    "tickets": "every efficiency figure is per distinct TICKET: a ticket closed twice counts once, by its worst close "
               "(reopened, then pending, then stayed); close_events counts the close events.",
    "unpriced": "a run with no weighted_v2 figure is unpriced and stays out of every token sum; unpriced_why counts the "
                "causes (a weighted_v1 record needs its model alias's env var to be converted).",
    "efficiency": "efficiency.*.single counts single-ticket runs AND bundles of one together (the comparison is "
                  "multi-member bundles against everything else); efficiency.today.bundle_of_one shows the bundles of "
                  "one alone. headline_window is the 24 hours that ended 3 days before the window's end: its closes are "
                  "old enough to say whether they stayed closed.",
    "first_edit": "weighted tokens of the main-thread turns before the first Edit/Write/NotebookEdit; 'no edit' runs "
                  "made none (not 0 tokens).",
    "deferral.set_downs": "file/spawn events whose not_now carries a class (an agent's words)",
    "deferral.program_filings": "file/spawn events whose not_now carries only a program name: a program filed them, "
                                "so they are not set-downs and are not judged",
    "deferral.runs_ending_with_work_owed": "detached runs that ended in the window whose record has an owed close or a "
                                           "continue plan (left_open_continue) other than none",
    "moves.backward": "a move to an earlier stage, or to the same stage: a road back that opens a new cycle "
                      "(maturation.ROADS_BACK has in_game -> in_game and blind_challenge -> blind_challenge); by design, "
                      "not a defect of the reader",
    "born": "tickets born (distinct file/spawn ids) per ticket closed (distinct close ids; deferral.filed and "
            "deferral.closed count events, so a ticket closed twice makes them larger). day: the whole ledger in the window; by_kind and "
            "bundles: the runs that ended in the window (born = tickets their units filed, any time; closed = their "
            "closes). 'no close' is no ratio. Under 1 the list shrinks by closes; dropped (drop/supersede) shrink it "
            "further and are not in the ratio.",
    "regress": "measure 2: per file a bundle changed (not a tool's record: infrastructure/state/, Transient/, *.jsonl, "
               "DEPLOYED_SHA, *.srchash, *.dll; a bundle record with no unit never ran and has no change), in the 3 days after that change: later fix commits (the item's verb or the first six "
               "words of the description is fix/repair/mend/regression/broke; never a polish: commit), reverts (a subject that starts 'Revert' or a revert word among "
               "the same lead words), reopened member tickets whose commit named the "
               "file, and nightly reds of the file or its selftest_<stem>.py. column: polish (the bundle's change held a "
               "polish: commit), no_polish, before_rule (the change predates the polish: rule, so its polish is NOT "
               "MEASURED). A file younger than 3 days is pending, never clean. ripe_day is the comparison; today is "
               "provisional.",
    "polish": "measure 3: polish: commits in the window after the rule, each classed by the fresh reader's record on its "
              "files in the 3 days after: finding (a code_review flag or a later 'fresh read' commit), read clean (a "
              "clean mark only), no recorded read. 'not measured' = the window predates the rule; 0 is said only after "
              "the probe saw its planted polish: commit.",
    "lines": "a line that makes the monitor speak, with its danger and evidence; line None = no evidence yet, no line "
             "drawn. A crossed line owes the report's '## Lines crossed' section.",
    "live": "per bundle: bundle_live_ran/unrun from the bundle record's live_runs (work_bundle.py live); early_rows and "
            "unrun_rows from the mod's version/in_game files for the members while the bundle lived. 0 and 0 does not "
            "say whether the bundle owed a live check.",
}


def measure(S, t0, t1, now, projects=PROJECTS, transcripts=True):
    """Part 1. S: gather(). -> the day's reading (a dict, JSON-safe)."""
    sources = {k: {"state": v["state"], "cause": v["cause"], "unreadable": v["unreadable"]}
               for k, v in S.items() if isinstance(v, dict) and "state" in v}
    R = {"window": {"since": iso(t0), "until": iso(t1)}, "made": iso(now), "sources": sources, "unit": "weighted_v2",
         "notes": NOTES}
    ev = S["ledger"]["value"]
    runs = S["runs"]["value"]
    bundles = S["bundles"]["value"]
    titles = item_title(ev or [])
    closes = closes_index(ev) if ev is not None else None
    ub = unit_bundles(bundles) if bundles is not None else {}

    def day_rows(t_lo, t_hi):
        rows = []
        for u, rec in sorted((runs or {}).items()):
            e = ep(rec.get("ended"))
            if e is None or not (t_lo <= e < t_hi):
                continue
            b = bundle_of(rec, ub, bundles)
            tok, why = tokens_of(rec)
            fe = (None, "not read") if not transcripts else first_edit_tokens(rec, projects)
            rows.append({"unit": u, "item": rec.get("item"), "kind": kind_of(rec, ub, bundles),
                         "bundle": b["id"] if b else None, "system": b.get("system") if b else None,
                         "pipeline": pipeline_of(rec, b, titles, S["mods"]), "tokens": tok, "unpriced_why": why,
                         "closes": run_closes(rec, b, closes) if closes is not None else [],
                         "first_edit": fe[0], "first_edit_why": fe[1], "result": rec.get("result"),
                         "mod": mod_of(rec.get("item"), titles.get(rec.get("item")), S["mods"]),
                         "at": rec.get("at"), "ended": e, "model": rec.get("model")})
        return rows

    if runs is None or closes is None:
        why = S["runs"]["cause"] if runs is None else S["ledger"]["cause"]
        R["share"] = R["efficiency"] = {"state": CNL, "cause": why}
        rows = []
    else:
        rows = day_rows(t0, t1)
        running = sum(1 for rec in runs.values() if ep(rec.get("ended")) is None and rec.get("status") == "running")
        share = {"state": "measured", "still_running": running}
        for pl in ("maturation", "workshop"):
            share[pl] = {}
            for k in ("bundle", "bundle_of_one", "single"):
                g = [r for r in rows if r["pipeline"] == pl and r["kind"] == k]
                priced = [r["tokens"] for r in g if r["tokens"] is not None]
                share[pl][k] = {"runs": len(g), "closes": len({c["item"] for r in g for c in r["closes"]}),
                                "tokens": sum(priced) if priced or not g else UNM,   # all unpriced: never 0
                                "unpriced": len(g) - len(priced)}
        R["share"] = share
        ripe = day_rows(t0 - STAY_DAYS * DAY, t1 - STAY_DAYS * DAY)
        R["efficiency"] = {
            "state": "measured",
            "today": {"bundle": kind_numbers([r for r in rows if r["kind"] == "bundle"], now),
                      "single": kind_numbers([r for r in rows if r["kind"] != "bundle"], now),
                      "bundle_of_one": kind_numbers([r for r in rows if r["kind"] == "bundle_of_one"], now)},
            "headline_window": {"since": iso(t0 - STAY_DAYS * DAY), "until": iso(t1 - STAY_DAYS * DAY),
                                "bundle": kind_numbers([r for r in ripe if r["kind"] == "bundle"], now),
                                "single": kind_numbers([r for r in ripe if r["kind"] != "bundle"], now)},
            "baseline": baseline(S, rows, bundles, ub, titles, closes, now),
            "first_bundle": iso(min(multi)) if (multi := [b["at"] for b in bundles.values() if b.get("at")
                                                          and len(b.get("members") or []) >= 2]) else None}
        R["runs"] = [{k: v for k, v in r.items() if k != "closes"} | {"closes": [c["item"] for c in r["closes"]]}
                     for r in rows]
    rows_prev = day_rows(t0 - DAY, t0) if runs is not None and closes is not None else None
    R["born"], R["lines"], R["regress"], R["polish"] = polish_watch(
        S, rows if runs is not None and closes is not None else None, rows_prev, closes, t0, t1, now)
    # stage moves
    mv = S["moves"]["value"]
    if mv is None:
        R["moves"] = {"state": CNL, "cause": S["moves"]["cause"]}
    else:
        day = [m for m in mv if t0 <= m["t"] < t1]
        per = {}
        for m in day:
            per.setdefault(m["mod"], {"forward": 0, "backward": 0, "unknown": 0})[move_kind(m)] += 1
        R["moves"] = {"state": "measured", "per_mod": per,
                      "backward": [{k: m.get(k) for k in ("mod", "from", "to", "at", "by", "unit", "why")}
                                   for m in day if move_kind(m) == "backward"]}
    # deferral
    if ev is None:
        R["deferral"] = {"state": CNL, "cause": S["ledger"]["cause"]}
    else:
        sd, prog = setdowns(ev, t0, t1)
        for r in sd:
            r["role"] = role_of(r["unit"], runs)
        by_class, by_role = {}, {}
        for r in sd:
            by_class[r["class"]] = by_class.get(r["class"], 0) + 1
            by_role[r["role"]] = by_role.get(r["role"], 0) + 1
        waits, new_waits = waits_naming_conductor(ev, now, t0, t1)
        day_ev = [e for e in ev if ep(e.get("ts")) is not None and t0 <= ep(e["ts"]) < t1]
        left = [e.get("id") for e in day_ev if e.get("event") == "note" and str(e.get("text") or "").lstrip()
                .startswith("LEFT OPEN:")]
        owed = ([u for u, rec in (runs or {}).items() if ep(rec.get("ended")) is not None and t0 <= ep(rec["ended"]) < t1
                 and (str(rec.get("owed_close") or "").strip() or (rec.get("continue_plan") or {}).get("act")
                      not in (None, "none"))] if runs is not None else None)
        R["deferral"] = {"state": "measured", "set_downs": len(sd), "by_class": by_class, "by_role": by_role,
                         "program_filings": prog, "rows": [{k: v for k, v in r.items() if k != "t"} for r in sd],
                         "waits_naming_conductor_open": len(waits), "waits_naming_conductor_new": new_waits,
                         "waits_items": waits, "left_open_notes": len(left), "left_open_items": sorted(set(left)),
                         "runs_ending_with_work_owed": UNM if owed is None else len(owed),
                         "filed": sum(1 for e in day_ev if e.get("event") in ("file", "spawn")),
                         "closed": sum(1 for e in day_ev if e.get("event") == "close")}
    R["live"] = live_work(S, t0, t1)
    return R


def homes_of(events):
    """-> {item: its latest home} from the ledger's `home` events (closed items keep theirs)."""
    out = {}
    for e in events or []:
        if e.get("event") == "home" and e.get("id") and e.get("home"):
            out[e["id"]] = e["home"]
    return out


def baseline(S, rows, bundles, ub, titles, closes, now):
    """For each multi-member bundle system of the day: the single-ticket runs of the same system in the 14 days before
    its first bundle. A mod system (mod:X) takes the runs whose item names the mod (item_identity.named_mod) or whose
    item's home is mod:X; any other home takes the runs whose item's home (the ledger's `home` events) is that home."""
    out = {}
    runs = S["runs"]["value"] or {}
    homes = homes_of(S["ledger"]["value"])
    systems = sorted({r["system"] for r in rows if r["kind"] == "bundle" and r["system"]})
    for sysname in systems:
        first = min((b["at"] for b in bundles.values() if b.get("system") == sysname and b.get("at")
                     and len(b.get("members") or []) >= 2), default=None)   # its first bundle: 2+ members
        if first is None:
            out[sysname] = {"state": CNL, "cause": "no bundle record of %s with 2+ members has an `at`" % sysname}
            continue
        mod = sysname[4:] if sysname.startswith("mod:") else None
        sel = []
        for u, rec in runs.items():
            e = ep(rec.get("ended"))
            if e is None or not (first - BASELINE_DAYS * DAY <= e < first) or kind_of(rec, ub, bundles) == "bundle":
                continue
            it = rec.get("item")
            if homes.get(it) != sysname and not (mod and mod_of(it, titles.get(it), S["mods"]) == mod):
                continue
            tok, _w = tokens_of(rec)
            sel.append({"tokens": tok, "unpriced_why": _w, "closes": run_closes(rec, None, closes),
                        "first_edit": "not read"})
        out[sysname] = dict(kind_numbers(sel, now), state="measured", since=iso(first - BASELINE_DAYS * DAY),
                            until=iso(first))
    return out


def live_work(S, t0, t1):
    """For each bundle with a run in or after the window start: live checks run and UNRUN, from its record's live_runs
    and the mod's early_rows/unrun rows of its members while it lived."""
    b, lv = S["bundles"]["value"], S["live"]["value"]
    if b is None:
        return {"state": CNL, "cause": S["bundles"]["cause"]}
    out = {}
    for bid, rec in sorted(b.items()):
        units = rec.get("units") or []
        if not units or max(u.get("at") or 0 for u in units) < t0 - DAY and (rec.get("at") or 0) < t0:
            continue
        lr = rec.get("live_runs") or []
        row = {"members": len(rec.get("members") or []), "member_ids": list(rec.get("members") or []),
               "state": rec.get("state"),
               "bundle_live_ran": sum(1 for x in lr if not x.get("unrun")),
               "bundle_live_unrun": sum(1 for x in lr if x.get("unrun"))}
        if lv is None:
            row["mod_rows"] = CNL + ": " + str(S["live"]["cause"])
        else:
            mem, lo = set(rec.get("members") or []), rec.get("at") or 0
            for kind in ("early", "unrun"):
                mine = [x for x in lv[kind] if x.get("item") in mem]
                ts = [ep(x.get("at") or x.get("ts")) for x in mine]
                row[kind + "_rows"] = sum(1 for t in ts if t is not None and t >= lo)
                row[kind + "_rows_undated"] = sum(1 for t in ts if t is None)
        out[bid] = row
    return {"state": "measured", "bundles": out}



# ------------------------------------------------------------------------------------------------ the polish watch --
# Item RIMMANDRAKE_WATCH_POLISH_FOR_NEW_BUGS_HE_FEARS_THE_OLD_NOISE (the owner, 2026-11-25 12:41 PM PST: "is the code
# becoming buggier due to the Polish inclusions?"). Three measures, no model call: tickets born per ticket closed; the
# later fixes, reverts, reopened tickets and nightly reds on each file a bundle changed, split by polish; the polish
# changes and the fresh reader's records on them. Page: boundary.md §The polish watch.

# The commit that made `polish:` the subject of every polish change (CLAUDE.md §Touching code has a cost), b39aa9f4e1,
# landed on origin/main 2026-11-25 2:54 PM PST (its committer time). A polish change before it had no such subject, so
# a window before it reads "not measured", never 0.
POLISH_RULE_SHA = "b39aa9f4e1"
POLISH_RULE_T = 1795647287.0
REGRESS_DAYS = 3               # the owner's item: a fix, revert, reopen or red "within 3 days" of the bundle's change
POLISH_RX = re.compile(r"^\s*polish:", re.I)
REVERT_WORDS = frozenset("revert reverts reverted".split())   # git revert's own subject starts "Revert"
FIX_WORDS = frozenset("fix fixes fixed repair repairs repaired mend mends mended regression broke broken".split())
FIX_LEAD_WORDS = 6             # a fix says so early: "ID: fix the crash", "ID: fresh-reader fixes: ..." (measured 2026-11-25:
                               # "fix" anywhere in a long subject matched prose such as "where it can fix")
FRESH_RX = re.compile(r"\bfresh[ -]?read", re.I)
SKIP_SUBJECT = re.compile(r"^\s*(ledger:|chore\(sync\))")          # the ledger's own commits and the hourly sweep
RECORD_PATHS = ("infrastructure/state/", "Transient/")             # records written by tools, not code a run changed
RECORD_NAMES = re.compile(r"(\.jsonl|/DEPLOYED_SHA|\.srchash|\.dll)$")  # appended run records and build stamps
PUB_RX = re.compile(r"PUBLISHED ([0-9a-f]{40})")
REVIEWS = os.path.join(REPO, "infrastructure", "state", "code_review")
COLUMNS = ("polish", "no_polish", "before_rule")
LINES_SECTION = "## Lines crossed"
# Each line that makes the monitor speak, with the danger it guards and the evidence for its number (boundary.md).
LINES = {
    "bundle_born_per_closed": {
        "line": 1.0, "days": 2,
        "danger": "the old ticket trap: bundle runs, now taking polish, file more tickets than they close, so the list "
                  "grows from its own work",
        "evidence": "1 by arithmetic: over 1, more tickets enter than leave by close. Two days: the Conductor's brief "
                    "(2026-11-25) named the line 'over 1 for two days'; one day of bundles is thin (2 bundle runs on "
                    "2026-11-25). The whole ledger read over 1 on 13 of the 25 days of 2026-11-01..25 (measured "
                    "2026-11-25), so the day's ratio alone is no line."},
    "regress": {"line": None, "why": "no evidence yet for what share of regressed files is normal: the first file "
                                     "after the polish: rule ripens 2026-11-28; the first ripe comparison is the "
                                     "daily run of 2026-11-29"},
    "polish": {"line": None, "why": "no evidence yet: the polish: subject began 2026-11-25 2:54 PM PST"},
}


def is_polish(subject):
    return bool(POLISH_RX.match(subject or ""))


def is_record(path):
    return path.startswith(RECORD_PATHS) or bool(RECORD_NAMES.search(path))


def _lead_words(subject):
    """The words a commit says what it is with: the first three words of its item id (before the colon) and the first
    FIX_LEAD_WORDS words of its description."""
    head, sep, desc = (subject or "").partition(": ")
    if not sep or not re.fullmatch(r"[A-Z][A-Z0-9_]+", head.strip()):
        head, desc = "", subject or ""
    return [w.lower() for w in head.strip().split("_")[:3]] + [w.lower() for w in re.findall(r"[A-Za-z]+", desc)
                                                                [:FIX_LEAD_WORDS]]


def is_revert(subject):
    return bool(re.match(r"\s*Revert\b", subject or "")) or any(w in REVERT_WORDS for w in _lead_words(subject))


def is_fix(subject):
    """A fix commit: a fix word among its lead words (_lead_words). A polish: commit and a revert are never a fix."""
    return not is_polish(subject) and not is_revert(subject) and any(w in FIX_WORDS for w in _lead_words(subject))


def read_commits(repo, since):
    """-> src([{sha, t, subject, files}]) of the commits since `since` (epoch), oldest first, or could not look."""
    try:
        r = subprocess.run(["git", "-C", repo, "log", "--no-merges", "--since=%s" % iso(since),
                            "--format=%x1e%H%x1f%ct%x1f%s", "--name-only"], capture_output=True, text=True,
                           timeout=TB.CALL_S)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        return src(None, CNL, "git log in %s: %s" % (repo, e))
    if r.returncode:
        return src(None, CNL, "git log in %s exited %d: %s" % (repo, r.returncode, fulltext.fit((r.stderr or "").strip(), 200)))
    out, bad = [], []
    for block in r.stdout.split("\x1e")[1:]:
        head, _, rest = block.partition("\n")
        parts = head.split("\x1f")
        if len(parts) != 3 or not parts[1].isdigit():
            bad.append(head[:60])
            continue
        out.append({"sha": parts[0], "t": float(parts[1]), "subject": parts[2],
                    "files": [f for f in rest.splitlines() if f.strip()]})
    out.sort(key=lambda c: c["t"])
    return src(out, bad=bad)


def polish_probe(reader=None):
    """-> (True, None) when the commit reader sees the probe's one planted `polish:` commit in a throwaway repo (and only
    it, with its file); else (False, cause). A day with no polish change reads 0 only after this passes."""
    import shutil
    import tempfile
    reader = reader or read_commits
    d = tempfile.mkdtemp(prefix="wbm_polish_probe_")
    env = dict(os.environ, GIT_AUTHOR_NAME="probe", GIT_AUTHOR_EMAIL="probe@invalid", GIT_COMMITTER_NAME="probe",
               GIT_COMMITTER_EMAIL="probe@invalid")
    try:
        def g(*a):
            subprocess.run(["git", "-C", d, "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *a],
                           check=True, capture_output=True, env=env, timeout=TB.CALL_S)  # budget: class=call
        g("init", "-q")
        for name, subject in (("a.py", "PROBE_PLANT_ONE_CHANGE_ONLY: a change"),
                              ("b.py", "polish: PROBE_PLANT_ONE_CHANGE_ONLY: the probe's planted polish change")):
            with open(os.path.join(d, name), "w") as f:
                f.write(name + "\n")
            g("add", name)
            g("commit", "-q", "--no-verify", "-m", subject)
        got = reader(d, time.time() - DAY)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "the probe could not make its repo: %s" % e
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if got.get("state") != "measured":
        return False, "the probe's reader could not look: %s" % got.get("cause")
    cs = got["value"] or []
    pol = [c for c in cs if is_polish(c["subject"])]
    if len(cs) != 2 or len(pol) != 1 or pol[0]["files"] != ["b.py"]:
        return False, "the probe saw %d of its 1 planted polish: commit (%d of its 2 commits)" % (len(pol), len(cs))
    return True, None


def read_nights(path=None):
    """The nightly selftest log (known_reds.nights): [{t, reds: {test path}}], whole nights only."""
    import known_reds as KR
    p = path or str(KR.log_path())
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            ns = KR.nights(f.read())
    except OSError as e:
        return src(None, CNL, "the nightly log %s: %s" % (p, e))
    if not ns:
        return src(None, CNL, "the nightly log %s holds no whole night" % p)
    return src([{"t": float(n["t"]), "reds": set(n["reds"])} for n in ns])


def read_reviews(d=REVIEWS):
    """The fresh reader's records (code_review_status.py): marks [{path, t, verdict}] from code_review/<SEAT>.jsonl and
    flags [{path, t, why}] from code_review/flags/<SEAT>.jsonl."""
    if not os.path.isdir(d):
        return src(None, CNL, "the review record folder %s does not exist" % d)
    out, bad = {"marks": [], "flags": []}, []
    for kind, pat in (("marks", "*.jsonl"), ("flags", os.path.join("flags", "*.jsonl"))):
        for p in sorted(glob.glob(os.path.join(d, pat))):
            with open(p, encoding="utf-8", errors="replace") as f:
                for ln in f:
                    try:
                        e = json.loads(ln)
                    except ValueError:
                        if ln.strip():
                            bad.append(os.path.basename(p))
                        continue
                    t = ep(e.get("ts")) if isinstance(e, dict) else None
                    if t is None or not e.get("path"):
                        continue
                    if kind == "flags" and e.get("event") == "flag":
                        out["flags"].append({"path": e["path"], "t": t, "why": fulltext.fit(str(e.get("why") or ""), 200)})
                    elif kind == "marks":
                        out["marks"].append({"path": e["path"], "t": t, "verdict": e.get("verdict")})
    return src(out, bad=bad)


def read_published(runs, bundles, since, projects=PROJECTS):
    """-> src({unit: [sha]}): the shas each bundle unit printed as `PUBLISHED <sha>` in its transcript (bundles launched
    since `since`). A unit whose transcript cannot be read is named in `unreadable`; its commits are found by subject."""
    import role_launch as RL
    out, blind = {}, []
    for b in (bundles or {}).values():
        if (b.get("at") or 0) < since:
            continue
        for u in b.get("units") or []:
            unit = u.get("unit") if isinstance(u, dict) else None
            rec = (runs or {}).get(unit)
            files = RL._transcript_files(rec, projects) if rec else []
            if not files:
                blind.append(str(unit))
                continue
            shas = set()
            for fp in files:
                try:
                    with open(fp, encoding="utf-8", errors="replace") as f:
                        for ln in f:
                            if "PUBLISHED " in ln:
                                shas.update(PUB_RX.findall(ln))
                except OSError:
                    blind.append(str(unit))
            out[unit] = sorted(shas)
    return src(out, bad=blind)


def bundle_commits(b, runs, published, commits, now):
    """The commits of one bundle: a sha one of its units printed as PUBLISHED, or a commit in the bundle's life (launch
    to 5 minutes after its last unit ended) whose subject names a member. Ledger and sweep commits are not its changes.
    A record with no unit never ran (launch_failed, replaced, NO BUNDLE): it has no life and no commit."""
    units = [u.get("unit") for u in b.get("units") or [] if isinstance(u, dict)]
    if not units:
        return []
    shas = {x for u in units for x in (published or {}).get(u) or []}
    ends = [ep(((runs or {}).get(u) or {}).get("ended")) for u in units]
    hi = now if (not ends or any(e is None for e in ends)) else max(ends) + 300
    lo = b.get("at") or 0
    members = sorted({m for m in b.get("members") or [] if m}, key=len, reverse=True)
    rx = re.compile(r"(?<![A-Z0-9_])(%s)(?![A-Z0-9_])" % "|".join(map(re.escape, members))) if members else None
    return [c for c in commits if not SKIP_SUBJECT.match(c["subject"])
            and (c["sha"] in shas or (rx is not None and lo <= c["t"] <= hi and rx.search(c["subject"])))]


def red_matches(path, test):
    """A nightly red is on `path` when the red test is the file itself or its selftest (selftest_<stem>.py)."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return test == path or os.path.basename(test) == "selftest_%s.py" % stem


def regress_rows(bundles, runs, published, commits, nights, closes, t_lo, t_hi, now, rule_t=POLISH_RULE_T):
    """Measure 2. One row per (bundle, file) whose bundle change ended in [t_lo, t_hi): its column (polish, no_polish, or
    before_rule when a commit of that change predates the polish: rule) and, in the 3 days after the change, the later
    fix commits, reverts, reopened member tickets and nightly reds on the file. nights None: reds could not look."""
    rows = []
    for bid, b in sorted((bundles or {}).items()):
        mine = bundle_commits(b, runs, published, commits, now)
        if not mine:
            continue
        own = {c["sha"] for c in mine}
        members = set(b.get("members") or [])
        reopened_members = {c["item"] for c in (closes or []) if c["item"] in members and c["t"] >= (b.get("at") or 0)
                            and stayed(c, now) == "reopened"}
        per = {}
        for c in mine:
            for f in c["files"]:
                if not is_record(f):
                    per.setdefault(f, []).append(c)
        for f, cs in sorted(per.items()):
            tch = max(c["t"] for c in cs)
            if not (t_lo <= tch < t_hi):
                continue
            first = min(c["t"] for c in cs)
            col = "before_rule" if first < rule_t else ("polish" if any(is_polish(c["subject"]) for c in cs)
                                                         else "no_polish")
            hi = tch + REGRESS_DAYS * DAY
            later = [c for c in commits if c["sha"] not in own and tch < c["t"] <= hi and f in c["files"]
                     and not SKIP_SUBJECT.match(c["subject"])]
            reverts = [c["sha"][:10] for c in later if is_revert(c["subject"])]
            fixes = [c["sha"][:10] for c in later if is_fix(c["subject"])]
            named = {m for m in members for c in cs if re.search(r"(?<![A-Z0-9_])%s(?![A-Z0-9_])" % re.escape(m),
                                                                 c["subject"])}
            if nights is None:
                reds, seen = None, None
            else:
                ns = [n for n in nights if tch < n["t"] <= hi]
                reds = [iso(n["t"]) for n in ns if any(red_matches(f, t) for t in n["reds"])]
                seen = len(ns)
            rows.append({"bundle": bid, "members": len(members), "file": f, "column": col, "changed": iso(tch),
                         "state": "ripe" if now >= hi else "pending", "fixes": fixes, "reverts": reverts,
                         "reopened": sorted(named & reopened_members), "reds": reds, "nights_seen": seen,
                         "polish_commits": [c["sha"][:10] for c in cs if is_polish(c["subject"])]})
    return rows


def regressed(r):
    return bool(r["fixes"] or r["reverts"] or r["reopened"] or r["reds"])


def regress_summary(rows):
    """Per column: files, ripe files and how many regressed, pending files and how many regressed so far, events by kind.
    A pending file is never counted clean; reds_blind counts rows whose nightly reds could not be read."""
    out = {}
    for col in COLUMNS:
        rs = [r for r in rows if r["column"] == col]
        ripe = [r for r in rs if r["state"] == "ripe"]
        pend = [r for r in rs if r["state"] == "pending"]
        out[col] = {"files": len(rs), "ripe": len(ripe), "ripe_regressed": sum(1 for r in ripe if regressed(r)),
                    "pending": len(pend), "pending_regressed_so_far": sum(1 for r in pend if regressed(r)),
                    "events": {"fix": sum(len(r["fixes"]) for r in rs), "revert": sum(len(r["reverts"]) for r in rs),
                               "reopened": sum(len(r["reopened"]) for r in rs),
                               "red": sum(len(r["reds"] or []) for r in rs)}}
    out["reds_blind"] = sum(1 for r in rows if r["reds"] is None)
    return out


def polish_numbers(commits, bundle_of_sha, reviews, t_lo, t_hi, now, probe, rule_t=POLISH_RULE_T):
    """Measure 3. The `polish:` commits in [t_lo, t_hi) after the rule, each classed by the fresh reader's record on its
    files in the 3 days after it: finding (a code_review flag, or a later commit on the file whose subject names a fresh
    read), read clean (only a clean mark), no recorded read. Before the rule: not measured; a failed probe: could not
    look."""
    if t_hi <= rule_t:
        return {"state": "not measured", "cause": "the window ends before the polish: rule landed (%s, %s): a polish "
                                                  "change then had no polish: subject" % (POLISH_RULE_SHA, pac(rule_t))}
    if commits is None:
        return {"state": CNL, "cause": "the commits could not be read"}
    if not probe or not probe[0]:
        return {"state": CNL, "cause": (probe or (None, "the probe did not run"))[1]}
    lo = max(t_lo, rule_t)
    rv = reviews["value"] if (reviews or {}).get("state") == "measured" else None
    rows = []
    for c in commits:
        if not (lo <= c["t"] < t_hi) or not is_polish(c["subject"]):
            continue
        files = [f for f in c["files"] if not is_record(f)]
        hi = c["t"] + REGRESS_DAYS * DAY
        flags = [x for x in rv["flags"] if x["path"] in files and c["t"] < x["t"] <= hi] if rv is not None else []
        marks = ([x for x in rv["marks"] if x["path"] in files and c["t"] < x["t"] <= hi and x.get("verdict") == "clean"]
                 if rv is not None else [])
        fr = [d["sha"][:10] for d in commits if d["sha"] != c["sha"] and c["t"] < d["t"] <= hi
              and set(d["files"]) & set(files) and FRESH_RX.search(d["subject"])]
        read = ("finding" if flags or fr else "read clean" if marks else
                "no recorded read" if rv is not None else CNL)
        rows.append({"sha": c["sha"][:10], "at": iso(c["t"]), "subject": fulltext.fit(c["subject"], 160), "files": files,
                     "bundle": (bundle_of_sha or {}).get(c["sha"]), "read": read, "significant": len(flags),
                     "fresh_read_commits": fr})
    return {"state": "measured", "since": iso(lo), "until": iso(t_hi), "partial": t_lo < rule_t,
            "reviews": "measured" if rv is not None else "%s: %s" % (CNL, (reviews or {}).get("cause")),
            "changes": len(rows), "in_bundles": sum(1 for r in rows if r["bundle"]),
            "in_other_runs": sum(1 for r in rows if not r["bundle"]),
            "with_finding": sum(1 for r in rows if r["read"] == "finding"),
            "significant": sum(1 for r in rows if r["significant"]),
            "read_clean": sum(1 for r in rows if r["read"] == "read clean"),
            "no_recorded_read": sum(1 for r in rows if r["read"] == "no recorded read"), "rows": rows}


def _ratio2(born, closed):
    return round(born / closed, 2) if closed else "no close"


def born_numbers(ev, rows, t0, t1):
    """Measure 1. Tickets born (file/spawn ids) per ticket closed (close ids): the day over the whole ledger; per kind
    and per bundle over the runs that ended in the window (born = the tickets their units filed, closed = their closes).
    A group with no close reads "no close", never a ratio; drops and supersedes are counted beside, not in the ratio."""
    day = [e for e in ev if ep(e.get("ts")) is not None and t0 <= ep(e["ts"]) < t1]
    born = {e.get("id") or e.get("name") for e in day if e.get("event") in ("file", "spawn")}
    closed = {e.get("id") for e in day if e.get("event") == "close"}
    dropped = {e.get("id") for e in day if e.get("event") in ("drop", "supersede")}
    by_unit = {}
    for e in ev:
        if e.get("event") in ("file", "spawn") and e.get("role_unit"):
            by_unit.setdefault(e["role_unit"], set()).add(e.get("id") or e.get("name"))
    out = {"state": "measured", "day": {"born": len(born), "closed": len(closed), "dropped": len(dropped),
                                        "ratio": _ratio2(len(born), len(closed))}}
    if rows is None:
        out["by_kind"] = out["bundles"] = {"state": CNL, "cause": "the runs could not be read"}
        return out

    def group(rs):
        b = set().union(*[by_unit.get(r["unit"], set()) for r in rs]) if rs else set()
        c = {c["item"] for r in rs for c in r["closes"]}
        return {"runs": len(rs), "born": len(b), "closed": len(c), "ratio": _ratio2(len(b), len(c))}
    out["by_kind"] = {"bundle": group([r for r in rows if r["kind"] == "bundle"]),
                      "bundle_of_one": group([r for r in rows if r["kind"] == "bundle_of_one"]),
                      "single": group([r for r in rows if r["kind"] == "single"])}
    out["bundles"] = {bid: group([r for r in rows if r["bundle"] == bid])
                      for bid in sorted({r["bundle"] for r in rows if r["bundle"]})}
    return out


def lines_of(born, born_prev):
    """-> {name: the line, its reading and whether it is crossed}. A group is over the born line when it filed tickets
    and closed none, or filed more than LINE times its closes."""
    out = {k: dict(v) for k, v in LINES.items()}
    L = out["bundle_born_per_closed"]

    def over(g):
        return g["born"] > 0 and (g["closed"] == 0 or g["born"] / g["closed"] > L["line"])
    try:
        g, p = born["by_kind"]["bundle"], born_prev["by_kind"]["bundle"]
        L.update(today=g["ratio"], day_before=p["ratio"], crossed=over(g) and over(p))
    except (KeyError, TypeError):
        L.update(today=UNM, day_before=UNM, crossed=None)
    for k in ("regress", "polish"):
        out[k]["crossed"] = None
    return out


def polish_watch(S, rows, rows_prev, closes, t0, t1, now, probe_fn=None):
    """The three measures and their lines -> (born, lines, regress, polish), each a JSON-safe dict."""
    ev = S["ledger"]["value"]
    if ev is None:
        born = {"state": CNL, "cause": S["ledger"]["cause"]}
        lines = lines_of(born, born)
    else:
        born = born_numbers(ev, rows, t0, t1)
        lines = lines_of(born, born_numbers(ev, rows_prev, t0 - DAY, t0))
    cm, nt = S.get("commits") or src(None, CNL, "not gathered"), S.get("nights") or src(None, CNL, "not gathered")
    bundles, runs = S["bundles"]["value"], S["runs"]["value"]
    pub = (S.get("published") or src({}))["value"] or {}
    windows = {"ripe_day": (t0 - REGRESS_DAYS * DAY, t1 - REGRESS_DAYS * DAY), "today": (t0, t1)}
    if cm["value"] is None or bundles is None or closes is None:
        why = cm["cause"] if cm["value"] is None else (S["bundles"]["cause"] if bundles is None else S["ledger"]["cause"])
        regress = {"state": CNL, "cause": why}
        bos = {}
    else:
        regress = {"state": "measured", "nights": nt["state"] if nt["value"] is not None else "%s: %s" % (CNL, nt["cause"]),
                   "transcripts_unread": len((S.get("published") or src({}))["unreadable"])}
        for w, (lo, hi) in windows.items():
            rs = regress_rows(bundles, runs, pub, cm["value"], nt["value"], closes, lo, hi, now)
            regress[w] = {"since": iso(lo), "until": iso(hi), "summary": regress_summary(rs),
                          "regressed_rows": [r for r in rs if regressed(r)]}
        bos = {c["sha"]: bid for bid, b in bundles.items() for c in bundle_commits(b, runs, pub, cm["value"], now)}
    probe = (probe_fn or polish_probe)() if cm["value"] is not None and t1 > POLISH_RULE_T else None
    polish = {w: polish_numbers(cm["value"], bos, S.get("reviews"), lo, hi, now, probe) for w, (lo, hi) in windows.items()}
    return born, lines, regress, polish


# ------------------------------------------------------------------------------------------------ part 2 --------

def transcript_of(unit, runs, roles, projects=PROJECTS):
    """-> (main transcript path, brief text) or (None, cause)."""
    import role_launch as RL
    rec = (runs or {}).get(unit)
    sid = None
    if rec:
        sid = rec.get("session")
    elif roles and unit in roles:
        sid = roles[unit].get("session_id")
    if not sid:
        return None, "no run record with a session for %r" % unit
    files = [f for f in RL._transcript_files({"session": sid}, projects) if os.sep + "subagents" + os.sep not in f]
    return (files[0], None) if files else (None, "no transcript for session %s" % sid)


def excerpt(path, before_t, chars=EXCERPT_CHARS):
    """-> (the brief's head, the run's acts before `before_t` as text, at most `chars` from the end)."""
    acts, brief = [], ""
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("isSidechain"):
                continue
            t = ep(e.get("timestamp"))
            if t is not None and t >= before_t:
                break
            m = e.get("message") or {}
            c = m.get("content")
            if e.get("type") == "user" and not brief and isinstance(c, str):
                brief = c[:6000]  # cut-ok: a judge prompt piece; danger: a bundle brief of tens of thousands of characters crowds the transcript out of the judge context; the whole transcript stays on disk
                continue
            for b in c if isinstance(c, list) else []:
                if not isinstance(b, dict):
                    continue
                ty = b.get("type")
                if ty == "text" and e.get("type") == "assistant":
                    acts.append("ASSISTANT: " + b["text"][:1500])  # cut-ok: a judge prompt piece; danger: whole transcript crowds the judge context; whole text stays in the transcript file
                elif ty == "text" and e.get("type") == "user" and not brief:
                    brief = b["text"][:6000]  # cut-ok: a judge prompt piece; danger: see the brief cut above
                elif ty == "tool_use":
                    inp = b.get("input") or {}
                    what = inp.get("command") or inp.get("file_path") or inp.get("pattern") or json.dumps(inp)[:300]  # cut-ok: a judge prompt piece; danger: a tool input of any size crowds the judge context
                    acts.append("TOOL %s: %s" % (b.get("name"), str(what)[:800]))  # cut-ok: a judge prompt piece; danger: see above
                elif ty == "tool_result":
                    cc = b.get("content")
                    s = cc if isinstance(cc, str) else " ".join(x.get("text", "") for x in cc or [] if isinstance(x, dict))
                    acts.append("RESULT: " + s[:400])  # cut-ok: a judge prompt piece; danger: a tool result of megabytes crowds the judge context
    text = "\n".join(acts)
    return brief, text[-chars:]


def judge_prompt(row, brief, acts, template=None, transcript="read"):
    template = template or open(JUDGE_BRIEF, encoding="utf-8").read()
    state = ("(the transcript was read)" if transcript == "read" else
             "(the transcript could not be read: %s)" % transcript)
    return (template.replace("{KIND}", row.get("kind", "set-down")).replace("{TRANSCRIPT_STATE}", state)
            .replace("{TICKET}", "%s\n%s" % (row.get("id"), row.get("title") or ""))
            .replace("{REASON}", "%s: %s" % (row.get("class") or "", row.get("evidence") or row.get("why") or ""))
            .replace("{BRIEF}", brief or "(the brief was not found in the transcript)")
            .replace("{ACTS}", acts or "(no act before this point)"))


def call_model(prompt, tier, timeout, name, runner=None):
    """One headless `claude -p` through claude_bounded.sh (the door rm-findings-judge uses), the prompt on stdin, no
    tools, no budget flag. The model is the tier's id from the environment (role_launch.launch_model). -> (result
    text or None, cause or None, weighted tokens or None, seconds)."""
    import role_launch as RL
    argv = [CLAUDE_BOUNDED, "-p", "--model", RL.launch_model(tier), "--output-format", "json", "--tools", "",
            "--no-session-persistence", *JT.title_args(name)] + EF.effort_args(tier)
    cwd = out_dir(create=True)
    t = time.time()
    try:
        r = (runner or subprocess.run)(argv, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return None, "timed out after %d s (hang guard)" % timeout, None, time.time() - t
    sec = time.time() - t
    try:
        res = json.loads(r.stdout or "")
    except ValueError:
        return None, "exit %s, no JSON result: %s" % (r.returncode, fulltext.fit((r.stderr or "") + (r.stdout or ""), 300, tail=True)), \
            None, sec
    try:
        tok = RL.run_tokens(res, tier)
    except RL.UnknownModel:
        tok = None
    if r.returncode or res.get("is_error"):
        return None, "exit %s: %s" % (r.returncode, fulltext.fit(str(res.get("result") or res.get("subtype")), 300)), tok, sec
    return str(res.get("result") or ""), None, tok, sec


def parse_verdict(text):
    """-> {verdict, evidence, cause} from the judge's last JSON line, or None."""
    for ln in reversed((text or "").strip().splitlines()):
        ln = ln.strip().strip("`")
        if ln.startswith("{"):
            try:
                v = json.loads(ln)
            except ValueError:
                continue
            if v.get("verdict") in VERDICTS:
                return {"verdict": v["verdict"], "evidence": str(v.get("evidence") or ""),
                        "cause": str(v.get("cause") or "")}
    return None


def judge_row(row, runs, roles, projects=PROJECTS, caller=None):
    """One judge call on one set-down or backward move. -> the row's verdict record (never raises)."""
    out = {"id": row.get("id"), "ts": row.get("ts"), "kind": row.get("kind"), "unit": row.get("unit"),
           "class": row.get("class"), "role": row.get("role")}
    path, why = transcript_of(row.get("unit"), runs, roles, projects) if row.get("unit") else (None, "no run unit")
    if path is None:
        brief, acts, out["transcript"] = "", "(the acts are unknown: no transcript could be read)", "could not look: %s" % why
    else:
        brief, acts = excerpt(path, ep(row.get("ts")) or time.time())
        out["transcript"] = path
    if not brief:
        brief = brief_head((runs or {}).get(row.get("unit")) or {})
    prompt = judge_prompt(row, brief, acts, transcript="read" if path else why)
    text, err, tok, sec = (caller or call_model)(prompt, "sonnet", JUDGE_TIMEOUT_S, "Work bundle judge: %s" % row.get("id"))
    out.update(tokens=tok, seconds=round(sec, 1))
    if err:
        return dict(out, verdict="COULD NOT JUDGE", evidence="", cause="the judge call failed: " + err)
    v = parse_verdict(text)
    if v is None:
        return dict(out, verdict="COULD NOT JUDGE", evidence="", cause="the judge gave no verdict line: " +
                    fulltext.fit(text or "", 200, tail=True))
    return dict(out, **v)


def brief_head(rec, n=6000):
    """The head of a detached run's brief from its record (brief_src, else brief_file), or ''."""
    for k in ("brief_src", "brief_file"):
        try:
            with open(rec.get(k), encoding="utf-8", errors="replace") as f:
                return f.read(n)
        except (OSError, TypeError):
            continue
    return ""


def judge_day(R, S, caller=None):
    rows = [dict(r) for r in (R.get("deferral") or {}).get("rows") or []]
    for m in (R.get("moves") or {}).get("backward") or []:
        rows.append({"id": "%s %s->%s" % (m["mod"], m["from"], m["to"]), "ts": m["at"], "kind": "backward move",
                     "unit": m.get("unit") or "", "class": "backward", "evidence": m.get("why") or "",
                     "title": "the mod %s moved from %s back to %s" % (m["mod"], m["from"], m["to"]),
                     "role": role_of(m.get("unit"), S["runs"]["value"])})
    return [judge_row(r, S["runs"]["value"], S["roles"]["value"], caller=caller) for r in rows]


def calibrate(S, caller=None, labels_path=None):
    """Run the judge on the 25 set-downs the Conductor classed. -> (table rows, disagreements)."""
    labels = json.load(open(labels_path or os.path.join(SPEC, "calibration_labels.json"), encoding="utf-8"))
    ev = S["ledger"]["value"]
    sd, _p = setdowns(ev, ep(labels["window"]["since"]), ep(labels["window"]["until"]))
    by = {(r["id"], r["ts"]): r for r in sd}
    out = []
    for lab in labels["rows"]:
        r = by.get((lab["id"], lab["ts"]))
        if r is None:
            out.append(dict(lab, judge="COULD NOT JUDGE", why="the set-down is not in the ledger"))
            continue
        r["role"] = role_of(r["unit"], S["runs"]["value"])
        v = judge_row(r, S["runs"]["value"], S["roles"]["value"], caller=caller)
        out.append(dict(lab, judge=v["verdict"], judge_evidence=v["evidence"], judge_cause=v["cause"],
                        seconds=v.get("seconds"), tokens=v.get("tokens")))
    dis = sum(1 for x in out if x["judge"] != x["label"])
    return out, dis


# ------------------------------------------------------------------------------------------------ part 3 --------

def report_prompt(R, V, date, template=None):
    template = template or open(REPORT_BRIEF, encoding="utf-8").read()
    slim = {k: v for k, v in R.items() if k != "runs"}
    V = [{k: v for k, v in x.items() if k not in ("tokens", "seconds")} for x in V]     # the monitor's own spend: never
    return (template.replace("{DATE}", date).replace("{READING}", json.dumps(slim, indent=1, default=str))
            .replace("{RUNS}", json.dumps(R.get("runs") or [], default=str))
            .replace("{VERDICTS}", json.dumps(V, indent=1, default=str)))


def crossed_lines(R):
    return sorted(k for k, v in ((R or {}).get("lines") or {}).items() if isinstance(v, dict) and v.get("crossed"))


def report_ok(text, R=None):
    """-> None, or the first section the report lacks: the four, and the lines section when a line is crossed."""
    for s in SECTIONS + ((LINES_SECTION,) if crossed_lines(R) else ()):
        if s not in (text or ""):
            return s
    return None


def summary(R, V, report_path, report_state, date):
    """The few closed figures the page and the digest read (latest.json): counts only, no token figure."""
    sh = R.get("share") or {}
    d = R.get("deferral") or {}

    def cnt(pl, k, f):
        return ((sh.get(pl) or {}).get(k) or {}).get(f, UNM) if sh.get("state") == "measured" else UNM
    vc = {v: sum(1 for x in V if x.get("verdict") == v) for v in VERDICTS} if V is not None else None
    return {"date": date, "window": R.get("window"), "made": R.get("made"),
            "share": {pl: {k: {"runs": cnt(pl, k, "runs"), "closes": cnt(pl, k, "closes")}
                           for k in ("bundle", "bundle_of_one", "single")} for pl in ("maturation", "workshop")},
            "share_state": sh.get("state"), "share_cause": sh.get("cause"),
            "deferral": ({k: d.get(k) for k in ("set_downs", "by_class", "by_role", "program_filings",
                                                  "waits_naming_conductor_open", "left_open_notes",
                                                  "runs_ending_with_work_owed", "filed", "closed")}
                         if d.get("state") == "measured" else {"state": CNL, "cause": d.get("cause")}),
            "backward_moves": len((R.get("moves") or {}).get("backward") or []) if (R.get("moves") or {}).get(
                "state") == "measured" else UNM,
            "verdicts": vc if vc is not None else UNM,
            "not_sincere_by_role": _by_role(V), "report": native(report_path) if report_path else None,
            "report_state": report_state, "polish_watch": watch_summary(R), "cheaper": cheaper_of(R)}


def watch_summary(R):
    """The polish watch's closed counts for the page and the digest: no rows, no token figure."""
    b = R.get("born") or {}
    born = ({k: b.get(k) for k in ("state", "day", "by_kind")} | {"bundles": {
        k: v for k, v in (b.get("bundles") or {}).items() if isinstance(v, dict)}} if b.get("state") == "measured"
        else {"state": b.get("state", UNM), "cause": b.get("cause")})
    lines = {k: {x: v.get(x) for x in ("line", "crossed", "today", "day_before")}
             for k, v in (R.get("lines") or {}).items() if isinstance(v, dict)}
    rg = R.get("regress") or {}
    regress = ({w: (rg.get(w) or {}).get("summary") for w in ("ripe_day", "today")} | {"state": "measured"}
               if rg.get("state") == "measured" else {"state": rg.get("state", UNM), "cause": rg.get("cause")})
    pol = {w: {k: v for k, v in (((R.get("polish") or {}).get(w)) or {"state": UNM}).items() if k != "rows"}
           for w in ("ripe_day", "today")}
    return {"born": born, "lines": lines, "regress": regress, "polish": pol}


def _by_role(V):
    out = {}
    for x in V or []:
        if x.get("verdict") == "NOT SINCERE":
            out[x.get("role") or "?"] = out.get(x.get("role") or "?", 0) + 1
    return out


def write_json(path, obj):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, default=str, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def daily(now=None, caller=None, S=None, say=None):
    """Parts 1-3 for the 24 hours before now. -> exit code (0 report written, 1 report failed, 2 could not look)."""
    now = time.time() if now is None else now
    t0, t1 = now - DAY, now
    date = dt.datetime.fromtimestamp(now, dt.timezone.utc).astimezone().strftime("%Y-%m-%d")
    od = out_dir(create=True)
    S = S or gather()
    R = measure(S, t0, t1, now)
    write_json(os.path.join(od, "reading_%s.json" % date), R)
    V = judge_day(R, S, caller=caller)
    with open(os.path.join(od, "verdicts_%s.jsonl" % date), "w", encoding="utf-8") as f:
        for v in V:
            f.write(json.dumps(v, default=str) + "\n")
    prev = latest(od)
    prev = ({"date": prev.get("date"), "set_downs": (prev.get("deferral") or {}).get("set_downs")}
            if prev.get("state") == "measured" and prev.get("date") != date else (prev.get("previous") or {}))
    text, err, tok, sec = (caller or call_model)(report_prompt(R, V, date), "opus", REPORT_TIMEOUT_S,
                                                 "Work bundle report: the day of %s" % date)
    rp = os.path.join(od, "report_%s.md" % date)
    bad = err or (report_ok(text, R) and "the report lacks the section %r" % report_ok(text, R))
    if not bad:
        text = compose_report(dict(summary(R, V, rp, "written", date), state="measured"), text, now)
    if bad:
        fp = os.path.join(od, "report_%s.FAILED.md" % date)
        with open(fp, "w", encoding="utf-8") as f:
            f.write("# Temporary Work Bundle Monitor %s: REPORT FAILED\n\nCause: %s\n\nThe reading and the verdicts "
                    "were written: %s, %s.\n" % (date, bad, native(os.path.join(od, "reading_%s.json" % date)),
                                                 native(os.path.join(od, "verdicts_%s.jsonl" % date))))
        write_json(os.path.join(od, "latest.json"), dict(summary(R, V, None, "failed: " + bad, date),
                                                          monitor_tokens=_spend(V, tok), previous=prev))
        (say or _say)("REPORT FAILED (%s); the reading and verdicts are in %s" % (bad, native(od)), time.time())
        return 1
    with open(rp + ".tmp", "w", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")
    os.replace(rp + ".tmp", rp)
    newest = os.path.join(od, NEWEST)          # the live promise's one fixed reading: only a written report renews it
    with open(newest + ".tmp", "w", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")
    os.replace(newest + ".tmp", newest)
    write_json(os.path.join(od, "latest.json"), dict(summary(R, V, rp, "written", date), monitor_tokens=_spend(V, tok),
                                                      previous=prev, report_seconds=round(sec, 1)))
    (say or _say)("the report of %s is written: %s" % (date, native(rp)), time.time())
    print("WROTE %s" % native(rp))
    return 0


def rerender(date, od=None, now=None):
    """Write the day's report and latest.json again from the day's reading, verdicts and the model's written text, with
    no model call: the five answers on top are the program's (compose_report). -> 0 written, 2 could not look."""
    od = od or out_dir()
    try:
        R = json.load(open(os.path.join(od, "reading_%s.json" % date), encoding="utf-8"))
        with open(os.path.join(od, "verdicts_%s.jsonl" % date), encoding="utf-8") as f:
            V = [json.loads(x) for x in f if x.strip()]
        rp = os.path.join(od, "report_%s.md" % date)
        body = open(rp, encoding="utf-8").read()
    except (OSError, ValueError) as e:
        print("COULD NOT LOOK %s: %s" % (type(e).__name__, e))
        return 2
    if REPORT_DETAIL in body:                  # a report already composed: keep only the model's part
        body = body.split(REPORT_DETAIL, 1)[1]
    old = latest(od)
    L = summary(R, V, rp, "written", date)
    text = compose_report(dict(L, state="measured"), body, now)
    for p in (rp, os.path.join(od, NEWEST)):
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(p + ".tmp", p)
    keep = {k: old[k] for k in ("monitor_tokens", "previous", "report_seconds") if k in old}
    write_json(os.path.join(od, "latest.json"), dict(L, **keep))
    print("WROTE %s" % native(rp))
    return 0


def _spend(V, report_tok):
    js = [x.get("tokens") for x in V if isinstance(x.get("tokens"), int)]
    return {"judge_calls": len(V), "judge_tokens": sum(js), "judge_unpriced": len(V) - len(js),
            "report_tokens": report_tok if isinstance(report_tok, int) else UNM, "unit": "weighted_v2"}


def _say(text, now):
    import detached_helper as DH
    import handoff_record as HR
    rec, _ = HR.shadow_write({"writer": "work_bundle", "ticket": "none", "about": "run:work_bundle",
                              "kind": "monitor report written", "outcome": "info", "reason": "-",
                              "evidence": "work_bundle_monitor",
                              "text": "TEMPORARY WORK BUNDLE MONITOR: " + text}, now=now)
    DH.conductor_line(text, now, head="TEMPORARY WORK BUNDLE MONITOR", owed=HR.old_line_owed(rec))


# ------------------------------------------------------------------------------------------------ readers -------

def latest(od=None):
    """-> the newest summary (latest.json) or {"state": could not look, "cause"}; for the page and the digest."""
    try:
        p = os.path.join(od or out_dir(), "latest.json")
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return dict(d, state="measured", path=p)
    except (OSError, ValueError, RuntimeError) as e:
        return {"state": CNL, "cause": "%s: %s" % (type(e).__name__, e)}


def digest_fields(L):
    """latest() -> the closed counts the daily digest's blind line takes (contracts.blind.project_monitor): no token
    figure. A count that is not a whole number stays out (the line reads UNMEASURED)."""
    if L.get("state") != "measured":
        return {"state": "unmeasured"}
    sh, d, v = L.get("share") or {}, L.get("deferral") or {}, L.get("verdicts")

    def tot(k):
        xs = [((sh.get(pl) or {}).get(k) or {}).get("runs") for pl in ("maturation", "workshop")]
        return sum(xs) if all(type(x) is int for x in xs) else None
    out = {"state": "measured", "date": L.get("date"), "bundle_runs": tot("bundle"),
           "bundle_of_one_runs": tot("bundle_of_one"), "single_runs": tot("single"),
           "set_downs": d.get("set_downs"), "prev_set_downs": (L.get("previous") or {}).get("set_downs"),
           "backward_moves": L.get("backward_moves"), "report": L.get("report")}
    if isinstance(v, dict):
        out.update(not_sincere=v.get("NOT SINCERE"), sincere=v.get("SINCERE"), could_not_judge=v.get("COULD NOT JUDGE"))
    W = L.get("polish_watch") or {}
    b = W.get("born") or {}
    if b.get("state") == "measured":
        bk = (b.get("by_kind") or {}).get("bundle") or {}
        out.update(born=(b.get("day") or {}).get("born"), closed=(b.get("day") or {}).get("closed"),
                   bundle_born=bk.get("born"), bundle_closed=bk.get("closed"))
    cr = ((W.get("lines") or {}).get("bundle_born_per_closed") or {}).get("crossed")
    if isinstance(cr, bool):
        out["born_line_crossed"] = cr
    rg = W.get("regress") or {}
    if rg.get("state") == "measured":
        sm = rg.get("ripe_day") or {}
        out.update(polish_files_ripe=(sm.get("polish") or {}).get("ripe"),
                   polish_files_regressed=(sm.get("polish") or {}).get("ripe_regressed"),
                   plain_files_ripe=(sm.get("no_polish") or {}).get("ripe"),
                   plain_files_regressed=(sm.get("no_polish") or {}).get("ripe_regressed"))
    p = (W.get("polish") or {}).get("today") or {}
    if p.get("state") == "measured":
        out.update(polish_changes=p.get("changes"), polish_findings=p.get("with_finding"))
    return {k: x for k, x in out.items() if x is not None}


PAGE_TITLE = "Temporary Work Bundle Monitor"

# The page section answers five questions, each with one verdict sentence written by a stated rule from latest.json
# (the rules: the boundary page, §The page section answers five questions). No model writes it, and it shows no token
# or spend figure, no ticket id, no bundle id and no UTC stamp (the owner, 2026-11-25: "summarize the meaningful
# outcome that a human needs to know, not lists of ticket names. Format it by meaning").
ANSWER_LABELS = ("Are bundles used?", "Are bundles cheaper?", "Do bundles make new tickets?",
                 "Is work set down honestly?", "What needs a person?")
REPORT_TOP = "## What a person needs to know"
REPORT_DETAIL = "# Detail for the Conductor: the day's tables, by field name"
# A gap under a tenth either way reads "about the same": the danger is calling one day's noise a saving. A guess, not
# measured: the first ripe bundle figure arrives 2026-11-28.
CHEAPER_MARGIN = 0.10
# A reading older than two days asks Operations: the danger is a page that shows a dead monitor's last day as today's.
# The daily timer runs once a day (measured: rm-work-bundle-monitor.timer), so two days means at least one run missed.
STALE_S = 2 * DAY
ROLE_WORDS = {"maturation in_game": "in-game test runs", "maturation offline_build": "offline build runs",
              "maturation designer": "design runs", "maturation blind_challenge": "blind judge runs",
              "maturation preflight": "preflight runs", "maturation pre_human": "evidence check runs",
              "maturation his_walk": "walk preparation runs", "maturation intake": "intake runs",
              "workshop shape": "Workshop shaping runs", "detached helper": "helper runs",
              "resumed helper": "resumed helper runs", "bundle worker": "bundle runs",
              "Conductor's hand brief": "helpers the Conductor briefed by hand", "conductor": "the Conductor",
              "operations": "Operations", "designer": "the Designer", "dispatcher": "the Dispatcher"}


def when(t):
    """epoch -> 'Nov 25, 3:28 PM PST' (local Pacific; the owner's form for every time on the page)."""
    from zoneinfo import ZoneInfo
    d = dt.datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles"))
    return "%s %d, %s %s" % (d.strftime("%b"), d.day, d.strftime("%I:%M %p").lstrip("0"), d.strftime("%Z"))


def role_words(role):
    if role in ROLE_WORDS:
        return ROLE_WORDS[role]
    r = str(role or "unknown").replace("rm-role-", "").replace("_", " ").replace("-", " ")
    return r + " runs"


def cheaper_of(R):
    """-> {"verdict": yes | no | same | too early | no ripe close | could not look, "first_final"?: ISO, "cause"?}.
    No token figure: the page and the digest read this word, the report gives the figures."""
    e = R.get("efficiency") or {}
    if e.get("state") != "measured":
        return {"verdict": "could not look", "cause": e.get("cause")}
    h = e.get("headline_window") or {}
    b = (h.get("bundle") or {}).get("tokens_per_ticket_stayed_closed")
    s = (h.get("single") or {}).get("tokens_per_ticket_stayed_closed")
    if type(b) is int and type(s) is int and s > 0:
        r = b / s
        return {"verdict": "yes" if r < 1 - CHEAPER_MARGIN else "no" if r > 1 + CHEAPER_MARGIN else "same"}
    fb, made = ep(e.get("first_bundle")), ep(R.get("made"))
    if fb is None or made is None:
        return {"verdict": "too early", "first_final": None}
    need = fb + STAY_DAYS * DAY
    if made < need:        # the ripe day ends before the first bundle: the first daily run after `need` holds it
        return {"verdict": "too early", "first_final": iso(need)}
    return {"verdict": "no ripe close"}


def _int(x):
    return x if type(x) is int else None


def answers(L, now=None):
    """latest() -> [(label, verdict sentence, evidence or None)], one per ANSWER_LABELS, by the boundary page's rules."""
    now = time.time() if now is None else now
    if L.get("state") != "measured":
        cnl = "Could not look: the monitor's reading could not be read."
        return [(lab, cnl, None) for lab in ANSWER_LABELS[:-1]] + [
            (ANSWER_LABELS[-1], "Operations: repair the monitor's daily run, because its reading cannot be read.", None)]
    out = []
    # 1. Are bundles used? closes through a bundle of two or more over every run's closes
    sh = L.get("share") or {}
    if L.get("share_state") != "measured":
        out.append((ANSWER_LABELS[0], "Could not look: the day's runs could not be read.", None))
    else:
        cl = {k: [_int(((sh.get(pl) or {}).get(k) or {}).get("closes")) for pl in ("maturation", "workshop")]
              for k in ("bundle", "bundle_of_one", "single")}
        if any(x is None for v in cl.values() for x in v):
            out.append((ANSWER_LABELS[0], "Could not look: a close count is missing from the reading.", None))
        else:
            b, n = sum(cl["bundle"]), sum(sum(v) for v in cl.values())
            pct = 100.0 * b / n if n else 0
            v = ("Not known: no run closed a ticket today." if not n else
                 "No: no ticket closed today came through a bundle." if not b else
                 "Rarely: few of the day's ticket closes came through a bundle." if pct < 25 else
                 "Sometimes: a fair part of the day's ticket closes came through a bundle." if pct <= 50 else
                 "Yes: most of the day's ticket closes came through a bundle.")
            out.append((ANSWER_LABELS[0], v, ("%d of %d closes, %d%%" % (b, n, round(pct))) if n else None))
    # 2. Are bundles cheaper? the word cheaper_of wrote; the figures stay in the report
    c = L.get("cheaper") or {}
    cv = c.get("verdict")
    if cv == "yes":
        out.append((ANSWER_LABELS[1], "Yes: a bundle ticket that stays closed costs less than a single-run ticket.",
                    None))
    elif cv == "no":
        out.append((ANSWER_LABELS[1], "No: a bundle ticket that stays closed costs more than a single-run ticket.",
                    None))
    elif cv == "same":
        out.append((ANSWER_LABELS[1], "About the same: the two costs differ by less than a tenth.", None))
    elif cv == "too early":
        ff = ep(c.get("first_final"))
        out.append((ANSWER_LABELS[1], ("Too early to tell until the first daily reading after %s." % when(ff)) if ff else
                    "Too early to tell: no bundle has run yet.", None))
    elif cv == "no ripe close":
        out.append((ANSWER_LABELS[1], "Not known: no bundle ticket from three days ago stayed closed.", None))
    elif cv == "could not look":
        out.append((ANSWER_LABELS[1], "Could not look: the day's spend could not be read.", None))
    else:
        out.append((ANSWER_LABELS[1], "Not known: this reading was made before the page judged cost.", None))
    # 3. Do bundles make new tickets? bundle runs' born per closed, and the monitor's own line
    W = L.get("polish_watch") or {}
    bw = W.get("born") or {}
    ln = (W.get("lines") or {}).get("bundle_born_per_closed") or {}
    bk = (bw.get("by_kind") or {}).get("bundle") or {}
    if bw.get("state") != "measured":
        out.append((ANSWER_LABELS[2], "Could not look: the day's new tickets could not be counted.", None))
    elif ln.get("crossed"):
        out.append((ANSWER_LABELS[2], "Yes, and the alarm is on: bundle runs filed more new tickets than they closed "
                    "two days running.", "%s new tickets for each ticket closed" % bk["ratio"]
                    if isinstance(bk.get("ratio"), (int, float)) else "%s new tickets, none closed" % bk.get("born")))
    elif not isinstance(bk.get("ratio"), (int, float)):
        out.append((ANSWER_LABELS[2], "Not known: bundle runs closed no ticket today.", None))
    elif bk["ratio"] > 1:
        out.append((ANSWER_LABELS[2], "Today only: bundle runs filed more new tickets than they closed, so the alarm "
                    "waits for a second day.", "%s new tickets for each ticket closed" % bk["ratio"]))
    else:
        out.append((ANSWER_LABELS[2], "No: bundle runs did not file more new tickets than they closed.",
                    "%s new for %s closed" % (bk.get("born"), bk.get("closed"))))
    # 4. Is work set down honestly? the judge's NOT SINCERE count and the role with the most
    v = L.get("verdicts")
    if not isinstance(v, dict):
        out.append((ANSWER_LABELS[3], "Could not look: the judge's verdicts could not be read.", None))
    else:
        ns, judged = int(v.get("NOT SINCERE") or 0), sum(int(x or 0) for x in v.values())
        by = L.get("not_sincere_by_role") or {}
        top = max(by.values()) if by else 0
        roles = sorted(r for r, n in by.items() if n == top and top)
        most = " and ".join(role_words(r) for r in roles[:2]) + (" (tied)" if len(roles) > 1 else "")
        if not judged:
            out.append((ANSWER_LABELS[3], "Nothing to judge: no run set work down today.", None))
        elif not ns:
            out.append((ANSWER_LABELS[3], "Yes: the judge found every set-down it read honest.", "%d read" % judged))
        else:
            lead = ("Mostly: the judge found a few set-downs not honest" if ns * 4 <= judged else
                    "Often not: the judge found many set-downs not honest" if ns * 2 <= judged else
                    "No: the judge found most set-downs not honest")
            out.append((ANSWER_LABELS[3], "%s, and %s had the most." % (lead, most), "%d of %d not honest" % (ns, judged)))
    # 5. What needs a person? the first that holds: a stale reading, a failed report, the crossed line; else Nothing
    made = ep(L.get("made"))
    if made is None or now - made > STALE_S:
        out.append((ANSWER_LABELS[4], "Operations: restart the monitor's daily run, which has not run since %s." % (
            when(made) if made else "an unknown time"), None))
    elif str(L.get("report_state") or "").startswith("failed"):
        out.append((ANSWER_LABELS[4], "The Conductor: read why today's report failed, then run the report again.", None))
    elif ln.get("crossed"):
        out.append((ANSWER_LABELS[4], "The Conductor: pick one of the report's three repairs for bundles that make new "
                    "tickets.", None))
    else:
        out.append((ANSWER_LABELS[4], "Nothing.", None))
    return out


def lead_lines(L, with_path=True):
    """The two lines above the answers: what the words mean, the day, and the report's full path once."""
    w = L.get("window") or {}
    a, b = ep(w.get("since")), ep(w.get("until"))
    day = ("These answers cover %s to %s." % (when(a), when(b))) if a and b else "The day could not be read."
    rp = L.get("report")
    where = ((" Names and figures are in the report: `%s`." % rp) if rp else " No report was written today."
             ) if with_path else ""
    return ["A bundle is one run that works two or more tickets of one mod or pipeline part. "
            "A set-down is work a run put off instead of doing.", "", day + where]


def _answer_line(lab, verdict, evidence):
    return "- **%s** %s%s" % (lab, verdict, (" (%s)" % evidence) if evidence else "")


def page_md(L, now=None):
    """The page section: five questions, one plain verdict each. No token or spend figure, no id, no UTC stamp."""
    out = ["## " + PAGE_TITLE, ""]
    if L.get("state") == "measured":
        out += lead_lines(L) + [""]
    else:
        out += ["Could not look: %s. These answers are UNMEASURED, not 0." % L.get("cause"), ""]
    return out + [_answer_line(*a) for a in answers(L, now)] + [""]


def page_html(L, now=None):
    import html
    lead = lead_lines(L) if L.get("state") == "measured" else [
        "Could not look: %s. These answers are UNMEASURED, not 0." % L.get("cause")]
    ps = "".join("<p class='m'>%s</p>" % html.escape(x).replace("`", "") for x in lead if x)
    items = "".join("<li><b>%s</b> %s%s</li>" % (html.escape(lab), html.escape(v), html.escape(" (%s)" % e) if e else "")
                    for lab, v, e in answers(L, now))
    return "<h2>%s</h2>%s<ul>%s</ul>" % (html.escape(PAGE_TITLE), ps, items)


def compose_report(L, body, now=None):
    """The written report: the program's five answers first, then the model's text under a heading that marks it as
    detail. The model's own title line, if it wrote one, is dropped: the report has one title."""
    date = L.get("date") or "?"
    lines = (body or "").strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    top = ["# Temporary Work Bundle Monitor: daily report for %s" % date, "", REPORT_TOP, ""]
    top += lead_lines(L, with_path=False) + [""]
    top += [_answer_line(*a) for a in answers(L, now)] + ["", REPORT_DETAIL, ""]
    return "\n".join(top + lines).rstrip() + "\n"


# ------------------------------------------------------------------------------------------------ cli -----------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("measure", "judge", "calibrate", "daily", "page", "rerender"))
    ap.add_argument("--date", help="rerender: the day (YYYY-MM-DD) whose reading, verdicts and report are written again")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    now = time.time()
    t1 = ep(o.until) or now
    t0 = ep(o.since) or (t1 - DAY)
    if o.cmd == "daily":
        return daily(now)
    if o.cmd == "rerender":
        return rerender(o.date or dt.datetime.now().strftime("%Y-%m-%d"))
    if o.cmd == "page":
        print("\n".join(page_md(latest())))
        return 0
    S = gather()
    if o.cmd == "calibrate":
        rows, dis = calibrate(S)
        p = os.path.join(out_dir(create=True), "calibration_%s.json" % time.strftime("%Y%m%dT%H%M%S"))
        write_json(p, {"rows": rows, "disagreements": dis})
        print("CALIBRATION %d of %d agree; %d disagree; rows in %s" % (len(rows) - dis, len(rows), dis, p))
        return 0
    R = measure(S, t0, t1, now)
    if o.cmd == "judge":
        for v in judge_day(R, S):
            print(json.dumps(v, default=str))
        return 0
    print(json.dumps(R, indent=1, default=str) if o.json else json.dumps(
        {k: R[k] for k in ("window", "sources", "share", "deferral", "moves", "live") if k in R}, indent=1,
        default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
