#!/usr/bin/env python3
"""selftest_findings_fold.py - the no-AI findings sorter (findings_fold.py, FINDINGS_FOLD_BUILD_QUARRY_SAID_IT_23X).

One group per guarantee (coordinator rulings after blind reviews 2 and 3, v3_review/blind/findings/review3.md).
The review-3 checks (marked "review 3 #N") fail against 2016e11ef7:
  G1 exact merge: failures differing only in job ids, timestamps and durations share a signature; count, first/last
     seen and every raw text are kept;
  G2 no over-merge: codes, file names, hex, values, whitespace, rows, chains and mods keep failures apart; rows are
     grouped by the whole tuple and signed with all of sha256; a lane finding is its own HEALTH row;
  G3 evidence, never judgment: passes after the last failure are counted and reported, nothing is retired or reopened;
  G4 contradictions: an item's own latest verdict of a row; G5 health routing is case-insensitive;
  G6 fails closed: wrong records (a row twice, under chain None and ''), findings or decisions exit 2 and change
     nothing; ONE file is published by one rename; a retire decision renders;
  G7 one writer: a held queue or clone lock stops `run` and `decide`; rules are read inside the lock;
  G8 publication: an unchanged rerun rewrites nothing; a partial, foreign or unreadable report aborts the run; the
     ledger tree is byte-identical to before the first run.
"""
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "testq"))
import findings_fold as FF  # noqa: E402

FAILS = []
RULES = FF.load_rules()


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def ts(day, hh, mm=0):
    return "2026-10-%02dT%02d:%02d:00Z" % (day, hh, mm)


def fev(name, item, row, text, at, chain="c1"):
    """A ledger finding line, as ingest.py files it."""
    return {"seat": "RUNNER", "event": "finding", "id": item, "type": "UNTRIAGED", "severity": "medium",
            "name": name, "from": "%s/run-1@steve-targeted" % item,
            "why": "%s/%s FAIL on SteveDesktop: %s" % (chain, row, text[:160]), "ts": at}


def rec(job, mod, at, rows, findings=(), item="X"):
    """rows: (chain, row, verdict, detail)."""
    return {"job": {"id": job, "mod": mod, "item": item},
            "result": {"outcome": "DONE", "finished": at, "attempt": job + ".a1",
                       "rows": [{"chain": c, "row": r, "verdict": v, "detail": d} for c, r, v, d in rows]},
            "ingested": {"run": "%s/run-1@steve-targeted" % item, "findings": list(findings), "at": at}}


def fold(evs, states, recs, decisions=()):
    finds = {e["name"]: {k: e.get(k) for k in ("id", "why", "ts", "from")} for e in evs}
    return FF.fold(finds, [], states, recs, list(decisions), RULES, ts(29, 20))


def one(evs, recs, states=None, decisions=()):
    """-> (table, {finding: sig})."""
    t = fold(evs, states or {}, recs, decisions)
    return t, {n: f["sig"] for n, f in t["raw"].items()}


def pair(text_a, text_b, row_b="r1", chain_b="c1", mod_b="FlowWorks"):
    evs = [fev("A_1", "IT_A", "r1", text_a, ts(27, 1)), fev("B_1", "IT_A", row_b, text_b, ts(27, 2), chain_b)]
    recs = [rec("JA", "FlowWorks", ts(27, 1), [("c1", "r1", "FAIL", text_a)], ["A_1"], "IT_A"),
            rec("JB", mod_b, ts(27, 2), [(chain_b, row_b, "FAIL", text_b)], ["B_1"], "IT_A")]
    _, s = one(evs, recs)
    return s["A_1"] == s["B_1"]


# ------------------------------------------------------------------ G1 exact merge on volatile fields only
T1 = ("ExpectationFailed: dig never finished (dig_result_2026102%dT1%d0000.json, job J2026102%dT101010Z-a1b2c%d.a2, "
      "at 2026-10-2%dT0%d:11:12Z, took %d s, pawn Human476708)")
V1 = {"Q_A": (7, 1, 7, 1, 7, 1, 12), "Q_B": (8, 2, 8, 2, 8, 2, 340), "Q_C": (9, 3, 9, 3, 9, 3, 7)}
evs1 = [fev(n, "IT_Q", "cut", T1 % V1[n], ts(27 + k, k + 1)) for k, n in enumerate(sorted(V1))]
recs1 = [rec("JQ%d" % k, "FlowWorks", ts(27 + k, k + 1), [("c1", "cut", "FAIL", T1 % V1[n])], [n], "IT_Q")
         for k, n in enumerate(sorted(V1))]
t, s = one(evs1, recs1)
check(len(set(s.values())) == 1, "G1 three runs apart only in timestamps, job ids and a duration share one signature")
row = t["signatures"].get(s["Q_A"], {})
check(row.get("count") == 3 and row.get("first_seen") == ts(27, 1) and row.get("last_seen") == ts(29, 3),
      "G1 the merged row counts 3 with first and last seen")
check(sorted(row.get("findings") or []) == ["Q_A", "Q_B", "Q_C"] and t["raw"]["Q_B"]["text"] == T1 % V1["Q_B"],
      "G1 every finding name is listed and every raw text kept verbatim")
check(t["counts"]["findings"] == 3 and t["counts"]["distinct"] == 1, "G1 counts: 3 findings, 1 distinct")

# ------------------------------------------------------------------ G2 nothing else merges
check(not pair("assert failed: CODE1234", "assert failed: CODE5678"), "G2 error codes CODE1234/CODE5678 stay apart")
check(not pair("missing result1234.json", "missing result5678.json"), "G2 numbered file names stay apart")
check(not pair("expected flags 0xdeadbeef1 got 0xdeadbeef2", "expected flags 0xdeadbeef1 got 0xcafebabe2"),
      "G2 hex values stay apart")
