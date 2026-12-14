#!/usr/bin/env python3
"""The owner rates ten of the 30 calibration records himself, blind, so the readers can be measured against him.

The owner's ruling (card, 2026-12-13), asked which reader does the full scan: "You rate ten first". Agreement between
the readers is not accuracy; his own ratings show which reader reads him best.

  python3 chronicle/tools/owner_sheet.py pick      choose the ten by a fixed rule and seed -> owner/pick.json
  python3 chronicle/tools/owner_sheet.py build     the sheet he works in -> owner/rate_ten.html (+ an empty decisions
                                                   file, written only when none exists: his ratings are never replaced)
  python3 chronicle/tools/owner_sheet.py export    his saved ratings -> owner/<record>.json in the readers' shape
  python3 chronicle/tools/agreement.py --cal chronicle/record/calibration --readers sonnet gpt gemini --truth owner
                                                   (exports, then prints each reader's distance from him)

THE PICK. No model chooses. Records the owner has already seen rated are left out: the eight that
PICK_A_READER.md sets side by side with every reader's levels (he would not rate those blind). From the rest, with
random.Random(SEED): every two-week span gives one record on which the three readers differ (a record they agree on
cannot tell them apart), then four spans drawn at random give one more record each, drawn from all that span's
remaining records. At most two records from the draw's long third (the owner's time: one long record can take
longer than the other nine together). No record under 2 KB (a "/clear" or one command and little else). The pick
FAILS rather than ship fewer than five records where the readers differ.

BLIND. The page carries no reader's rating, quote or name: the ten records, the form's own words and nothing from
the readers' files. `selftest_owner_sheet.py` checks the built page for it.
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CAL = os.path.join(REPO, "chronicle", "record", "calibration")
OWNER = os.path.join(CAL, "owner")
FORM = os.path.join(REPO, "chronicle", "record", "FORM.md")
TEMPLATE = os.path.expanduser("~/.claude/skills/review-sheets/assets/sheet_template.html")
NONART = os.path.join(REPO, "src", "RimMandrake", "Utils", "art", "nonart_sheet.py")
SHEET = "rate_ten"
EXPORT_SOURCE = "chronicle/record/calibration/owner/%s.decisions.json" % SHEET
SEED = 20261213
SIZE = 10
MIN_DIFFER = 5
MAX_LONG = 2
MIN_BYTES = 2000     # a record under 2 KB holds a line or two ("/clear", one wake command): little to rate
READERS = ("sonnet", "gpt", "gemini")
MOODS = ["innovation_and_dreaming", "repair_and_implementation", "despair_and_frustration", "triumph_and_overcoming"]
KINDS = ["design_and_inspiration", "coding_and_implementation", "testing_and_debugging", "pipeline", "hardware",
         "other"]
PRESENCE = ["user_at_keyboard", "user_by_phone", "user_away"]
NOTICE = "<task-notification>"   # a ## Lukas turn that starts so was written by the harness, not typed


# ------------------------------------------------------------------------------------------------------- the pick

def shown_with_ratings(cal=CAL):
    """Record ids that PICK_A_READER.md shows beside the readers' levels: the owner has seen those rated."""
    text = open(os.path.join(cal, "PICK_A_READER.md"), encoding="utf-8").read()
    return set(re.findall(r"conversations[\\/](\d{4}-\d\d-\d\d-\d{4}-[0-9a-f]{8})\.md", text))


def readers_differ(cal, rid, readers=READERS):
    """True when the readers gave different levels on any mood, different presence, or a different largest share."""
    rs = []
    for rd in readers:
        f = os.path.join(cal, rd, rid + ".json")
        r = json.load(open(f, encoding="utf-8")).get("rating") if os.path.exists(f) else None
        if r:
            rs.append(r)
    if len(rs) < 2:
        return False
    keys = [(tuple(r["moods"][m]["level"] for m in MOODS), (r.get("presence") or {}).get("value"),
             max(KINDS, key=lambda k: int(r["work_kind"].get(k, 0) or 0))) for r in rs]
    return len(set(keys)) > 1


