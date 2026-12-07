#!/usr/bin/env python3
"""selftest_judge_calibration.py - the judge calibration registry (RIMMANDRAKE_SEED_JUDGE_CALIBRATION_FROM_CORPORA, T6 of
design/specs/2026-11-12-refusal-contract-for-judges-and-gates.md section 5).

Every live judge brief has a row keyed by its brief hash; an edit to a brief resets it to UNTESTED; a free deterministic
check (the evidence gate's corpus) sets CALIBRATED or FAILED; only a CALIBRATED brief's refusal has a consequence: an
UNTESTED coverage judge's refusal is stored and shown but does not send the Designer back. No model, no network."""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import refusal_contract as RC  # noqa: E402

FAILS = []
LIVE = ("coverage_judge", "art_judge_brief", "scene_look_judge_brief", "art_eval_first_pass", "evidence_gate")


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


GENERATED = ("status", "hash", "last_run", "was", "reset_at")   # a free family's generated fields: never in git
PAGE = "design/specs/2026-11-30-judge-calibration-folder/boundary.md"   # one t_ test per promise of that page


def t_the_committed_registry_is_one_file_per_family():
    """The registry in git is a folder, one file per family (RIMMANDRAKE_STOP_COMMITTING_GENERATED_JUDGE_CALIBRATION_FILE):
    a model_check row keeps its paid record; a free_check row is a definition only, its status generated where read."""
    reg = RC.load_calibration(os.path.join(REPO, RC.CALIBRATION_REL))
    check("the committed registry has a row for every live judge brief",
          all(f in reg["families"] for f in LIVE), sorted(reg["families"]))
    paid = {k: r for k, r in reg["families"].items() if not r.get("free_check")}
    free = {k: r for k, r in reg["families"].items() if r.get("free_check")}
    check("every model_check row names its brief files, a hash, a status and its seed cases",
          paid and all(set(("brief", "hash", "status", "cases")) <= set(r) and r["status"] in RC.CAL_STATUS
                       for r in paid.values()), sorted(paid))
    check("every free_check row names its brief files and seed cases and carries no generated field (%s)"
          % ", ".join(GENERATED),
          free and all(set(("brief", "cases", "planted")) <= set(r) and not set(GENERATED) & set(r)
                       for r in free.values()), {k: sorted(set(GENERATED) & set(r)) for k, r in free.items()})
    import subprocess
    old = "infrastructure/state/judge_calibration.json"
    p = subprocess.run(["git", "ls-files", "--error-unmatch", old], cwd=REPO, capture_output=True, text=True)
    check("the single generated file %s is not in git" % old, p.returncode != 0, p.stdout.strip())
    return reg


