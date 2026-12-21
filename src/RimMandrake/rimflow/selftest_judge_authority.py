#!/usr/bin/env python3
"""selftest_judge_authority.py - a judge keeps the authority its last calibration earned; a file edit near it does not
switch it off. One t_ test per promise of design/specs/2026-12-07-keep-judge-authority/boundary.md (item
RIMMANDRAKE_KEEP_JUDGE_AUTHORITY_WHEN_A_NEARBY_FILE_CHANGES). No model, no network: a temp registry, a temp brief and a
fake launcher stand in."""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import brief_text  # noqa: E402
import refusal_contract as RC  # noqa: E402
import judge_calibration_watch as W  # noqa: E402

FAILS = []
DAY = 86400
NOW = 1_800_000_000


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


PLANTED = [{"id": "g", "expect": "pass"}, {"id": "b", "expect": "refuse"}]


def verdict_script(got_bad="refuse", only_good=False):
    cases = [{"id": "g", "expect": "pass", "got": "pass"}]
    if not only_good:
        cases.append({"id": "b", "expect": "refuse", "got": got_bad})
    return ("import json,os\njson.dump({'cases': %r}, open(os.environ['RM_CALIBRATION_RESULTS'], 'w'))\n" % cases)


class Reg:
    """A temp folder registry with one model family `fam`: brief j.py (code) and j.md (the judge's words), CALIBRATED at
    the brief's hash now. Its model_check runs chk.py, which this class rewrites."""

    KEYS = ("RM_JUDGE_CALIBRATION", "RM_CALIBRATION_ROOT", "RM_REFUSAL_DIR", "RM_MATURATION_DISPATCH_DIR", RC.GENERATING_ENV)

    def __init__(self, brief=("j.py", "j.md")):
        self.brief = list(brief)

    def __enter__(self):
        self.was = {k: os.environ.get(k) for k in self.KEYS}
        self.root = tempfile.mkdtemp(prefix="judge_authority_")
        self.cal = os.path.join(self.root, "cal")
        os.makedirs(self.cal)
        self.put("j.py", "PROMPT = 'v1'\n\n\ndef helper():\n    return 1\n")
        self.put("j.md", "You are the judge. Refuse a bad claim.\n")
        self.put("chk.py", verdict_script())
        row = {"brief": self.brief, "cases": {"gap": "x"}, "planted": PLANTED, "status": "CALIBRATED",
               "hash": RC.brief_hash(self.brief, self.root), "model_check": [sys.executable, "chk.py"]}
        with open(os.path.join(self.cal, "fam.json"), "w") as f:
            json.dump(row, f, indent=1, sort_keys=True)
        os.environ.update(RM_JUDGE_CALIBRATION=self.cal, RM_CALIBRATION_ROOT=self.root,
                          RM_REFUSAL_DIR=os.path.join(self.root, "store"),
                          RM_MATURATION_DISPATCH_DIR=os.path.join(self.root, "dispatch"))
        os.environ.pop(RC.GENERATING_ENV, None)
        return self

    def __exit__(self, *exc):
        for k, v in self.was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.root, ignore_errors=True)

    def put(self, name, text):
        with open(os.path.join(self.root, name), "w") as f:
            f.write(text)

    def row(self):
        with open(os.path.join(self.cal, "fam.json")) as f:
            return json.load(f)

    def bytes(self):
        with open(os.path.join(self.cal, "fam.json"), "rb") as f:
            return f.read()

    def launcher(self):
        calls = []

        def launch(family, key):
            calls.append((family, key))
            return 0, "STARTED unit-%d" % len(calls), "unit-%d" % len(calls)
        launch.calls = calls
        launch.done = lambda fam: {"unit": "unit-%d" % len(calls)}      # the last unit ended with its own result
        return launch


def t_a_code_edit_near_the_brief_keeps_the_status():
    with Reg(brief=("j.py",)) as F:
        check("a fresh row reads CALIBRATED and is not stale",
              RC.status("fam") == "CALIBRATED" and RC.stale("fam") is False)
        F.put("j.py", "PROMPT = 'v1'\n\n\ndef helper():\n    return 2   # a code line the judge never reads\n")
        check("after a code edit the row still reads CALIBRATED", RC.status("fam") == "CALIBRATED", RC.status("fam"))
        check("the row's refusal still has a consequence (not advisory)", RC.advisory("fam") is False)
        check("the edit shows as stale (a recalibration is due)", RC.stale("fam") is True)