check(not pair("Human476708 never drank", "Human118501 never drank"), "G2 a pawn id is not stripped")
check(not pair("got 0.117750995", "got 0.117750996"), "G2 measured values stay apart")
check(not pair("x", "x", row_b="r2") and not pair("x", "x", chain_b="c2") and not pair("x", "x", mod_b="Thirst"),
      "G2 same text on another row, chain or mod stays apart")
check(pair("took 12 s at 2026-10-27T01:02:03Z", "took 340 s at 2026-10-28T09:08:07Z"),
      "G2 sanity: the same pair with only volatile fields apart DOES merge")
# a finding no done record explains merges with nothing, not even its own twin text
evs = [fev("U_1", "IT_A", "r1", "boom", ts(27, 1)), fev("U_2", "IT_A", "r1", "boom", ts(27, 2))]
_, s = one(evs, [])
check(s["U_1"] != s["U_2"], "G2 two record-less findings with one text stay two rows")
for a_, b_ in (("expected 'a  b'", "expected 'a b'"), ("a\tb", "a b"), ("a\nb", "a b"), ("x ", "x"), (" x", "x")):
    check(not pair(a_, b_), "G2 whitespace is meaningful: %r and %r stay apart (review 3 #2)" % (a_, b_))
check(not pair("assert code 703455", "assert code 856996"),
      "G2 the review's colliding pair stays apart: grouped by the whole row, signed with all of sha256 (review 3 #3)")
# a paused-lane finding names no test row, so no record explains it: it is its own row, labelled HEALTH by name
lane = [dict(fev(n, "IT_LANE", "r1", "x", ts(27, k)), why="SteveDesktop lane paused: TIMEOUT/hung")
        for k, n in enumerate(("STEVE_LANE_PAUSED_AAAAAA", "STEVE_LANE_PAUSED_BBBBBB"), 1)]
t, s = one(lane, [dict(rec("JL%d" % k, mod, ts(27, k), []), ingested={"lane_finding": e["name"]})
                  for k, (mod, e) in enumerate(zip(("FlowWorks", "Thirst"), lane), 1)])
check(len(set(s.values())) == 2 and all(t["signatures"][g].get("status") == "HEALTH" for g in s.values()),
      "G2 two lane findings with one text, from records of two mods, stay apart and are HEALTH (review 3 #4)")
check(all(re.match(r"^S[0-9a-f]{64}$", g) for g in s.values()), "G2 a signature is the full sha256")

# ------------------------------------------------------------------ G3 evidence only
TA = "thirst never rose"
evs3 = [fev("A_1", "IT_T", "r1", TA, ts(27, 1))]
recs3 = [rec("J0", "FlowWorks", ts(27, 1), [("c1", "r1", "FAIL", TA)], ["A_1"], "IT_T")] + \
    [rec("J%d" % k, "FlowWorks", ts(27, 2 + k), [("c1", "r1", "PASS", "")], [], "IT_T") for k in (1, 2, 3)]
t, s = one(evs3, recs3, {"IT_T": "doing"})
row = t["signatures"][s["A_1"]]
check(row.get("passes_since") == 3, "G3 three later passes are counted (got %s)" % row.get("passes_since"))
check(row.get("status") == "NEW", "G3 and nothing is retired: the row stays NEW (got %s)" % row.get("status"))
check((row.get("row_latest") or {}).get("verdict") == "PASS", "G3 the row's latest verdict is reported")
md = FF.render_md(t)
check("passed 3 later run(s)" in md, "G3 curation says 'passed 3 later run(s)'")
# an empty-detail FAIL after the passes is the row's latest verdict but is pinned on no signature
recs3b = recs3 + [rec("J9", "FlowWorks", ts(28, 1), [("c1", "r1", "FAIL", "")], [], "IT_T")]
t, s = one(evs3, recs3b, {"IT_T": "doing"})
row = t["signatures"][s["A_1"]]
check(row.get("last_fail") == ts(27, 1) and row.get("passes_since") == 3 and row.get("status") == "NEW",
      "G3 an empty-detail FAIL changes no signature's last failure (F7)")
check((row.get("row_latest") or {}).get("verdict") == "FAIL", "G3 but the row's latest verdict shows it")
# a later FAIL of the same exact text, with no new finding (ingest deduped it), moves last_fail
recs3c = recs3 + [rec("J8", "FlowWorks", ts(28, 2), [("c1", "r1", "FAIL", TA)], [], "IT_T")]
t, s = one(evs3, recs3c, {"IT_T": "doing"})
row = t["signatures"][s["A_1"]]
check(row.get("last_fail") == ts(28, 2) and row.get("passes_since") == 0 and row.get("status") == "NEW",
      "G3 a recurrence of the exact text resets the passes, and nothing is 'reopened' (F4, F8)")
# decisions: a retire decision retires nothing; failures since a decision are reported, a newer decision resets
sig = s["A_1"]
dec = [{"sig": sig, "as": "retire", "by": "FOUNDRY", "ts": ts(27, 10), "why": "fixed in abc"}]
t, s = one(evs3, recs3c, {"IT_T": "doing"}, dec)
row = t["signatures"][sig]
check(row.get("status") == "DECIDED" and row.get("failed_since_decision") == 1,
      "G3 a FAIL after a retire decision is reported as 1 failure since it (got %s, %s)"
      % (row.get("status"), row.get("failed_since_decision")))
dec2 = dec + [{"sig": sig, "as": "work", "into": "IT_T", "by": "FOUNDRY", "ts": ts(28, 5), "why": "back to it"}]
t, s = one(evs3, recs3c, {"IT_T": "doing"}, dec2)
row = t["signatures"][sig]
check(row.get("status") == "DECIDED" and row.get("failed_since_decision") == 0 and (row.get("decision") or {}).get("as") == "work",
      "G3 a newer decision acknowledges it (F8)")

