#!/usr/bin/env python3
"""list_tick_slim_accept.py: the outcome checks of RIMMANDRAKE_SLIM_LIST_TICK_TWO_GIG_EVERY_RUN_SWAPS.

    python3 src/RimMandrake/rimflow/acceptance/list_tick_slim_accept.py records
    python3 src/RimMandrake/rimflow/acceptance/list_tick_slim_accept.py children

records: the list tick (list_dispatch.py) reads only the run records that changed since the last tick, and its answer
  is the answer of a read of every record. A folder of RECORDS ended records and LIVE live ones is read by
  `_runs_kept` three times (keep on): the second read opens only the live records, a record that is rewritten is read
  again on the third, and every answer equals `_runs` with no cache. (Measured 2026-11-29: about 12,000 records, 13.3 s
  of a 63 s dry tick on Archmagi.)
children: the memory of the tick's check children is not charged to the tick's own memory group. In a transient user
  service with MemoryMax=MAX and no swap, a batch of CHECKS outcome checks (check_once.run_many, as the tick runs them)
  and one adoption script (list_dispatch.timed_accept, as gather times it) each hold CHILD_MB; the service peaks under LINE_MB and every
  check holds. (Measured 2026-11-27 and 11-28: every list tick reached its 2G group, four check children at a time.)

Exit 0 holds, 1 fails, 2 could not look (no systemd-run, or the service gave no reading)."""
import inspect
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
sys.path.insert(0, RIMFLOW)

RECORDS, LIVE = 400, 3
CHECKS, CHILD_MB, MAX, LINE_MB = 4, 250, "768M", 150.0     # one child charged to the service crosses the line


def _records(tmp):
    os.environ["RM_DISPATCHER_STATE"] = tmp
    import detached_helper as DH
    import list_dispatch as LD
    if "cache" not in inspect.signature(LD._runs).parameters or not hasattr(LD, "_runs_kept"):
        return 1, "FAILS: the list tick reads every run record on every tick (no record cache in list_dispatch._runs)"
    if "_runs_kept(" not in inspect.getsource(LD.gather):
        return 1, "FAILS: gather does not read the run records through _runs_kept, so no tick keeps what it read"
    now = time.time()
    ids = set()
    for n in range(RECORDS):
        item = "ITEM_%d" % (n % 40)
        if n % 2:
            ids.add(item)
        rec = {"unit": "rm-detached-bench-item-%d-%d" % (n, 1795000000 + n), "item": item, "seat": "BENCH",
               "at": now - 86400 - n, "status": ("finished", "refused", "launch_failed", "dead")[n % 4],
               "result": ("success", "killed: signal", "timeout 600s", "exit-code/1")[n % 4]}
        if n % 5 == 0:
            rec["next_act_owner"] = "list_dispatch"
        if n % 7 == 0:
            rec["host"] = "SteveDesktop"
        DH.write_record(rec)
    for n in range(LIVE):    # young launching records: live with no systemd question
        DH.write_record({"unit": "rm-detached-bench-live-%d-%d" % (n, int(now)), "item": "ITEM_%d" % n, "seat": "BENCH",
                         "at": now - 1, "status": "launching", "next_act_owner": "list_dispatch"})
        ids.add("ITEM_%d" % n)
    opened = []
    real = DH.read_record

    def counting(unit, root=None):
        opened.append(unit)
        return real(unit, root)
    DH.read_record = counting

    def ref():
        hosts, old = {}, []
        out, recent = LD._runs(ids, now, 120, hosts, old)
        return out, recent.ok, recent.value, hosts, old

    def kept():
        hosts, old = {}, []
        del opened[:]
        out, recent = LD._runs_kept(ids, now, 120, hosts, old, keep=True)
        return (out, recent.ok, recent.value, hosts, old), len(opened)
    try:
        want = ref()
        got1, n1 = kept()
        got2, n2 = kept()
        if got1 != want or got2 != want:
            return 1, "FAILS: a kept read answers otherwise than a read of every record (%r)" % (
                [k for k in want[0] if (got1[0].get(k), got2[0].get(k)) != (want[0][k],) * 2][:3],)
        if n2 > LIVE:
            return 1, "FAILS: the second tick opened %d of %d records; only the %d live ones changed" % (
                n2, RECORDS + LIVE, LIVE)
        u = "rm-detached-bench-item-1-1795000001"
        rec = real(u)
        rec["result"] = "success"
        rec["status"] = "finished"
        DH.write_record(rec)
        want3 = ref()
        got3, n3 = kept()
        if got3 != want3 or want3 == want:
            return 1, "FAILS: a rewritten record is not read again (%s)" % (got3[0].get(rec["item"]),)
    finally:
        DH.read_record = real
    return 0, ("HOLDS: of %d records the first kept tick opened %d, the second %d (the live ones), the third %d after one "
               "rewrite; each answer equals a read of every record" % (RECORDS + LIVE, n1, n2, n3))