def t_an_edit_of_the_judges_words_queues_a_calibration_and_keeps_the_status():
    with Reg(brief=("j.md",)) as F:
        go = F.launcher()
        r = W.tick(NOW, launcher=go, alive=lambda u: False, result=go.done)
        check("a row at its brief starts no calibration", go.calls == [] and r["launched"] == [], r)
        F.put("j.md", "You are the judge. Refuse a bad claim, and say why.\n")
        key = W.key_of("fam")
        r = W.tick(NOW + 60, launcher=go, alive=lambda u: False, result=go.done)
        check("the judge's own words changed: one unit is started for that family at that brief hash",
              go.calls == [("fam", key)] and r["launched"] == ["fam"], (go.calls, r))
        check("the row still reads CALIBRATED while the run is out", RC.status("fam") == "CALIBRATED"
              and RC.advisory("fam") is False)
        r = W.tick(NOW + 120, launcher=go, alive=lambda u: True)
        check("a second pass while the unit lives starts no second unit", len(go.calls) == 1, go.calls)
        r = W.tick(NOW + 60 + W.RETRY_S - 1, launcher=go, alive=lambda u: False, result=go.done)
        check("a unit that ended with no new status is not started again before the retry gap", len(go.calls) == 1, go.calls)
        W.tick(NOW + 60 + W.RETRY_S + 1, launcher=go, alive=lambda u: False, result=go.done)
        check("after the gap it starts one more (try 2)", len(go.calls) == 2, go.calls)
        W.tick(NOW + 2 * W.RETRY_S + 100, launcher=go, alive=lambda u: False, result=go.done)
        W.tick(NOW + 3 * W.RETRY_S + 200, launcher=go, alive=lambda u: False, result=go.done)
        check("never more than TRIES units at one brief hash", len(go.calls) == W.TRIES, go.calls)
        F.put("j.md", "You are the judge. A third wording.\n")
        # a unit that ended with no result of its own (a system kill) spends no try
        gone = F.launcher()
        F.put("j.md", "You are the judge. A fourth wording.\n")
        t0 = NOW + 10 * W.RETRY_S
        W.tick(t0, launcher=gone, alive=lambda u: False, result=lambda fam: None)
        W.tick(t0 + W.RETRY_S + 1, launcher=gone, alive=lambda u: False, result=lambda fam: None)
        W.tick(t0 + 2 * W.RETRY_S + 2, launcher=gone, alive=lambda u: False, result=lambda fam: None)
        W.tick(t0 + 3 * W.RETRY_S + 3, launcher=gone, alive=lambda u: False, result=lambda fam: None)
        check("units killed before any result spend no try: a fresh unit still starts every retry gap", len(gone.calls) >= 3,
              gone.calls)
        F.put("j.md", "You are the judge. A third wording.\n")
        W.tick(NOW + 4 * W.RETRY_S + 300, launcher=go, alive=lambda u: False, result=go.done)
        check("a new wording starts its own tries", len(go.calls) == W.TRIES + 1, go.calls)


    with Reg(brief=("j.md",)) as F:
        go = F.launcher()
        F.put("j.md", "words A\n")
        key_a = W.key_of("fam")

        def live_first(unit):
            return unit == "unit-1"

        W.tick(NOW, launcher=go, alive=live_first, result=go.done)
        F.put("j.md", "words B\n")
        W.tick(NOW + 60, launcher=go, alive=live_first, result=go.done)
        F.put("j.md", "words A\n")
        W.tick(NOW + 120, launcher=go, alive=live_first, result=go.done)
        check("returning to a brief with a live unit does not start a duplicate",
              go.calls.count(("fam", key_a)) == 1, go.calls)

    with Reg(brief=("j.md",)) as F:
        go = F.launcher()
        F.put("j.md", "words A\n")
        key_a = W.key_of("fam")
        for now in (NOW, NOW + W.RETRY_S):
            W.tick(now, launcher=go, alive=lambda u: False, result=go.done)
        F.put("j.md", "words B\n")
        W.tick(NOW + 2 * W.RETRY_S, launcher=go, alive=lambda u: False, result=go.done)
        F.put("j.md", "words A\n")
        W.tick(NOW + 3 * W.RETRY_S, launcher=go, alive=lambda u: False, result=go.done)
        check("returning to a brief with spent tries does not start another unit",
              go.calls.count(("fam", key_a)) == W.TRIES, go.calls)


def t_a_failed_run_removes_the_status():
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "changed words\n")
        F.put("chk.py", verdict_script(got_bad="pass"))     # the bad planted case comes out as a pass
        RC.calibrate(model=("fam",))
        row = F.row()
        check("a run that judges a planted case the other way writes FAILED at the current hash",
              row["status"] == "FAILED" and row["hash"] == RC.brief_hash(["j.md"], F.root), row)
        check("a FAILED row is advisory", RC.advisory("fam") is True)
        go = F.launcher()
        W.tick(NOW, launcher=go, alive=lambda u: False)
        check("a FAILED row at its current words is not run again (the same words fail the same way)",
              go.calls == [], go.calls)
        F.put("j.md", "better words\n")
        W.tick(NOW + 60, launcher=go, alive=lambda u: False)
        check("new words on a FAILED row start a calibration", len(go.calls) == 1, go.calls)
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "changed words\n")
        RC.calibrate(model=("fam",))
        row = F.row()
        check("a run that comes out as planted writes CALIBRATED at the current hash",
              row["status"] == "CALIBRATED" and row["hash"] == RC.brief_hash(["j.md"], F.root)
              and RC.stale("fam") is False, row)


def t_a_run_with_no_verdict_removes_nothing():
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "changed words\n")
        was = F.row()
        F.put("chk.py", verdict_script(only_good=True))     # the bad planted case did not run
        RC.calibrate(model=("fam",))
        row = F.row()
        check("a run whose planted case did not run keeps the status and the old hash",
              row["status"] == "CALIBRATED" and row["hash"] == was["hash"], row)
        check("it records the attempt", "last_attempt" in row and "b" in str(row["last_attempt"]), row)
        check("the row still binds", RC.advisory("fam") is False)
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "changed words\n")
        was = F.row()
        F.put("chk.py", "raise SystemExit(4)\n")     # the call was refused (a leave line, a dead transport): no cases written
        RC.calibrate(model=("fam",))
        row = F.row()
        check("a model check that exits non-zero with no case results (a refused call) keeps the status",
              row["status"] == "CALIBRATED" and row["hash"] == was["hash"] and "exited 4" in str(row.get("last_attempt")), row)
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "changed words\n")
        F.put("chk.py", verdict_script(got_bad="pass") + "raise SystemExit(1)\n")
        RC.calibrate(model=("fam",))
        check("a planted case that came out the other way is still FAILED when the check also exits non-zero",
              F.row()["status"] == "FAILED", F.row())


    with Reg(brief=("j.md",)) as F:
        F.put("chk.py", verdict_script(got_bad="pass"))
        RC.calibrate(model=("fam",))
        was = F.row()
        F.put("j.md", "changed words after FAILED\n")
        F.put("chk.py", "raise SystemExit(4)\n")
        RC.calibrate(model=("fam",))
        row = F.row()
        check("a transport fault after FAILED keeps the failed status and earned hash and records the attempt",
              was["status"] == row["status"] == "FAILED" and row["hash"] == was["hash"]
              and "exited 4" in str(row.get("last_attempt")), row)


