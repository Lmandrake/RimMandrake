"""testq/gaps.py -- the filler's evidence-gap order (TESTQ_FILL_RANK_BY_EVIDENCE_GAPS).

Spec: design/RimMandrake/work_allocation_framework_2026-10-26.md section 6.3. It replaces "the stalest chains of
FlowWorks first". When SteveDesktop's lane is idle, `testq.py fill MOD` queues the first non-empty rank, in this order:

  1. fix_landed   a chain whose latest valid run FAILED, and a fix has landed since then: a commit after that run's
                  runner_sha names the chain, one of its FAIL rows or the item the run was for, or it changes files
                  that modcheck's `--changed` maps to the chain. Queued with purpose "fix" against the FAIL rows'
                  owner. FAIL rows with different owners cannot share one chain-level fix pick
                  (fix_uses_passing_rows_item).
  2. item_owed    a built or validated rimflow item owing a live level a testq run can give (L1, L2 or GREEN-MIN),
                  linked to a chain of MOD the way `modcheck run --item` links them: the chain's source names the item,
                  or the item's ledger text names the chain or one of its rows. Purpose "guard", recorded against the
                  item through row_items.
  3. unmeasured   a chain whose latest valid run at the current identity has UNMEASURED or NOT_RUN rows, except a
                  DRY chain (its last two runs measured nothing; see testq.is_dry).
  4. never_run    a chain with no valid run at the current identity, stalest first.
  The filler queues only ranks 1 and 2 (FILL_RANKS: work a mod owes). Ranks 3 and 4 are counted and named, never queued.
  The winning rank supplies the pick's owner and reason (owed_rank_overwrites_fix_owner).
  5. the sweep    is not the filler's: it is a named act (`testq.py sweep`), no timer queues it.

ONE VERDICT PER CODE VERSION (owner ruling by card 2026-10-31, "Retest only after a code change"; retest.py): a chain
holding a verdict of any kind at its current code version is in NO rank: not a PASS, not a FAIL (a fix that changed no
code changed nothing), not a GAP (a row owed a live check stays owed however often it runs), not a flaky chain (it is
reported in the plan; the repeatability budget, which spent lane time at unchanged code, is gone). A run with no
chain_versions (from before the rule) counts at its identity; a stamped --rows job settles nothing: it ran a prefix. A
harness run is no verdict: its chains are HELD while the repair item for its cause is open, and run once it closes.

IDENTITY. A valid run is a DONE result. Its identity is result.deployed: each mod's dll and defs sha256 plus the
ModsConfig sha256, i.e. what was on the game's disk. The CURRENT identity is that of MOD's latest valid run, unless
MOD's source has changed since that run's runner_sha (the next run deploys a new build); then it is unknown and every
chain counts as never run at it. A run with no `deployed` block has no identity, so it never blocks a re-run.

modcheck (the chain catalogue, item links and `--changed`) is reached through gapprobe.py, a subprocess in this
checkout's src/RimMandrake/Utils/modcheck. A checkout without it, or without MOD's source, cannot see ranks 2 or the
file half of 1. The plan then says "blind: ..." in its text rather than pretending those ranks are empty.
When only gap ranks are visible, the filler says it could not determine owed work (blind_plan_reports_no_owed_work).
"""
import functools
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import retest as R  # noqa: E402
import schema as S  # noqa: E402

RANKS = ("fix_landed", "item_owed", "unmeasured", "never_run")
# The ranks the idle lane may queue: work a mod owes (RIMMANDRAKE_MEASURE_LANE_FILLER_FAULTS_FOUND_THEN_REPLACE_WITH_OWED_LIVE_WORK).
# Measured 2026-11-10..24: 577 filler jobs from the gap ranks (unmeasured, never_run), 85 of 121 lane hours, and no mod
# fault; every item their FAILs closed was a check, harness or mod-list fault. The gap ranks are still counted and named.
FILL_RANKS = ("fix_landed", "item_owed")
PURPOSE = {"fix_landed": "fix", "item_owed": "guard", "unmeasured": "guard", "never_run": "guard"}
LIVE_LEVELS = ("L1", "L2", "GREEN-MIN")       # the levels one testq run can give an item (minimal list, live)
SITE_HOLD_ROW = "<site hold"
TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
GIT_TIMEOUT_S = 60  # budget: danger=a hung git read (a stuck drvfs read) holds its caller; longest=3.8s (210 local git calls sampled at load 20 to 52, 2026-11-24)
# budget: danger=a hung probe holds the ranking of the fill; evidence=at 120 s the ranking went blind; longest=118s (a FlowWorks
# budget: probe at load 20, 2026-11-24)
PROBE_TIMEOUT_S = 1200     # a hang guard. A FlowWorks probe took 78 to 118 s at load 20 (2026-11-24); at 120 the ranking went blind


