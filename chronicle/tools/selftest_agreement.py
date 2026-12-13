#!/usr/bin/env python3
"""Selftest of agreement.alpha against the worked example of Krippendorff, "Computing Krippendorff's Alpha-
Reliability" (2011): four coders, twelve units, published alpha nominal 0.743, ordinal 0.815, interval 0.849.
Also: perfect agreement gives 1, and the quote check tells a quote at its line from one elsewhere and one not found.
Run: python3 chronicle/tools/selftest_agreement.py   (exit 0 = pass)"""
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agreement as ag  # noqa: E402

N = None
A = [1, 2, 3, 3, 2, 1, 4, 1, 2, N, N, N]
B = [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, N, 3]
C = [N, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, N]
D = [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, N]
units = [list(u) for u in zip(A, B, C, D)]
fails = []
for level, want in (("nominal", 0.743), ("ordinal", 0.815), ("interval", 0.849)):
    got = ag.alpha(units, level)
    if got is None or abs(got - want) > 0.0015:
        fails.append("%s alpha %r, published %s" % (level, got, want))
if ag.alpha([[1, 1, 1], [2, 2, 2], [0, 0, 0]], "ordinal") != 1.0:
    fails.append("perfect agreement is not 1")
lines = ["one", "two", "the quote is here", "four", "five", "six", "seven"]
if ag.quote_check(lines, "quote is here", 3) != "at_line":
    fails.append("quote at its line")
if ag.quote_check(lines, "quote is here", 7) != "elsewhere":
    fails.append("quote elsewhere")
if ag.quote_check(lines, "not in it", 3) != "not_found":
    fails.append("quote not found")
prefix = "a" * 120
if ag.quote_check([prefix + " original"], prefix + " invented", 1) != "not_found":
    fails.append("quote with a matching prefix and an absent suffix")
if ag.quote_check([prefix + " original"], prefix + " original", 1) != "at_line":
    fails.append("full long quote at its line")


def check_partial_calibration(third_reader_rated):
    with tempfile.TemporaryDirectory() as tmp:
        cal = Path(tmp)
        (cal / "record.md").write_text("A calibration record.\n", encoding="utf-8")
        (cal / "draw.json").write_text(json.dumps({"records": [
            {"id": rid, "path": "record.md"} for rid in ("first", "second")
        ]}), encoding="utf-8")
        readers = ["sonnet", "gpt", "gemini"]
        for reader, rid in zip(readers, ("first", "first", "second")):
            if reader == "gemini" and not third_reader_rated:
                continue
            (cal / reader).mkdir()
            rating = {"moods": {m: {"level": 0} for m in ag.MOODS},
                      "work_kind": {"pipeline": 100},
                      "presence": {"value": "user_away"}, "topics": ["calibration"]}
            (cal / reader / (rid + ".json")).write_text(json.dumps({"rating": rating}), encoding="utf-8")

        label = "staggered ratings" if third_reader_rated else "reader with no ratings"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                ag.main(["--cal", tmp, "--repo", tmp, "--readers", *readers])
        except (ZeroDivisionError, TypeError) as exc:
            fails.append(f"{label}: agreement report crashed: {exc}")
            return
        report = json.loads((cal / "agreement.json").read_text(encoding="utf-8"))
        third = report["per_reader"]["gemini"]
        if not third_reader_rated and (third["rated"], third["shares_sum_to_100"],
                                       third["mean_share"]["pipeline"], third["topics_per_record"]) != (0, 0, None, None):
            fails.append(f"{label}: expected zero counts and unavailable averages")
        mood = report["fields"][ag.MOODS[0]]
        if (mood["all_equal"], mood["all_within_one"], mood["alpha_ordinal"]) != (None, None, 1.0):
            fails.append(f"{label}: expected unavailable raw agreement and perfect paired alpha")
        if report["fields"]["topics_word_overlap"]["mean_jaccard"] != 1.0:
            fails.append(f"{label}: missing ratings should not count as topic disagreement")


check_partial_calibration(False)
check_partial_calibration(True)
print("FAIL\n - " + "\n - ".join(fails) if fails else "PASS selftest_agreement")
sys.exit(1 if fails else 0)