def t_calibrate_never_resets_a_row():
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "changed words\n")
        before = F.bytes()
        RC.calibrate(run_free=True)
        RC.calibrate(run_free=False)
        check("calibrate over an edited brief writes nothing into the row", F.bytes() == before)
        row = F.row()
        check("no UNTESTED, was or reset_at appears", row["status"] == "CALIBRATED"
              and not {"was", "reset_at"} & set(row), row)
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = RC.main(["calibrate", "--no-run"])
        check("calibrate --no-run writes nothing and says the row is stale", rc == 0 and F.bytes() == before
              and "stale" in buf.getvalue().lower() and "CALIBRATED" in buf.getvalue(), buf.getvalue())


def t_a_failed_or_long_untested_family_rings_one_alarm():
    from unittest.mock import patch

    with Reg(brief=("j.md",)) as F, patch("incident.signal", return_value=True) as signal:
        go = F.launcher()
        # FAILED rings at once
        F.put("j.md", "changed words\n")
        F.put("chk.py", verdict_script(got_bad="pass"))
        RC.calibrate(model=("fam",))
        r = W.tick(NOW, launcher=go, alive=lambda u: False)
        rows = RC.open_alarms()
        check("a FAILED family rings the one alarm id, subject calibration:fam",
              len(rows) == 1 and rows[0]["id"] == "REFUSAL_NOTHING_COULD_EVER_PASS"
              and rows[0]["subject"] == "calibration:fam" and r["rang"] == ["fam"], (rows, r))
        check("the first FAILED tick sends one notification", signal.call_count == 1, signal.call_count)
        signal.reset_mock()
        W.tick(NOW + 600, launcher=go, alive=lambda u: False)
        rows = RC.open_alarms()
        check("a repeat FAILED tick sends no further notification", not signal.called, signal.call_count)
        check("a repeat pass updates the one row",
              len(rows) == 1 and rows[0]["trips"] == 2, rows)
        # back to CALIBRATED closes it
        F.put("j.md", "fixed words\n")
        F.put("chk.py", verdict_script())
        RC.calibrate(model=("fam",))
        W.tick(NOW + 1200, launcher=go, alive=lambda u: False)
        check("the family back to CALIBRATED at its words closes the row", RC.open_alarms() == [], RC.open_alarms())
    with Reg(brief=("j.md",)) as F:
        row = F.row()
        row.update(status="UNTESTED", hash=None)
        with open(os.path.join(F.cal, "fam.json"), "w") as f:
            json.dump(row, f)
        go = F.launcher()
        W.tick(NOW, launcher=go, alive=lambda u: False)
        check("UNTESTED under a day rings nothing", RC.open_alarms() == [], RC.open_alarms())
        W.tick(NOW + DAY + 1, launcher=go, alive=lambda u: False)
        check("UNTESTED for more than a day rings", [r["subject"] for r in RC.open_alarms()] == ["calibration:fam"],
              RC.open_alarms())
    with Reg(brief=("j.md",)) as F:
        go = F.launcher()
        F.put("j.md", "changed words\n")
        W.tick(NOW, launcher=go, alive=lambda u: False)
        check("a stale row with a run out rings nothing inside the day", RC.open_alarms() == [], RC.open_alarms())
        W.tick(NOW + DAY + 1, launcher=go, alive=lambda u: False)
        check("a recalibration unfinished more than a day after the words changed rings",
              [r["subject"] for r in RC.open_alarms()] == ["calibration:fam"], RC.open_alarms())
        check("and the row still binds meanwhile", RC.advisory("fam") is False)


def t_a_renewal_held_by_a_stop_rings_nothing_and_clears_its_row():
    """2026-12-21: the user's Temporary Stop on family:look_cal (HanSolo replaces the Maturation Pipeline) refused every
    renewal unit, and after a day the watch rang REFUSAL_NOTHING_COULD_EVER_PASS for six families (coverage_judge 10650
    trips), each a distressed incident for the Conductor about a hold the user ordered. A held renewal is not a refusal."""
    from unittest.mock import patch

    with Reg(brief=("j.md",)) as F, patch("incident.signal", return_value=True) as signal:
        go = F.launcher()
        F.put("j.md", "changed words\n")
        W.tick(NOW, launcher=go, alive=lambda u: False, result=go.done)
        W.tick(NOW + DAY + 1, launcher=go, alive=lambda u: False, result=go.done)
        check("held-test setup: an unrenewed stale row rings after a day",
              [r["subject"] for r in RC.open_alarms()] == ["calibration:fam"], RC.open_alarms())
        signal.reset_mock()
        n = len(go.calls)
        r = W.tick(NOW + DAY + 120, launcher=go, alive=lambda u: False, result=go.done, held=lambda: "OFF (family:look_cal)")
        check("a renewal held by a stop starts no unit", len(go.calls) == n, go.calls)
        check("a renewal held by a stop rings nothing and clears the open row",
              RC.open_alarms() == [] and r["rang"] == [] and r["cleared"] == ["fam"] and not signal.called, (RC.open_alarms(), r))
        check("the held family says why it waits", "OFF (family:look_cal)" in r["waiting"].get("fam", ""), r["waiting"])
        W.tick(NOW + 3 * DAY, launcher=go, alive=lambda u: False, result=go.done, held=lambda: "OFF (family:look_cal)")
        check("days under the stop still ring nothing", RC.open_alarms() == [], RC.open_alarms())
        lifted = NOW + 3 * DAY + 60
        W.tick(lifted, launcher=lambda f, k: (1, "no free slot", None), alive=lambda u: False, held=lambda: None)
        check("the day counts again from the lift, not from the words' change", RC.open_alarms() == [], RC.open_alarms())
        W.tick(lifted + DAY + 1, launcher=lambda f, k: (1, "no free slot", None), alive=lambda u: False, held=lambda: None)
        check("a day after the lift with no renewal, it rings again",
              [r["subject"] for r in RC.open_alarms()] == ["calibration:fam"], RC.open_alarms())
    with Reg(brief=("j.md",)) as F, patch("incident.signal", return_value=True):
        go = F.launcher()
        F.put("j.md", "changed words\n")
        F.put("chk.py", verdict_script(got_bad="pass"))
        RC.calibrate(model=("fam",))
        W.tick(NOW, launcher=go, alive=lambda u: False, held=lambda: "OFF (family:look_cal)")
        check("a FAILED family still rings under a stop (its words need repair, no run renews them)",
              [r["subject"] for r in RC.open_alarms()] == ["calibration:fam"], RC.open_alarms())