class Folder:
    """A temp folder registry: family `free` (a free check that counts its runs) and family `paid` (a model record)."""

    KEYS = ("RM_JUDGE_CALIBRATION", "RM_CALIBRATION_ROOT", "RM_REFUSAL_DIR", RC.GENERATING_ENV)

    def __enter__(self):
        self.was = {k: os.environ.get(k) for k in self.KEYS}
        self.root = tempfile.mkdtemp(prefix="judge_cal_folder_")
        self.cal = os.path.join(self.root, "cal")
        os.makedirs(self.cal)
        self.edit_brief("judge brief v1\n")
        self.runs = os.path.join(self.root, "runs.txt")
        self.script()
        planted = [{"id": "g", "expect": "pass"}, {"id": "b", "expect": "refuse"}]
        free = {"brief": ["b.md"], "cases": {"gap": "x"}, "planted": planted, "free_check": [sys.executable, "chk.py"]}
        paid = {"brief": ["b.md"], "hash": RC.brief_hash(["b.md"], self.root), "status": "CALIBRATED",
                "cases": {"gap": "x"}, "model_check": [sys.executable, "-c", "raise SystemExit(9)"]}
        for name, row in (("free", free), ("paid", paid)):
            with open(os.path.join(self.cal, name + ".json"), "w") as f:
                json.dump(row, f, indent=1, sort_keys=True)
        os.environ.update(RM_JUDGE_CALIBRATION=self.cal, RM_CALIBRATION_ROOT=self.root,
                          RM_REFUSAL_DIR=os.path.join(self.root, "store"))
        os.environ.pop(RC.GENERATING_ENV, None)
        return self

    def __exit__(self, *exc):
        for k, v in self.was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.root, ignore_errors=True)

    def edit_brief(self, text):
        with open(os.path.join(self.root, "b.md"), "a") as f:
            f.write(text)

    def script(self, got_bad="refuse"):
        with open(os.path.join(self.root, "chk.py"), "w") as f:
            f.write("import json,os\nopen(%r,'a').write('run\\n')\n"
                    "json.dump({'cases': [{'id': 'g', 'expect': 'pass', 'got': 'pass'}, "
                    "{'id': 'b', 'expect': 'refuse', 'got': %r}]}, open(os.environ['RM_CALIBRATION_RESULTS'], 'w'))\n"
                    % (self.runs, got_bad))

    def n_runs(self):
        try:
            return len(open(self.runs).read().splitlines())
        except OSError:
            return 0

    def files(self):
        return {n: open(os.path.join(self.cal, n), "rb").read() for n in sorted(os.listdir(self.cal))}


def t_a_free_family_is_generated_where_read():
    with Folder() as F:
        check("a folder registry reads one family per file",
              sorted(RC.load_calibration()["families"]) == ["free", "paid"], RC.load_calibration())
        check("a free family with no recorded status is generated where read: its check runs, CALIBRATED",
              RC.status("free") == "CALIBRATED" and F.n_runs() == 1, (RC.status("free"), F.n_runs()))
        check("a second read at the same brief and check reads the cache: the check does not run again",
              RC.status("free") == "CALIBRATED" and F.n_runs() == 1, F.n_runs())
        check("the model family reads its recorded status", RC.status("paid") == "CALIBRATED")
        F.edit_brief("an edit\n")
        check("an edited brief re-runs the free check at the new hash", RC.status("free") == "CALIBRATED"
              and F.n_runs() == 2, F.n_runs())
        check("an edited brief keeps the model family's earned status and reads it stale (a run is due)",
              RC.status("paid") == "CALIBRATED" and RC.stale("paid") is True, (RC.status("paid"), RC.stale("paid")))
        F.script(got_bad="pass")
        check("an edited check re-runs too, and a case that came out the other way reads FAILED",
              RC.status("free") == "FAILED" and F.n_runs() == 3, (RC.status("free"), F.n_runs()))


def t_calibrate_writes_no_generated_row():
    import contextlib
    import io
    with Folder() as F:
        before = F.files()
        out = RC.calibrate()
        check("calibrate on a folder runs the free check and shows its generated status",
              out["families"]["free"].get("status") == "CALIBRATED" and F.n_runs() == 1, out["families"]["free"])
        check("calibrate on a folder writes no family file when no brief changed", F.files() == before,
              sorted(n for n in F.files() if F.files()[n] != before.get(n)))
        check("the free family's file never gains a generated field",
              not set(GENERATED) & set(json.load(open(os.path.join(F.cal, "free.json")))))
        from unittest.mock import patch
        with patch.object(RC, "run_check", return_value=("FAILED", {})) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            rc = RC.main(["calibrate", "--no-run", "--model", "paid"])
        check("conflicting calibration flags refuse without running or writing",
              rc == 2 and not run.called and F.files() == before, (rc, run.call_count))
        F.edit_brief("an edit\n")
        before = F.files()
        with contextlib.redirect_stdout(io.StringIO()):
            RC.main(["calibrate", "--no-run"])
        check("calibrate --no-run writes no family file", F.files() == before)
        RC.calibrate()
        check("calibrate over an edited brief writes no reset into any file (the row keeps its earned status)",
              json.load(open(os.path.join(F.cal, "paid.json")))["status"] == "CALIBRATED" and F.files() == before,
              F.files()["paid.json"][:200])