# ---------------------------------------------------------------- runs and identity

def identity_of(res):
    """-> a 12-hex identity of what a result ran against (result.deployed), or None when it has no deployed block."""
    dep = (res or {}).get("deployed") or {}
    mods = dep.get("mods") or {}
    if not mods:
        return None
    key = {"mods": {k: [(v or {}).get("dll_sha256"), (v or {}).get("defs_sha256")] for k, v in sorted(mods.items())},
           "modsconfig": dep.get("modsconfig_sha256_prerun")}
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:12]


def chain_verdict(rows):
    """-> (verdict, fail_rows) for one chain's rows in one run. verdict: FAIL (a row FAILED), GAP (a row UNMEASURED or
    NOT_RUN, none FAILED), PASS (every row that ran PASSED or was SKIPped), or None (nothing ran but the site hold:
    the site, not the chain, so no verdict)."""
    real = [r for r in rows if not str(r.get("row") or "").startswith(SITE_HOLD_ROW)]
    ran = [r for r in real if r.get("verdict") not in ("NOT_RUN", "SKIP")]
    if not ran:
        return (None, []) if not real or all(r.get("verdict") == "SKIP" for r in real) else ("GAP", [])
    fails = [r.get("row") for r in ran if r.get("verdict") == "FAIL"]
    if fails:
        return "FAIL", fails
    if any(r.get("verdict") not in ("PASS", "SKIP") for r in real):
        return "GAP", []
    return "PASS", []


def valid_runs(mod, recs):
    """-> [{t, id, sha, ident, items, chains: {chain: (verdict, fail_rows)}, failed_items, versions, partial, harness}]
    oldest first: MOD's DONE results. `failed_items` is the set of mapped owners (None for an unmapped row) per
    failed chain. A harness chain is not in `chains`; it is in `harness`, {chain: cause}."""
    out = []
    for rec in recs:
        job, res = (rec or {}).get("job") or {}, (rec or {}).get("result") or {}
        if job.get("mod") != mod or res.get("outcome", "DONE") != "DONE" or not res.get("rows"):
            continue
        kept, _, causes = R.split_rows(res["rows"])
        by = {}
        for r in kept:
            if r.get("chain"):
                by.setdefault(r["chain"], []).append(r)
        chains = {c: v for c, v in ((c, chain_verdict(rows)) for c, rows in by.items()) if v[0]}
        items = sorted({i for i in [job.get("item")] + list((job.get("row_items") or {}).values()) if i})
        ri = job.get("row_items") or {}
        # the item each chain's rows were recorded against (ingest.groups_of): its row id, else its chain, else the job's
        chain_items = {c: next((ri[r["row"]] for r in rows if r.get("row") in ri), None) or ri.get(c) or job.get("item")
                       for c, rows in by.items()}
        failed_items = {c: {ri.get(row) or ri.get(c) or job.get("item") for row in fail_rows}
                        for c, (_, fail_rows) in chains.items() if fail_rows}
        sel = job.get("selector") or {}
        harness = {c: why for c, why in causes.items() if c != R.ORPHAN}
        if R.ORPHAN in causes:      # the run died: a chain it was asked for and never reached is the same fault
            harness.update({c: causes[R.ORPHAN] for c in sel.get("chains") or [] if c not in by and c not in harness})
        died = causes.get(R.ORPHAN) if sel.get("full") else None    # its chains: every one, known to harness_last
        out.append({"t": S.parse_ts(rec.get("finished") or res.get("finished") or job["submitted"]),
                    "died": died, "reached": set(by), "id": job.get("id"), "sha": res.get("runner_sha") or job.get("source_sha"),
                    "ident": identity_of(res), "items": items, "chain_items": {c: i for c, i in chain_items.items() if i},
                    "chains": chains, "failed_items": failed_items,
                    "versions": res.get("chain_versions"), "partial": bool(sel.get("rows")), "harness": harness})
    out.sort(key=lambda r: (r["t"], r["id"] or ""))
    return out


def verdict_versions(runs):
    """-> {chain: {code version}} with a verdict recorded."""
    out = {}
    for run in runs:
        if run["partial"] or not run["versions"]:
            continue
        for c in run["chains"]:
            if run["versions"].get(c):
                out.setdefault(c, set()).add(run["versions"][c])
    return out