def t_the_look_rows_name_prompt_text_not_code():
    reg = RC.load_calibration(os.path.join(REPO, RC.CALIBRATION_REL))["families"]
    harness = [(fam, e) for fam, r in reg.items() for e in r.get("brief") or []
               if e.partition("::")[0].endswith("_calibration.py")]
    check("no row's brief names the harness that runs its own cases", not harness, harness)
    look = ("blind_round", "code_fix", "live_game", "repaired_check", "art", "walk_brief")
    entries = {fam: [e for e in reg[fam]["brief"] if e.startswith("src/RimMandrake/rimflow/judge_beside.py")]
               for fam in look}
    check("each look row names judge_beside.py once, by roots", all(len(v) == 1 and "::" in v[0] for v in entries.values()),
          entries)
    expected_roots = {"JUDGE_INSTRUCTIONS", "LANE2_PREFIX", "LANE2_SUFFIX", "judge_launch_spec"}
    for fam in look:
        entry = entries[fam][0]
        rel, _, names = entry.partition("::")
        roots = tuple(n for n in names.split(",") if n)
        check("%s: the brief names all four judge prompt roots" % fam, set(roots) == expected_roots, roots)
        data = open(os.path.join(REPO, rel), "rb").read()
        got = brief_text.rule_bytes(rel, data, roots)
        check("%s: the roots (%s) are bound in the file and reach only the judge's words (%d of %d bytes)" % (
            fam, names, len(got), len(data)), "prepare" not in roots and "look" not in roots and 0 < len(got) < len(data) // 5,
              (len(got), len(data)))


def t_the_watch_unit_calibrates_one_family_and_publishes_its_row():
    import subprocess
    import maturation_dispatch as MD
    reg = "infrastructure/state/judge_calibration"
    keep = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    tmp = tempfile.mkdtemp(prefix="judge_authority_unit_")
    os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(tmp, "state")
    try:
        clone = os.path.join(tmp, "clone")
        os.makedirs(os.path.join(clone, reg))
        os.makedirs(os.path.join(clone, "src"))
        with open(os.path.join(clone, "src", "words.md"), "w") as f:
            f.write("the judge's words\n")
        with open(os.path.join(clone, reg, "fam.json"), "w") as f:
            json.dump({"brief": ["src/words.md"], "status": "CALIBRATED", "hash": "old"}, f)
        calls = []

        brief_h = RC.brief_hash(["src/words.md"], clone)

        def run(argv, cwd=None, **kw):
            calls.append(list(argv))
            if "calibrate" in argv:
                with open(os.path.join(clone, reg, "fam.json"), "w") as fh:
                    json.dump({"brief": ["src/words.md"], "status": "CALIBRATED", "hash": brief_h}, fh)
                return subprocess.CompletedProcess(argv, 0, "fam CALIBRATED\n", "")
            if argv[:2] == ["git", "status"]:
                return subprocess.CompletedProcess(argv, 0, " M %s/fam.json\n M %s/other.json\n M design/specs/x/judge_agreement.md\n" % (reg, reg), "")
            if argv[0] == "./publish":
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED abc1234\n", "")
            if argv[:2] == ["git", "checkout"]:      # another family's row that the clone re-hashed goes back
                return subprocess.CompletedProcess(argv, 0, "", "")
            raise AssertionError(argv)
        key = MD.look_cal_key(RC.load_calibration(os.path.join(clone, reg))["families"], clone, families=("fam",))
        res = MD.look_cal_worker(["fam"], key, "rm-judge-cal-1", runner=run, take=lambda item: (clone, "made"), watch=True)
        pub = [a for a in calls if a[0] == "./publish"]
        check("the watch unit calibrates its one family at the key the watch computed and publishes only that row",
              res["published"] == "abc1234" and not res["error"] and len(pub) == 1
              and "%s/fam.json" % reg in pub[0] and "%s/other.json" % reg not in pub[0]
              and "calibrated after its words changed" in pub[0][2]
              and res.get("stale") == {"fam": False}
              and [a for a in calls if "calibrate" in a][0][-2:] == ["--model", "fam"],
              (res, calls))
        back = [a for a in calls if a[:2] == ["git", "checkout"]]
        check("a tracked file that the calibrate run rewrote outside the row (the agreement table) goes back to HEAD, so the "
              "pool clone is not left dirty (work_belt-20261207190254)",
              any("design/specs/x/judge_agreement.md" in a for a in back) and "design/specs/x/judge_agreement.md" not in pub[0],
              (back, pub))
        check("its result is in the watch's own folder, not the card look's result.json",
              os.path.isfile(os.path.join(MD.watch_cal_dir(), "fam.json"))
              and not os.path.isfile(os.path.join(MD.look_cal_dir(), "result.json")))
        # When calibrate records only last_attempt and leaves hash stale (no verdict, like Dec 8 live_game/walk_brief),
        # look_cal_worker marks the family stale and does not publish a false "calibrated after its words changed" message.
        calls.clear()
        with open(os.path.join(clone, reg, "fam.json"), "w") as fh:
            json.dump({"brief": ["src/words.md"], "status": "CALIBRATED", "hash": "old"}, fh)

        def run_no_verdict(argv, cwd=None, **kw):
            calls.append(list(argv))
            if "calibrate" in argv:
                with open(os.path.join(clone, reg, "fam.json"), "w") as fh:
                    json.dump({"brief": ["src/words.md"], "status": "CALIBRATED", "hash": "old",
                               "last_attempt": {"cases": "did not run: case_1"}}, fh)
                return subprocess.CompletedProcess(argv, 0, "fam CALIBRATED (stale)\n", "")
            if argv[:2] == ["git", "status"]:
                return subprocess.CompletedProcess(argv, 0, " M %s/fam.json\n" % reg, "")
            if argv[0] == "./publish":
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED def5678\n", "")
            raise AssertionError(argv)
        res_nv = MD.look_cal_worker(["fam"], key, "rm-judge-cal-nv", runner=run_no_verdict,
                                    take=lambda item: (clone, "made"), watch=True)
        pub_nv = [a for a in calls if a[0] == "./publish"]
        check("a watch unit that recorded only last_attempt marks stale and never claims calibrated after its words changed",
              res_nv["published"] == "def5678" and res_nv.get("stale") == {"fam": True}
              and len(pub_nv) == 1 and "attempt recorded with no verdict" in pub_nv[0][2]
              and "stale" in pub_nv[0][2] and "calibrated after its words changed" not in pub_nv[0][2],
              (res_nv, pub_nv))
        calls.clear()
        bad = MD.look_cal_worker(["fam"], "fam:0000000000000000", "rm-judge-cal-2", runner=run,
                                 take=lambda item: (clone, "made"), watch=True)
        check("a unit asked for another brief hash than its clone reads spends nothing and names itself",
              bad.get("key_mismatch") and not [a for a in calls if "calibrate" in a or a[0] == "./publish"], (bad, calls))
        rc, text, unit = MD.look_cal_unit(["fam"], key, runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", ""),
                                          now=NOW, watch=True)
        check("the watch's launcher names its unit rm-judge-cal-<t>", rc == 0 and unit == "rm-judge-cal-%d" % NOW, (rc, text, unit))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if keep is None:
            os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
        else:
            os.environ["RM_MATURATION_DISPATCH_DIR"] = keep