# ------------------------------------------------------------------ G4 contradictions per item, row's own verdict
evs4 = [fev("C_1", "IT_DONE", "r1", "well dry", ts(27, 1))]
recs4 = [rec("JC1", "FlowWorks", ts(27, 1), [("c1", "r1", "FAIL", "well dry")], ["C_1"], "IT_DONE"),
         rec("JC2", "FlowWorks", ts(27, 2), [("c1", "r1", "PASS", "")], [], "IT_SWEEP")]
t, _ = one(evs4, recs4, {"IT_DONE": "done", "IT_SWEEP": "doing"})
check([c["item"] for c in t.get("contradictions") or []] == ["IT_DONE"],
      "G4 a pass under another item's build does not clear a done item's own FAIL (got %s)"
      % [c["item"] for c in t.get("contradictions") or []])
recs4b = recs4 + [rec("JC3", "FlowWorks", ts(27, 3), [("c1", "r1", "PASS", "")], [], "IT_DONE"),
                  rec("JC4", "FlowWorks", ts(27, 4), [("c1", "r1", "FAIL", "other bug")], [], "IT_SWEEP")]
t, _ = one(evs4, recs4b, {"IT_DONE": "done", "IT_SWEEP": "doing"})
check(t.get("contradictions") == [], "G4 a done item whose own latest run passed is not contradicted")
t, _ = one(evs4, recs4b, {"IT_DONE": "done", "IT_SWEEP": "validated"})
check([(c.get("item"), c.get("job")) for c in t.get("contradictions") or []] == [("IT_SWEEP", "JC4")],
      "G4 the validated item whose own latest run failed is (F9)")
evs4c = [fev("H_1", "IT_DONE", "r1", "Canary was red: no module", ts(27, 1))]
recs4c = [rec("JH1", "FlowWorks", ts(27, 1), [("c1", "r1", "FAIL", "Canary was red: no module")], ["H_1"],
              "IT_DONE")]
t, _ = one(evs4c, recs4c, {"IT_DONE": "done"})
check(len(t.get("contradictions") or []) == 1, "G4 a health-routed failure on a done item is still a contradiction")

# ------------------------------------------------------------------ G5 health, any case
for txt in ("Runner pull refused: dirty tree", "Canary was red", "NO SPACE LEFT ON DEVICE", "no module named 'PIL'"):
    evs = [fev("M_1", "IT_A", "r1", txt, ts(27, 1))]
    t, s = one(evs, [rec("JM", "FlowWorks", ts(27, 1), [("c1", "r1", "FAIL", txt)], ["M_1"], "IT_A")])
    check(t["signatures"][s["M_1"]].get("status") == "HEALTH", "G5 %r is HEALTH" % txt)

