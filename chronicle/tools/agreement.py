#!/usr/bin/env python3
"""How much the chronicle's readers agree, field by field, on the same records (chronicle step 2.4).

  python3 chronicle/tools/agreement.py --cal chronicle/record/calibration --readers sonnet gpt gemini

Writes <cal>/agreement.json and prints a table. Per field:
  raw agreement      the share of records on which every reader gave the same value (and, for the 0-3 moods, the
                     share where all readers are within one level)
  chance-corrected   Krippendorff's alpha: 1 = perfect agreement, 0 = no better than chance, below 0 = worse.
                     Chosen over Cohen's or Fleiss' kappa because it takes three readers at once, takes the measure
                     that fits each field (ordinal for the 0-3 moods, interval for the work shares, nominal for
                     presence and the main kind of work), and counts chance from the readers' pooled values. That
                     matters here: most records sit at 0 or 1 on most moods, so raw agreement is high by chance alone.
Topics get word overlap (Jaccard of their word sets), which has no chance correction.
It also checks every quote against its record: found at its line (within 2 lines), found elsewhere, or not found.

  python3 chronicle/tools/agreement.py --cal chronicle/record/calibration --readers sonnet gpt gemini --truth owner

With --truth <rater>, it does not compare the readers with each other; it measures each reader's distance from that
rater's own ratings (<cal>/<rater>/<record>.json, the readers' shape), on the records both rated, writes
<cal>/<rater>/distance.json and prints the nearest reader. For --truth owner it first exports the owner's sheet
(owner_sheet.py export), so the files are his latest saved ratings. The distances:
  moods    the mean absolute level difference over the four moods (0 = the same levels, 3 = opposite ends)
  shares   the work put in a different kind: half the sum of the absolute share differences (0 to 100 points)
  presence how many records got the same presence value
  overall  the mean of moods/3 and shares/100, so that both count the same (0 = identical, 1 = opposite)
A reader at the lowest value is the nearest; equal values are a tie and every tied reader is named.
"""
import argparse
import collections
import itertools
import json
import os
import re

MOODS = ["innovation_and_dreaming", "repair_and_implementation", "despair_and_frustration", "triumph_and_overcoming"]
KINDS = ["design_and_inspiration", "coding_and_implementation", "testing_and_debugging", "pipeline", "hardware",
         "other"]
PRESENCE = ["user_at_keyboard", "user_by_phone", "user_away"]
STOP = set("a an the of and or to in on for with by from at is are was be as it this that its into".split())


# --------------------------------------------------------------------------------------- Krippendorff's alpha

def alpha(units, level):
    """units: list of lists of values (one list per record, one value per reader; None = missing).
    level: 'nominal' | 'ordinal' | 'interval'. -> alpha (float) or None when it cannot be computed."""
    units = [[v for v in u if v is not None] for u in units]
    units = [u for u in units if len(u) >= 2]
    if not units:
        return None
    values = sorted({v for u in units for v in u})
    # coincidence matrix
    o = collections.defaultdict(float)
    for u in units:
        m = len(u)
        for i, j in itertools.permutations(range(m), 2):
            o[(u[i], u[j])] += 1.0 / (m - 1)
    n_c = collections.defaultdict(float)
    for (c, k), w in o.items():
        n_c[c] += w
    n = sum(n_c.values())
    if n <= 1:
        return None

    def delta2(c, k):
        if level == "nominal":
            return 0.0 if c == k else 1.0
        if level == "interval":
            return float(c - k) ** 2
        lo, hi = (c, k) if values.index(c) <= values.index(k) else (k, c)
        between = [v for v in values if lo <= v <= hi]
        s = sum(n_c[g] for g in between) - (n_c[lo] + n_c[hi]) / 2.0
        return s * s

    d_o = sum(w * delta2(c, k) for (c, k), w in o.items()) / n
    d_e = sum(n_c[c] * n_c[k] * delta2(c, k) for c in values for k in values) / (n * (n - 1))
    if d_e == 0:
        return 1.0 if d_o == 0 else None
    return 1.0 - d_o / d_e