def t_a_planted_look_calibration_passes_the_one_mod_rule_as_pipeline_work():
    from unittest.mock import patch
    import control as C
    import control_settings as CS
    import judge_beside as JB
    import selftest_art_walk_look_calibration as SAW
    import selftest_look_judge_calibration as SLJ
    import work_router as WR

    keys = ("RM_CONTROL_DB", "RM_CONTROL_SNAPSHOT_NO_AUTO", "RM_OWNER_HOLD_FILE", RC.RESULTS_ENV,
            "RM_MATURATION_DISPATCH_DIR")
    saved = {k: os.environ.get(k) for k in keys}
    tmp = tempfile.mkdtemp(prefix="judge_authority_adv_")
    try:
        db = os.path.join(tmp, "control.db")
        C.init(db)
        CS.set_values(
            {"router.binds": True, "mod_pipeline.advancing": ["Ignition"]},
            "calibration advancing-gate selftest", p=db,
        )
        hold_path = os.path.join(tmp, "mod_owner_hold.json")
        with open(hold_path, "w", encoding="utf-8") as f:
            json.dump({"holds": []}, f)
        os.environ["RM_CONTROL_DB"] = db
        os.environ["RM_CONTROL_SNAPSHOT_NO_AUTO"] = "1"
        os.environ["RM_OWNER_HOLD_FILE"] = hold_path
        # step 4 below calls maturation_dispatch.look_cal_unit, which reaches sdir(); with
        # RM_MATURATION_DISPATCH_DIR unset, sdir() falls back to the live doorbell.state_dir()
        # (/mnt/d/ClaudeWork/rimmandrake/dispatcher) and os.makedirs() on that live path can
        # raise (a read-only /mnt on a Mac) or, worse, write real state on a Linux box.
        dispatch_dir = os.path.join(tmp, "dispatch")
        os.environ["RM_MATURATION_DISPATCH_DIR"] = dispatch_dir

        def meter(left=80.0):
            return {"state": "MEASURED", "left": left, "stale": False, "periods": [], "session": {}}

        snap = {
            "schema": 1, "at": NOW,
            "accounts": {"steven": dict(meter(), provider="Claude", line=20.0)},
            "machines": {
                "Archmagi": {"live_account": "steven", "free_slots": 4, "gate": True, "gate_why": None,
                             "load_open": True, "gemini_account": None, "gemini_why": "off"},
                "SteveDesktop": {"live_account": "steven", "free_slots": 4, "gate": True, "gate_why": None,
                                 "load_open": True, "gemini_account": None, "gemini_why": "off"},
            },
            "lanes": {}, "route_marks": [], "reservations": [],
        }
        local_host = JB._local_machine() if hasattr(JB, "_local_machine") else WR.ARCH
        peer_host = WR.STEVE if local_host == WR.ARCH else WR.ARCH

        with patch.object(WR, "collect", return_value=snap), \
                patch("test_process.under_test", return_value=False):
            # 0. Pipeline calibration routes to the local host where judge_beside._judge_process actually launches Claude
            p_route = JB.route_judge_look("PitFittings", "live_game", model="opus", game="saved-captures",
                                          work="pipeline", snapshot=snap)
            check("pipeline calibration pins its route to the local host (%s), not peer %s" % (local_host, peer_host),
                  p_route.get("machine") == local_host and p_route.get("provider") == "Claude", p_route)

            # 1. Planted calibrations for non-advancing mods (PitFittings, MarkWeather, DrakeFacings) pass and seal verdicts
            for fam, helper in (("live_game", SLJ), ("repaired_check", SLJ), ("blind_round", SLJ),
                                ("code_fix", SLJ), ("walk_brief", SAW), ("art", SAW)):
                st, why, _res, _fake, lines, code = helper.run_family(fam, lambda bad: "right")
                check("%s: planted calibration for non-advancing mod passes one-mod rule to CALIBRATED" % fam,
                      code == 0 and st == "CALIBRATED", (st, why, lines))

            # 2. The fixture mods were not added to mod_pipeline.advancing
            adv = CS.setting("mod_pipeline.advancing", p=db)
            check("mod_pipeline.advancing stays unchanged (no fixture mod added)", adv == ["Ignition"], adv)

            # 3. Real game work (no work="pipeline") for the same non-advancing mods is STILL refused NOT ADVANCING
            for mod, kind, game in (("PitFittings", "live_game", "ArchBig"),
                                    ("MarkWeather", "walk_brief", None),
                                    ("MarkWeather", "repaired_check", None),
                                    ("DrakeFacings", "art", None)):
                err = ""
                try:
                    JB.route_judge_look(mod, kind, model="opus", game=game, snapshot=snap)
                except JB.Refused as e:
                    err = str(e)
                check("real game look for non-advancing %s (%s) is still refused NOT ADVANCING" % (mod, kind),
                      "NOT ADVANCING" in err and mod in err, err)

            # 4. Stage and mod game-content pauses (`pipe off stage:in_game`, `stage:blind_challenge`, `mod:<fixture>`)
            # do not block pipeline calibrations, and watch look_cal_unit passes `pipe off stage:blind_challenge`.
            import maturation_dispatch as MD
            import subprocess
            C.switch("stage:in_game", True, "selftest stage in_game pause", p=db)
            C.switch("stage:blind_challenge", True, "selftest stage blind pause", p=db)
            for mod in ("PitFittings", "MarkWeather", "DrakeFacings"):
                C.switch("mod:" + mod, True, "selftest game-content pause", p=db)
            for fam, helper in (("live_game", SLJ), ("blind_round", SLJ), ("walk_brief", SAW), ("art", SAW)):
                st, why, _res, _fake, lines, code = helper.run_family(fam, lambda bad: "right")
                check("%s: pipeline calibration passes stage and mod game-content pauses" % fam,
                      code == 0 and st == "CALIBRATED", (st, why, lines))
            rc_w, text_w, unit_w = MD.look_cal_unit(
                ["live_game"], "live_game:abc",
                runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", ""),
                now=NOW, watch=True,
            )
            check("watch look_cal_unit passes pipe off stage:blind_challenge as pipeline work",
                  rc_w == 0 and unit_w == "rm-judge-cal-%d" % NOW, (rc_w, text_w, unit_w))
            # Hermeticity guard: look_cal_unit (and everything it calls, including sdir()) must stay
            # inside this test's own temp dir, never the live dispatcher state under doorbell.DEFAULT_STATE.
            # A real sdir() fallback would write there and crash on a read-only host, or quietly leave a
            # live trace on one that is writable.
            real_sdir = os.path.realpath(MD.sdir())
            check("look_cal_unit wrote its state under this test's own temp dir, not the live dispatcher state",
                  real_sdir.startswith(os.path.realpath(tmp) + os.sep), real_sdir)

            # 5. Global stop (`pipe off all`) refuses pipeline calibration BEFORE JB.prepare launches any model call
            C.switch("all", True, "selftest global stop", p=db)
            err = ""
            try:
                JB.route_judge_look("PitFittings", "live_game", model="opus", game="saved-captures",
                                    work="pipeline", snapshot=snap)
            except JB.Refused as e:
                err = str(e)
            check("global pipe off all still blocks pipeline calibration",
                  "selftest global stop" in err, err)
            for fam, helper in (("live_game", SLJ), ("walk_brief", SAW)):
                st, why, _res, fake, lines, code = helper.run_family(fam, lambda bad: "right")
                check("%s: pipe off all refuses before JB.prepare launches any model call" % fam,
                      code == 0 and st == "UNTESTED" and fake.calls == []
                      and any("selftest global stop" in ln for ln in lines),
                      (st, why, len(fake.calls), lines))

            # 6. claude_pause on the local host refuses before JB.prepare launches any model call, even when the peer
            # host is open (a local _judge_process run must never bypass the local host's pause or account line).
            C.switch("all", False, "lift selftest global stop", p=db)
            paused_snap = json.loads(json.dumps(snap))
            paused_snap["machines"][local_host]["claude_pause"] = "Claude start pause: on (selftest)"
            paused_snap["machines"][peer_host].pop("claude_pause", None)
            with patch.object(WR, "collect", return_value=paused_snap):
                for fam, helper in (("live_game", SLJ), ("walk_brief", SAW)):
                    st, why, _res, fake, lines, code = helper.run_family(fam, lambda bad: "right")
                    check("%s: local claude_pause refuses before JB.prepare launches any model call (even with peer open)" % fam,
                          code == 0 and st == "UNTESTED" and fake.calls == []
                          and any("Claude start pause" in ln for ln in lines),
                          (st, why, len(fake.calls), lines))
            # Stays green: a pause only on the peer host does not block pipeline calibration on the open local host.
            peer_paused_snap = json.loads(json.dumps(snap))
            peer_paused_snap["machines"][peer_host]["claude_pause"] = "Claude start pause: on (peer only)"
            with patch.object(WR, "collect", return_value=peer_paused_snap):
                st_ok, why_ok, _res_ok, _fake_ok, lines_ok, code_ok = SLJ.run_family("live_game", lambda bad: "right")
                check("live_game: peer-only claude_pause still allows pipeline calibration on the open local host",
                      code_ok == 0 and st_ok == "CALIBRATED", (st_ok, why_ok, lines_ok))

            # 7. Real game JB.prepare for a non-advancing mod is refused NOT ADVANCING before launching any model call
            C.switch("mod:PitFittings", False, "lift selftest mod pause", p=db)
            C.switch("stage:in_game", False, "lift selftest stage pause", p=db)
            seen_prep = []
            err = ""
            try:
                JB.prepare(tmp, "PitFittings", "live_game", "deadbeef", "opus",
                           lambda *a, **kw: seen_prep.append((a, kw)), game="ArchBig")
            except JB.Refused as e:
                err = str(e)
            check("real game JB.prepare for non-advancing PitFittings is refused NOT ADVANCING with zero model calls",
                  "NOT ADVANCING" in err and seen_prep == [], (err, seen_prep))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def t_watch_units_serialize_on_the_shared_clone_and_setup_faults_spend_no_try():
    from unittest.mock import patch
    import list_dispatch as LD
    with Reg(brief=("j.md",)) as F:
        # Add a second family fam2 using the same brief
        row = F.row()
        with open(os.path.join(F.cal, "fam2.json"), "w") as f:
            json.dump(row, f, indent=1, sort_keys=True)
        F.put("j.md", "new judge words for both families\n")
        go = F.launcher()
        r1 = W.tick(NOW, launcher=go, alive=lambda u: u == "unit-1", result=go.done)
        check("two stale families in one tick launch only one watch unit (serialized on shared clone)",
              r1["launched"] == ["fam"] and "fam2" in r1["waiting"] and len(go.calls) == 1, (r1, go.calls))
        # While unit-1 is still live, fam2 waits and spends no try
        r2 = W.tick(NOW + 60, launcher=go, alive=lambda u: u == "unit-1", result=go.done)
        check("while the first watch unit is live, the second family waits without starting",
              r2["launched"] == [] and "fam2" in r2["waiting"] and len(go.calls) == 1, (r2, go.calls))
        # Once unit-1 ends, fam2 launches on the next tick
        r3 = W.tick(NOW + 120, launcher=go, alive=lambda u: False, result=go.done)
        check("once the first unit finishes, the second family launches",
              r3["launched"] == ["fam2"] and len(go.calls) == 2, (r3, go.calls))

    # 2026-12-12: blind_round rang REFUSAL_NOTHING_COULD_EVER_PASS. Both Claude run slots were held for hours, so each
    # planted case of both renewal units ended "DID NOT RUN: the judge could not look: ... no free Claude slots". No
    # judge was asked, yet each unit spent a try, and after TRIES the watch started no more. A unit whose missing
    # cases all read "could not look" spends no try (a system failure spends no trial).
    def _attempt(F, go, out, cases):
        def result(fam):
            row = F.row()
            row["last_attempt"] = {"at": "2099-01-01T00:00:00Z", "cases": cases, "exit": 0, "out": out}
            with open(os.path.join(F.cal, "fam.json"), "w") as fh:
                json.dump(row, fh, indent=1, sort_keys=True)
            return {"unit": "unit-%d" % len(go.calls), "status": {"fam": "CALIBRATED"}, "out": "fam  CALIBRATED (stale)"}
        return result
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "words that changed while no judge had room\n")
        go = F.launcher()
        no_room = _attempt(F, go, "case_1   expect refuse  DID NOT RUN: the judge could not look: no free Claude slots\n"
                                  "case_2   expect pass    DID NOT RUN: the judge could not look: no free Claude slots",
                           "did not run: case_1, case_2")
        for i in range(4):
            W.tick(NOW + i * (W.RETRY_S + 1), launcher=go, alive=lambda u: False, result=no_room)
        check("units whose cases all read 'could not look' spend no try (a unit still starts after TRIES units)",
              len(go.calls) > W.TRIES, go.calls)
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "other words: a case that the judge itself did not answer\n")
        go = F.launcher()
        own = _attempt(F, go, "case_1   expect refuse  got refuse\n"
                              "case_2   expect pass    DID NOT RUN: the verdict was malformed after one re-ask",
                       "did not run: case_2")
        for i in range(5):
            W.tick(NOW + i * (W.RETRY_S + 1), launcher=go, alive=lambda u: False, result=own)
        check("a case that did not run for a cause of the judge's own still spends its try (no more than TRIES units)",
              len(go.calls) == W.TRIES, go.calls)

    # A unit that fails in setup before calibrate runs (error set, no 'out') spends no try
    with Reg(brief=("j.md",)) as F:
        F.put("j.md", "words triggering setup fault\n")
        go = F.launcher()
        setup_fail = lambda fam: {"unit": "unit-%d" % len(go.calls), "status": None,
                                  "error": "RuntimeError: reused clone ./sync failed"}
        W.tick(NOW, launcher=go, alive=lambda u: False, result=setup_fail)
        W.tick(NOW + W.RETRY_S + 1, launcher=go, alive=lambda u: False, result=setup_fail)
        W.tick(NOW + 2 * W.RETRY_S + 2, launcher=go, alive=lambda u: False, result=setup_fail)
        check("setup faults before calibrate runs spend no try (3+ launches past TRIES)",
              len(go.calls) >= 3, go.calls)
        # refund resets tries and retry timestamp at the current brief hash
        W.tick(NOW + 2 * W.RETRY_S + 10, launcher=go, alive=lambda u: False, result=go.done)
        W.tick(NOW + 3 * W.RETRY_S + 20, launcher=go, alive=lambda u: False, result=go.done)
        before_refund = len(go.calls)
        W.tick(NOW + 4 * W.RETRY_S + 30, launcher=go, alive=lambda u: False, result=go.done)
        check("spent tries block further launches before refund", len(go.calls) == before_refund, go.calls)
        refunded = W.refund(["fam"])
        check("refund returns the refunded family", "fam" in refunded, refunded)
        r_after = W.tick(NOW + 4 * W.RETRY_S + 40, launcher=go, alive=lambda u: False, result=go.done)
        check("after refund, the very next tick launches immediately without waiting RETRY_S",
              r_after["launched"] == ["fam"] and len(go.calls) == before_refund + 1, (r_after, go.calls))

    # claude_pause holds Claude calibration families in default_launcher without launching, while code_review passes;
    # calls the real LD.claude_pause_reason(cfg) so signature mismatches cannot hide behind a mock.
    import maturation_dispatch as MD
    with patch.object(LD, "load_cfg", return_value={"claude_pause": {"on": True, "reason": "test"}}), \
            patch.object(MD, "look_cal_unit", return_value=(0, "STARTED u", "rm-judge-cal-1")) as m_unit:
        rc, text, unit = W.default_launcher("live_game", "abc")
        check("default_launcher obeys claude_pause for Claude calibration families",
              rc != 0 and unit is None and "Claude start pause" in text and not m_unit.called, (rc, text, unit))
        rc2, text2, unit2 = W.default_launcher("code_review", "abc")
        check("default_launcher still allows multi-provider code_review during claude_pause",
              rc2 == 0 and unit2 == "rm-judge-cal-1" and m_unit.called, (rc2, text2, unit2))
    with patch.object(LD, "load_cfg", return_value={"claude_pause": {"on": False}}), \
            patch.object(MD, "look_cal_unit", return_value=(0, "STARTED u", "rm-judge-cal-2")) as m_unit_off:
        rc3, text3, unit3 = W.default_launcher("live_game", "abc")
        check("default_launcher launches Claude calibration family once claude_pause is off",
              rc3 == 0 and unit3 == "rm-judge-cal-2" and m_unit_off.called, (rc3, text3, unit3))