# ------------------------------------------------------------------ G6-G8 run() on temp inputs
tmp = tempfile.mkdtemp(prefix="ffold_")
try:
    qd, out, led = (os.path.join(tmp, n) for n in ("q", "out", "ledger"))
    os.makedirs(os.path.join(qd, "done"))
    os.makedirs(os.path.join(led, "events"))
    events_file = os.path.join(led, "events.jsonl")
    open(events_file, "w").close()
    shard = os.path.join(led, "events", "RUNNER.jsonl")

    def write_shard(evs):
        with open(shard, "w") as f:
            for e in evs:
                f.write(json.dumps(e) + "\n")

    def write_recs(recs):
        for n in os.listdir(os.path.join(qd, "done")):
            os.remove(os.path.join(qd, "done", n))
        for r_ in recs:
            with open(os.path.join(qd, "done", r_["job"]["id"] + ".json"), "w") as f:
                json.dump(r_, f)
    write_shard(evs1)
    write_recs(recs1)
    decf = os.path.join(tmp, "decisions.jsonl")
    lockdir = os.path.join(tmp, "locks")         # ingest.repo_lock lives in the temp dir: a private one, so this
    os.makedirs(lockdir)                         # test never holds the real clone lock against ingest's selftest
    tempfile.tempdir = lockdir
    env = dict(os.environ, TESTQ_QUEUE=qd, FINDINGS_FOLD_OUT=out, RIMFLOW_LEDGER=events_file,
               FINDINGS_FOLD_DECISIONS=decf, FINDINGS_FOLD_LOCK_WAIT_S="1", TMPDIR=lockdir)
    env.pop("FINDINGS_FOLD_RULES", None)
    rules_f = os.path.join(tmp, "rules.json")
    shutil.copy(FF.RULES_PATH, rules_f)
    env["FINDINGS_FOLD_RULES"] = rules_f
    rep = os.path.join(out, "findings_fold.md")

    def tree(root):
        """Every file under root with its bytes: the ledger must be identical after every run."""
        return sorted((os.path.relpath(os.path.join(d, n), root), open(os.path.join(d, n), "rb").read())
                      for d, _, ns in os.walk(root) for n in ns)
    ledger0 = tree(led)

    def run(*args, wrap=""):
        before = tree(led)
        r_ = subprocess.run([sys.executable, "-c", wrap + "import runpy, sys; sys.argv = ['findings_fold.py'] + %r; "
                             "runpy.run_path(%r, run_name='__main__')" % (list(args or ["run"]),
                                                                        os.path.join(HERE, "findings_fold.py"))],
                            env=env, capture_output=True, text=True, timeout=120)
        if tree(led) != before:              # around THIS run, before any fixture restores the shard (closeout #8)
            check(False, "a run changed the ledger: %r" % (args,))
        return r_

    def snap():
        return open(rep, "rb").read() if os.path.exists(rep) else None

    def table(b):
        try:
            return json.loads(b.decode().rpartition("```json findings_fold table\n")[2].rpartition("\n```")[0])
        except (AttributeError, ValueError):
            return {}

    def same_table(b):
        return FF.semantic(table(snap())) == FF.semantic(table(b))
    count = ("import os; _r = os.replace; R = []\n"     # the kept ledger state's own records (.pickle) are not its output
             "def _rep(a, b): R.extend([] if str(b).endswith('.pickle') else [os.path.basename(b)]); _r(a, b)\n"
             "os.replace = _rep; import atexit; atexit.register(lambda: print('RENAMES', R))\n")
    r = run(wrap=count)
    check(r.returncode == 0 and "RENAMES ['findings_fold.md']" in r.stdout and os.listdir(out) == ["findings_fold.md"],
          "G6 a clean run publishes ONE file with one rename (review 3 #1) (%d: %s)"
          % (r.returncode, (r.stderr or r.stdout)[-300:]))
    good = snap() or b""

    def closed(label, setup, undo):
        setup()
        want = snap()
        try:
            r_ = run()
            check(r_.returncode == 2 and "UNMEASURED" in r_.stdout and snap() == want,
                  "%s: exit 2, UNMEASURED, no output change (got %d: %s)" % (label, r_.returncode, r_.stdout[-160:]))
        finally:
            undo()

    def bad_rec(mut):
        def setup():
            r_ = json.loads(json.dumps(recs1[0]))
            mut(r_)
            write_recs([r_] + recs1[1:])
        return setup

    restore = (lambda: write_recs(recs1))
    closed("G6 ingested.findings is a string (F10)", bad_rec(lambda r_: r_["ingested"].update(findings="Q_A")), restore)
    closed("G6 a row verdict that is no verdict", bad_rec(lambda r_: r_["result"]["rows"][0].update(verdict="MEH")),
           restore)
    closed("G6 one row twice in a record (F5)",
           bad_rec(lambda r_: r_["result"]["rows"].append(dict(r_["result"]["rows"][0], verdict="PASS"))), restore)
    closed("G6 a DONE result with rows null (F6)", bad_rec(lambda r_: r_["result"].update(rows=None)), restore)
    closed("G6 job.row_items not a mapping", bad_rec(lambda r_: r_["job"].update(row_items=["c1"])), restore)
    closed("G6 no finish time", bad_rec(lambda r_: r_["result"].pop("finished")), restore)
    closed("G6 one row as a FAIL with no chain and a PASS with chain '' (review 3 #7)",
           bad_rec(lambda r_: r_["result"].update(rows=[dict(r_["result"]["rows"][0], chain=None),
                                                        dict(r_["result"]["rows"][0], chain="", verdict="PASS")])),
           restore)

    def dup_job():
        write_recs(recs1)
        with open(os.path.join(qd, "done", "copy.json"), "w") as f:
            json.dump(recs1[0], f)
    closed("G6 one job in two done files (F5)", dup_job, restore)
    closed("G6 a finding name reused with another text (F3)",
           lambda: write_shard(evs1 + [dict(evs1[0], why="c1/cut FAIL on SteveDesktop: a different bug")]),
           lambda: write_shard(evs1))
    closed("G6 a finding with no time", lambda: write_shard(evs1 + [dict(fev("Z_1", "IT_Q", "cut", "z", ""))]),
           lambda: write_shard(evs1))
    write_shard(evs1 + [evs1[0]])
    r = run()
    check(r.returncode == 0 and snap() == good, "G6 an exact duplicate finding line is one finding")
    write_shard(evs1)
    sig = table(good).get("raw", {}).get("Q_A", {}).get("sig", "S" + "0" * 64)
    for label, line in (("no ts or into (F10)", {"sig": sig, "as": "work", "by": "F", "why": "w"}),
                        ("work with no into", {"sig": sig, "as": "work", "by": "F", "ts": ts(28, 1), "why": "w"}),
                        ("no why", {"sig": sig, "as": "retire", "by": "F", "ts": ts(28, 1), "why": " "}),
                        ("a malformed sig", {"sig": "nope", "as": "retire", "by": "F", "ts": ts(28, 1), "why": "w"})):
        closed("G6 a decision with %s" % label, lambda line=line: open(decf, "w").write(json.dumps(line) + "\n"),
               lambda: os.remove(decf))
    with open(decf, "w") as f:
        f.write(json.dumps({"sig": sig, "as": "retire", "by": "F", "ts": ts(29, 1), "why": "fixed"}) + "\n")
    r = run()
    check(r.returncode == 0 and b"decided retire into -" in (snap() or b""),
          "G6 a retire decision, which names no destination, is published (review 3 #9) (%d: %s)"
          % (r.returncode, r.stderr[-200:]))
    os.remove(decf)
    run()
    good = snap() or b""

    # G7 one writer, from the first read (rules included) to the last write, and `decide` takes the same locks
    sys.path.insert(0, os.path.join(HERE, "testq"))
    import ingest as I

    def hold_queue_lock():
        fh = open(os.path.join(qd, "ingest.lock"), "a")
        fcntl.flock(fh, fcntl.LOCK_EX)
        return fh
    write_shard(evs1 + [fev("NEW_1", "IT_Q", "other", "new bug", ts(29, 5))])   # a run would change the output
    fh = hold_queue_lock()
    try:
        r = run()
        check(r.returncode == 2 and snap() == good, "G7 while ingest holds the queue lock: exit 2, nothing written "
                                                     "(got %d)" % r.returncode)
        r = run("decide", sig, "--as", "retire", "--why", "w", "--seat", "FOUNDRY")
        check(r.returncode == 2 and "UNMEASURED" in r.stdout and not os.path.exists(decf),
              "G7 `decide` waits for the same lock: exit 2, no decision written (review 3 #8) (got %d: %s)"
              % (r.returncode, r.stdout[-120:]))
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()
    with I.repo_lock(0) as got:
        check(got and I.repo_lock_path().startswith(lockdir), "G7 sanity: the test holds the (private) repo lock")
        r = run()
        check(r.returncode == 2 and snap() == good, "G7 while the clone lock is held: exit 2, nothing written "
                                                     "(got %d)" % r.returncode)
    r = run()
    check(r.returncode == 0 and snap() != good, "G7 sanity: with both locks free the same input does change it")
    write_shard(evs1)
    fh = hold_queue_lock()                       # a run started now waits; the rules change while it waits
    try:
        env["FINDINGS_FOLD_LOCK_WAIT_S"] = "60"
        p = subprocess.Popen([sys.executable, os.path.join(HERE, "findings_fold.py"), "run"], env=env,
                             stdout=subprocess.PIPE, text=True)
        time.sleep(3)
        rl = json.load(open(rules_f))
        rl["machine_health_patterns"].append("dig never finished")
        json.dump(rl, open(rules_f, "w"))
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()
        env["FINDINGS_FOLD_LOCK_WAIT_S"] = "1"
    p.communicate(timeout=120)
    check(p.returncode == 0 and table(snap() or b"").get("signatures", {}).get(sig, {}).get("status") == "HEALTH",
          "G7 a run reads the rules inside the lock: a change made while it waited is applied (review 3 #8)")
    shutil.copy(FF.RULES_PATH, rules_f)
    r = run()
    check(r.returncode == 0 and same_table(good), "G7 and back")

    # G8 publication: the one file is the table's own render; anything else that is there aborts the run
    open(rep, "ab").close()                     # already there (keeps the old-code proof running past here)
    os.utime(rep, (1, 1))
    r = run()
    check(r.returncode == 0 and os.stat(rep).st_mtime == 1, "G8 an unchanged rerun rewrites nothing (F14)")
    stale = good.replace(b"# Findings fold", b"# Findings fold STALE", 1)
    with open(rep, "wb") as f:
        f.write(stale)
    r = run()
    check(r.returncode == 0 and b"STALE" not in (snap() or b"") and same_table(good), "G8 an edited markdown part is re-rendered")
    tbl = table(good)
    head = good.decode().rpartition("\n\n```json")[0]
    for label, text in (("a header and no table", head + "\n"),
                        ("a table that is only {generated} (review 3 #5)", head + FF.TABLE_FENCE +
                         json.dumps({"generated": ts(29, 0)}) + FF.TABLE_END),
                        ("a table cut short", good.decode()[:-40]),
                        ("a table of another schema", head + FF.TABLE_FENCE +
                         json.dumps(dict(tbl, schema="findings_fold/2")) + FF.TABLE_END)):
        closed("G8 an existing report with %s" % label, lambda text=text: open(rep, "w").write(text),
               lambda: open(rep, "wb").write(good))
    for label, bad in (("counts null (closeout #7)", dict(tbl, counts=None)), ("signatures null", dict(tbl, signatures=None)),
                       ("a signature that is no row", dict(tbl, signatures={"S1": 7})),
                       ("empty counts", dict(tbl, counts={})), ("a signature with no status", dict(tbl, signatures={"S1": {}})),
                       ("raw null", dict(tbl, raw=None)),
                       ("a row reduced to its status (closeout r3)",
                        dict(tbl, signatures=dict(tbl["signatures"], **{next(iter(tbl["signatures"])): {"status": "NEW"}})))):
        closed("G8 an existing report with %s" % label,
               lambda bad=bad: open(rep, "w").write(head + FF.TABLE_FENCE + json.dumps(bad) + FF.TABLE_END),
               lambda: open(rep, "wb").write(good))
    os.chmod(rep, 0)
    r = run()
    os.chmod(rep, 0o644)
    check(r.returncode == 2 and "UNMEASURED" in r.stdout and snap() == good,
          "G8 an existing report that cannot be read: exit 2, untouched (review 3 #6) (got %d)" % r.returncode)
    os.remove(rep)
    r = run()
    check(r.returncode == 0 and os.path.isfile(rep) and same_table(good), "G8 a missing report is written")
    sig0 = next(iter(json.loads(snap().decode().rpartition(FF.TABLE_FENCE)[2][:-len(FF.TABLE_END)])["signatures"]))
    keep = open(decf, "rb").read() if os.path.exists(decf) else None
    line0 = json.dumps({"sig": sig0, "as": "undo", "by": "F", "ts": ts(29, 1), "why": "w"})
    with open(decf, "w") as f:
        f.write(line0)                       # a valid last line with no newline (closeout #4)
    r = run("decide", sig0, "--as", "retire", "--why", "w", "--seat", "FOUNDRY")
    lines = open(decf).read().splitlines()
    check(r.returncode == 0 and len(lines) == 2 and all(json.loads(x)["sig"] == sig0 for x in lines),
          "G8 decide never fuses onto a last line with no newline (got %d: %r)" % (r.returncode, lines))
    # a finding NAME is a fault of form: decide maps it to its signature (it once refused with "run first", which
    # was no repair: Operations 2026-11-22, UNFINISHEDLINE_PARENT_OFFERS_AND_ACCEPTS_FAILS_3F70A7)
    raw0 = json.loads(snap().decode().rpartition(FF.TABLE_FENCE)[2][:-len(FF.TABLE_END)])["raw"]
    name0, sign = next((n, v["sig"]) for n, v in raw0.items() if v.get("sig"))
    r = run("decide", name0, "--as", "retire", "--why", "w", "--seat", "FOUNDRY")
    last = json.loads(open(decf).read().splitlines()[-1])
    check(r.returncode == 0 and last["sig"] == sign and sign in r.stdout,
          "G8 decide by a finding name records that finding's signature (got %d: %r)" % (r.returncode, r.stdout))
    with open(decf, "w") as f:
        f.write("not json\n")
    r = run("decide", sig0, "--as", "retire", "--why", "w", "--seat", "FOUNDRY")
    check(r.returncode == 2 and open(decf).read() == "not json\n", "G8 decide appends nothing to a log that does not parse")
    if keep is None:
        os.remove(decf)
    else:
        open(decf, "wb").write(keep)
    other = os.path.join(led, "events", "OTHER.jsonl")
    open(other, "w").close()
    seen_new = tree(led) != ledger0
    os.remove(other)
    write_shard(evs1[::-1])
    check(seen_new and tree(led) != ledger0, "G8 sanity: the ledger comparison sees a new shard and a reordered one")
    write_shard(evs1)
    check(tree(led) == ledger0, "G8 no run wrote, added or removed any ledger file (review 3 #10)")
    check(os.listdir(out) == ["findings_fold.md"], "G8 nothing else is left in the output folder")