# ------------------------------------------------------------------------------------------------ reading

def norm(s):
    return " ".join((s or "").split())


def quote_check(rec_lines, quote, line):
    """-> 'at_line' | 'elsewhere' | 'not_found' | 'empty'. Whitespace and markdown emphasis are ignored."""
    q = norm(quote).replace("**", "").strip().strip('"')
    if not q:
        return "empty"

    def has(text):
        return q in norm(text).replace("**", "")
    if isinstance(line, int) and line > 0:
        window = "\n".join(rec_lines[max(0, line - 3):line + 2])
        if has(window):
            return "at_line"
    return "elsewhere" if has("\n".join(rec_lines)) else "not_found"


def words(phrases):
    return {w for p in phrases or [] for w in re.findall(r"[a-z0-9]+", str(p).lower()) if w not in STOP}


def rounded(value, digits):
    return round(value, digits) if value is not None else None


def ratio(total, count, digits):
    return round(total / count, digits) if count else None


def lowest(scores):
    """{reader: value or None} -> the readers at the lowest value (a tie names every one); [] when none measured."""
    have = {k: v for k, v in scores.items() if v is not None}
    if not have:
        return []
    low = min(have.values())
    return sorted(k for k, v in have.items() if v == low)


def distance(cal, ids, readers, truth):
    """Each reader's distance from the truth rater's ratings, on the records both rated. See the module doc."""
    def load(who, rid):
        f = os.path.join(cal, who, rid + ".json")
        return (json.load(open(f, encoding="utf-8")).get("rating") if os.path.exists(f) else None)
    own = {rid: load(truth, rid) for rid in ids}
    own = {rid: r for rid, r in own.items() if r}
    out = {"truth": truth, "truth_rated": len(own), "per_reader": {}, "nearest": {}}
    for rd in readers:
        mood_by = collections.defaultdict(list)
        mood, share, pres = [], [], 0
        for rid, o in own.items():
            r = load(rd, rid)
            if not r:
                continue
            gaps = [abs(r["moods"][m]["level"] - o["moods"][m]["level"]) for m in MOODS]
            for m, g in zip(MOODS, gaps):
                mood_by[m].append(g)
            mood.append(sum(gaps) / len(gaps))
            share.append(sum(abs(int(r["work_kind"].get(k, 0) or 0) - int(o["work_kind"].get(k, 0) or 0))
                             for k in KINDS) / 2.0)
            pres += (r.get("presence") or {}).get("value") == (o.get("presence") or {}).get("value")
        md, sh = ratio(sum(mood), len(mood), 2), ratio(sum(share), len(share), 1)
        out["per_reader"][rd] = {
            "records": len(mood), "mood_mean_abs": md, "share_points": sh, "presence_same": pres,
            "mood_by": {m: ratio(sum(v), len(v), 2) for m, v in mood_by.items()},
            "overall": round((md / 3.0 + sh / 100.0) / 2.0, 3) if mood else None}
    for key, field in (("moods", "mood_mean_abs"), ("shares", "share_points"), ("overall", "overall")):
        out["nearest"][key] = lowest({rd: v[field] for rd, v in out["per_reader"].items()})
    return out


