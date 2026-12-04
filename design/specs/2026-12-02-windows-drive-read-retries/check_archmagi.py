#!/usr/bin/env python3
"""Check the paired Archmagi host measurements recorded beside the reader fix."""

import json
import re
import sys
from datetime import datetime
from fractions import Fraction
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def timestamp(value):
    time = datetime.fromisoformat(value)
    require(time.utcoffset() is not None, "timestamps need a time zone")
    return time


def window(record):
    start = timestamp(record["start"])
    end = timestamp(record["end"])
    require(start < end, "a test window must have positive duration")
    return start, end


def count(record, key, minimum=0):
    value = record[key]
    require(type(value) is int and value >= minimum, f"invalid {key}: {value!r}")
    return value


def enomem_rate(record):
    attempts = count(record, "attempts", 1)
    enomem = count(record, "enomem")
    require(enomem <= attempts, "raw ENOMEM exceeds read attempts")
    return Fraction(enomem, attempts)


def effective_msize(mount, target, mode):
    actual_target, source, filesystem, options = mount.split(maxsplit=3)
    require(actual_target == target and source.rstrip("\\") == "D:" and filesystem == "9p",
            f"expected an Archmagi D: 9p mount at {target}")
    require(mode in options.split(","), f"expected {mode} for {target}")
    sizes = re.findall(r"(?:^|,)msize=(\d+)(?=,|$)", options)
    require(len(sizes) == 1 and int(sizes[0]) > 0, f"missing effective msize for {target}")
    return int(sizes[0])


def recurrence(trial, start):
    trigger = trial["recurrence"]
    require(timestamp(trigger["timestamp"]) <= start, "recurrence must precede the trial")
    reports = re.split(r"page allocation failure: order:(\d+),", trigger["report"])
    frame = r"^(?:.*?kernel:)?[ \t]*(?:\?[ \t]+)?p9_fcall_init\+0x[0-9a-f]+/0x[0-9a-f]+\b"
    require(any(order == "4" and re.search(frame, body, re.MULTILINE)
                for order, body in zip(reports[1::2], reports[2::2])),
            "missing order-4 9p recurrence evidence")
    require(trial["workload"].strip(), "missing shared read workload")


def compare(before, after):
    if not before:
        return "inconclusive (zero baseline)"
    return "reduction observed" if after < before else "no reduction observed"


def smaller_msize(trial):
    start, _ = window(trial)
    recurrence(trial, start)
    control = trial["control"]
    probe = trial["probe"]
    control_size = effective_msize(control["findmnt"], "/mnt/d", "rw")
    probe_size = effective_msize(probe["findmnt"], "/mnt/rm9pprobe", "ro")
    require(probe_size == 16384 and control_size > probe_size,
            "the approved 16384-byte probe must have a smaller effective msize")
    p9_count = count(trial, "order4_p9")
    outcome = compare(enomem_rate(control), enomem_rate(probe))
    return f"Smaller msize: raw ENOMEM {outcome}, {p9_count} shared order-4 9p reports"


def timed_compaction(trial):
    before, after = trial["before"], trial["after"]
    before_start, before_end = window(before)
    after_start, after_end = window(after)
    compaction_start, compaction_end = window(trial["compaction"])
    recurrence(trial, before_start)
    require(before_end <= compaction_start < compaction_end <= after_start,
            "compaction must run between the before and after read windows")
    require(before_end - before_start == after_end - after_start,
            "the compaction read windows must have equal duration")
    require(effective_msize(before["findmnt"], "/mnt/d", "rw")
            == effective_msize(after["findmnt"], "/mnt/d", "rw"),
            "the compaction comparison must keep the same effective msize")
    proactiveness = count(before, "compaction_proactiveness")
    require(proactiveness == count(after, "compaction_proactiveness") <= 100,
            "the compaction comparison must keep the same compaction_proactiveness")
    for phase in (before, after):
        require(re.search(r"^Node\s+\d+,\s+zone\s+\w+\s+\d+", phase["buddyinfo"], re.MULTILINE),
                "missing /proc/buddyinfo snapshot")
    raw = compare(enomem_rate(before), enomem_rate(after))
    kernel = compare(count(before, "order4_p9"), count(after, "order4_p9"))
    return f"Timed manual compaction: raw ENOMEM {raw}, order-4 9p reports {kernel}"


def main(path):
    report = path.read_text(encoding="utf-8")
    for trial in ("Smaller msize", "Timed manual compaction"):
        require(re.search(rf"^\| {trial} \| MEASURED\b", report, re.MULTILINE),
                f"{trial} has no measured result in {path.name}")
    blocks = re.findall(r"^```json\s*\n(.*?)^```$", report, re.MULTILINE | re.DOTALL)
    require(len(blocks) == 1, "expected one JSON measurement record")
    evidence = json.loads(blocks[0])
    require(evidence["host"].casefold() == "archmagi", "expected evidence from Archmagi")
    outcomes = smaller_msize(evidence["msize"]), timed_compaction(evidence["compaction"])
    for outcome in outcomes:
        print(outcome)


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name("archmagi.md"))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        sys.exit(f"FAIL: {error}")