def pick(cal=CAL, seed=SEED, size=SIZE):
    draw = json.load(open(os.path.join(cal, "draw.json"), encoding="utf-8"))
    seen = shown_with_ratings(cal)
    rng = random.Random(seed)
    by_span = {}
    for r in sorted(draw["records"], key=lambda r: r["id"]):
        if r["id"] not in seen and r["bytes"] >= MIN_BYTES:
            by_span.setdefault(r["span"], []).append(dict(r, differ=readers_differ(cal, r["id"])))
    for recs in by_span.values():
        rng.shuffle(recs)
    chosen = []

    def take(span, want_differ):
        long_now = sum(1 for c in chosen if c["length"] == "long")
        for r in by_span[span]:
            if r in chosen or (want_differ and not r["differ"]) or (r["length"] == "long" and long_now >= MAX_LONG):
                continue
            chosen.append(r)
            return True
        return False

    spans = sorted(by_span)
    for s in spans:
        take(s, True) or take(s, False)
    extra = [s for s in spans]
    rng.shuffle(extra)
    for s in extra:
        if len(chosen) >= size:
            break
        take(s, False)
    differ = sum(1 for c in chosen if c["differ"])
    if len(chosen) < size or differ < MIN_DIFFER:
        raise SystemExit("PICK FAILED: %d records, %d where the readers differ (want %d and at least %d)"
                         % (len(chosen), differ, size, MIN_DIFFER))
    chosen.sort(key=lambda r: r["began"])
    return {"seed": seed, "size": size, "left_out_seen_rated": sorted(seen),
            "rule": "one record per two-week span where the readers differ, then one more from four random spans; "
                    "at most %d long (the draw's long third); none under %d bytes; records shown rated on PICK_A_READER.md left out"
                    % (MAX_LONG, MIN_BYTES),
            "readers_differ_on": differ,
            "records": [{k: c[k] for k in ("id", "path", "span", "began", "kind", "length", "bytes", "differ")}
                        for c in chosen],
            "made_by": "chronicle/tools/owner_sheet.py pick --seed %d" % seed}


# ---------------------------------------------------------------------------------------------------- the form

def form_parts(path=FORM):
    """The form's own words for the four moods, the work kinds and presence, parsed from between FORM BEGIN/END."""
    text = open(path, encoding="utf-8").read()
    body = text.split("<!-- FORM BEGIN -->", 1)[1].split("<!-- FORM END -->", 1)[0]
    moods_sec = body.split("## The four moods", 1)[1].split("## The kind of work", 1)[0]
    kinds_sec = body.split("## The kind of work", 1)[1].split("## Topics", 1)[0]
    pres_sec = body.split("## Presence", 1)[1].split("## Quotes", 1)[0]
    moods = []
    for m in re.finditer(r"\*\*([^*]+)\*\*: (.+?)\n((?:- [0-3]: .+\n?)+)", moods_sec):
        levels = re.findall(r"- ([0-3]): (.+)", m.group(3))
        moods.append({"label": m.group(1), "about": m.group(2).strip(), "levels": [t.strip() for _, t in levels]})
    intro = moods_sec.split("**", 1)[0]
    blunt = " ".join(p.strip() for p in intro.split("\n\n") if "blunt" in p).replace("\n", " ")
    kinds = [{"key": k, "about": " ".join(t.split())}
             for k, t in re.findall(r"- `(\w+)`: (.+?)(?=\n- `|\Z)", kinds_sec.strip() + "\n", re.S)]
    pres = [{"key": k, "about": " ".join(t.split())}
            for k, t in re.findall(r"- `(\w+)`: (.+?)(?=\n- `|\Z)", pres_sec.split(":\n", 1)[1].strip() + "\n", re.S)]
    if ([len(m["levels"]) for m in moods] != [4] * 4 or [k["key"] for k in kinds] != KINDS
            or [p["key"] for p in pres] != PRESENCE or not blunt):
        raise SystemExit("FORM PARSE FAILED: %s no longer reads as version 1 (moods %r, kinds %r, presence %r)"
                         % (path, [len(m["levels"]) for m in moods], [k["key"] for k in kinds],
                            [p["key"] for p in pres]))
    for key, m in zip(MOODS, moods):
        m["key"] = key
    return {"version": 1, "moods": moods, "kinds": kinds, "presence": pres, "blunt": blunt}


