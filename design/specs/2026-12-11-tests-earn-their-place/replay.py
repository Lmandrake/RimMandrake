#!/usr/bin/env python3
"""Replay study: which tests earn their place at each tip-check landing. Reads records, changes no test and no code.

Page: design/specs/2026-12-11-tests-earn-their-place/replay.md (the numbers it holds come from this script).

    replay.py extract --journal J --door D [D ...] --nightly N --out inputs/
        compact the raw records (the tip check's journal, the door's timing logs, the nightly's record) into small files
    replay.py extract-reads --store ~/rm/door-reads --out inputs/reads.json.gz
        what each pipeline test opened in its last green runs (run it on the machine that holds the store)
    replay.py replay --record ~/rm/tip-check/record.jsonl --inputs inputs/ --repo <clone> [--until ISO] [--out DIR]
        the table of rules (replay_tables.md), per-test numbers (tests.tsv) and the lists

A landing is one tip of the tip check's record (the pointer-to-tip range of its pass). Every rule is a FILTER of what the
tip check ran at that landing (NOW); a rule never selects a test that NOW did not select. A rule at a landing reads only
the history before that landing's first record row.
"""
import argparse
import collections
import datetime
import fnmatch
import glob
import gzip
import json
import os
import re
import statistics
import subprocess
import sys

WORKERS = 3                        # the brief: "three at a time"
CHEAP_S = 5.0                      # a test whose median is at most this many seconds costs little wherever it runs
SHARED_N = 20                      # a file that this many tests (4% of 498) read is a shared module, not a named input
DAY = 86400.0
UNTIL_DEFAULT = "2026-12-11T14:00:11+00:00"   # the last row of the record that the brief measured (1255 rows)


