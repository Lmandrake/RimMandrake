#!/usr/bin/env python3
"""Check that file still checks declared facts and that the pickup CLI leaves no preflight record."""

import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(RIMFLOW, "..", "..", ".."))
CLI = os.path.join(RIMFLOW, "cli.py")
RESULTS = []
MISSING = "RIMMANDRAKE_PLANT_MISSING_PATH_FOR_ENFORCE_RUN"
NOREFS = "RIMMANDRAKE_PLANT_NO_REFS_FOR_ENFORCE_RUN"
DROP = ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RIMFLOW_GITINDEX")
HELPER_UNIT = "rm-detached-acceptance-preflight-enforce"


def check(ok, what):
    RESULTS.append((bool(ok), what))
    print(("ok    " if ok else "FAIL  ") + what)


def lines(path):
    return [json.loads(l) for l in open(path) if l.strip()] if os.path.isfile(path) else []


def prose(refs):
    return "## spec\nA planted ticket.\n\n%s## verify\ntrue\n\n## criteria\n- A1: planted.\n" % (
        ("## refs\n%s\n\n" % refs) if refs else "")


def main():
    tmp = tempfile.mkdtemp(prefix="preflight_enforce_")
    items = os.path.join(tmp, "items")
    os.makedirs(items)
    runs = os.path.join(tmp, "runs.jsonl")
    plant = {MISSING: "file: src/A/missing_on_purpose.py", NOREFS: ""}
    for i, refs in plant.items():
        open(os.path.join(items, i + ".md"), "w").write(prose(refs))
    base = {k: v for k, v in os.environ.items() if not k.startswith("RIMFLOW_") and k not in DROP}
    base.update(RIMFLOW_LEDGER=os.path.join(tmp, "events.jsonl"), RIMFLOW_ITEMS=items, RIMFLOW_SEAT="BENCH",
                RIMFLOW_PROBE="no-reading", RIMFLOW_PREFLIGHT_RUNS=runs, PYTHONDONTWRITEBYTECODE="1")

    def cli(*a, helper=True, **env):
        e = dict(base, **env)
        if helper:
            e["RM_ROLE_UNIT"] = HELPER_UNIT
        why = [] if a[0] == "preflight" else ["--why", "acceptance sandbox"]
        return subprocess.run([sys.executable, CLI] + list(a) + why, cwd=REPO, env=e, capture_output=True, text=True,
                              timeout=300)

    def events(verb, iid):
        out = []
        for f in glob.glob(os.path.join(tmp, "events", "*.jsonl")) + [base["RIMFLOW_LEDGER"]]:
            out += [e for e in lines(f) if e.get("event") == verb and e.get("id") == iid]
        return out

    try:
        for i in plant:
            f = cli("file", i, "--for", "BENCH", "--title", "planted", "--kind", "build", helper=False)
            check(f.returncode == 0, "the fixture ticket files")
            if i == MISSING:
                check("B1" in f.stdout + f.stderr, "filing still reports the missing path")

        for verb, iid in (("claim", MISSING), ("start", NOREFS)):
            result = cli(verb, iid)
            check(result.returncode == 0, "%s accepts the ticket as filed" % verb)
            check("preflight" not in (result.stdout + result.stderr).lower(), "%s emits no preflight output" % verb)
            written = events(verb, iid)
            check(len(written) == 1 and "preflight_run" not in written[0], "%s records no preflight fields" % verb)

        before = lines(runs)
        check(not any(row.get("door") in ("claim", "start") for row in before), "pickup writes no timing rows")
        result = cli("preflight", MISSING, "--trigger", "pickup", "--json")
        check(result.returncode == 0 and not result.stdout and not result.stderr, "legacy pickup preflight is silent")
        check(lines(runs) == before, "legacy pickup preflight records nothing")
        race = "RIMMANDRAKE_PLANT_TWO_CLAIMS_AT_ONCE"
        check(cli("file", race, "--for", "BENCH", "--title", "concurrent claims", helper=False).returncode == 0,
              "the race fixture files")
        start = threading.Barrier(2)

        def race_claim(n):
            start.wait()
            return cli("claim", race, helper=False, RM_ROLE_UNIT=HELPER_UNIT + "-%d" % n)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = [r.returncode for r in pool.map(race_claim, range(2))]
        check(outcomes.count(0) == 1 and len(events("claim", race)) == len(events("start", race)) == 1,
              "two simultaneous claims of one ticket in the same ledger admit exactly one worker")
    except Exception as e:
        check(False, "sandbox doors crashed: %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    n = sum(1 for ok, _ in RESULTS if ok)
    print("PASS %d/%d" % (n, len(RESULTS)))
    return 0 if n == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