finally:
    tempfile.tempdir = None
    shutil.rmtree(tmp, ignore_errors=True)

# ---- Codex closeout review 2026-10-31 (#1 #3 #4 #5 #6)
check(not pair("lookup failed: tenant20261027T010203A", "lookup failed: tenant20261028T010203A"),
      "C1 a timestamp glued inside an identifier is the identifier: no merge")
check(not pair("opaque=J20261027T010101Z-a1b2c3ff", "opaque=J20261028T020202Z-d4e5f6ff"),
      "C1 a job-shaped prefix of a longer id is kept")
check(not pair("key=2026-10-27T01:02:03A", "key=2026-10-28T01:02:03A"), "C1 no truncated ISO match: a glued seconds part is kept")
check(not pair("id J20261027T010101Z-a1b2c3.a2x", "id J20261028T020202Z-d4e5f6.a2x"), "C1 no truncated job match")
check(pair("at 2026-10-27T01:02:03.5Z failed", "at 2026-10-28 02:02 failed"), "C1 real ISO forms still fold")
check(pair("at 20261027T010101Z failed", "at 20261028T020202Z failed"), "C1 a real compact timestamp still folds")
check(pair("run J20261027T010101Z-a1b2c3.a2 failed", "run J20261028T020202Z-d4e5f6 failed"), "C1 a real job id still folds")
_d = {"sig": "S1", "as": "merge", "into": "X", "by": "F", "ts": ts(29, 1), "why": "w"}
_u = dict(_d, **{"as": "undo", "into": None})
check(FF.latest_decision("S1", set(), [], [_d, _u]) is None, "C3 an undo in the same second as the decision wins")
check((FF.latest_decision("S1", set(), [], [_u, _d]) or {}).get("as") == "merge", "C3 and the later of a tie is what counts")
_sp = [{"name": "W", "seat": "F", "ts": ts(29, 1), "from": "A_1"}]
check(FF.latest_decision("S1", {"A_1"}, _sp, [_u]) is None, "C3 an undo in the same second as a spawn wins")
_r = rec("JX", "FlowWorks", ts(27, 1), [("c1", "r1", "FAIL", "x")], [], "IT_A")
_r["result"]["outcome"] = "FAILED"
_r["result"]["rows"] = 7
check(FF.record_fault(_r) is not None, "C5 rows that are no list are refused on a non-DONE result too")
del _r["result"]["rows"]
check(FF.record_fault(_r) is None, "C5 a non-DONE result with no rows stays valid")
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as _f:
    json.dump(dict(json.load(open(FF.RULES_PATH)), normalise=[["x", "\\2"]]), _f)