def t_the_set_down_row_names_judge_roots_not_door_plumbing():
    reg = RC.load_calibration(os.path.join(REPO, RC.CALIBRATION_REL))["families"]
    brief = list((reg.get("set_down_judge") or {}).get("brief") or [])
    expected_roots = {"judge_argv", "ask_model", "digest", "build_prompt", "parse", "judge"}
    py_entries = [e for e in brief if e.startswith("src/RimMandrake/rimflow/set_down_judge.py")]
    check("set_down_judge: brief names roles/set_down_judge.md and set_down_judge.py by roots, not the whole file",
          "src/RimMandrake/rimflow/roles/set_down_judge.md" in brief
          and len(py_entries) == 1 and "::" in py_entries[0], brief)
    if len(py_entries) != 1 or "::" not in py_entries[0]:
        return
    rel, _, names = py_entries[0].partition("::")
    roots = tuple(n for n in names.split(",") if n)
    check("set_down_judge: brief names the six judge roots (excluding door plumbing)",
          set(roots) == expected_roots
          and not ({"wanted", "transcript_of_this_run", "door_judge", "binding"} & set(roots)), roots)
    src_bytes = open(os.path.join(REPO, rel), "rb").read()
    extracted = brief_text.rule_bytes(rel, src_bytes, roots).decode("utf-8")
    check("set_down_judge: extracted judge bytes exclude door plumbing wanted/transcript_of_this_run/door_judge/binding",
          "def judge_argv(" in extracted and "def build_prompt(" in extracted and "def parse(" in extracted
          and "def wanted(" not in extracted and "def transcript_of_this_run(" not in extracted
          and "def door_judge(" not in extracted and "def binding(" not in extracted,
          len(extracted))
    tmp = tempfile.mkdtemp(prefix="judge_authority_setdown_")
    try:
        md_rel = "src/RimMandrake/rimflow/roles/set_down_judge.md"
        for p in (md_rel, rel):
            dst = os.path.join(tmp, p)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(REPO, p), dst)
        base_h = RC.brief_hash(brief, tmp)
        # Non-judge door plumbing edit (like commit 4aed93d7de1) must not change brief_hash.
        py_path = os.path.join(tmp, rel)
        orig_py = open(py_path, encoding="utf-8").read()
        plumbing_py = orig_py.replace(
            "ANTIGRAVITY_CONVERSATION_ID",
            "ANTIGRAVITY_CONVERSATION_ID, OTHER_HARNESS_ID",
        ).replace(
            "The reader of its harness:",
            "The reader of its harness (edited docstring):",
        )
        check("set_down_judge: fixture plumbing edit actually changed set_down_judge.py", plumbing_py != orig_py)
        with open(py_path, "w", encoding="utf-8") as fh:
            fh.write(plumbing_py)
        plumbing_h = RC.brief_hash(brief, tmp)
        check("set_down_judge: editing door plumbing (wanted/transcript_of_this_run) keeps brief_hash unchanged",
              plumbing_h == base_h, (base_h, plumbing_h))
        # Stays green: editing the judge's system prompt in judge_argv or roles/set_down_judge.md changes brief_hash.
        prompt_py = orig_py.replace(
            "You judge whether a helper run may set work down.",
            "You strictly judge whether a helper run may set work down.",
        )
        with open(py_path, "w", encoding="utf-8") as fh:
            fh.write(prompt_py)
        prompt_h = RC.brief_hash(brief, tmp)
        check("set_down_judge: editing judge_argv system prompt changes brief_hash",
              prompt_h != base_h, (base_h, prompt_h))
        with open(py_path, "w", encoding="utf-8") as fh:
            fh.write(orig_py)
        md_path = os.path.join(tmp, md_rel)
        with open(md_path, "a", encoding="utf-8") as fh:
            fh.write("\nExtra judge wording.\n")
        md_h = RC.brief_hash(brief, tmp)
        check("set_down_judge: editing roles/set_down_judge.md changes brief_hash",
              md_h != base_h, (base_h, md_h))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_readings_hash_each_distinct_brief_once():
    """Waste read 113: readings() runs on every dispatch tick (maturation_dispatch -> tick). It hashed each family's
    brief twice (stale, then key): 34 brief_hash calls for 17 families, about 0.1 s each on the live registry. One
    hash per distinct brief gives the same rows."""
    with Reg(brief=("j.md",)) as F:
        row = F.row()
        with open(os.path.join(F.cal, "twin.json"), "w") as f:
            json.dump(dict(row, hash="old"), f, indent=1, sort_keys=True)     # same brief, a stale twin
        want = [(fam, RC.status(fam), RC.stale(fam), RC.brief_hash(["j.md"], F.root)) for fam in ("fam", "twin")]
        calls = []
        real = RC.brief_hash

        def counted(*a, **k):
            calls.append(a)
            return real(*a, **k)
        RC.brief_hash = counted
        try:
            got = W.readings()
        finally:
            RC.brief_hash = real
        check("readings() gives the same family, status, stale and key as the one-family readers",
              [(r["family"], r["status"], r["stale"], r["key"]) for r in got] == want, (got, want))
        check("readings() hashes a brief that two families share once", len(calls) == 1, len(calls))


def main():
    tests = (t_a_code_edit_near_the_brief_keeps_the_status,
             t_an_edit_of_the_judges_words_queues_a_calibration_and_keeps_the_status,
             t_a_failed_run_removes_the_status,
             t_a_run_with_no_verdict_removes_nothing,
             t_calibrate_never_resets_a_row,
             t_a_failed_or_long_untested_family_rings_one_alarm,
             t_a_renewal_held_by_a_stop_rings_nothing_and_clears_its_row,
             t_the_look_rows_name_prompt_text_not_code,
             t_the_watch_unit_calibrates_one_family_and_publishes_its_row,
             t_a_planted_look_calibration_passes_the_one_mod_rule_as_pipeline_work,
             t_watch_units_serialize_on_the_shared_clone_and_setup_faults_spend_no_try,
             t_the_set_down_row_names_judge_roots_not_door_plumbing,
             t_readings_hash_each_distinct_brief_once)
    for fn in tests:
        print("== " + fn.__name__)
        fn()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