def harness_last(mod, runs, recs, every=()):
    """-> {chain: cause}: chains whose latest attempt was a harness run. A job that left no sheet names its chains
    through its selector; a --full one stood for EVERY chain, or the sweep would repeat its death nightly."""
    events = [(run["t"], run["id"] or "", dict({c: run["died"] for c in every if c not in run["reached"]}, **run["harness"])
               if run.get("died") else run["harness"], set(run["chains"])) for run in runs]
    for rec in recs:
        job, res = (rec or {}).get("job") or {}, (rec or {}).get("result") or {}
        cause = R.job_cause(res) if job.get("mod") == mod else None
        if cause:
            sel = job.get("selector") or {}
            chains = every if sel.get("full") else sel.get("chains") or []
            events.append((S.parse_ts(rec.get("finished") or res.get("finished") or job["submitted"]),
                           job.get("id") or "", {c: cause for c in chains}, set()))
    last = {}
    for _, _, harness, measured in sorted(events, key=lambda e: e[:2]):
        for c in measured:
            last.pop(c, None)
        last.update(harness)
    return last


def chain_state(runs, ident):
    """-> {chain: {"last": (run, verdict, fail_rows), "at": (run, verdict) latest at IDENT or None, "flaky": bool,
    "age": t of its latest valid run}}. IDENT None (unknown) matches no run."""
    st = {}
    for run in runs:
        for c, (v, fails) in run["chains"].items():
            s = st.setdefault(c, {"last": None, "at": None, "seen": set(), "age": 0})
            s["last"], s["age"] = (run, v, fails), run["t"]
            if ident is not None and run["ident"] == ident:
                s["at"] = (run, v)
                s["seen"].add(v)
    for s in st.values():
        s["flaky"] = {"PASS", "FAIL"} <= s.pop("seen")
    return st


# ---------------------------------------------------------------- git (this checkout; injectable for selftests)

def repo_root():
    return os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def git(*args):
    """-> stdout, or None when git cannot answer (an unknown sha, no repo)."""
    try:
        r = subprocess.run(["git", "-C", repo_root()] + list(args), capture_output=True, text=True,
                           timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def mod_dir_rel(mod):
    for t in TIERS:
        rel = "src/%s/%s" % (t, mod)
        if os.path.isdir(os.path.join(repo_root(), rel)):
            return rel
    return None


def source_moved(mod, sha, g=git):
    """True when MOD's source differs between SHA and origin/main; None when that cannot be told."""
    rel = mod_dir_rel(mod)
    if not sha or not rel:
        return None
    out = g("diff", "--name-only", sha, "origin/main", "--", rel)
    return None if out is None else bool(out.strip())


def commits_since(sha, g=git):
    """-> [(short sha, message)] of commits after SHA up to origin/main, or None when git cannot answer."""
    if not sha:
        return None
    out = g("log", "--format=%h%x1f%B%x1e", "%s..origin/main" % sha)
    if out is None:
        return None
    return [tuple(c.strip("\n").split("\x1f", 1)) for c in out.split("\x1e") if c.strip()]


def names_in(text, name):
    """modcheck targeting._names_in: a name with an underscore or digit as a whole token; a one-word name only in
    backticks."""
    if "_" in name or any(ch.isdigit() for ch in name):
        return re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(name), text) is not None
    return ("`%s`" % name) in text


# ---------------------------------------------------------------- modcheck, through gapprobe.py

_PROBE_MEMO = {}