try:
    FF.load_rules(_f.name)
    _refused = False
except FF.Unmeasured:
    _refused = True
os.remove(_f.name)
check(_refused, "C6 a bad replacement template is UNMEASURED at load")
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as _f:
    json.dump(dict(json.load(open(FF.RULES_PATH)), normalise=[["x", "\\g<missing>"]]), _f)
try:
    FF.load_rules(_f.name)
    _refused = False
except FF.Unmeasured:
    _refused = True
os.remove(_f.name)
check(_refused, "C6 an unknown named group is UNMEASURED at load")

# Codex review at 96e854cc: a literal marker is not a timestamp; Unicode letters guard a stamp like ASCII ones
check(not pair("missing result_<ts>.json", "missing result_20261027T010203.json"), "C7 a literal <ts> is not a timestamp")
check(not pair("missing <lit:ts>", "missing <ts>"), "C7 the escape cannot collide with itself")
check(not pair("id=\u03b120261027T010203\u03b2", "id=\u03b120261028T020304\u03b2"), "C7 a Unicode identifier keeps its stamp")
for _bad in ('"finding_types": null', '"normalise": ["ab"]'):
    _r = dict(json.load(open(FF.RULES_PATH, encoding="utf-8")))
    _k, _v = _bad.split(": ")
    _r[_k.strip('"')] = json.loads(_v)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as _f:
        json.dump(_r, _f)
    try:
        FF.load_rules(_f.name)
        _refused = False
    except FF.Unmeasured:
        _refused = True
    os.remove(_f.name)
    check(_refused, "C7 rules with %s are UNMEASURED at load" % _bad)
_d = tempfile.mkdtemp()
_p = os.path.join(_d, "decisions.jsonl")
open(_p, "w").close()
os.chmod(_d, 0)
try:
    if os.access(_p, os.R_OK):
        check(True, "C7 running as a user no mode stops: search-denied case not measurable")
    else:
        try:
            FF.read_decisions(_p)
            _refused = False
        except FF.Unmeasured:
            _refused = True
        check(_refused, "C7 a decisions file behind a denied directory is UNMEASURED, not absent")
