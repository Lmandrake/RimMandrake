#!/usr/bin/env python3
"""selftest_lane_two_text.py: long lane-1 rows never end a blind look at the prompt size guard.

    python3 src/RimMandrake/rimflow/selftest_lane_two_text.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_beside as JB  # noqa: E402

FAILS = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def main():
    small = [{"id": "L1_a", "bars": ["b1"], "kind": "kernel", "verdict": "PASS", "cases": 3, "detail": "short"}]
    big = [{"id": "L1_%d" % i, "bars": ["b%d" % i], "kind": "kernel", "verdict": "PASS", "cases": 9,
            "detail": "probe and output " * 2000} for i in range(12)]
    with tempfile.TemporaryDirectory() as room:
        text = JB.lane_two_text(small, room, 50_000)
        check(json.dumps(small) in text and not os.path.exists(os.path.join(room, JB.LANE1_ROOM_FILE)),
              "rows that fit go into the prompt whole, and no file is written")
        check(text.startswith(JB.LANE2_PREFIX) and text.endswith(JB.LANE2_SUFFIX), "the calibrated prefix and suffix stand")
        left = 50_000
        text = JB.lane_two_text(big, room, left)
        check(len(json.dumps(big)) > JB.PACKET_MAX_CHARS, "the fixture's rows are over the size guard by themselves")
        check(len(text) <= left, "long rows: the lane-2 text fits the room left (%d of %d)" % (len(text), left))
        path = os.path.join(room, JB.LANE1_ROOM_FILE)
        check(os.path.isfile(path) and json.load(open(path, encoding="utf-8")) == big, "the whole rows are in the room file")
        check(JB.LANE1_ROOM_FILE in text and all(('"L1_%d"' % i) in text for i in range(12)),
              "the prompt names the file and keeps each row's id")
        check("probe and output probe" not in text, "the long detail is not in the prompt")
        check(text.startswith(JB.LANE2_PREFIX) and text.endswith(JB.LANE2_SUFFIX), "the calibrated prefix and suffix stand for long rows")
    text = JB.lane_two_text(big, None, 50_000)
    check(json.dumps(big) in text, "with no room the rows stay whole (the size guard then decides, as before)")
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
