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


def check_distance_from_owner():
    """--truth owner: each reader's distance from the owner's own ratings, on the records both rated; nearest named."""
    def rating(levels, shares, presence="user_away"):
        return {"moods": {m: {"level": lv} for m, lv in zip(ag.MOODS, levels)},
                "work_kind": dict(zip(ag.KINDS, shares)), "presence": {"value": presence}, "topics": []}
    with tempfile.TemporaryDirectory() as tmp:
        cal = Path(tmp)
        (cal / "record.md").write_text("A calibration record.\n", encoding="utf-8")
        (cal / "draw.json").write_text(json.dumps({"records": [
            {"id": rid, "path": "record.md"} for rid in ("r1", "r2", "r3")]}), encoding="utf-8")
        own = {"r1": rating([1, 2, 0, 1], [0, 0, 20, 80, 0, 0], "user_at_keyboard"),
               "r2": rating([0, 1, 0, 0], [0, 0, 0, 100, 0, 0])}          # r3: the owner could not rate it
        near = dict(own)
        far = {"r1": rating([2, 3, 1, 2], [0, 0, 40, 60, 0, 0]), "r2": own["r2"],
               "r3": rating([3, 3, 3, 3], [100, 0, 0, 0, 0, 0])}       # r3 must not count: no owner rating
        for reader, rs in (("owner", own), ("near", near), ("far", far)):
            (cal / reader).mkdir()
            for rid, r in rs.items():
                (cal / reader / (rid + ".json")).write_text(json.dumps({"rating": r}), encoding="utf-8")
        before = (cal / "draw.json").read_text(encoding="utf-8")
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                ag.main(["--cal", tmp, "--repo", tmp, "--readers", "near", "far", "--truth", "owner"])
        except SystemExit as exc:
            fails.append("--truth owner: refused (%s)" % exc)
            return
        if (cal / "agreement.json").exists():
            fails.append("--truth owner wrote agreement.json; it must leave the readers' comparison alone")
        f = cal / "owner" / "distance.json"
        if not f.exists():
            fails.append("--truth owner wrote no owner/distance.json")
            return
        d = json.loads(f.read_text(encoding="utf-8"))
        pr = d["per_reader"]
        if (pr["near"]["records"], pr["far"]["records"]) != (2, 2):
            fails.append("records compared: %r (want 2 and 2: r3 has no owner rating)" % pr)
        if (pr["near"]["mood_mean_abs"], pr["far"]["mood_mean_abs"]) != (0.0, 0.5):
            fails.append("mood distance %r / %r (want 0.0 / 0.5)" % (pr["near"]["mood_mean_abs"], pr["far"]["mood_mean_abs"]))
        if (pr["near"]["share_points"], pr["far"]["share_points"]) != (0.0, 10.0):
            fails.append("share distance %r / %r (want 0.0 / 10.0)" % (pr["near"]["share_points"], pr["far"]["share_points"]))
        if (pr["near"]["presence_same"], pr["far"]["presence_same"]) != (2, 1):
            fails.append("presence agreement %r / %r (want 2 / 1)" % (pr["near"]["presence_same"], pr["far"]["presence_same"]))
        overall = (pr["near"]["overall"], pr["far"]["overall"])
        if overall != (0.0, round((0.5 / 3 + 10 / 100) / 2, 3)):
            fails.append("overall distance %r does not weight moods and shares equally" % (overall,))
        if d["nearest"] != {"moods": ["near"], "shares": ["near"], "overall": ["near"]}:
            fails.append("nearest %r (want near on all three)" % d["nearest"])
        if "nearest reader: near" not in out.getvalue():
            fails.append("the printout does not name the nearest reader: %r" % out.getvalue()[-300:])
        if (cal / "draw.json").read_text(encoding="utf-8") != before:
            fails.append("--truth owner changed draw.json")
    with tempfile.TemporaryDirectory() as tmp:                          # no owner ratings at all: a refusal, not zeros
        cal = Path(tmp)
        (cal / "draw.json").write_text(json.dumps({"records": [{"id": "r1", "path": "x.md"}]}), encoding="utf-8")
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ag.main(["--cal", tmp, "--repo", tmp, "--readers", "a", "--truth", "owner"])
            fails.append("--truth owner with no owner ratings did not refuse")
        except SystemExit as exc:
            if exc.code in (0, None):
                fails.append("--truth owner with no owner ratings exited 0")


check_partial_calibration(False)
check_partial_calibration(True)
check_distance_from_owner()
print("FAIL\n - " + "\n - ".join(fails) if fails else "PASS selftest_agreement")
sys.exit(1 if fails else 0)