def t_a_free_check_never_runs_inside_itself():
    with Folder() as F:
        os.environ[RC.GENERATING_ENV] = "other,free"
        check("inside its own generating check a free family reads UNTESTED and runs nothing (no fork loop)",
              RC.status("free") == "UNTESTED" and F.n_runs() == 0, F.n_runs())
        os.environ.pop(RC.GENERATING_ENV)
        check("outside it, the same read runs the check", RC.status("free") == "CALIBRATED" and F.n_runs() == 1)
        st, last = RC.run_check([sys.executable, "-c", "import os; print(os.environ.get(%r))" % RC.GENERATING_ENV],
                                F.root, {}, family="free")
        check("a free check's own process carries its family in %s" % RC.GENERATING_ENV, last.get("out") == "free",
              last)


def main():
    reg = t_the_committed_registry_is_one_file_per_family()
    t_a_free_family_is_generated_where_read()
    t_calibrate_writes_no_generated_row()
    t_a_free_check_never_runs_inside_itself()
    check("each row's cases hold at least one known-good and one known-bad, or say why not",
          all((r["cases"].get("good") and r["cases"].get("bad")) or r["cases"].get("gap")
              for r in reg["families"].values()))
    with tempfile.TemporaryDirectory() as root:
        # a copy of the brief files, so an edit can be planted without touching the repo
        fam = {"brief": ["b.md"], "hash": None, "status": "CALIBRATED", "cases": {"good": ["g"], "bad": ["b"]}}
        with open(os.path.join(root, "b.md"), "w") as f:
            f.write("judge brief v1\n")
        fam["hash"] = RC.brief_hash(fam["brief"], root)
        path = os.path.join(root, "cal.json")
        with open(path, "w") as f:
            json.dump({"families": {"fam": fam}}, f)
        out = RC.calibrate(path, root, run_free=False)
        check("an unedited CALIBRATED brief stays CALIBRATED", out["families"]["fam"]["status"] == "CALIBRATED", out)
        os.environ["RM_JUDGE_CALIBRATION"] = path
        os.environ["RM_CALIBRATION_ROOT"] = root
        check("a CALIBRATED brief at its hash is not advisory", RC.advisory("fam") is False)
        with open(os.path.join(root, "b.md"), "a") as f:
            f.write("one more line\n")
        check("an edited brief keeps its earned status and reads stale, before any calibrate run",
              RC.status("fam") == "CALIBRATED" and RC.stale("fam") is True)
        out = RC.calibrate(path, root, run_free=False)
        check("an edit to the brief resets nothing", out["families"]["fam"]["status"] == "CALIBRATED", out)
        os.environ["RM_JUDGE_CALIBRATION"] = path
        os.environ["RM_CALIBRATION_ROOT"] = root
        check("an UNTESTED brief's refusals are advisory", RC.advisory("no_such_row_untested") is True)
        check("a family with no row is advisory (UNTESTED)", RC.advisory("no_such_family") is True)
        # the free check (RIMMANDRAKE_EARN_CALIBRATION_BOTH_WAYS): exit 0 is not enough; every planted case must have
        # run and come out as planted, both ways, before a brief is CALIBRATED
        def writes(cases, code=0):
            body = "import json,os\nif os.environ.get('RM_CALIBRATION_RESULTS'):\n" \
                   "    json.dump({'cases': %r}, open(os.environ['RM_CALIBRATION_RESULTS'], 'w'))\n" \
                   "raise SystemExit(%d)\n" % (cases, code)
            return [sys.executable, "-c", body]
        planted = [{"id": "p_good", "expect": "pass"}, {"id": "p_bad", "expect": "refuse"}]
        both = [{"id": "p_good", "expect": "pass", "got": "pass"}, {"id": "p_bad", "expect": "refuse", "got": "refuse"}]

        def row(cmd, pl=planted):
            return {"brief": ["b.md"], "hash": None, "status": "UNTESTED", "cases": {"gap": "x"}, "planted": pl,
                    "free_check": cmd}
        reg2 = {"families": {"ok": row(writes(both)),
                             "bad": row(writes(both, code=1)),
                             "silent": row(writes([])),
                             "nowrite": row([sys.executable, "-c", "raise SystemExit(0)"]),
                             "short": row(writes(both[:1])),
                             "wrong": row(writes([both[0], dict(both[1], got="pass")])),
                             "oneway": row(writes(both[:1]), pl=planted[:1])}}
        with open(path, "w") as f:
            json.dump(reg2, f)
        out = RC.calibrate(path, root, run_free=True)
        F = out["families"]
        check("every planted case ran and came out as planted: CALIBRATED at the current hash",
              F["ok"]["status"] == "CALIBRATED" and F["ok"]["hash"] == RC.brief_hash(["b.md"], root), F["ok"])
        check("a failing free check sets FAILED", F["bad"]["status"] == "FAILED", F["bad"])
        check("exit 0 with no case results stays UNTESTED", F["silent"]["status"] == "UNTESTED"
              and F["nowrite"]["status"] == "UNTESTED", (F["silent"], F["nowrite"]))
        check("exit 0 with a planted case that did not run stays UNTESTED and names it",
              F["short"]["status"] == "UNTESTED" and "p_bad" in str(F["short"].get("last_run")), F["short"])
        check("a planted case that came out the other way sets FAILED and names it",
              F["wrong"]["status"] == "FAILED" and "p_bad" in str(F["wrong"].get("last_run")), F["wrong"])
        check("planted cases one way only stay UNTESTED (a gate is trusted both ways)",
              F["oneway"]["status"] == "UNTESTED", F["oneway"])
        check("CALIBRATED is not advisory, FAILED and UNTESTED are",
              RC.advisory("ok") is False and RC.advisory("bad") is True and RC.advisory("short") is True)
        # calibrate --no-run is a read-only status: the registry's bytes do not move, even over an edited brief
        with open(path, "rb") as f:
            before = f.read()
        with open(os.path.join(root, "b.md"), "a") as f:
            f.write("an edit the status must report, not write\n")
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = RC.main(["calibrate", "--no-run"])
        with open(path, "rb") as f:
            after = f.read()
        check("calibrate --no-run leaves the registry bytes unchanged", rc == 0 and before == after)
        check("calibrate --no-run reports the edited brief as CALIBRATED and stale",
              "stale" in buf.getvalue().split("\nok", 1)[-1].splitlines()[0]
              and "CALIBRATED" in buf.getvalue().split("\nok", 1)[-1].splitlines()[0], buf.getvalue())

        # the coverage judge: an UNTESTED brief's well-formed refusal does not send the Designer back
        import selftest_coverage_refusal_record as T
        import coverage_judge as CJ
        import designer_stage as DS
        import concept_tree as CT
        saved = (CT.coverage_problem, CT.sign, DS.exam_errors, DS.owner_away)
        CT.coverage_problem = lambda d, repo, tree: "no coverage signature"
        DS.exam_errors = lambda ex, d, st, repo=None: []
        CT.sign = lambda d, by, repo=None, **kw: []
        DS.owner_away = lambda: (False, "selftest: attended")
        CJ.delta_plan = lambda d, prior, read=None: None
        os.environ.update(RM_REFUSAL_DIR=os.path.join(root, "store"), RM_OPS_WATCH_DIR=os.path.join(root, "ops"),
                          RM_DISPATCHER_STATE=os.path.join(root, "dispatcher"))
        os.makedirs(os.path.join(root, "ops"))
        try:
            with open(path, "w") as f:
                json.dump({"families": {}}, f)
            croot = os.path.join(root, "c")
            d = T.concept(croot)
            rec, msg = CJ.run(d, croot, T.script([T.answer("not_covered", [T.good_gap()])], []))
            check("an UNTESTED coverage judge's not_covered is stored, marked advisory, and stops the Designer's rework",
                  rec["verdict"] == "not_covered" and rec.get("advisory") and CJ.stop_exit(rec), (rec.get("advisory"), msg))
            with open(path, "w") as f:
                json.dump({"families": {"coverage_judge": {"brief": ["b.md"], "hash": RC.brief_hash(["b.md"], root),
                                                           "status": "CALIBRATED", "cases": {"gap": "x"}}}}, f)
            shutil.rmtree(croot)
            d = T.concept(croot)
            rec, msg = CJ.run(d, croot, T.script([T.answer("not_covered", [T.good_gap()])], []))
            check("a CALIBRATED coverage judge's not_covered sends the Designer back (no stop)",
                  rec["verdict"] == "not_covered" and not rec.get("advisory") and not CJ.stop_exit(rec), msg)
            # covered signs only under a CALIBRATED brief (RIMMANDRAKE_EARN_CALIBRATION_BOTH_WAYS)
            ok_rows = [T.ROWS[0], dict(T.ROWS[1], parts=[{"what": "a wall stops a throw", "scene": "sc_throw", "ok": True}])]
            signed = []
            CT.sign = lambda d, by, repo=None, **kw: signed.append(d) or []
            shutil.rmtree(croot)
            d = T.concept(croot)
            rec, msg = CJ.run(d, croot, T.script([T.answer("covered", [], rows=ok_rows)], []))
            check("a CALIBRATED coverage judge's covered signs and records its calibration",
                  rec["verdict"] == "covered" and rec["signed"] and signed and rec.get("calibration") == "CALIBRATED",
                  (msg, rec.get("calibration")))
            with open(path, "w") as f:
                json.dump({"families": {}}, f)
            signed[:] = []
            shutil.rmtree(croot)
            d = T.concept(croot)
            rec, msg = CJ.run(d, croot, T.script([T.answer("covered", [], rows=ok_rows)], []))
            check("an UNTESTED coverage judge's covered does not sign: advisory, and the Designer's run stops",
                  rec["verdict"] == "covered" and not rec["signed"] and not signed and rec.get("advisory")
                  and CJ.stop_exit(rec) and rec.get("calibration") == "UNTESTED", (msg, rec.get("advisory")))
            # not retroactive: a signature already made under an unproven brief is flagged in the status, not voided
            srepo = os.path.join(root, "srepo")
            for name, verdict in (("Old", {"verdict": "covered", "signed": True}),
                                  ("New", {"verdict": "covered", "signed": True, "calibration": "CALIBRATED"})):
                cd = os.path.join(srepo, "design", "concepts", name)
                os.makedirs(cd)
                with open(os.path.join(cd, "tree.json"), "w") as f:
                    json.dump({"coverage": {"signed_by": "CoverageJudge", "at": "2026-11-15T05:54:32Z"}}, f)
                with open(os.path.join(cd, CJ.VERDICT_FILE), "w") as f:
                    json.dump(verdict, f)
            flagged = CJ.unproven_signatures(srepo)
            check("a signature made under an unproven brief is flagged; one under CALIBRATED is not",
                  [f["concept"] for f in flagged] == ["design/concepts/Old"], flagged)
            with open(os.path.join(srepo, "design", "concepts", "Old", "tree.json")) as f:
                check("the flagged signature is not voided", json.load(f)["coverage"]["signed_by"] == "CoverageJudge")
        finally:
            CT.coverage_problem, CT.sign, DS.exam_errors, DS.owner_away = saved
            for k in ("RM_JUDGE_CALIBRATION", "RM_CALIBRATION_ROOT", "RM_REFUSAL_DIR", "RM_OPS_WATCH_DIR",
                      "RM_DISPATCHER_STATE"):
                os.environ.pop(k, None)
    print("selftest_judge_calibration: %s" % ("PASS" if not FAILS else "FAIL (%d)" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