def main_truth(a, ids):
    if a.truth == "owner":
        import owner_sheet
        dec = os.path.join(a.cal, "owner", owner_sheet.SHEET + ".decisions.json")
        if os.path.exists(dec):
            print(owner_sheet.export(dec, os.path.join(a.cal, "owner")))
    d = distance(a.cal, ids, a.readers, a.truth)
    if not d["truth_rated"]:
        raise SystemExit("REFUSED: %s has rated none of the %d records (no %s/<record>.json with a rating); "
                         "there is nothing to measure the readers against" % (a.truth, len(ids),
                                                                              os.path.join(a.cal, a.truth)))
    d["made_by"] = "chronicle/tools/agreement.py --readers %s --truth %s" % (" ".join(a.readers), a.truth)
    with open(os.path.join(a.cal, a.truth, "distance.json"), "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1)
        fh.write("\n")
    print("distance from %s's own ratings (%d records rated by %s; lower is nearer)" % (a.truth, d["truth_rated"],
                                                                                      a.truth))
    print("%-10s %8s %12s %14s %10s %9s" % ("reader", "records", "moods 0-3", "shares points", "presence", "overall"))
    for rd, v in d["per_reader"].items():
        print("%-10s %8d %12s %14s %10s %9s" % (rd, v["records"], v["mood_mean_abs"], v["share_points"],
                                              "%d/%d" % (v["presence_same"], v["records"]), v["overall"]))
    for key in ("moods", "shares"):
        print("nearest on %s: %s" % (key, " = ".join(d["nearest"][key]) or "UNMEASURED (no reader rated these records)"))
    best = d["nearest"]["overall"]
    print("nearest reader: %s%s" % (" = ".join(best) or "UNMEASURED", " (a tie)" if len(best) > 1 else ""))
    if d["truth_rated"] < 10:
        print("note: only %d records rated; one record more or less can change the order" % d["truth_rated"])
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cal", required=True)
    ap.add_argument("--readers", nargs="+", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--truth", help="measure each reader against this rater (e.g. owner) instead of each other")
    a = ap.parse_args(argv)
    draw = json.load(open(os.path.join(a.cal, "draw.json")))
    if a.truth:
        return main_truth(a, [r["id"] for r in draw["records"]])
    ids = [r["id"] for r in draw["records"]]
    paths = {r["id"]: r["path"] for r in draw["records"]}
    R = {}
    for rd in a.readers:
        for rid in ids:
            f = os.path.join(a.cal, rd, rid + ".json")
            d = json.load(open(f)) if os.path.exists(f) else {}
            R[(rd, rid)] = d.get("rating")

    out = {"readers": a.readers, "records": len(ids), "fields": {}, "per_reader": {}, "per_record": {}}
    # validity per reader
    for rd in a.readers:
        rs = [R[(rd, i)] for i in ids]
        ok = [r for r in rs if r]
        sums = [sum(int(r.get("work_kind", {}).get(k, 0) or 0) for k in KINDS) for r in ok]
        qc = collections.Counter()
        for rid in ids:
            r = R[(rd, rid)]
            if not r:
                continue
            lines = open(os.path.join(a.repo, paths[rid]), encoding="utf-8", errors="replace").read().split("\n")
            for m in MOODS:
                mm = r["moods"].get(m) or {}
                if (mm.get("level") or 0) >= 1:
                    qc["mood_" + quote_check(lines, mm.get("quote"), mm.get("line"))] += 1
            for q in r.get("quotes") or []:
                qc["quote_" + quote_check(lines, q.get("text"), q.get("line"))] += 1
        levels = {m: [r["moods"][m]["level"] for r in ok if m in r["moods"]] for m in MOODS}
        out["per_reader"][rd] = {
            "rated": len(ok), "shares_sum_to_100": sum(1 for s in sums if s == 100),
            "mean_level": {m: round(sum(v) / len(v), 2) for m, v in levels.items() if v},
            "level_counts": {m: dict(sorted(collections.Counter(v).items())) for m, v in levels.items()},
            "mean_share": {k: ratio(sum(int(r["work_kind"].get(k, 0) or 0) for r in ok), len(ok), 1) for k in KINDS},
            "presence": dict(collections.Counter((r.get("presence") or {}).get("value") for r in ok)),
            "quote_check": dict(sorted(qc.items())),
            "topics_per_record": ratio(sum(len(r.get("topics") or []) for r in ok), len(ok), 1)}

    def col(get):
        return [[(get(R[(rd, i)]) if R[(rd, i)] else None) for rd in a.readers] for i in ids]

    for m in MOODS:
        units = col(lambda r, m=m: r["moods"][m]["level"])
        full = [u for u in units if None not in u]
        out["fields"][m] = {
            "all_equal": ratio(sum(1 for u in full if len(set(u)) == 1), len(full), 2),
            "all_within_one": ratio(sum(1 for u in full if max(u) - min(u) <= 1), len(full), 2),
            "alpha_ordinal": rounded(alpha(units, "ordinal"), 2),
            "pairwise_equal": {"%s-%s" % p: ratio(sum(1 for u in full if u[a.readers.index(p[0])] ==
                                                       u[a.readers.index(p[1])]), len(full), 2)
                               for p in itertools.combinations(a.readers, 2)}}
    for k in KINDS:
        units = col(lambda r, k=k: int(r["work_kind"].get(k, 0) or 0))
        full = [u for u in units if None not in u]
        out["fields"]["share_" + k] = {
            "mean_abs_spread": ratio(sum(max(u) - min(u) for u in full), len(full), 1),
            "alpha_interval": rounded(alpha(units, "interval"), 2)}
    main_kind = col(lambda r: max(KINDS, key=lambda k: int(r["work_kind"].get(k, 0) or 0)))
    full = [u for u in main_kind if None not in u]
    out["fields"]["main_kind_of_work"] = {"all_equal": ratio(sum(1 for u in full if len(set(u)) == 1), len(full), 2),
                                          "alpha_nominal": rounded(alpha(main_kind, "nominal"), 2)}
    pres = col(lambda r: (r.get("presence") or {}).get("value"))
    full = [u for u in pres if None not in u]
    out["fields"]["presence"] = {"all_equal": ratio(sum(1 for u in full if len(set(u)) == 1), len(full), 2),
                                 "alpha_nominal": rounded(alpha(pres, "nominal"), 2)}
    jac = []
    for i in ids:
        ws = [words(r.get("topics")) for rd in a.readers if (r := R[(rd, i)])]
        for x, y in itertools.combinations(ws, 2):
            if x or y:
                jac.append(len(x & y) / len(x | y))
    out["fields"]["topics_word_overlap"] = {"mean_jaccard": ratio(sum(jac), len(jac), 2),
                                            "chance_corrected": "none (free text)"}

    # where the readers differ most, per record
    for i in ids:
        rs = [R[(rd, i)] for rd in a.readers]
        if None in rs:
            continue
        mood_spread = {m: max(r["moods"][m]["level"] for r in rs) - min(r["moods"][m]["level"] for r in rs)
                       for m in MOODS}
        share_spread = sum(max(int(r["work_kind"].get(k, 0) or 0) for r in rs) -
                           min(int(r["work_kind"].get(k, 0) or 0) for r in rs) for k in KINDS) / 2.0
        pv = [(r.get("presence") or {}).get("value") for r in rs]
        out["per_record"][i] = {"mood_spread": mood_spread, "mood_spread_total": sum(mood_spread.values()),
                                "share_spread_points": share_spread, "presence": dict(zip(a.readers, pv)),
                                "presence_split": len(set(pv)) > 1,
                                "levels": {m: dict(zip(a.readers, [r["moods"][m]["level"] for r in rs]))
                                           for m in MOODS}}
    worst = sorted(out["per_record"].items(),
                   key=lambda kv: (-kv[1]["mood_spread_total"], -kv[1]["share_spread_points"]))
    out["most_disagreed"] = [k for k, _ in worst[:10]]
    out["made_by"] = "chronicle/tools/agreement.py --readers %s" % " ".join(a.readers)
    with open(os.path.join(a.cal, "agreement.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")

    print("%-28s %10s %10s %10s" % ("field", "all equal", "within 1", "alpha"))
    for f, v in out["fields"].items():
        al = v.get("alpha_ordinal", v.get("alpha_interval", v.get("alpha_nominal", "-")))
        print("%-28s %10s %10s %10s" % (f, v.get("all_equal", v.get("mean_abs_spread", v.get("mean_jaccard"))),
                                       v.get("all_within_one", "-"), al))
    for rd, v in out["per_reader"].items():
        print(rd, json.dumps(v)[:900])
    print("most disagreed:", out["most_disagreed"])


if __name__ == "__main__":
    main()