finally:
    os.chmod(_d, 0o700)
    shutil.rmtree(_d)
# two jobs fail alike in one second and ingest filed only the first: both still count after the decision
_ev = [fev("A_1", "IT_A", "r1", "boom", ts(28, 1))]
_rc = [rec("JA", "FlowWorks", ts(28, 1), [("c1", "r1", "FAIL", "boom")], ["A_1"], "IT_A"),
       rec("JB", "FlowWorks", ts(28, 1), [("c1", "r1", "FAIL", "boom")], [], "IT_A")]
_, _s = one(_ev, _rc)
_t, _ = one(_ev, _rc, None, [{"sig": _s["A_1"], "as": "retire", "by": "FOUNDRY", "ts": ts(27, 1), "why": "x"}])
check(_t["signatures"][_s["A_1"]]["failed_since_decision"] == 2,
      "C7 two jobs failing in the same second are two failures (got %s)" % _t["signatures"][_s["A_1"]]["failed_since_decision"])

# OPS_FINDINGS_DIAGNOSE_17B4: a ledger retype is an outcome; the finding stays, and read_ledger finds it unaided
def _led(*extra):
    base = {"seat": "RUNNER", "event": "finding", "id": "IT_R", "type": "UNTRIAGED", "severity": "medium", "from": "IT_R/run-1@x"}
    return [dict(base, name=n, why="c1/r1 FAIL on h: boom", ts=at, **k) for n, at, k in extra]


def _rl(events):
    sys.path.insert(0, FF.RIMFLOW)
    import model as _m
    _sr, _sp = _m.read, _m.replay
    _m.read, _m.replay = (lambda: events), (lambda ev, **k: type("W", (), {"items": {}})())
    try:
        return FF.read_ledger(RULES)[:3]
    finally:
        _m.read, _m.replay = _sr, _sp


_rt = {"type": "TRACKED", "seat": "BENCH"}
_f, _sp, _st = _rl(_led(("R_1", ts(28, 1), {}), ("R_1", ts(29, 1), _rt)))
_t = FF.fold(_f, _sp, _st, [], [], RULES, ts(29, 20))
_r = list(_t["signatures"].values())[0]
check(_t["counts"]["findings"] == 1 and _r["status"] == "DECIDED" and _r["decision"]["as"] == "retype"
      and _r["decision"]["into"] == "TRACKED" and _t["raw"]["R_1"]["outcome"] is True,
      "R1 a retyped finding stays in the table, DECIDED, with an outcome (got %s)" % _r["decision"])
_f, _sp, _st = _rl(_led(("R_1", ts(28, 1), {}), ("R_1", ts(29, 1), _rt), ("R_1", ts(28, 1), {})))
check([e["from"] for e in _sp if e.get("as") == "retype"] == ["R_1"], "R2 a union-merge duplicate after the retype keeps it")
_f, _sp, _st = _rl(_led(("R_0", ts(27, 1), _rt)))
check(not _f and not _sp, "R3 a hand-typed finding never folded is no retype")
_ev = [fev("D_1", "IT_D", "r1", "boom", ts(28, 1))]
_, _s = one(_ev, [])
_dl = {"sig": _s["D_1"], "as": "retire", "by": "FOUNDRY", "ts": ts(28, 2), "why": "x"}
_t, _ = one(_ev, [], None, [_dl])
_u, _ = one(_ev, [], None, [_dl, dict(_dl, **{"as": "undo", "ts": ts(28, 3)})])
_l, _ = one(_ev, [], None, [dict(_dl, ts=ts(28, 0))])
check(_t["raw"]["D_1"]["outcome"] is True and _u["raw"]["D_1"]["outcome"] is False,
      "R4 a decide gives the outcome, its undo takes it back")
check(_l["raw"]["D_1"]["outcome"] is False, "R5 a failure newer than the decision has no outcome")
_d = tempfile.mkdtemp()
_ledev = [dict(_ev[0])]
try:
    check(FF.no_outcome(_ledev, _d) == {"D_1"}, "R6 no report yet: every folded finding has no outcome")
    with open(os.path.join(_d, FF.REPORT), "w", encoding="utf-8") as _o:
        _o.write(FF.render_report(_t))
    check(FF.no_outcome(_ledev, _d) == set(), "R6 no_outcome reads the published table")
    check(FF.no_outcome(_ledev + [fev("N_1", "IT_D", "r9", "new", ts(29, 1))], _d) == {"N_1"},
          "R6 a finding newer than the table has none yet")
    check(FF.no_outcome(_ledev + _led(("H_0", ts(27, 1), {"type": "TRACKED"})), _d) == set(),
          "R6 a hand-typed finding never folded is not the alarm's")
    _old = json.loads(json.dumps(_t))
    del _old["raw"]["D_1"]["outcome"]
    with open(os.path.join(_d, FF.REPORT), "w", encoding="utf-8") as _o:
        _o.write(FF.render_report(_old))
    try:
        FF.no_outcome(_ledev, _d)
        check(False, "R6 a table with no outcome field is UNMEASURED")
    except FF.Unmeasured:
        check(True, "R6 a table with no outcome field is UNMEASURED")
finally:
    shutil.rmtree(_d)
_f, _sp, _st = _rl(_led(("I_1", ts(28, 1), {})) + [{"event": "file", "id": "I_1", "seat": "BENCH", "ts": ts(27, 1)}])
_t = FF.fold(_f, _sp, _st, [], [], RULES, ts(29, 20))
check(_t["raw"]["I_1"]["outcome"] is True and list(_t["signatures"].values())[0]["decision"]["as"] == "item",
      "R7 an item of the finding's name is an outcome, even an older one")