# ---------------------------------------------------------------------------------------------------- the sheet

def _when(began):
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)", began)
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return "%s %d, %s:%s" % (months[int(m.group(2)) - 1], int(m.group(3)), m.group(4), m.group(5))


def _span_label(n):
    for d in os.listdir(os.path.join(REPO, "chronicle", "record", "spans")):
        m = re.match(r"(\d\d)_(\d{4}-\d\d-\d\d)_(\d{4}-\d\d-\d\d)$", d)
        if m and int(m.group(1)) == n:
            return "two weeks %s to %s" % (m.group(2), m.group(3))
    return "span %d" % n


def items(pk):
    out = []
    for i, r in enumerate(pk["records"], 1):
        text = open(os.path.join(REPO, r["path"]), encoding="utf-8", errors="replace").read()
        lines = text.split("\n")
        words = len(text.split())
        mine, notices = 0, 0
        for turn in re.split(r"^## ", text, flags=re.M)[1:]:
            if turn.startswith("Lukas"):
                body = turn[len("Lukas"):].strip()
                if body.startswith(NOTICE):
                    notices += 1
                else:
                    mine += len(body.split())
        acts = sum(1 for ln in lines if ln.startswith("- `"))
        full_min = max(1, round(words / 250))
        skim_min = min(full_min, 2 + round(mine / 250))
        out.append({
            "id": r["id"], "label": "%d of %d · %s" % (i, len(pk["records"]), _when(r["began"])),
            "group": _span_label(r["span"]),
            "effect": "%s lines, %s words, %d actions; about %d min to read whole, about %d min to skim "
                      "(%s words in its ## Lukas turns%s)"
                      % (format(len(lines), ","), format(words, ","), acts, full_min, skim_min, format(mine, ","),
                         ", %d task notifications folded" % notices if notices else ""),
            "long": r["length"] == "long", "lines": len(lines), "mine_words": mine, "skim_min": skim_min, "text": text, "prefill": None,
            "meta": {"record": r["path"]}})
    return out


def brief_html(pk, its, form):
    skim = sum(it["skim_min"] for it in its)
    longs = [it for it in its if it["long"]]
    return (
        "<p><b>What you decide:</b> how each of these ten records reads to <i>you</i>, on the chronicle's rating form "
        "(version 1, <code>chronicle/record/FORM.md</code>). Three model readers rated the same records; your ratings "
        "are the measure. The reader whose ratings sit nearest yours does the full scan of the 4,226 records. You "
        "decided on 2026-12-13: \"You rate ten first\".</p>"
        "<p><b>Blind:</b> this page shows no reader's rating, quote or name. Nothing is pre-filled, on purpose: a "
        "visible guess would anchor your answer.</p>"
        "<p><b>Each record:</b> the record is on the left, its form on the right. Runs of the agent's actions are "
        "folded to one line (click to open), and so are the task notifications a program wrote into the "
        "<code>## Lukas</code> turns. To skim, press <b>## Lukas turns only</b>: it shows just what was sent to the "
        "agent (your typing, or a brief that a program wrote), then glance at the agent's last reply. A row reads <b>rated</b> once all four "
        "moods, shares that sum to 100, and who was present are set; it saves as you click. The form's quote, topic "
        "and project-state fields are left out: they are free text, and the comparison does not use them.</p>"
        "<p><b>From the form:</b> %s</p>"
        "<p><b>Time:</b> skimming all ten takes about %d minutes (each record shows its own estimate: two minutes "
        "plus its <code>## Lukas</code> words at 250 a minute, never more than reading it whole). %s"
        "Stop and come back whenever you like; what you set is saved. A record you cannot rate: press <b>can't "
        "rate</b>; it is left out of the comparison. A note is optional.</p>"
        "<p><b>What your answers change:</b> once you have rated, a script measures how far each reader's ratings "
        "sit from yours and names the nearest; the Conductor brings you that result before the full scan starts. "
        "The readers stay unnamed here so that nothing on this page leans your answer.</p>"
        % (form["blunt"], skim,
           ("%d record%s long (marked LONG, the longest third of the 30): skim %s. "
            % (len(longs), " is" if len(longs) == 1 else "s are", "it" if len(longs) == 1 else "them")) if longs else ""))


