#!/usr/bin/env python3
"""Each promise on the dispatch trio's lint-reads boundary pages goes red on a planted fault.

Pages: design/specs/2026-11-19-{maturation-dispatch,card-capture}-reads/boundary.md (written by
RIMMANDRAKE_LAUNCH_LINT_READS_AFTER_HE_RULES_PAGE_STRICTNESS, the dispatch trio; red_dispatch.py has no page: none of
its places is RARE). For each promise, its module is loaded with one planted fault and that promise's test
(selftest_<module>_reads.py --only t_<name>) must FAIL. Built like lint_reads_promise_breaks_accept.py.

    python3 src/RimMandrake/rimflow/acceptance/lint_reads_dispatch_trio_breaks_accept.py    exit 0 when every fault is caught
"""
import contextlib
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

PAGES = {
    "maturation_dispatch": os.path.join(REPO, "design", "specs", "2026-11-19-maturation-dispatch-reads", "boundary.md"),
    "card_capture": os.path.join(REPO, "design", "specs", "2026-11-19-card-capture-reads", "boundary.md"),
}
MUT = [
 ("maturation_dispatch", "t_dispatch_state_absent_is_empty_unreadable_raises",
  "    except (OSError, ValueError) as e:\n        raise RuntimeError(\"%s cannot be read",
  "    except (OSError, ValueError) as e:\n        return {}\n        raise RuntimeError(\"%s cannot be read"),
 ("maturation_dispatch", "t_unparseable_time_is_no_time",
  "fromisoformat(str(iso_s)).timestamp()\n    except ValueError:\n        return None",
  "fromisoformat(str(iso_s)).timestamp()\n    except ValueError:\n        return 0.0"),
 ("maturation_dispatch", "t_unreadable_run_record_ends_nothing",
  'rec = rec_of(r["unit"]) or {}\n            done', 'rec = rec_of(r["unit"]) or {"status": "finished"}\n            done'),
 ("maturation_dispatch", "t_clone_age_counts_from_heads_last_move",
  '    moved = bool(head and c.get("head") and head != c["head"] and not ahead)',
  "    moved = False"),
 ("card_capture", "t_answer_time_parses_or_is_none", '"%Y-%m-%dT%H:%M:%S"))\n    except ValueError:\n        return None',
  '"%Y-%m-%dT%H:%M:%S"))\n    except ValueError:\n        return 0'),
 ("card_capture", "t_a_card_without_a_readable_time_is_never_matched",
  "        t = _epoch(c.get(\"answered\"))\n", "        t = _epoch(c.get(\"answered\")) or now - 60\n"),
]


def _run_one(mod, st_name, test, src_override=None):
    for k in (mod, st_name):
        sys.modules.pop(k, None)
    try:
        if src_override is not None:
            m = importlib.util.module_from_spec(importlib.util.spec_from_loader(mod, loader=None))
            m.__file__ = os.path.join(R, mod + ".py")
            sys.modules[mod] = m
            exec(compile(src_override, m.__file__, "exec"), m.__dict__)
        st = importlib.import_module(st_name)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = st.main(["--only", test])
        return rc, buf.getvalue()
    finally:
        for k in (mod, st_name):
            sys.modules.pop(k, None)


def main():
    expected = {(mod, B.test_name(p)) for mod, page in PAGES.items() for p in B.promises(page)}
    have = {(mod, test) for mod, test, _, _ in MUT}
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
        st_name = "selftest_%s_reads" % mod
        base_rc, base_out = _run_one(mod, st_name, test)
        if base_rc != 0 or "PASS " not in base_out:
            print("UNREADABLE %s / %s: unbroken module did not pass (%s)" % (mod, test, base_out.strip()[-160:]))
            return 3
        rc, out = _run_one(mod, st_name, test, src.replace(old, new))
        caught = rc != 0 and "FAILED " in out
        print("%s %s / %s" % ("caught" if caught else "NOT CAUGHT", mod, test))
        if not caught:
            missed.append(test)
    print("RESULT: %d of %d planted faults caught" % (len(MUT) - len(missed), len(MUT)))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