def probe(mod, items, since):
    """-> gapprobe.py's answer {"chains", "offline", "item_chains", "changed"}, or {"blind": why}.
    Answered once per process for one (src tree at origin/main, mod, items, since): a fill whose pick names a chain
    modcheck no longer declares ranks again (testq.fill_rank_declared), and each FlowWorks probe takes 78 s (2 of 224 s
    in one fill_plan, 2026-12-10, OPS_STEVE_FEED_IDLE_LANE_HURP). The danger of a memo is a stale answer. The answer
    reads this checkout's code and `since..origin/main`, so the key holds the src tree at origin/main: a code commit runs
    the probe again, while the ledger and data commits that move the dispatch clone's HEAD every few minutes do not (a
    HEAD key missed on them, measured 2026-12-10). A blind answer is never kept; with no tree to read nothing is kept. An
    uncommitted edit of this checkout during one process is not seen (the dispatch clone's code changes only before the
    tick, at verified_pointer sync); a stale answer lives at most one process, one fill or one steward pass.
    """
    script = os.path.join(HERE, "gapprobe.py")
    if not os.path.isfile(os.path.join(HERE, "..", "modcheck", "cli.py")):
        return {"blind": "no modcheck in this checkout (a sparse dispatch clone needs src/RimMandrake/Utils/modcheck)"}
    if not mod_dir_rel(mod):
        return {"blind": "no source for %s in this checkout" % mod}
    stdin = json.dumps({"mod": mod, "items": items, "since": since}, sort_keys=True)
    tree = (git("rev-parse", "origin/main:src") or "").strip()
    key = (tree, stdin) if tree else None
    if key in _PROBE_MEMO:
        return json.loads(_PROBE_MEMO[key])
    try:
        r = subprocess.run([sys.executable, script], input=stdin,
                           capture_output=True, text=True, timeout=PROBE_TIMEOUT_S, cwd=repo_root())
        out = json.loads((r.stdout or "").strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return {"blind": "gapprobe failed: %s" % ((r.stderr or "").strip()[-200:] if "r" in locals() else "no run")}
    if key and isinstance(out, dict) and not out.get("blind"):
        _PROBE_MEMO[key] = json.dumps(out)     # kept as text: a caller's edit of its answer never reaches the memo
    return out


def ledger():
    """-> (model, events, world): the replayed ledger (production: every shard; a selftest: RIMFLOW_LEDGER)."""
    rf = os.path.abspath(os.path.join(HERE, "..", "..", "rimflow"))
    if os.path.dirname(rf) not in sys.path:
        sys.path.insert(0, os.path.dirname(rf))
    from rimflow import model
    model.EVENTS = os.environ.get("RIMFLOW_LEDGER") or model.EVENTS
    events = model.read()
    return model, events, model.replay(events)


def owed_items(world=None):
    """-> {item id: ledger text (title, note texts, prose file)} for built/validated items owing a level in
    LIVE_LEVELS, or None when the ledger cannot be read. WORLD is ledger()'s (model, events, world)."""
    try:
        model, events, w = world or ledger()
    except Exception:      # noqa: BLE001 - a ledger that cannot be read hides rank 2; the plan says so
        return None
    out = {}
    for iid, it in w.items.items():
        if it.state not in ("built", "validated") or not set(it.owed_levels()) & set(LIVE_LEVELS):
            continue
        text = [it.title or ""]
        for h in it.history:
            ev = events[h] if isinstance(h, int) and 0 <= h < len(events) else h
            if isinstance(ev, dict) and ev.get("text"):
                text.append(str(ev["text"]))
        p = os.path.join(getattr(model, "ITEMS", ""), iid + ".md")
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    text.append(fh.read())
            except OSError:
                pass
        out[iid] = "\n".join(text)
    return out


# ---------------------------------------------------------------- the order

def routed_ids(world):
    """-> {item ids} the Test Pilot rule routes (rimflow testpilot_route.routed over WORLD = ledger()), or set()."""
    if not world:
        return set()
    try:
        model, events, w = world
        rf = os.path.abspath(os.path.join(HERE, "..", "..", "rimflow"))
        if os.path.dirname(rf) not in sys.path:
            sys.path.insert(0, os.path.dirname(rf))
        from rimflow import testpilot_route
        return {v["id"] for v in testpilot_route.routed(w, events)}
    except Exception:      # noqa: BLE001 - no ledger, no routing
        return set()


def pilot_chains(world, st, pr):
    """-> {chain: item id} for chains tied to an item the Test Pilot rule routes (rimflow testpilot_route). A Test
    Pilot, not another code-and-retest run, takes those; the filler, the sweep and submit all skip them. A chain is tied
    to the item that OWNS it (owner_of: the strongest link, never a passing mention), and a chain no owed item owns to
    the item its latest run's rows were recorded against (that run's chain_items, else its only item). Never to every
    item a multi-item run listed, nor every item naming it: that held 13 of 19 FlowWorks chains for pilots of items
    that did not own them (STEVE_FILLER_DIAGNOSE_NINETY_CHAINS_HELD). An unreadable ledger routes nothing."""
    routed = routed_ids(world)
    if not routed:
        return {}
    own = owner_of(pr)
    out = {c: iid for c, iid in own.items() if iid in routed}
    for c, s in st.items():
        if c in own:
            continue
        run = s["last"][0]
        iid = (run.get("chain_items") or {}).get(c)
        if iid is None and len(run.get("items") or []) == 1:
            iid = run["items"][0]
        if iid in routed:
            out[c] = iid
    return out


def stage6_tests(mod):
    """-> {id: test} of MOD's table entries, or None when the table cannot be read."""
    try:
        with open(os.path.join(repo_root(), "design", "concepts", mod, "version", "test_table.json"), encoding="utf-8") as f:
            return {k: t for k, t in (json.load(f).get("tests") or {}).items() if isinstance(t, dict)}
    except (OSError, ValueError):
        return None


def chain_specs(mod, tests):
    """-> {chain: spec} of the chains that version/exercises.json declares under `chains`, for a chain that no stage-6 check
    names: {"file", "entry", "reads", "exercises", "like": [check ids whose declared lists it takes too]}. Not the locked
    table. {} when none. A declaration that cannot be read, or a `like` that names no declared check, declares nothing."""
    try:
        with open(os.path.join(repo_root(), "design", "concepts", mod, "version", "exercises.json"), encoding="utf-8") as f:
            d = json.load(f)
        out = {}
        named = {c for t in tests.values() if str(t.get("stage")) == "6" for c in (t.get("testq") or {}).get("chains") or []}
        for c, x in (d.get("chains") or {}).items():
            like = x.get("like") or []
            if c in tests or c in named or not all((d.get("checks") or {}).get(k) for k in like):
                continue
            own = list(x.get("exercises") or [])            # its own entry for a file stands over a `like` list's
            mine = {p.split("::")[0] for p in own}
            got = own + [p for k in like for p in d["checks"][k] if p.split("::")[0] not in mine]
            if x.get("file") and got:
                out[c] = {"stage": "chain", "kind": "live_minimal", "file": x["file"], "entry": x.get("entry") or c,
                          "reads": list(x.get("reads") or []) + [x["file"]], "exercises": sorted(set(got))}
        return out
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _relation(mod, tests, new):
    """The change relation of MOD at NEW (rimflow/rerun_relation.py: the files, the C# members and the test entry a check
    declares, the mod's exercises.json with it). One per process and commit: it caches what it reads."""
    rf = os.path.join(HERE, "..", "..", "rimflow")
    if rf not in sys.path:
        sys.path.append(rf)
    import rerun_relation as RR
    key = (mod, new)
    if key not in _REL:
        _REL[key] = RR.Relation(repo_root(), mod, tests, new=new)
    return _REL[key]


_REL = {}
RELATION_CACHE = "relation_cache.json"
RELATION_CACHE_KEEP = 10000   # budget: see _related


def _cache_key(mod, chain, old, new, tests, g, checks=None):
    """What the answer reads at NEW: the mod's own tree, its version folder, the files that CHECKS (the checks that decide
    CHAIN; every test when None) declare elsewhere, and the relation's code. None when git cannot say (nothing is cached).
    Only the chain's own checks: a path another chain's check reads (the ledger, written every minute) changed the key
    on every tick, so no kept answer was ever found again (RIMMANDRAKE_FIX_STEVEDESKTOP_TOP_WASTE_HE_SAID_END_THIS)."""
    root = next((os.path.join("src", t, mod) for t in TIERS if os.path.isdir(os.path.join(repo_root(), "src", t, mod))), None)
    if not root:
        return None
    rel = _relation(mod, tests, new)
    paths = {root, "design/concepts/%s/version/test_table.json" % mod, "design/concepts/%s/version/exercises.json" % mod,
             "src/RimMandrake/rimflow/rerun_relation.py", "src/RimMandrake/rimflow/declaration_check.py"}
    for t in sorted(tests if checks is None else checks):
        spec = tests.get(t) or {}
        paths.update(p.rstrip("/") for p in rel._paths(t, spec)[0] if not p.startswith(root + "/") and not os.path.isabs(p))
    out = g("ls-tree", new, "--", *sorted(paths))
    if not out:
        return None
    return hashlib.sha256(("%s|%s|%s|%s" % (mod, chain, old, out)).encode()).hexdigest()[:24]


def untouched(mod, chain, old_sha, new_sha, changed=None, tests=None, g=git, mod_reads=None):
    """-> True | False | None. True: the change OLD_SHA..NEW_SHA touches nothing that a stage-6 check of CHAIN reads or
    exercises (rerun_relation.py, the one change relation). False: it touches one. A chain that no check names is read by
    its own declaration (chain_specs), else by MOD_READS, the paths its whole mod reads (gapprobe.mod_reads). None: nothing
    says what the chain reads, a check that names it declares nothing, or the relation cannot be read: the chain runs again.
    CHANGED / TESTS stand in for git's file list and the test table: then the checks' declared `reads` decide, by path."""
    real = changed is None and tests is None
    tests = stage6_tests(mod) if tests is None else tests
    checks = {k: t for k, t in (tests or {}).items()
              if str(t.get("stage")) == "6" and chain in ((t.get("testq") or {}).get("chains") or [])}
    if real and not checks:
        specs = chain_specs(mod, tests or {}) if tests else {}
        if chain in specs:
            return _related(mod, chain, {chain: specs[chain]}, old_sha, new_sha, tests, g)
        return _whole(mod_reads, old_sha, new_sha, g)
    if not checks or any(not t.get("reads") for t in checks.values()):
        return None
    if real:
        return _related(mod, chain, checks, old_sha, new_sha, tests, g)
    if changed is None:
        out = g("diff", "--name-only", old_sha, new_sha) if old_sha and new_sha else None
        if out is None:
            return None
        changed = [l for l in out.splitlines() if l.strip()]
    reads = [r.rstrip("/") for t in checks.values() for r in t["reads"]]
    return not any(f == r or f.startswith(r + "/") for f in changed for r in reads)


def _whole(mod_reads, old_sha, new_sha, g):
    """The relation of a chain by its whole mod: True when no file under MOD_READS differs, None when that cannot be told."""
    if not mod_reads or not old_sha or not new_sha:
        return None
    out = g("diff", "--name-only", "--no-renames", old_sha, new_sha, "--", *mod_reads)
    return None if out is None else not out.strip()


def _related(mod, chain, checks, old_sha, new_sha, tests, g):
    import testq as T
    new_sha = (g("rev-parse", "--verify", "-q", new_sha + "^{commit}") or "").strip() if new_sha else None   # a ref moves
    if not old_sha or not new_sha:
        return None
    path = T.q(RELATION_CACHE)
    cache = T.read_json(path) or {}
    tests = dict(chain_specs(mod, tests), **tests)      # one relation per mod and commit: every chain's declaration is in it
    try:
        key = _cache_key(mod, chain, old_sha, new_sha, tests, g, checks)
        if key and key in cache:
            return cache[key]
        rel = _relation(mod, tests, new_sha)
        got = [rel.touches(k, old_sha)[0] for k in sorted(checks)]
    except Exception:  # noqa: BLE001 - a relation that could not be read is no answer: the chain runs again
        return None
    ans = False if "touched" in got else None if "unreadable" in got else True
    if key and ans is not None:         # an answer is the same for the same bytes; "could not look" is asked again
        # budget: danger=the file grows with every commit that moves a mod's reads, and each answer reads it whole;
        # need=about 900 keys for one fill round (29 wired mods x about 30 chains, 2026-11-25); 400 evicted a mod's
        # answers before its next rank (RIMMANDRAKE_FIX_STEVEDESKTOP_TOP_WASTE_HE_SAID_END_THIS)
        cache = dict(list((T.read_json(path) or {}).items())[-RELATION_CACHE_KEEP:], **{key: ans})
        try:
            S.dump(cache, path)
        except OSError:
            pass
    return ans


def settled(mod, recs, world=None, g=None, prober=None, items=None):
    """-> {"settled": chains with a verdict at their code version, "held": chains waiting for a repair item, "runs",
    "ident", "moved", "st", "pr", "items", "blind"}: the retest rule, for rank and for every other door (submit, sweep)."""
    g, prober = g or git, prober or probe
    runs = valid_runs(mod, recs)
    latest = runs[-1] if runs else None
    ident, moved = (latest or {}).get("ident"), None
    if latest and ident:
        moved = source_moved(mod, latest["sha"], g)
        if moved:
            ident = None
    st = chain_state(runs, ident)
    blind = []
    fails = {c: s["last"] for c, s in st.items() if s["last"][1] == "FAIL"}
    since = sorted({run["sha"] for run, _, _ in fails.values() if run["sha"]})
    try:
        world = world or ledger()
    except Exception:  # noqa: BLE001 - a ledger that cannot be read hides ranks and repairs; the plan says so
        world = None
    items = owed_items(world) if world else None
    if items is None:
        blind.append("the ledger could not be read (rank 2, repair holds)")
    pr = prober(mod, items or {}, since)
    if pr.get("blind"):
        blind.append(pr["blind"])
    now_v = pr.get("versions") or {}
    done_v = verdict_versions(runs)
    settled_set, by_identity = set(), set()
    for c in set(st) | set(now_v):
        v = now_v.get(c)
        at = (st.get(c) or {}).get("at")
        if v and v in done_v.get(c, ()):
            settled_set.add(c)
        elif at and not (v and (at[0]["versions"] or {}).get(c)) \
                and not (at[0]["partial"] and (v or (at[0]["versions"] or {}).get(c))):
            by_identity.add(c)      # a run from before chain_versions, or no version known: the identity decides. A
            #                         --rows run is a verdict on its prefix once a version can tell: only the old rule's
    settled_set |= by_identity
    gm = functools.lru_cache(None)(g)       # many chains passed at one commit: one answer from git for this call
    for c, s_ in st.items():     # a PASS whose checks nothing touched since its commit stands (the code version hashes the whole mod)
        if c not in settled_set and s_["last"][1] == "PASS" and not s_["last"][0]["partial"] \
                and untouched(mod, c, s_["last"][0]["sha"], "origin/main", g=gm, mod_reads=pr.get("reads")) is True:
            settled_set.add(c)
    skew = sorted(c for c, s in st.items() if latest and s["last"][0]["sha"] == latest["sha"] and not moved
                  and now_v.get(c) and (s["last"][0]["versions"] or {}).get(c) not in (None, now_v[c])
                  and latest["sha"] and g("rev-parse", "--short", "origin/main") is not None
                  and not g("diff", "--name-only", latest["sha"], "origin/main"))
    if skew:
        blind.append("code version skew: %s differ from the run at this very sha (host-dependent hash?)"
                     % ",".join(skew[:4]))
    w_items = getattr(world[2], "items", {}) if world else {}
    last = harness_last(mod, runs, recs, set(pr.get("chains") or []) | set(st))
    held = sorted(c for c, why in last.items() if c not in settled_set and R.repair_open(w_items, why))
    pilot = pilot_chains(world, st, pr)
    held = sorted(set(held) | set(pilot))
    return {"settled": settled_set, "held": held, "pilot": pilot, "runs": runs, "ident": ident, "moved": moved, "st": st, "pr": pr,
            "items": items, "blind": blind, "fails": fails, "harness": last, "by_identity": by_identity}


LINK_STRENGTH = {"source": 0, "chain": 1, "row": 2}


def owner_of(pr):
    """-> {chain: item id}: of the owed items linked to a chain (pr item_chains), the one its verdict is recorded
    against. The strongest link wins (gapprobe link_kind: the chain's source names the item, then the item's text names
    the chain, then only one of its rows), then the item linking the fewest chains (the most specific), then the id.
    Never the first by name alone: CAUSEWAY_DIAGNOSE_WAITS_AT_THE_LIP named five shared FlowWorks chains in passing,
    took every one of their verdicts and gathered 313 partials (TESTQ_FIX_ROW_ITEMS_FIRST_ALPHABETICAL).
    A link with no kind (an older probe) counts as a chain-name link."""
    ic, kind = pr.get("item_chains") or {}, pr.get("link_kind") or {}
    best = {}
    for iid, chains in ic.items():
        for c in chains:
            key = (LINK_STRENGTH.get((kind.get(iid) or {}).get(c), 1), len(set(chains)), iid)
            if c not in best or key < best[c][0]:
                best[c] = (key, iid)
    return {c: best[c][1] for c in sorted(best)}


def rank(mod, n, now, recs, dry_of, world=None, g=None, prober=None, exclude=()):
    """-> {"rank", "purpose", "pick", "row_items", "dry", "held", "ident", "counts", "flaky", "blind", "text"}.

    RECS: finished records (testq records("done")). DRY_OF(chain) -> bool (testq.is_dry over its history).
    "rank" None means nothing may be queued as filler (every chain holds a verdict at its code version, is held for
    a repair, or is DRY): testq reports verdict "exhausted". EXCLUDE: chains never to pick (modcheck refused them
    this fill).
    G / PROBER: the git and modcheck answers (selftests pass fakes). The ranks are in order, so a picked rank outside
    FILL_RANKS means no visible owed work: the filler (testq.fill_rank) reads it as exhausted and reports blindness."""
    g = g or git
    s0 = settled(mod, recs, world, g, prober)
    runs, ident, moved, st, pr, blind, fails = (s0["runs"], s0["ident"], s0["moved"], s0["st"], s0["pr"], s0["blind"],
                                                s0["fails"])
    done, held_now = s0["settled"], set(s0["held"])
    known = list(pr.get("chains") or [])
    offline = set(pr.get("offline") or [])
    names = [c for c in (known or sorted(st)) if c not in offline]
    if known:
        names += [c for c in sorted(st) if c not in known and c not in offline]     # modcheck dropped: submit decides
    names = [c for c in dict.fromkeys(names) if c not in set(exclude)]
    dry = sorted(c for c in names if dry_of(c))

    def fresh(c):
        """The one question every rank asks: may this chain be tested now?"""
        return c not in done and c not in held_now

    age = {c: st[c]["age"] if c in st else 0 for c in names}
    cand = {r: {} for r in RANKS}       # rank -> chain -> (item, reason)
    ambiguous = []                      # FAILed chains whose rows belong to several items: no fix pick
    # 1. FAILs with a fix since
    for c, (run, _, frows) in sorted(fails.items()):
        # A FAIL with no version on it is the one case a commit can reopen: only the version could have said "unchanged"
        if c not in names or c in held_now or (c in done and c not in s0["by_identity"]):
            continue
        owners = run["failed_items"][c]
        if len(owners) != 1:       # a whole-chain retest can carry only one owner: refused, and named in the plan
            ambiguous.append("%s (FAIL rows of %d items; one retest carries one)" % (c, len(owners)))
            continue
        owner, = owners
        hit = named_item = None
        msgs = commits_since(run["sha"], g)
        for h, msg in msgs or []:
            for nm in [c] + list(frows) + list(run["items"]):
                if names_in(msg, nm):
                    hit = "commit %s names %s" % (h, nm)
                    named_item = nm if nm in run["items"] else None
                    break
            if hit:
                break
        if not hit and c in ((pr.get("changed") or {}).get(run["sha"]) or []):
            hit = "files changed since %s map to it (modcheck --changed)" % run["sha"]
        if hit:
            # A chain with no mapped FAIL rows goes to the item the fixing commit names, else stays unmapped.
            cand["fix_landed"][c] = (owner or named_item, hit)
    # 2. built/validated items owing a live level, linked to a chain
    for c, iid in owner_of(pr).items():
        if c in names and fresh(c) and c not in dry:
            cand["item_owed"][c] = (iid, "%s owes a live level" % iid)
    # 3. UNMEASURED/NOT_RUN rows at the current identity, at a version with no verdict yet, not DRY
    for c in names:
        if c not in dry and fresh(c) and st.get(c) and st[c]["at"] and st[c]["at"][1] == "GAP":
            cand["unmeasured"][c] = (None, None)
    # 4. no verdict at the current version
    for c in names:
        if c not in dry and fresh(c) and c not in cand["unmeasured"]:
            cand["never_run"][c] = (None, None)
    flaky = sorted(c for c in names if st.get(c) and st[c]["flaky"])
    counts = {r: len(cand[r]) for r in RANKS}
    counts["flaky"] = len(flaky)
    held = sorted(c for c in names if c in held_now)
    counts["held"] = len(held)
    out = {"dry": dry, "held": held, "ident": ident, "moved": moved, "counts": counts, "flaky": flaky, "blind": blind,
           "row_items": {}, "why": {}, "all_dry": False, "ambiguous": ambiguous}
    blind_text = ("; blind: " + "; ".join(blind) if blind else "") + \
        ("; no fix retest for " + ", ".join(ambiguous) if ambiguous else "")
    for r in RANKS:
        seq = sorted(cand[r], key=lambda c: (age[c], c))
        if seq:
            pick = seq[:n]
            ri = {c: cand[r][c][0] for c in pick if cand[r][c][0]}
            why = {c: reason for c, (_, reason) in cand[r].items() if reason}
            return dict(out, rank=r, purpose=PURPOSE[r], pick=pick, row_items=ri, why=why,
                        text="%s: %s%s" % (r, ", ".join("%s (%s)" % (c, why[c]) if c in why else c for c in pick),
                                           blind_text))
    out["all_dry"] = bool(names) and set(dry) == set(names)
    return dict(out, rank=None, purpose=None, pick=[],
                text="exhausted: %d chain(s) hold a verdict at their code version, %d held for a repair, %d DRY%s%s"
                     % (sum(1 for c in names if c in done), len(held), len(dry),
                        "; %d flaky (reported, not repeated)" % len(flaky) if flaky else "",
                        blind_text))