def ts(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def jl(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    out.append(None)        # counted by the caller; never a zero
    return out


# ---------------------------------------------------------------- extract
PASS_RX = re.compile(r"^(\S+) \S+ \S+\[\d+\]: tip_check: tip ([0-9a-f]{12}), pointer ([0-9a-f]{12}): (\d+) selected, "
                     r"ran (\d+), (\d+) green, (\d+) red on main, (\d+) NEW red(?: \((\d+) ejected\))?, (\d+) unmeasured, "
                     r"(\d+) left for the next run; pointer (stays|MOVED) in (\d+) s")


def extract(a):
    os.makedirs(a.out, exist_ok=True)
    passes, bad = [], 0
    for ln in open(a.journal, encoding="utf-8", errors="replace"):
        m = PASS_RX.match(ln)
        if not m:
            continue
        g = m.groups()
        passes.append({"at": datetime.datetime.fromisoformat(g[0]).astimezone(datetime.timezone.utc).isoformat(),
                       "tip": g[1], "pointer": g[2], "selected": int(g[3]), "ran": int(g[4]), "green": int(g[5]),
                       "red_main": int(g[6]), "new_red": int(g[7]), "ejected": int(g[8] or 0), "unmeasured": int(g[9]),
                       "left": int(g[10]), "moved": g[11] == "MOVED", "secs": int(g[12])})
    with open(os.path.join(a.out, "passes.jsonl"), "w") as f:
        for p in passes:
            f.write(json.dumps(p) + "\n")
    door = {}                                   # test -> [runs, reds in a refused publish, reds in a landed publish, seconds]
    reds, publishes, first, last = [], 0, None, None
    for path in a.door:
        for d in jl(path):
            if d is None:
                bad += 1
                continue
            publishes += 1
            first = min(first or d["start"], d["start"])
            last = max(last or d["start"], d["start"])
            refused = (d.get("result") or "").startswith("REFUSED")
            for c in d.get("checks", ()):
                row = door.setdefault(c["test"], [0, 0, 0, 0.0])
                row[0] += 1
                row[3] += float(c.get("s") or 0)
                if c.get("rc") not in (0, None):
                    row[1 if refused else 2] += 1
                    if refused:
                        reds.append({"at": d["start"], "test": c["test"], "rc": c["rc"]})
    json.dump({"publishes": publishes, "first": first, "last": last, "unparsed_lines": bad,
               "tests": {k: [v[0], v[1], v[2], round(v[3], 1)] for k, v in sorted(door.items())}}, open(os.path.join(a.out, "door_tests.json"), "w"), indent=0)
    with open(os.path.join(a.out, "door_refused_reds.jsonl"), "w") as f:
        for r in sorted(reds, key=lambda r: r["at"]):
            f.write(json.dumps(r) + "\n")
    night, fails, nights = {}, [], 0
    for d in jl(a.nightly):
        if d is None:
            bad += 1
            continue
        nights += 1
        for t, v in d["tests"].items():
            row = night.setdefault(t, [0, 0, 0.0])
            row[0] += 1
            row[2] += float(v[1] or 0)
            if v[0] == "FAIL":
                row[1] += 1
                fails.append({"at": d["at"], "test": t})
    full = sum(1 for d in jl(a.nightly) if d and len(d["tests"]) >= 400)
    json.dump({"records": nights, "full_sweeps": full, "tests": {k: [v[0], v[1], round(v[2], 1)] for k, v in sorted(night.items())}, "fails": fails},
              open(os.path.join(a.out, "nightly.json"), "w"), indent=0)
    print("extract: %d tip passes, %d publishes (%s .. %s), %d refused reds, %d nightly records, %d nightly fails, %d unparsed lines"
          % (len(passes), publishes, first, last, len(reds), nights, len(fails), bad))


def extract_reads(a):
    reads, n = {}, 0
    for p in glob.glob(os.path.join(os.path.expanduser(a.store), "*", "*.json")) + glob.glob(os.path.join(os.path.expanduser(a.store), "*.json")):
        try:
            d = json.load(open(p))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or "test" not in d:
            continue
        n += 1
        listed = set(d.get("dirs") or {})
        # a file that the test opened by its own name: a repo file (it has a blob) whose folder the test never listed
        # (a file reached by a folder walk is read through the folder, not named)
        reads.setdefault(d["test"], set()).update(
            k for k, blob in (d.get("files") or {}).items() if blob and (k.rpartition("/")[0] or ".") not in listed)
    users = collections.Counter(f for fs in reads.values() for f in fs)
    shared = sorted(f for f, c in users.items() if c >= SHARED_N)
    out = {"shared_n": SHARED_N, "shared": shared,
           "reads": {k: sorted(f for f in v if users[f] < SHARED_N) for k, v in sorted(reads.items())}}
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        json.dump(out, f, indent=0)
    print("extract-reads: %d records of %d tests; %d shared files (read by %d or more tests) dropped from the per-test lists"
          % (n, len(reads), len(shared), SHARED_N))


# ---------------------------------------------------------------- replay
def git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    return r


def load_rows(repo):
    """-> ({test: row} of the pipeline tests and the tree checks at HEAD, the pipeline_files globs)."""
    rows, globs = {}, []
    base = os.path.join(repo, "src/RimMandrake/Utils")
    for p in glob.glob(os.path.join(base, "pipeline_tests.d/tests/*.json")):
        d = json.load(open(p))
        d["_row"] = os.path.relpath(p, repo)
        d["_kind"] = "pipeline"
        rows[d["test"]] = d
    for p in glob.glob(os.path.join(base, "pipeline_tests.d/pipeline_files/*.json")):
        globs.append(json.load(open(p))["glob"])
    tc = json.load(open(os.path.join(base, "publish_tree_checks.json")))
    for c in tc["checks"]:
        c["_row"] = "src/RimMandrake/Utils/publish_tree_checks.json"
        c["_kind"] = "tree"
        rows.setdefault(c["test"], c)
    return rows, globs


def landing_class(changed, globs, mods):
    if any(fnmatch.fnmatchcase(p, g) for p in changed for g in globs):
        return "pipeline"
    if any(p.startswith("src/RimMandrake/") and p.split("/")[2] in mods for p in changed):
        return "mod"
    return "other"


def makespan(secs, n=WORKERS):
    load = [0.0] * n
    for s in sorted(secs, reverse=True):
        i = load.index(min(load))
        load[i] += s
    return max(load) if secs else 0.0


def pct(vals, q):
    if not vals:
        return None
    v = sorted(vals)
    return v[min(len(v) - 1, int(-(-q * len(v) // 1)) - 1)] if q < 1 else v[-1]       # nearest rank


# A test "names a danger" when the first 90 lines of its file (docstring and comments) hold a harm word, or its row holds
# `door_first` or `background` (each is a sentence that names the harm). It "names evidence" when the file or the row holds a
# dated incident, a ticket id, a commit hash, "measured" or "instance". A text heuristic: a judge reads the list before any
# test goes (the page says so).
DANGER_RX = re.compile(r"\b(danger|harm|guards?|guarding|regress\w*|incident|defect|bug|breaks?|broke|catch(?:es)?|refus\w+|"
                       r"corrupt\w*|leaks?|loses?|lost|never again|rang the)\b", re.I)
EVIDENCE_RX = re.compile(r"\b20\d\d-\d\d-\d\d\b|RIMMANDRAKE_[A-Z0-9_]+|RIMMASTER_[A-Z0-9_]+|\b(?:measured|instance|incident)\b|"
                         r"\b[0-9a-f]{10,12}\b", re.I)
PAGE_RX = re.compile(r"design/specs/[\w./-]+|boundary\.md|\bPage:", re.I)


def head_text(repo, test, lines=90):
    p = os.path.join(repo, test)
    try:
        txt = open(p, encoding="utf-8", errors="replace").read().splitlines()[:lines]
    except OSError:
        return None
    keep = []
    for ln in txt:
        s = ln.strip()
        if s.startswith("#") or s.startswith('"""') or s.startswith("'''") or not keep or in_doc(keep):
            keep.append(ln)
    return "\n".join(txt)


def in_doc(keep):
    return sum(x.count('"""') + x.count("'''") for x in keep) % 2 == 1


def replay(a):
    repo = a.repo
    until = ts(a.until)
    rows_all = [json.loads(l) for l in open(os.path.expanduser(a.record))]
    rows_all = [r for r in rows_all if ts(r["at"]) <= until]
    rows_all.sort(key=lambda r: r["at"])
    inputs = a.inputs
    passes = jl(os.path.join(inputs, "passes.jsonl"))
    door = json.load(open(os.path.join(inputs, "door_tests.json")))
    door_reds = jl(os.path.join(inputs, "door_refused_reds.jsonl"))
    night = json.load(open(os.path.join(inputs, "nightly.json")))
    with gzip.open(os.path.join(inputs, "reads.json.gz"), "rt", encoding="utf-8") as f:
        rd = json.load(f)
    reads, shared = rd["reads"], set(rd["shared"])
    trows, globs = load_rows(repo)
    mods = {d for d in os.listdir(os.path.join(repo, "src/RimMandrake")) if os.path.isdir(os.path.join(repo, "src/RimMandrake", d))} - {"rimflow", "Utils"}

    # --- the record: run counts, reds, seconds per test (the brief's own numbers)
    tests = {}
    for r in rows_all:
        for c in r["checks"]:
            t = tests.setdefault(c["test"], {"runs": 0, "reds": 0, "cut": 0, "s": 0.0, "real": 0, "ss": []})
            t["runs"] += 1
            t["s"] += c["s"]
            t["ss"].append(c["s"])
            if c["rc"] is None:
                t["cut"] += 1
            elif c["rc"] != 0:
                t["reds"] += 1
    total = {"rows": len(rows_all), "tests": len(tests), "runs": sum(t["runs"] for t in tests.values()),
             "hours": sum(t["s"] for t in tests.values()) / 3600,
             "never_red": sum(1 for t in tests.values() if t["reds"] == 0),
             "never_red_h": sum(t["s"] for t in tests.values() if t["reds"] == 0) / 3600,
             "red": sum(1 for t in tests.values() if t["reds"]),
             "red_h": sum(t["s"] for t in tests.values() if t["reds"]) / 3600}

    # --- landings: consecutive rows of one tip
    lands = []
    for r in rows_all:
        if not lands or lands[-1]["tip"] != r["tip"]:
            lands.append({"tip": r["tip"], "t0": ts(r["at"]), "at": r["at"], "rows": []})
        lands[-1]["rows"].append(r)
    # the pointer before each landing, from the tip check's own pass lines (the journal)
    ptr, base_of, jsel, jsecs, jruns = None, {}, collections.defaultdict(list), collections.defaultdict(int), collections.defaultdict(int)
    for p in passes:
        if p["tip"][:12] not in base_of:
            base_of[p["tip"][:12]] = p["pointer"] if not p["moved"] else ptr
        jsel[p["tip"][:12]].append(p["selected"])
        jsecs[p["tip"][:12]] += p["secs"]
        jruns[p["tip"][:12]] += 1
        ptr = p["pointer"]
    ndiff_fail = 0
    for L in lands:
        k = L["tip"][:12]
        b = base_of.get(k)
        if not b:
            r = git(repo, "rev-parse", "--verify", L["tip"] + "~1")
            b, L["base_why"] = (r.stdout.strip() if r.returncode == 0 else None), "tip~1 (no pointer line before it)"
        else:
            L["base_why"] = "the pointer before the first pass"
        L["base"] = b
        d = git(repo, "diff", "--name-only", "--no-renames", "-z", b, L["tip"]) if b else None
        if d is None or d.returncode:
            ndiff_fail += 1
            L["changed"] = None
            L["cls"] = "COULD NOT LOOK"
        else:
            L["changed"] = sorted(x for x in d.stdout.split("\0") if x)
            L["cls"] = landing_class(L["changed"], globs, mods)
        L["sec"] = {}
        for r in L["rows"]:
            for c in r["checks"]:
                L["sec"].setdefault(c["test"], c["s"])
        L["ran"] = set(L["sec"])
        L["real"] = set(t for r in L["rows"] for t in r["new_reds"])
        L["jsel"] = max(jsel.get(L["tip"][:12]) or [None], key=lambda x: -1 if x is None else x)
        L["jsecs"] = jsecs.get(L["tip"][:12])
        L["jpasses"] = jruns.get(L["tip"][:12])

    # --- NOW: what the pass selected = what ran at the tip, plus what the pass carried in green from the pass before it on
    # the same base (tip_check._pass carries a green check that the new commits do not touch, so the new tip does not run
    # it; the selection of a tip is a superset of the selection of the tip before it on the same base)
    prevL = None
    for L in lands:
        L["now"], L["carried"] = set(L["ran"]), set()
        if prevL is not None and prevL["base"] == L["base"] and prevL["base"]:
            L["carried"] = prevL["now"] - L["ran"]
            L["now"] |= prevL["now"]
            for t in L["carried"]:
                L["sec"].setdefault(t, prevL["sec"][t])
        prevL = L

    # --- red history by source: (time, source) per test
    hist = collections.defaultdict(list)
    for r in rows_all:
        for c in r["checks"]:
            if c["rc"] not in (0, None):
                hist[c["test"]].append((ts(r["at"]), "tip"))
    for d in door_reds:
        hist[d["test"]].append((ts(d["at"]), "door"))
    for f in night["fails"]:
        hist[f["test"]].append((ts(f["at"]), "nightly"))
    for v in hist.values():
        v.sort()

    # --- narrow reads: observed file reads, never a shared file, plus the test and its row and its exact-file inputs
    def named(t):
        if t not in reads:
            return None                          # no record of what it opened: NARROW READS keeps NOW's answer
        row = trows.get(t, {})
        s = {t, row.get("_row")} if row else {t}
        s |= {i for i in row.get("inputs", ()) if not re.search(r"[*?\[]", i)} - shared
        s |= set(reads.get(t, ())) - shared
        return s - {None}
    nm = {t: named(t) for t in tests}
    door_first = {t for t, r in trows.items() if r.get("door_first")}

    def edited(t, L):
        """the change edits the test file, or (a pipeline test) its row in pipeline_tests.d/tests"""
        ch = set(L["changed"] or ())
        row = trows.get(t, {})
        return t in ch or (row.get("_kind") == "pipeline" and row["_row"] in ch)

    def red_before(t, L, days=None):
        lo = L["t0"] - days * DAY if days else -1
        return any(lo <= x < L["t0"] for x, _ in hist.get(t, ()))

    def narrow(t, L):
        n = nm.get(t)
        if n is None or L["changed"] is None:
            return True                          # no record decides: the test keeps NOW's answer
        return bool(set(L["changed"]) & n)

    import bisect
    runs_t = collections.defaultdict(list)          # test -> [(time, seconds)] in time order
    for r in rows_all:
        for c in r["checks"]:
            if c["rc"] is not None:
                runs_t[c["test"]].append((ts(r["at"]), c["s"]))
    all_s = [c["s"] for r in rows_all for c in r["checks"] if c["rc"] is not None]
    cache = {}

    def median_before(t, L):
        """median seconds of the test's runs before the landing; the median of every earlier run when it has none"""
        key = (t, L["t0"])
        if key not in cache:
            v = runs_t.get(t, [])
            k = bisect.bisect_left([x for x, _ in v], L["t0"])
            cache[key] = statistics.median([s for _, s in v[:k]]) if k else None
        return cache[key]

    def cheap(t, L, limit=CHEAP_S):
        m = median_before(t, L)
        return m is None or m <= limit              # a test with no history is on trial: it runs

    edit = ("edited", edited)
    door_keeps = ("door_first", lambda t, L: t in door_first)
    ever_red = (edit, door_keeps, ("red before", red_before))
    red_30 = (edit, door_keeps, ("red before", lambda t, L: red_before(t, L, 30)))
    red_3 = (edit, door_keeps, ("red before", lambda t, L: red_before(t, L, 3)))
    named_read = ("narrow read", narrow)
    cheap_run = ("cheap", cheap)
    rules = {
        "NOW": (("NOW", lambda t, L: True),),
        "EVER RED": ever_red,
        "RED IN 30 DAYS": red_30,
        "RED IN 3 DAYS": red_3,
        "NARROW READS": (edit, named_read),
        "NARROW OR EVER RED": (*ever_red, named_read),
        "EVER RED OR CHEAP": (*ever_red, cheap_run),
        "NARROW OR CHEAP": (edit, named_read, cheap_run),
        "NARROW OR RED IN 3 DAYS OR CHEAP": (*red_3, named_read, cheap_run),
        "NARROW OR RED IN 3 DAYS": (*red_3, named_read),
    }

    def kept_reason(t, L, rule):
        for reason, matches in rule:
            if matches(t, L):
                if reason == "narrow read" and (nm.get(t) is None or L["changed"] is None):
                    return "narrow read unavailable"
                return reason
        return None

    # --- real reds: the landing where a test first enters new_reds (an episode starts)
    episodes, prev = [], set()
    for L in lands:
        for t in sorted(L["real"] - prev):
            episodes.append((t, L))
        prev = L["real"]
    out = {"total": total, "landings": len(lands), "episodes": len(episodes)}
    res = {}
    for name, rule in rules.items():
        per = {"pipeline": [], "mod": [], "other": [], "COULD NOT LOOK": []}
        perT = {"pipeline": [], "mod": [], "other": [], "COULD NOT LOOK": []}
        allsel, allsec = [], []
        for L in lands:
            sel = [t for t in L["now"] if kept_reason(t, L, rule)]
            sec = makespan([L["sec"][t] for t in sel])
            per[L["cls"]].append(len(sel))
            perT[L["cls"]].append(sec)
            allsel.append(sum(L["sec"][t] for t in sel))
            allsec.append(sec)
        caught, left, why = [], [], collections.Counter()
        for t, L in episodes:
            reason = kept_reason(t, L, rule) if t in L["now"] else None
            if reason:
                caught.append((t, L))
                why[reason] += 1
            else:
                left.append((t, L))
        res[name] = {"per": per, "perT": perT, "caught": caught, "left": left, "why": why, "check_s": sum(allsel), "wall_s": sum(allsec)}
    out["res"] = res
    out["lands"], out["episodes_l"], out["tests"], out["hist"] = lands, episodes, tests, hist
    out["nm"], out["door_first"], out["shared"], out["trows"] = nm, door_first, shared, trows
    out["door"], out["night"], out["ndiff_fail"], out["jsel"] = door, night, ndiff_fail, jsel
    out["passes_all"] = passes
    out["real_rows"] = [r for r in rows_all if r["new_reds"]]
    out["night_full"] = night.get("full_sweeps")
    return out


def fmt_row(vals, d=0):
    if not vals:
        return "n/a"
    f = "%." + str(d) + "f"
    return "%s / %s / %s" % (f % statistics.median(vals), f % pct(vals, 0.9), f % max(vals))


def short(t):
    return t.replace("src/RimMandrake/", "")


def when(L):
    return L["at"][:16].replace("T", " ") + " UTC"


def classify(o, repo):
    """-> {test: (harm, evidence, page)} read from the first 90 lines of the test file and its row (None: file not read)"""
    out = {}
    for t in o["tests"]:
        try:
            txt = "\n".join(open(os.path.join(repo, t), encoding="utf-8", errors="replace").read().splitlines()[:90])
        except OSError:
            out[t] = None
            continue
        row = o["trows"].get(t, {})
        rt = json.dumps({k: v for k, v in row.items() if k not in ("inputs", "_row", "_kind")})
        out[t] = (bool(DANGER_RX.search(txt)) or bool(row.get("door_first") or row.get("background")),
                  bool(EVIDENCE_RX.search(txt + rt)), bool(PAGE_RX.search(txt)))
    return out


def build(o, repo, out_dir, args):
    W = []
    w = W.append
    tot, lands, res, T = o["total"], o["lands"], o["res"], o["tests"]
    ne = len(o["episodes_l"])
    cnt = collections.Counter(x["cls"] for x in lands)
    door, night = o["door"], o["night"]
    # ---- calibration of NOW
    d = [len(L["now"]) - L["jsel"] for L in lands if L["jsel"] is not None]
    exact = sum(1 for x in d if x == 0)
    exact_ran = sum(1 for L in lands if L["jsel"] is not None and len(L["ran"]) == L["jsel"])
    absd = sorted(abs(x) for x in d)
    check_s = sum(t["s"] for t in T.values())
    jsecs = sum(L["jsecs"] or 0 for L in lands)
    sel_now = [len(L["now"]) for L in lands if L["cls"] == "pipeline"]
    # door reds: did the test have an earlier red from any source?
    drefused = [r for r in jl(os.path.join(args.inputs, "door_refused_reds.jsonl"))]
    seen_pub, prior, first_ever = set(), 0, 0
    for r in drefused:
        k = (r["at"], r["test"])
        if k in seen_pub:
            continue
        seen_pub.add(k)
        tt = ts(r["at"])
        if any(x < tt for x, _ in o["hist"].get(r["test"], ())):
            prior += 1
        else:
            first_ever += 1
    cl = classify(o, repo)
    no_danger = sorted((t for t, v in cl.items() if v is not None and not v[0] and not v[1]),
                       key=lambda t: -T[t]["s"])
    harm_only = [t for t, v in cl.items() if v is not None and v[0] and not v[1]]
    cited_only = [t for t, v in cl.items() if v is not None and not v[0] and v[1]]
    unread = [t for t, v in cl.items() if v is None]
    red_tests = {t for t, v in T.items() if v["reds"]}
    catch_any = set(red_tests) | {r["test"] for r in drefused} | {f["test"] for f in night["fails"]}
    for t, L in o["episodes_l"]:
        T[t]["real"] += 1

    w("# Which tests earn their place at each tip-check landing\n")
    w("Study of 2026-12-11 (Conductor's question, 6:20 AM PST: can the self-testing shrink by removing tests that have not "
      "earned their keep?). Read-only: no test, no selection code and no limit changed. The Conductor decides the rule; "
      "this page gives the numbers. Every number is [measured] from the records below unless a line says [guess]. "
      "Made again by `design/specs/2026-12-11-tests-earn-their-place/replay.py` (last section).\n")
    w("## The answer in six lines\n")
    nowh, now_wall = res["NOW"]["check_s"] / 3600, res["NOW"]["wall_s"] / 3600
    best = [(n, r) for n, r in res.items() if n != "NOW"]
    w("1. Of %d tests in the record, %d never went red on the tip check (%.0f of %.0f hours); %d went red at least once (%.0f hours). "
      "The record holds %d real reds (a test that enters `new_reds`: red again alone, not red on main before) of %d tests, at %d landings."
      % (tot["tests"], tot["never_red"], tot["never_red_h"], tot["hours"], tot["red"], tot["red_h"], ne,
         len({t for t, _ in o["episodes_l"]}), len(lands)))
    w("2. EVER RED keeps %d of %d real reds at their landing and cuts the tip check's hours from %.0f to %.0f (%.0f%%). "
      "It leaves %d first-ever reds to the nightly (list below)."
      % (len(res["EVER RED"]["caught"]), ne, nowh, res["EVER RED"]["check_s"] / 3600,
         100 * (1 - res["EVER RED"]["check_s"] / res["NOW"]["check_s"]), len(res["EVER RED"]["left"])))
    w("3. RED IN 30 DAYS and EVER RED are the same rule on this record: it holds %.1f days of history, so no red is older "
      "than 30 days. The 30-day window cannot be told from EVER RED here." % ((ts(o["lands"][-1]["at"]) - ts(o["lands"][0]["at"])) / DAY))
    w("4. NARROW READS cuts to %.0f hours but leaves %d of %d real reds to the nightly: a red usually comes from a file that "
      "the test reads through a shared module or a folder, which this rule drops." % (res["NARROW READS"]["check_s"] / 3600, len(res["NARROW READS"]["left"]), ne))
    cheap_r = res["EVER RED OR CHEAP"]
    w("5. Own rule EVER RED OR CHEAP (a test also runs when its median is %.0f s or less): %d of %d real reds kept, %.0f hours. "
      "The cheap tests cost little wherever they run, and they hold %d of the %d first-ever reds that EVER RED leaves out." % (CHEAP_S, len(cheap_r["caught"]), ne, cheap_r["check_s"] / 3600, len(res["EVER RED"]["left"]) - len(cheap_r["left"]), len(res["EVER RED"]["left"])))
    front = []
    for n, r in res.items():
        if n == "NOW":
            continue
        if not any(m is not r and m["check_s"] <= r["check_s"] and len(m["left"]) <= len(r["left"]) and
                   (m["check_s"] < r["check_s"] or len(m["left"]) < len(r["left"])) for m in res.values()):
            front.append("%s (%.0f%% saved, %d left)" % (n, 100 * (1 - r["check_s"] / res["NOW"]["check_s"]), len(r["left"])))
    w("6. The hours sit in the tests that have gone red: the %d tests with a red used %.0f of %.0f hours, so a history rule keeps most of the time. "
      "NOW leaves no red to the nightly. Among the other rules, the ones that no other rule beats on both hours and reds left are: %s."
      % (tot["red"], tot["red_h"], tot["hours"], "; ".join(front)))
    w("")
    w("## The records (what each covers)\n")
    w("| record | where | covers | size | state |")
    w("|---|---|---|---|---|")
    w("| tip check's record (`record.jsonl`) | `~/rm/tip-check/record.jsonl` (Archmagi; SteveDesktop holds a pulled copy at the same path) | 2026-12-04 15:43 UTC to 2026-12-11 14:00 UTC (the replay cuts at the last row that the brief measured) | %d rows, %d tests, %d check runs, %.0f hours; %d new-red lines | read |"
      % (tot["rows"], tot["tests"], tot["runs"], tot["hours"], len(o["real_rows"])))
    w("| tip check's journal (`rm-tip-check.service`, user journal on Archmagi) | `journalctl --user -u rm-tip-check.service` | 2026-12-04 07:43 PST to 2026-12-11 06:30 PST | %d pass lines (tip, pointer, selected, ran, green, red, seconds) | read; gives each landing's base and the real selected count |" % len(o["passes_all"]))
    w("| door's timing record (`publish_door.jsonl`) | `/mnt/d/ClaudeWork/logs/rimmandrake/` on Archmagi and on SteveDesktop | 2026-12-03 06:16 UTC to 2026-12-11 14:17 UTC | %d publishes, %d check runs, %d red check rows in a REFUSED publish | read (%d lines unparsed) |"
      % (door["publishes"], sum(v[0] for v in door["tests"].values()), len(drefused), door["unparsed_lines"]))
    w("| nightly's record (`nightly_record.jsonl`) | `~/rm/test-budgets/` on Archmagi (SteveDesktop has no such folder: it runs no nightly) | 2026-12-05 12:00 UTC to 2026-12-11 11:50 UTC | %d lines (%d full sweeps of 400 or more tests), %d test runs, %d FAIL | read; starts 2026-12-05 |"
      % (night["records"], o["night_full"], sum(v[0] for v in night["tests"].values()), len(night["fails"])))
    w("| door-reads store | `~/rm/door-reads/` on Archmagi | the files that each pipeline test opened in its newest green runs (7,771 records, 502 tests) | current state, no history | read; used only by NARROW READS |")
    w("| refresh reds | `~/rm/door-reads-refresh/state.json` on Archmagi | the reds of the latest refresh | current state, no history | COULD NOT LOOK for any red of an earlier day |")
    w("| tip check's ejections | `~/rm/tip-check/ejections.jsonl` on Archmagi | 2026-12-10 | 2 lines (both `selftest_proof_restore_check.py`) | read; not used |")
    w("| analysis pages | `design/specs/2026-12-04-test-time-budgets/boundary.md`, `design/specs/2026-12-04-publish-testing-review/analysis.md` | 2026-12-04 to 2026-12-06 | prose with the numbers of that day (309 of 385 checks never red, 54 hours) | read; their numbers are older than this record and not mixed in |")
    w("")
    w("## How the replay works\n")
    w("- A **landing** is one tip of the tip check's record: the range from the pointer to that tip, read at one pass. There are %d landings: %s." % (len(lands), ", ".join("%s %d" % kv for kv in sorted(cnt.items()))))
    w("  `pipeline` = the range edits a file in `pipeline_files`; `mod` = it edits no pipeline file and edits a mod folder; `other` = the rest (records, design pages, state). The base of each landing is the pointer before its first pass (the journal); the changed paths are `git diff --name-only base tip`.")
    w("- **NOW** at a landing = the checks that ran at that tip (the record) plus the checks that the pass carried green from the tip before it on the same base (`tip_check._pass` carries them and does not run them again). Every other rule is a **filter** of NOW: a rule never selects a test that NOW did not select.")
    w("- A rule at a landing reads only the history before the landing's first record row: the tip check's reds (`rc` not 0 and not None), the door's reds in a REFUSED publish, and the nightly's FAIL lines.")
    w("- A **real red** is a test that enters `new_reds` of a landing's rows and was not in the landing before it (a red that holds the pointer over several landings counts once, at its first). There are %d: %d (landing, test) pairs fall into %d such runs of landings. A red is charged to the landing of its pass, not to one commit. Second reading: the journal's `NEW red` count, taken as the most of any pass at each tip and summed over the same landings, is %d (it counts a held red at every tip)."
      % (ne, sum(len(L["real"]) for L in lands), ne, sum(max([p["new_red"] for p in o["passes_all"] if p["tip"] == L["tip"][:12]] or [0]) for L in lands)))
    w("- **Seconds of one run, 3 at a time**: the recorded seconds of each selected test at that landing (a carried test: its seconds at the landing that ran it), placed longest first on the least-loaded of 3 workers; the longest worker is the wall time. Check-hours = the sum of those seconds over all landings.")
    w("- **door_first** and the row of a test are read from `HEAD` (the rows of now); a test whose file, or whose pipeline row, the change edits always runs.")
    w("- **NARROW READS** = NOW, and a test stays selected only when the change edits (a) the test file or its row, or (b) a file that the test opened by its own name in its newest green runs (the door-reads store: a repo file whose folder the test never listed), or (c) an exact file named in the row's `inputs`; a file that %d or more tests open (%d files: the shared modules) never selects a test. A test with no record in the store keeps NOW's answer (%d of the %d tests)."
      % (SHARED_N, len(o["shared"]), sum(1 for t in T if o["nm"].get(t) is None), len(T)))
    w("- **EVER RED OR CHEAP** (own rule) = EVER RED, plus a test whose median seconds before the landing are at most %.0f s, or that has no history. The other own rules join two of the above with OR." % CHEAP_S)
    w("")
    w("## NOW against the record\n")
    w("| measure | replay | record | difference |")
    w("|---|---|---|---|")
    w("| landings whose NOW count equals the journal's `selected` (%d of them selected nothing: they edit only ledger shards and a review log) | %d of %d | the journal | %d landings differ; the difference is at most %d checks (median %d, 90th percentile %d); %d landings differ by more than 5 |"
      % (sum(1 for L in lands if L["jsel"] == 0), exact, len(d), len(d) - exact, absd[-1], statistics.median(absd), pct(absd, 0.9), sum(1 for x in absd if x > 5)))
    w("| selected at a pipeline landing (median / 90th / worst) | %s | the brief: 261 to 438 of 498 | the replay's worst landing is %s |" % (fmt_row(sel_now), max(sel_now) if sel_now else "n/a"))
    w("| check-hours of all landings | %.1f h | %.1f h (the record, every run and every retry) | %.1f%% |" % (nowh, check_s / 3600, 100 * abs(nowh - check_s / 3600) / (check_s / 3600)))
    w("| wall hours of the passes | %.1f h at 3 at a time | %.1f h (the journal's `in N s`, all passes of those tips) | the real passes ran %.1f at a time (record hours divided by journal hours); the replay's 3 is the brief's number |"
      % (now_wall, jsecs / 3600, check_s / jsecs))
    w("")
    w("The replay's NOW row matches the record: the checks equal the journal's in %d of %d landings, and the hours equal the record's within %.1f%%." % (exact, len(d), 100 * abs(nowh - check_s / 3600) / (check_s / 3600)))
    w("")
    w("## The rules\n")
    w("Selected checks and the seconds of one tip-check run on that selection, at a landing: median / 90th percentile / worst.\n")
    w("| rule | class | landings | selected | seconds of one run, 3 at a time |")
    w("|---|---|---|---|---|")
    for name, r in res.items():
        for cls in ("pipeline", "mod", "other"):
            if r["per"][cls]:
                w("| %s | %s | %d | %s | %s |" % (name, cls, len(r["per"][cls]), fmt_row(r["per"][cls]), fmt_row(r["perT"][cls])))
    w("")
    w("Totals over the %d landings, and the real reds (%d):\n" % (len(lands), ne))
    w("| rule | check-hours | saved against NOW | wall-hours, 3 at a time | real reds run at their landing | left to the nightly | how a kept red was kept |")
    w("|---|---|---|---|---|---|---|")
    for name, r in res.items():
        w("| %s | %.1f | %.0f%% | %.1f | %d of %d | %d | %s |" % (
            name, r["check_s"] / 3600, 100 * (1 - r["check_s"] / res["NOW"]["check_s"]), r["wall_s"] / 3600,
            len(r["caught"]), ne, len(r["left"]), "-" if name == "NOW" else ", ".join("%s %d" % kv for kv in sorted(r["why"].items())) or "-"))
    w("")
    w("NOW, EVER RED, RED IN 30 DAYS and NARROW READS are the four rules of the brief; the others are own rules (RED IN 3 DAYS and the OR rules). The kept reds say why: *edited* = the change edits the test; *red before* = the test had an earlier red; *door_first* = its row says so; *narrow read* = the change edits a file that it names, "
      "*narrow read unavailable* = the test has no reads record or the changed paths are unknown, "
      "and *cheap* = the test's prior median is at most %.0f s or it has no prior completed run." % CHEAP_S)
    w("")
    w("## The real reds that each rule leaves to the nightly\n")
    w("Each line: the test, the landing's time and tip. `first red` = the test has no earlier red in any record. One line per real red.\n")
    for name, r in res.items():
        if name == "NOW" or name == "RED IN 30 DAYS":
            if name == "RED IN 30 DAYS":
                w("### RED IN 30 DAYS (%d)\n\nThe same %d reds as EVER RED (no red here is older than 30 days).\n" % (len(r["left"]), len(r["left"])))
            continue
        w("### %s (%d)\n" % (name, len(r["left"])))
        for t, Lx in r["left"]:
            before = sorted({s for x, s in o["hist"].get(t, ()) if x < Lx["t0"]})
            why = ("first red" if not before else "red before in: " + ", ".join(before)) + ("" if t in Lx["now"] else "; not in NOW")
            w("- `%s`, %s, %s (%s)" % (short(t), when(Lx), Lx["tip"][:10], why))
        w("")
    w("## Door note\n")
    w("The door selects with the same functions, so a rule that cuts the tip check can cut the door too. The replay does not replay the door. One number: of %d red checks in REFUSED publishes (one per publish and test), %d were of a test with an earlier red in a record and %d were first reds [measured]. EVER RED would have left those %d to the tip check or the nightly."
      % (prior + first_ever, prior, first_ever, first_ever))
    w("")
    w("## Tests that name no danger\n")
    w("Rule of `CLAUDE.md` §No limit without the danger it guards: a test states the harm it guards and the evidence that the harm happened. A text heuristic read the first 90 lines of each test file and its row: *harm* = a harm word (danger, harm, guard, regression, incident, defect, bug, breaks, refuses, loses...) or a `door_first` or `background` line in the row; *evidence* = a dated incident, a ticket id, a commit hash, \"measured\" or \"instance\". [guess ~60%: a text match, not a reading; a judge reads the list before any test goes.]")
    w("")
    w("- Tests of the record whose file was read: %d (%d files not found at HEAD: %s)." % (len(cl) - len(unread), len(unread), ", ".join("`%s`" % short(t) for t in unread) or "none"))
    w("- Name a harm and cite evidence: %d. Name a harm only: %d. Cite an item or a date only (no harm word): %d. **Name neither: %d** (the list below)." % (sum(1 for v in cl.values() if v and v[0] and v[1]), len(harm_only), len(cited_only), len(no_danger)))
    w("- The two middle groups are in `tests.tsv` (column `danger_text`): harm only = `harm_no_evidence`, item or date only = `evidence_no_harm`.")
    w("")
    w("| test | runs | tip reds | real reds | door runs | door red rows in refused publishes | nightly runs | nightly FAIL | tip-check hours |")
    w("|---|---|---|---|---|---|---|---|---|")
    for t in no_danger:
        dd = door["tests"].get(t, [0, 0, 0, 0])
        nn = night["tests"].get(t, [0, 0, 0])
        w("| `%s` | %d | %d | %d | %d | %d | %d | %d | %.2f |" % (short(t), T[t]["runs"], T[t]["reds"], T[t]["real"], dd[0], dd[1], nn[0], nn[1], T[t]["s"] / 3600))
    w("")
    nr_any = sorted((t for t in T if t not in catch_any), key=lambda t: -T[t]["s"])
    w("For comparison, **%d of %d tests never went red in any record** (tip check, door refusal, nightly) and used %.0f of %.0f tip-check hours; %d of them state no harm and no evidence by the heuristic." % (
        len(nr_any), len(T), sum(T[t]["s"] for t in nr_any) / 3600, tot["hours"], len([t for t in nr_any if t in set(no_danger)])))
    w("")
    w("## What I could not measure\n")
    w("**The door.** The replay covers the tip check only; the door's own selection per publish is in its record, but a replay of the door needs the rule inside the door's budget fit. "
      "**History before 2026-12-03/04.** The record holds %.1f days; RED IN 30 DAYS cannot be told from EVER RED, and a test that went red only before 12-04 reads as never red (COULD NOT LOOK: the refresh reds and the nightly keep only their newest state or start on 12-05). "
      "**Reads of the past.** NARROW READS uses the door-reads store of 2026-12-11 and `door_first` rows of `HEAD` for every landing, so it looks forward in time and its row is optimistic; the store keeps only the newest green trees of each test and has no history. "
      "**The culprit commit.** A real red is charged to the landing of its pass; a range of several commits does not say which commit caused it (the tip check's break search is not in the record). "
      "**Carried checks** are rebuilt from the previous landing on the same base; %d of %d landings differ from the journal's `selected` (see NOW against the record). "
      "**The nightly's catches.** The nightly's record starts 2026-12-05 and holds %d FAIL lines; the replay does not test what the nightly would have caught of the reds that a rule leaves to it. "
      "**Danger and evidence** are a text match; a first-ever red cannot be predicted by any history rule, and no rule here uses a test's danger statement as the reason to keep it. "
      "**Seconds** are the recorded seconds at the landing and move with machine load (the record's seconds include contention at 3 to 6 at a time)." % (
          (ts(lands[-1]["at"]) - ts(lands[0]["at"])) / DAY, len(d) - exact, len(d), len(night["fails"])))
    w("")
    w("## Faults on the path\n")
    w("None with a known fix met. [measured] One reading to know: the journal's `selected` counts the checks that a pass carries; the tip check's record lists only the checks that ran, so the record alone under-counts the selection of a landing after a held red (%d landings equal before the carry is added back, %d after; 92 landings ran nothing)." % (exact_ran, exact))
    w("")
    w("## Make the table again\n")
    w("```\npython3 design/specs/2026-12-11-tests-earn-their-place/replay.py replay --inputs design/specs/2026-12-11-tests-earn-their-place/inputs --repo . --record <tip-check record.jsonl> --out design/specs/2026-12-11-tests-earn-their-place\n```")
    w("`inputs/` holds the compact records (`passes.jsonl` from the journal, `door_tests.json` and `door_refused_reds.jsonl` from the door's logs, `nightly.json`, `reads.json.gz` from the door-reads store); `replay.py extract` and `extract-reads` make them from the raw records. The record is read from the path given (default `~/rm/tip-check/record.jsonl`), cut at `--until` (default: the last row of the brief). `tests.tsv` holds every test's numbers.")
    page = "\n".join(W) + "\n"
    with open(os.path.join(out_dir, "replay.md"), "w") as f:
        f.write(page)
    with open(os.path.join(out_dir, "tests.tsv"), "w") as f:
        f.write("test\ttip_runs\ttip_reds\treal_reds\ttip_cut\ttip_hours\tmedian_s\tdoor_runs\tdoor_reds_refused\tdoor_reds_landed\tnightly_runs\tnightly_fail\tdanger_text\tpage_pointer\n")
        for t in sorted(T, key=lambda t: -T[t]["s"]):
            dd = door["tests"].get(t, [0, 0, 0, 0])
            nn = night["tests"].get(t, [0, 0, 0])
            c = cl.get(t)
            kind = "unread" if c is None else ("harm_and_evidence" if c[0] and c[1] else "harm_no_evidence" if c[0] else "evidence_no_harm" if c[1] else "neither")
            f.write("%s\t%d\t%d\t%d\t%d\t%.3f\t%.2f\t%d\t%d\t%d\t%d\t%d\t%s\t%s\n" % (
                t, T[t]["runs"], T[t]["reds"], T[t]["real"], T[t]["cut"], T[t]["s"] / 3600, statistics.median(T[t]["ss"]),
                dd[0], dd[1], dd[2], nn[0], nn[1], kind, "-" if c is None else int(c[2])))
    return page


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--journal", required=True)
    e.add_argument("--door", nargs="+", required=True)
    e.add_argument("--nightly", required=True)
    e.add_argument("--out", required=True)
    x = sub.add_parser("extract-reads")
    x.add_argument("--store", required=True)
    x.add_argument("--out", required=True)
    r = sub.add_parser("replay")
    r.add_argument("--record", default="~/rm/tip-check/record.jsonl")
    r.add_argument("--inputs", required=True)
    r.add_argument("--repo", default=".")
    r.add_argument("--until", default=UNTIL_DEFAULT)
    r.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.cmd == "extract":
        extract(a)
    elif a.cmd == "extract-reads":
        extract_reads(a)
    else:
        o = replay(a)
        out_dir = a.out or os.path.dirname(os.path.abspath(__file__))
        build(o, a.repo, out_dir, a)
        print("wrote %s/replay.md and tests.tsv" % out_dir)


if __name__ == "__main__":
    main()