SERVICE = r'''
import json, os, sys
sys.path.insert(0, %(rimflow)r)
import check_once
import list_dispatch as LD
tmp = %(tmp)r
hold = "import time; b = b'x' * (%(mb)d << 20); time.sleep(4)"
checks = ["cmd:python3 -c \"%%s\" %%d" %% (hold, n) for n in range(%(n)d)]
store = os.path.join(tmp, "store")
os.makedirs(store)
res, stats = check_once.run_many(checks, tmp, write=False, store=store)
script = os.path.join(tmp, "adopt.py")
open(script, "w").write(hold + "\n")
adopt = LD.timed_accept("ITEM", script, 1, {}, 120)    # as gather times an adoption script
json.dump({"verdicts": [res.get(c, ("missing", ""))[0] for c in checks], "adopt": repr(adopt)},
          open(os.path.join(tmp, "result.json"), "w"))
'''


def _children(tmp):
    import json
    import shutil
    if not shutil.which("systemd-run"):
        return 2, "COULD NOT LOOK: no systemd-run on this machine"
    prog = os.path.join(tmp, "service.py")
    with open(prog, "w", encoding="utf-8") as f:
        f.write(SERVICE % {"rimflow": RIMFLOW, "tmp": tmp, "mb": CHILD_MB, "n": CHECKS})
    unit = "rm-accept-list-tick-children-%d.service" % os.getpid()
    try:
        r = subprocess.run(["systemd-run", "--user", "--wait", "--collect", "--unit", unit, "-p", "MemoryMax=" + MAX,
                            "-p", "MemorySwapMax=0", "--working-directory", tmp, sys.executable, prog],
                           capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        return 2, "COULD NOT LOOK: the service could not run (%s)" % e
    m = re.search(r"Memory peak:\s*([0-9.]+)([BKMGT])?", r.stdout + r.stderr)
    if not m:
        return 2, "COULD NOT LOOK: systemd-run gave no memory peak (exit %d: %s)" % (
            r.returncode, " ".join((r.stdout + r.stderr).split())[-300:])
    peak = float(m.group(1)) * {"B": 1 / 1048576, "K": 1 / 1024, "M": 1, "G": 1024, "T": 1048576, None: 1 / 1048576}[m.group(2)]
    try:
        with open(os.path.join(tmp, "result.json"), encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        got = None
    if peak >= LINE_MB:
        return 1, "FAILS: the service that ran the checks peaked at %.0f MB (line %.0f MB, limit %s): its check " \
                  "children are charged to it (%s)" % (peak, LINE_MB, MAX, got)
    if got is None:
        return 2, "COULD NOT LOOK: the service peaked at %.0f MB and wrote no result (exit %d: %s)" % (
            peak, r.returncode, " ".join((r.stdout + r.stderr).split())[-300:])
    if any(v != "holds" for v in got["verdicts"]):
        return 1, "FAILS: the checks read %s, not holds (peak %.0f MB)" % (got["verdicts"], peak)
    return 0, "HOLDS: %d checks and one adoption script of %d MB each; the tick's service peaked at %.0f MB (line %.0f)" % (
        CHECKS, CHILD_MB, peak, LINE_MB)


def main(argv):
    if argv[1:] not in (["records"], ["children"]):
        print("usage: list_tick_slim_accept.py records|children")
        return 2
    tmp = tempfile.mkdtemp(prefix="list-tick-slim-")
    try:
        code, line = (_records if argv[1] == "records" else _children)(tmp)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
