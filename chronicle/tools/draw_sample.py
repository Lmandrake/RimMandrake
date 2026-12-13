#!/usr/bin/env python3
"""Draw a sample of conversation records for the chronicle's readers: by script and fixed seed, never by a model's
taste, so no reader screens material out (chronicle step 2; the owner, 2026-12-13: "hopefully using Sonnet first
won't screen out/miss the very material we need to assess").

The pool: every record in conversations/*.md (Archmagi, from 2026-10-02). With --with-laptop, also the Lodestar
conversation records that the Work Laptop search copied (chronicle/record/sources/work_laptop/ledgers/conversations/,
2026-09). The calibration draw leaves those out: they are mostly about other projects and name this one in part
(the search's own caveat), and the one rated in a trial (2026-09-09-1835-9cbd5a64) is about a mail connector.
Each record gets four strata:
  span        the chronicle's two-week span (count_spans.span_of)
  hour band   of its Began time, Pacific: night 0-5, morning 6-11, afternoon 12-17, evening 18-23
  window kind count_spans.window_kind of its first prompt
  length      short, medium or long: the record's bytes against the pool's tertiles

The draw: the sample size is split as evenly as the spans allow (a span with fewer records gives its share away to
the largest spans). Within a span, the records are shuffled with the seed, then picked one at a time, each time the
record that adds the most strata cells not yet in that span's picks (hour band, window kind, length), ties broken
by the shuffled order. So each span's picks spread over hours, kinds and lengths.

  python3 chronicle/tools/draw_sample.py --size 30 --seed 20261213 --out chronicle/record/calibration/draw.json
"""
import argparse
import glob
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import count_spans as cs  # noqa: E402

BANDS = [(0, 5, "night"), (6, 11, "morning"), (12, 17, "afternoon"), (18, 23, "evening")]


def band(hour):
    for lo, hi, name in BANDS:
        if lo <= hour <= hi:
            return name
    raise ValueError(hour)


def pool(repo, with_laptop=False):
    recs = []
    pats = [("archmagi_conversations", os.path.join(repo, "conversations", "*.md"))]
    if with_laptop:
        pats.append(("work_laptop_lodestar",
                     os.path.join(repo, "chronicle/record/sources/work_laptop/ledgers/conversations/*.md")))
    for source, pat in pats:
        for p in sorted(glob.glob(pat)):
            r = cs.parse_conversation(p)
            if not r or not r["began"]:
                continue
            r["path"] = os.path.relpath(p, repo)
            r["source"] = source
            r["span"] = cs.span_of(r["began"])
            r["hour_band"] = band(cs.pacific(r["began"]).hour)
            recs.append(r)
    if not recs:
        raise SystemExit("No eligible conversation records found.")
    sizes = sorted(r["bytes"] for r in recs)
    t1, t2 = sizes[len(sizes) // 3], sizes[2 * len(sizes) // 3]
    for r in recs:
        r["length"] = "short" if r["bytes"] < t1 else ("medium" if r["bytes"] < t2 else "long")
    return recs, (t1, t2)


def allocate(counts, size):
    """counts {span: n records} -> {span: picks}, as even as possible, never more than a span holds."""
    spans = sorted(counts)
    alloc = {s: 0 for s in spans}
    left = size
    while left > 0:
        open_ = [s for s in spans if alloc[s] < counts[s]]
        if not open_:
            break
        # give one to each open span with the fewest picks, largest span first on ties
        open_.sort(key=lambda s: (alloc[s], -counts[s]))
        alloc[open_[0]] += 1
        left -= 1
    return alloc


def draw(recs, size, seed):
    by_span = {}
    for r in recs:
        by_span.setdefault(r["span"], []).append(r)
    alloc = allocate({s: len(v) for s, v in by_span.items()}, size)
    rng = random.Random(seed)
    picks = []
    for s in sorted(by_span):
        cands = sorted(by_span[s], key=lambda r: r["path"])
        rng.shuffle(cands)
        seen = set()
        chosen = []
        for _ in range(alloc[s]):
            best, best_gain = None, -1
            for i, r in enumerate(cands):
                if r in chosen:
                    continue
                cells = {("hour", r["hour_band"]), ("kind", r["kind"]), ("len", r["length"])}
                gain = len(cells - seen)
                if gain > best_gain:
                    best, best_gain = r, gain
            chosen.append(best)
            seen |= {("hour", best["hour_band"]), ("kind", best["kind"]), ("len", best["length"])}
        picks.extend(chosen)
    return picks, alloc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--size", type=int, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--with-laptop", action="store_true")
    a = ap.parse_args(argv)
    recs, (t1, t2) = pool(a.repo, a.with_laptop)
    picks, alloc = draw(recs, a.size, a.seed)
    doc = {"size": a.size, "seed": a.seed, "pool": len(recs),
           "pool_by_span": {str(s): sum(1 for r in recs if r["span"] == s) for s in sorted({r["span"] for r in recs})},
           "allocation": {str(k): v for k, v in sorted(alloc.items())},
           "length_tertiles_bytes": [t1, t2],
           "made_by": "chronicle/tools/draw_sample.py --size %d --seed %d%s" % (
               a.size, a.seed, " --with-laptop" if a.with_laptop else ""),
           "records": [{"id": os.path.basename(r["path"])[:-3], "path": r["path"], "source": r["source"],
                        "span": r["span"], "began": cs.pacific(r["began"]).isoformat(), "hour_band": r["hour_band"],
                        "kind": r["kind"], "length": r["length"], "bytes": r["bytes"], "turns": r["turns"]}
                       for r in picks]}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1)
        fh.write("\n")
    for r in doc["records"]:
        print(r["span"], r["hour_band"], r["kind"], r["length"], r["path"])


if __name__ == "__main__":
    main()