# RIMMANDRAKE_UNJAM_FINDINGS_FOLD_THREE_ITEMS_ONE_NAME: one multi-item job once gave three items' findings one name
# (RUNNER.jsonl, 2026-11-12T15:44Z). The ledger is append-only, so the fold reads them as three findings
_j3 = [dict(e, id=i, why="%s/r1 FAIL on h: boom" % c, ts=ts(28, k), **{"from": "%s/run-1@x" % i})
       for k, (i, c) in enumerate((("IT_A", "c1"), ("IT_B", "c2"), ("IT_C", "c3")), 1)
       for e in _led(("J_2AC601", ts(28, 1), {}))]
try:
    _f, _sp, _st = _rl(_j3)
    _t = FF.fold(_f, _sp, _st, [], [], RULES, ts(29, 20))
    check(sorted(_f) == ["J_2AC601", "J_2AC601@IT_B", "J_2AC601@IT_C"] and _t["counts"]["findings"] == 3
          and sorted(i for s in _t["signatures"].values() for i in s["items"]) == ["IT_A", "IT_B", "IT_C"],
          "U1 one name on three items' findings folds as three findings (got %s)" % sorted(_f))
except FF.Unmeasured as e:
    check(False, "U1 one name on three items' findings folds as three findings (UNMEASURED: %s)" % e)
try:
    _rl(_led(("J_2AC601", ts(28, 1), {}), ("J_2AC601", ts(28, 2), {})))
    check(False, "U2 one name reused with other content on the SAME item stays UNMEASURED")
except FF.Unmeasured:
    check(True, "U2 one name reused with other content on the SAME item stays UNMEASURED")
_d = tempfile.mkdtemp()
try:
    _f, _sp, _st = _rl(_j3)
    _t = FF.fold(_f, _sp, _st, [], [], RULES, ts(29, 20))
    with open(os.path.join(_d, FF.REPORT), "w", encoding="utf-8") as _o:
        _o.write(FF.render_report(_t))
    check(FF.no_outcome(_j3, _d) == {"J_2AC601", "J_2AC601@IT_B", "J_2AC601@IT_C"},
          "U3 no_outcome keys the shared name the fold's way: all three are open (got %s)" % FF.no_outcome(_j3, _d))
    _retyped = _j3 + [dict(_j3[1], type="TRACKED", seat="BENCH", ts=ts(29, 1))]
    _f, _sp, _st = _rl(_retyped)
    _t = FF.fold(_f, _sp, _st, [], [], RULES, ts(29, 20))
    with open(os.path.join(_d, FF.REPORT), "w", encoding="utf-8") as _o:
        _o.write(FF.render_report(_t))
    _open = FF.no_outcome(_retyped, _d)
    check(_open == {"J_2AC601", "J_2AC601@IT_C"},
          "U4 retyping the second item's finding closes only that finding (open: %s)" % sorted(_open))
    # U5 (OPS_FINDINGS_DIAGNOSE_XZLM, 2026-12-14: 3 retyped findings read untriaged after 9a358aab4d): Operations retypes
    # a finding under ITS OWN host item, not the item the finding was filed on; a name held by one finding is closed by it
    _one = _j3[:1] + [dict(_j3[0], type="TRACKED", seat="CONDUCTOR", id="OPS_HOST", ts=ts(29, 1))]
    _f, _sp, _st = _rl(_one)
    _t = FF.fold(_f, _sp, _st, [], [], RULES, ts(29, 20))
    with open(os.path.join(_d, FF.REPORT), "w", encoding="utf-8") as _o:
        _o.write(FF.render_report(_t))
    _open = FF.no_outcome(_one, _d)
    check(_open == set(), "U5 a retype filed under another item closes the one finding of that name (open: %s)" % sorted(_open))
except FF.Unmeasured as e:
    check(False, "U3 no_outcome keys the shared name the fold's way (UNMEASURED: %s)" % e)
finally:
    shutil.rmtree(_d)
# V1 a transient ENOMEM/EAGAIN reading a done record (seen 3x in 24 h on /mnt/d under memory pressure, each failing the
# testq-tick unit) is retried and read; a persistent fault still fails CLOSED as UNMEASURED.
import builtins as _bi
import errno as _errno
_qd = tempfile.mkdtemp()
try:
    os.makedirs(os.path.join(_qd, "done"))
    _r = rec("J_V1", "FlowWorks", ts(28, 1), [])
    with open(os.path.join(_qd, "done", "J_V1.json"), "w", encoding="utf-8") as _o:
        json.dump(_r, _o)
    _real_open, _fails = _bi.open, [2]
    def _flaky(path, *a, **k):
        if str(path).endswith("J_V1.json") and _fails[0] > 0:
            _fails[0] -= 1
            raise OSError(_errno.ENOMEM, "Cannot allocate memory")
        return _real_open(path, *a, **k)
    _bi.open = _flaky
    try:
        _got = FF.read_done(_qd)
        check(len(_got) == 1 and _fails[0] == 0, "V1 two transient ENOMEM reads of a done record are retried and read")
    except FF.Unmeasured as e:
        check(False, "V1 two transient ENOMEM reads of a done record are retried and read (UNMEASURED: %s)" % e)
    _fails[0] = 10 ** 6
    try:
        FF.read_done(_qd)
        check(False, "V2 a persistent read fault stays UNMEASURED")
    except FF.Unmeasured:
        check(True, "V2 a persistent read fault stays UNMEASURED")
    finally:
        _bi.open = _real_open
finally:
    shutil.rmtree(_qd)
print("\n%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
