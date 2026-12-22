#!/usr/bin/env python3
"""Selftest of film_swing.py on small fixed samples. Promises checked:
  - a session's day is Pacific, on both sides of the end of daylight time;
  - a session without the user is left out of the needle;
  - a day with no session reads sessions 0 and carries no mood, never a calm 0;
  - a session with frustration and a win at once is counted as both;
  - the strip draws one stroke for each conversation at its own two levels, in time order, never a day's average
    (an average hides the swing, which lives inside single days);
  - the strip draws every teardown and draws no stroke on an unrated day; a long unrated run says so in words;
    a teardown and a stop are drawn differently.
Run: python3 chronicle/tools/selftest_film_swing.py   (exit 0 = pass)
"""
import datetime as dt
import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_swing as F  # noqa: E402


def rating(record, who, d, j):
    return {"record": record, "rating": {"presence": {"value": who}, "moods": {
        F.DESPAIR: {"level": d}, F.JOY: {"level": j}, F.DREAM: {"level": 0}}}}


assert F.start_of("2026-11-25-0056-6f26a88c").strftime("%Y-%m-%d %H:%M") == "2026-11-24 16:56"
assert F.start_of("2026-10-22-0212-aee88c33").strftime("%Y-%m-%d %H:%M") == "2026-10-21 19:12"

with tempfile.TemporaryDirectory() as tmp:
    for n, r in enumerate([rating("2026-11-07-0200-d", "user_at_keyboard", 1, 0), rating("2026-11-06-1900-b", "user_away", 3, 0),
                           rating("2026-11-06-1800-a", "user_at_keyboard", 3, 2),
                           rating("2026-11-08-1800-c", "user_by_phone", 0, 3)]):
        with open(os.path.join(tmp, f"{n}.json"), "w") as f:
            json.dump(r, f)
    rows = F.read_ratings(tmp)
assert [r["record"][-1] for r in rows] == ["a", "d", "c"], rows
days = F.by_day(rows, {dt.date(2026, 11, 7): 5})
assert len(days) == 139
day = {d["day"]: d for d in days}
assert day["2026-11-07"] == {"day": "2026-11-07", "sessions": 0, "commits": 5}, day["2026-11-07"]
d6 = day["2026-11-06"]
assert (d6["sessions"], d6["despair"], d6["joy"], d6["worst"], d6["best"]) == (2, 2.0, 1.0, 3, 2), d6
s = F.summary(rows, days)
assert (s["sessions_with_him"], s["sessions_clear_frustration"], s["sessions_real_win"],
        s["sessions_both"], s["days_both"], s["day_pairs_that_change_sign"]) == (3, 1, 2, 1, 1, 1), s
talks = F.conversations(rows)
assert talks[0] == {"began": "2026-11-06 10:00", "despair": 3, "joy": 2}, talks[0]
svg = F.strip({"days": days, "conversations": talks},
              [{"date": "2026-11-06 19:04", "kind": "teardown", "short": "one & two"},
               {"date": "2026-11-08 09:00", "kind": "stop", "short": "three"}])
root = ET.fromstring(svg)
ns = {"s": "http://www.w3.org/2000/svg"}
groups = [g for g in root.findall("s:g", ns) if g.attrib.get("class") == "talk"]
strokes = []
for g in groups:
    xs, j, d = g.attrib["data-x"], int(g.attrib["data-joy"]), int(g.attrib["data-despair"])
    paths = [p.attrib["d"] for p in g.findall("s:path", ns)]
    assert paths == [f"M{xs} 330 V{330 - 62 * j}", f"M{xs} 330 V{330 + 62 * d}"], (g.attrib, paths)
    strokes.append((float(xs), j, d))
assert [x[1:] for x in strokes] == [(2, 3), (0, 1), (3, 0)], strokes
assert strokes == sorted(strokes) and strokes[1][0] - strokes[0][0] < F.STEP < strokes[2][0] - strokes[1][0], strokes
assert "one &amp; two" in svg and ">three<" in svg and svg.count("stroke-dasharray") == 1
assert F.unrated_runs(days) == [(0, 92), (96, 138)], F.unrated_runs(days)
assert svg.count("not rated: no needle") == 2
print("PASS selftest_film_swing")
