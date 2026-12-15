#!/usr/bin/env python3
"""Each promise on the failed-before lint-reads boundary page goes red on a planted fault.

Page: design/specs/2026-11-19-failed-before-reads/boundary.md (written by
RIMMANDRAKE_READ_ONLY_FILES_THAT_FAILED_PILOT_FOUND_ZERO). For each promise, its module is loaded with one planted
fault and that promise's test (selftest_failed_before_reads.py --only t_<name>) must FAIL. Built like
lint_reads_dispatch_trio_breaks_accept.py.

    python3 src/RimMandrake/rimflow/acceptance/lint_reads_failed_before_breaks_accept.py    exit 0 when every fault is caught
"""
import contextlib
import importlib
import importlib.util
import io
import os
import sys

R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REPO = os.path.abspath(os.path.join(R, "..", "..", ".."))
for _p in (R, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import boundary_check as B  # noqa: E402

PAGE = os.path.join(REPO, "design", "specs", "2026-11-19-failed-before-reads", "boundary.md")
ST = "selftest_failed_before_reads"
MUT = [
 ("maturation_autonomy", "t_unreadable_concept_stage_holds_the_designer_lane",
  'row.update(decision="designer_unreadable", why=', 'row.update(decision="designer_wait", why='),
 ("maturation_autonomy", "t_unparseable_stage_time_is_no_time",
  '.timestamp()\n    except ValueError:\n        return None', '.timestamp()\n    except ValueError:\n        return 0.0'),
 ("maturation_hands", "t_blind_ledger_on_road_back_is_named",
  'h["road_back_error"] = "%s: %s" % (e.__class__.__name__, e)\n        return None',
  'h["road_back_error"] = "%s: %s" % (e.__class__.__name__, e)\n        return set()'),
 ("coverage_judge", "t_unreadable_prior_verdict_is_no_baseline",
  "    except DS.Refused:\n        return None\n    import run_void",
  "    except DS.Refused:\n        return {\"verdict\": \"covered\"}\n    import run_void"),
 ("run_void", "t_unreadable_run_record_spend_is_unmeasured",
  "            tok += RL.list_usd_to_weighted(c)\n        else:\n            unm.append(u)",
  "            tok += RL.list_usd_to_weighted(c)\n        else:\n            pass"),
 ("maturation_hands", "t_hand_run_the_books_now_own_is_folded",
  '        if a["id"][len("run-"):] in units[mod]:',
  "        if False:"),
 ("maturation_hands", "t_lane_launched_run_is_no_hand_run",
  "    return units\n\n\ndef _fix_queue",
  "    return set()\n\n\ndef _fix_queue"),
 ("maturation_hands", "t_stage_move_time_reads_its_offset",
  "        t -= (1 if o[0] == \"+\" else -1) * (int(o[1:3]) * 3600 + int(o[3:5]) * 60)", "        pass"),
 ("maturation_hands", "t_pass_on_his_recorded_words_folds",
  "        if a[\"id\"] in folds or a.get(\"kind\") != \"hand_move\" or not a.get(\"owner_said\"):",
  "        if a[\"id\"] in folds or a.get(\"kind\") != \"hand_move\" or not a.get(\"owner_said\") or True:"),
 ("maturation_hands", "t_conductor_reasoned_act_folds_by_itself",
  "        if not (_has_conductor_reason(a.get(\"why\")) or has_auth):",
  "        if True:"),
 ("maturation_hands", "t_lane_whole_job_of_a_direct_line_is_no_hand_run",
  'if isinstance(it, dict) and it.get("direct"):', "if False:"),
 ("maturation_hands", "t_resumed_run_is_no_hand_run",
  '(rec.get("continued_from") or rec.get("resumed_from"))', 'rec.get("continued_from")'),
 ("maturation_hands", "t_rm_attempt_marker_is_no_run",
  'if str(r["unit"]).startswith("rm-attempt-"):', "if False:"),
]


def _run_one(mod, test, src_override=None):
    drop = (mod, ST, "maturation_dispatch")
    for k in drop:
        sys.modules.pop(k, None)
    try:
        if src_override is not None:
            m = importlib.util.module_from_spec(importlib.util.spec_from_loader(mod, loader=None))
            m.__file__ = os.path.join(R, mod + ".py")
            sys.modules[mod] = m
            exec(compile(src_override, m.__file__, "exec"), m.__dict__)
        st = importlib.import_module(ST)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = st.main(["--only", test])
        return rc, buf.getvalue()
    finally:
        for k in drop:
            sys.modules.pop(k, None)


def main():
    expected = {B.test_name(p) for p in B.promises(PAGE)}
    have = {test for _, test, _, _ in MUT}
    if expected != have or len(have) != len(MUT):
        print("UNREADABLE: page promises and MUT differ: page only %s; MUT only %s"
              % (sorted(expected - have), sorted(have - expected)))
        return 3
    missed = []
    for mod, test, old, new in MUT:
        with open(os.path.join(R, mod + ".py"), encoding="utf-8") as f:
            src = f.read()
        if src.count(old) != 1:
            print("UNREADABLE %s / %s: the planted fault's text is not in %s.py exactly once" % (mod, test, mod))
            return 3
        base_rc, base_out = _run_one(mod, test)
        if base_rc != 0 or "PASS " not in base_out:
            print("UNREADABLE %s / %s: unbroken module did not pass (%s)" % (mod, test, base_out.strip()[-160:]))
            return 3
        rc, out = _run_one(mod, test, src.replace(old, new))
        caught = rc != 0 and "FAILED " in out
        print("%s %s / %s" % ("caught" if caught else "NOT CAUGHT", mod, test))
        if not caught:
            missed.append(test)
    print("RESULT: %d of %d planted faults caught" % (len(MUT) - len(missed), len(MUT)))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
