#!/usr/bin/env python3
"""Each promise on the three lint-reads boundary pages goes red on a planted fault.

Pages: design/specs/2026-11-19-{seat-restart,designer-stage,maturation}-reads/boundary.md (written by
RIMMANDRAKE_LAUNCH_LINT_READS_AFTER_HE_RULES_PAGE_STRICTNESS). For each promise, its module is loaded with one planted
fault and that promise's test (selftest_<module>_reads.py --only t_<name>) must FAIL.

    python3 src/RimMandrake/rimflow/acceptance/lint_reads_promise_breaks_accept.py    exit 0 when every fault is caught
"""
import contextlib
import importlib.util
import io
import os
import sys

# a test process: never the live control store, nor SteveDesktop's pushed snapshot (which hid a missing RM_CONTROL_DB)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
R =os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REPO = os.path.abspath(os.path.join(R, "..", "..", ".."))
for _p in (R, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import boundary_check as B  # noqa: E402

PAGES = {
    "seat_restart": os.path.join(REPO, "design", "specs", "2026-11-19-seat-restart-reads", "boundary.md"),
    "designer_stage": os.path.join(REPO, "design", "specs", "2026-11-19-designer-stage-reads", "boundary.md"),
    "maturation": os.path.join(REPO, "design", "specs", "2026-11-19-maturation-reads", "boundary.md"),
}
MUT = [
 ("seat_restart", "t_unreadable_transcript_is_no_reading",
  "# fail closed: an unreadable or torn tail is no reading at all\n        return None", "# m\n        return {}"),
 ("seat_restart", "t_blind_bridge_reading_holds", 'return "bridge unreadable (%s)" % br.get("why")', "return None"),
 ("seat_restart", "t_unreadable_shard_is_no_reading", "    except OSError:\n        return None\n    # a line that cannot",
  "    except OSError:\n        return []\n    # a line that cannot"),
 ("seat_restart", "t_unreadable_schedule_is_not_empty",
  "    except (OSError, ValueError) as e:\n        raise ScheduleUnreadable(str(e)) from e",
  "    except (OSError, ValueError) as e:\n        return {}"),
 ("designer_stage", "t_absent_is_default_unparseable_refuses",
  'raise Refused("%s does not parse: %s" % (os.path.basename(p), e))', "return default"),
 ("designer_stage", "t_unread_owner_shard_is_none", "    if lines is None:\n        return None\n    tsns, delegated",
  "    if lines is None:\n        return []\n    tsns, delegated"),
 ("designer_stage", "t_unread_ledger_is_said_in_the_packet", 'notes.append("ledger UNMEASURED: done items not read")', "pass"),
 ("maturation", "t_absent_only_when_measured", "    except OSError:\n        return False\n    return False",
  "    except OSError:\n        return True\n    return False"),
 ("maturation", "t_mod_json_read_names_its_failure", 'return None, "unreadable JSON"', 'return None, "no file"'),
 ("maturation", "t_unread_ledger_endings_is_none",
  "# a shard that cannot be read: no partial count\n        return None", "# m\n        return {}"),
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
    expected = set()
    for mod, page in PAGES.items():
        for promise in B.promises(page):
            key = mod, B.test_name(promise)
            if key in expected:
                print("UNREADABLE %s / %s: multiple page promises use this test" % key)
                return 3
            expected.add(key)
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