def build(pk, out_dir=OWNER, template=TEMPLATE, declare=True):
    form = form_parts()
    its = items(pk)
    cfg = {
        "sheetId": SHEET,
        "title": "Rate ten chronicle records yourself",
        "subtitle": "blind · the form's own words · saves as you click",
        "briefHtml": brief_html(pk, its, form),
        "criterion": "Order: by date. The order means nothing; the ten were drawn by a fixed rule (owner_sheet.py).",
        "collect": "independent",
        "invented": [
            "The ten were drawn by a rule written for this sheet: one record per two-week span where the readers "
            "differ, four more at random, at most two from the longest third, none under 2 KB, and the eight records "
            "PICK_A_READER.md shows with the readers' levels left out (you have seen those rated).",
            "Distance from you: moods as the mean level gap (0 to 3), shares as the work put in a different kind "
            "(0 to 100 points), overall as the mean of the two scaled to 0 to 1 (agreement.py --truth).",
            "The form's quote, topic and project-state fields are not asked: free text, and not compared.",
        ],
        "posture": {"mode": "rating", "explain": "Each record gets your own rating on the form. Untouched rows and "
                    "rows marked can't rate are left out of the comparison."},
        "options": [
            {"key": "rated", "label": "rated", "hotkey": "", "color": "#9cc46a", "counts": "in", "bulk": False},
            {"key": "cant_rate", "label": "can't rate", "hotkey": "", "color": "#d9774f", "counts": "out",
             "bulk": False},
        ],
        "groupLabel": "two-week span",
        "media": False,
        "trueSize": "optional",
        "form": form,
        "decisionsFile": SHEET + ".decisions.json",
        "decisionsPath": "",
        "sheetPath": "",
    }
    html = open(template, encoding="utf-8").read()
    js = open(os.path.join(HERE, "owner_sheet.render.js"), encoding="utf-8").read()

    def block(tag, payload):
        return json.dumps(payload, ensure_ascii=False, indent=1).replace("</", "<\\/")
    html = re.sub(r'(<script id="CONFIG" type="application/json">\n).*?(\n</script>)',
                  lambda m: m.group(1) + block("CONFIG", cfg) + m.group(2), html, count=1, flags=re.S)
    html = re.sub(r'(<script id="ITEMS" type="application/json">\n).*?(\n</script>)',
                  lambda m: m.group(1) + block("ITEMS", its) + m.group(2), html, count=1, flags=re.S)
    html = html.replace("<title>Review sheet</title>", "<title>%s</title>" % cfg["title"], 1)
    marker = "<script>\n\"use strict\";"
    if marker not in html:
        raise SystemExit("TEMPLATE CHANGED: no main script marker in %s" % template)
    html = html.replace(marker, '<script id="RENDER">\n' + js + "\n</script>\n\n" + marker, 1)
    os.makedirs(out_dir, exist_ok=True)
    sheet = os.path.join(out_dir, SHEET + ".html")
    with open(sheet, "w", encoding="utf-8") as fh:
        fh.write(html)
    dec = os.path.join(out_dir, SHEET + ".decisions.json")
    if not os.path.exists(dec):
        with open(dec, "w", encoding="utf-8") as fh:
            json.dump({"sheetId": SHEET, "posture": "rating", "collect": "independent", "decisions": {},
                       "reviewStatus": {"state": "prefill", "by": None, "at": None,
                                        "evidence": "built empty by owner_sheet.py build; blind, nothing pre-filled"}},
                      fh, indent=1)
            fh.write("\n")
    if declare:
        r = subprocess.run([sys.executable, NONART, "declare", sheet], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("nonart_sheet.py declare failed: %s" % (r.stdout + r.stderr)[-400:])
    return sheet, dec


# ---------------------------------------------------------------------------------------------------- the export

def check_rating(r):
    """-> the list of what is missing or wrong in a saved rating ({moods:{m:level}, work_kind:{k:int}, presence})."""
    r = r or {}
    miss = [m for m in MOODS if (r.get("moods") or {}).get(m) not in (0, 1, 2, 3)]
    wk = r.get("work_kind") or {}
    try:
        vals = [int(wk.get(k, 0) or 0) for k in KINDS]
        if any(v < 0 for v in vals) or sum(vals) != 100:
            miss.append("work shares sum to %d, not 100" % sum(vals))
    except (TypeError, ValueError):
        miss.append("work shares are not whole numbers")
    if r.get("presence") not in PRESENCE:
        miss.append("presence")
    return miss


def reader_shape(rid, path, r):
    return {"form_version": 1,
            "moods": {m: {"level": r["moods"][m], "quote": "", "line": 0} for m in MOODS},
            "work_kind": {k: int(r["work_kind"].get(k, 0) or 0) for k in KINDS},
            "topics": [], "presence": {"value": r["presence"], "evidence": "", "line": 0}, "quotes": [],
            "project_state": ""}


def export(dec_path, out_dir):
    """His saved ratings -> <out_dir>/<record>.json in the readers' shape. A row not (or no longer) rated loses its
    file, so a deleted test rating leaves nothing behind. -> one line saying what was exported."""
    doc = json.load(open(dec_path, encoding="utf-8"))
    pk_path = os.path.join(out_dir, "pick.json")
    has_pick = os.path.exists(pk_path)
    pk = json.load(open(pk_path, encoding="utf-8")) if has_pick else {"records": []}
    paths = {r["id"]: r["path"] for r in pk["records"]}
    rated, cant, partial = [], [], []
    for rid in paths:
        row = (doc.get("decisions") or {}).get(rid) or {}
        f = os.path.join(out_dir, rid + ".json")
        miss = check_rating(row.get("rating")) if row.get("rating") else ["nothing set"]
        if row.get("decision") == "rated" and not miss:
            out = {"reader": "owner", "record": rid, "record_path": paths[rid], "form_version": 1,
                   "rated_at": row.get("decidedAt") or row.get("at"), "note": row.get("note") or "",
                   "from": EXPORT_SOURCE,
                   "rating": reader_shape(rid, paths[rid], row["rating"])}
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(out, fh, indent=1, ensure_ascii=False)
                fh.write("\n")
            rated.append(rid)
            continue
        if os.path.exists(f):
            os.remove(f)
        if row.get("decision") == "cant_rate":
            cant.append(rid)
        elif row.get("rating"):
            partial.append("%s (%s)" % (rid, ", ".join(miss)))
    for entry in os.scandir(out_dir) if has_pick else ():
        rid, ext = os.path.splitext(entry.name)
        if ext != ".json" or rid in paths or not entry.is_file(follow_symlinks=False):
            continue
        try:
            with open(entry.path, encoding="utf-8") as fh:
                old = json.load(fh)
        except ValueError:
            continue
        if (isinstance(old, dict) and old.get("reader") == "owner"
                and old.get("record") == rid and old.get("from") == EXPORT_SOURCE):
            os.remove(entry.path)
    return ("owner export: %d rated, %d can't rate, %d unfinished%s, %d untouched, from %s"
            % (len(rated), len(cant), len(partial), (": " + "; ".join(partial)) if partial else "",
               len(paths) - len(rated) - len(cant) - len(partial), dec_path))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["pick", "build", "export"])
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args(argv)
    pk_path = os.path.join(OWNER, "pick.json")
    if a.cmd == "pick":
        pk = pick(seed=a.seed)
        os.makedirs(OWNER, exist_ok=True)
        with open(pk_path, "w", encoding="utf-8") as fh:
            json.dump(pk, fh, indent=1)
            fh.write("\n")
        print("picked %d records (%d where the readers differ): %s" % (len(pk["records"]), pk["readers_differ_on"],
                                                                     " ".join(r["id"] for r in pk["records"])))
    elif a.cmd == "build":
        sheet, dec = build(json.load(open(pk_path, encoding="utf-8")))
        print("sheet %s\ndecisions %s" % (sheet, dec))
    else:
        print(export(os.path.join(OWNER, SHEET + ".decisions.json"), OWNER))


if __name__ == "__main__":
    main()
