#!/usr/bin/env python3
"""film_swing.py - measure the day-by-day swing of despair and joy for the chronicle film, and draw the strip.

Reads: chronicle/record/full_scan/gemini/*.json (the one reader that rated all 4,226 records), the commit times of
git (origin/main), and chronicle/film/teardowns.json (each teardown, with its source).
Writes: chronicle/film/swing.json and chronicle/film/strip.svg.

    film_swing.py measure      write swing.json
    film_swing.py strip        write strip.svg from swing.json and teardowns.json
    film_swing.py show         print the summary that the storyboard quotes

What a day is: the Pacific date on which a session began (a record's name carries its start time in UTC). A session
that ran over midnight counts on its first day. Only sessions where the reader found the user present are counted for
the needle; an agent alone in a log says nothing about how he felt. A day with no such session has "sessions": 0 and
no needle, which is not a calm day.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import subprocess
import sys
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RATINGS = os.path.join(ROOT, "chronicle/record/full_scan/gemini")
FILM = os.path.join(ROOT, "chronicle/film")
PACIFIC = ZoneInfo("America/Los_Angeles")
FIRST, LAST = dt.date(2026, 8, 5), dt.date(2026, 12, 21)
DESPAIR, JOY, DREAM = "despair_and_frustration", "triumph_and_overcoming", "innovation_and_dreaming"
SPAN_DAYS = 14
STEP = 16  # width of one day on the strip


def start_of(record):
    """'2026-11-25-0056-6f26a88c' -> the Pacific start time of that session."""
    utc = dt.datetime.strptime(record[:15], "%Y-%m-%d-%H%M").replace(tzinfo=dt.timezone.utc)
    return utc.astimezone(PACIFIC)


def read_ratings(folder=RATINGS):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(path) as f:
            d = json.load(f)
        r = d.get("rating")
        if not r or r["presence"]["value"] == "user_away":
            continue
        m = r["moods"]
        rows.append({"record": d["record"], "at": start_of(d["record"]),
                     "d": m[DESPAIR]["level"], "j": m[JOY]["level"], "i": m[DREAM]["level"]})
    return sorted(rows, key=lambda x: x["at"])


def by_day(rows, commits):
    days = collections.defaultdict(list)
    for r in rows:
        days[r["at"].date()].append(r)
    out = []
    for n in range((LAST - FIRST).days + 1):
        day = FIRST + dt.timedelta(days=n)
        s = days.get(day, [])
        row = {"day": day.isoformat(), "sessions": len(s), "commits": commits.get(day)}
        if s:
            row.update(despair=round(sum(x["d"] for x in s) / len(s), 2), joy=round(sum(x["j"] for x in s) / len(s), 2),
                       dream=round(sum(x["i"] for x in s) / len(s), 2), worst=max(x["d"] for x in s),
                       best=max(x["j"] for x in s))
        out.append(row)
    return out


def conversations(rows):
    """What the strip draws: one entry for each conversation with him, in time order."""
    return [{"began": r["at"].strftime("%Y-%m-%d %H:%M"), "despair": r["d"], "joy": r["j"]} for r in rows]


def summary(rows, days):
    rated = [d for d in days if d["sessions"]]
    both = [r for r in rows if r["d"] >= 2 and r["j"] >= 2]
    turns = [r for a, r in zip(rated, rated[1:])
             if (a["joy"] - a["despair"]) * (r["joy"] - r["despair"]) < 0]
    return {"sessions_with_him": len(rows), "days_rated": len(rated), "first_rated_day": rated[0]["day"],
            "last_rated_day": rated[-1]["day"],
            "sessions_clear_frustration": sum(r["d"] >= 2 for r in rows),
            "sessions_real_win": sum(r["j"] >= 2 for r in rows), "sessions_both": len(both),
            "sessions_strong_despair": sum(r["d"] == 3 for r in rows),
            "sessions_celebrated_win": sum(r["j"] == 3 for r in rows),
            "days_both": sum(d["worst"] >= 2 and d["best"] >= 2 for d in rated),
            "day_pairs_that_change_sign": len(turns)}


def commits_by_day():
    p = subprocess.run(["git", "-C", ROOT, "log", "--format=%at", "origin/main"], capture_output=True, text=True, check=True)
    return collections.Counter(dt.datetime.fromtimestamp(int(t), PACIFIC).date() for t in p.stdout.split())


def unrated_runs(days):
    """Each run of 7 days or more with no rated session, as (first index, last index)."""
    runs, begin = [], None
    for n, d in enumerate(days + [{"sessions": 1}]):
        if not d["sessions"]:
            begin = n if begin is None else begin
        elif begin is not None:
            if n - begin >= 7:
                runs.append((begin, n - 1))
            begin = None
    return runs


def strip(data, tears):
    """One picture over 139 days: a stroke for each conversation (joy up, despair down), and a tear at each teardown."""
    left, step, mid, unit, w, h = 60, STEP, 330, 62, 60 + STEP * 139 + 130, 700
    x = {d["day"]: left + step * n + step / 2 for n, d in enumerate(data["days"])}
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Georgia,serif" font-size="13">',
         f'<rect width="{w}" height="{h}" fill="#f3ead7"/>']
    for n in range(10):
        a = left + n * SPAN_DAYS * step
        width = min(SPAN_DAYS * step, left + 139 * step - a)
        s.append(f'<rect x="{a}" y="0" width="{width}" height="{h}" fill="{"#eadfc6" if n % 2 else "#f3ead7"}"/>'
                 f'<text x="{a + 6}" y="{h - 12}" fill="#5b4a33">frame {n + 1:02d}</text>')
    s.append(f'<line x1="{left}" x2="{left + 139 * step}" y1="{mid}" y2="{mid}" stroke="#8a7a5e"/>')
    top = max(d["commits"] or 0 for d in data["days"])
    for d in data["days"]:
        cx = x[d["day"]]
        if d["commits"]:
            bar = 90 * d["commits"] / top
            s.append(f'<rect x="{cx - 4}" y="{h - 34 - bar:.1f}" width="8" height="{bar:.1f}" fill="#b9a988"/>')
    talks = collections.defaultdict(list)
    for c in data["conversations"]:
        talks[c["began"][:10]].append(c)
    for day, those in talks.items():
        slot = (step - 2) / len(those)
        for n, c in enumerate(those):
            cx, wide = x[day] - step / 2 + 1 + slot * (n + .5), min(3, slot * .8)
            s.append(f'<g class="talk" data-x="{cx:.2f}" data-joy="{c["joy"]}" data-despair="{c["despair"]}" stroke-width="{wide:.2f}">'
                     f'<path d="M{cx:.2f} {mid} V{mid - unit * c["joy"]}" stroke="#1f7f8c"/>'
                     f'<path d="M{cx:.2f} {mid} V{mid + unit * c["despair"]}" stroke="#b3261e"/></g>')
    for a, b in unrated_runs(data["days"]):
        s.append(f'<text x="{left + step * (a + b + 1) / 2}" y="{mid - 10}" text-anchor="middle" font-style="italic" '
                 f'fill="#5b4a33">{"not rated: no needle" if b - a > 9 else "not rated"}</text>')
    for n, t in enumerate(tears):
        cx, y, whole = x[t["date"][:10]], 20 + 15 * (n % 8), t["kind"] == "teardown"
        s.append(f'<path d="M{cx} {y + 4} l3 40 l-6 60 l6 70 l-6 80 l5 90 l-4 100 l4 60" fill="none" stroke="#2b2118" '
                 f'stroke-width="{2.6 if whole else 1.2}"{"" if whole else ' stroke-dasharray="7 5"'}/>'
                 f'<text x="{cx + 5}" y="{y}" fill="#2b2118" font-weight="{"bold" if whole else "normal"}">{escape(t["short"])}</text>')
    s.append(f'<text x="8" y="{mid - 150}" fill="#1f7f8c">joy</text><text x="8" y="{mid + 160}" fill="#b3261e">despair</text>'
             f'<text x="8" y="{h - 60}" fill="#5b4a33">commits</text></svg>')
    return "\n".join(s) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("act", choices=["measure", "strip", "show"])
    act = ap.parse_args(argv).act
    swing = os.path.join(FILM, "swing.json")
    if act == "measure":
        rows = read_ratings()
        days = by_day(rows, commits_by_day())
        peaks = [{"record": r["record"], "began": r["at"].strftime("%Y-%m-%d %H:%M"), "despair": r["d"], "joy": r["j"]}
                 for r in rows if 3 in (r["d"], r["j"])]
        with open(swing, "w") as f:
            json.dump({"summary": summary(rows, days), "peaks": peaks, "conversations": conversations(rows), "days": days}, f, indent=1)
            f.write("\n")
    elif act == "strip":
        with open(swing) as f, open(os.path.join(FILM, "teardowns.json")) as g:
            text = strip(json.load(f), json.load(g)["teardowns"])
        with open(os.path.join(FILM, "strip.svg"), "w") as f:
            f.write(text)
    else:
        with open(swing) as f:
            d = json.load(f)
        print(json.dumps(d["summary"], indent=1))
        for p in d["peaks"]:
            print(p["began"], f'despair {p["despair"]} joy {p["joy"]}', p["record"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
