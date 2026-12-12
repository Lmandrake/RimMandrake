#!/usr/bin/env python3
"""bar_text_repair.py: the tick's route for a card look that ends with a flawed bar text.

The judge classes a bar BAR FLAWED when the bar's own text is wrong (the criteria repair route), and the neutral fixer
reads a bar's criterion `flawed` at its third refusal. A look end that held one stopped the mod until the Conductor
restated the text by hand and cleared the stop (WreckedMachines 0.1.0: look rm-card-look-wreckedmachines-1-9afc6745f194,
loop end 2026-12-12T00:06:59Z; hand repair cad15ef1bcde). Now, when a look end holds flawed bar texts and no other stop,
maturation_dispatch.decide_blind starts ONE repair run for that end (its brief: brief()); the run restates a text that
is older than the user's later words or the newer bars, changes no check and no mod file, and writes its record with
`record` below, which the tick reads (records()) and then starts a fresh look on HEAD. When the old text and the new
both are the user's words and give the player different things, the run changes neither and the record says
`his_choice`: the mod waits for the user. One repair run for each look end: a second flawed text on a repaired bar
stops for the Conductor. Promises: design/specs/2026-12-01-stages-are-report-cards/boundary.md §A look that ends with a
flawed bar text; tests: selftest_report_cards.py.

    bar_text_repair.py record <Mod> --look-unit U --end-at T --expect B1,B2 --bars-file F.json
        F.json: [{"bar", "outcome": restated|unchanged|his_choice, "old", "new", "old_source", "new_source", "why"}]
        exit 0: the record is appended to the mod's verdicts file (land it with the text); 1: refused, each cause named.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

KIND = "bar_text_repair"
RECORD_REL = os.path.join("version", "judge_looks", "verdicts.jsonl")     # judge_beside.SEALED_REL
OUTCOMES = ("restated", "unchanged", "his_choice")
# the words judge_beside.run_judge_loop writes in a stop of each kind (its `stopped` map)
BAR_FLAWED_RX = re.compile(r"classed BAR FLAWED \(criteria repair route\)")
NEUTRAL_FLAWED_RX = re.compile(r"neutral fixer read criterion flawed at refusal \d+")
# the mod's text files a restatement may change (the precedent: cad15ef1bcde); the verdicts file takes the record
TEXT_FILES = ("record.json", "journal.md", "version/bars.md", "version/build_state.md", "version/test_table.json",
              RECORD_REL.replace(os.sep, "/"))
TABLE = "version/test_table.json"
REPAIR_STAMP = "runs_today"     # a check's last run, stamped by `maturation.py certificate --run`: no change of the check


class Refused(Exception):
    pass


def flaws(end):
    """-> [{"bar", "why", "by"}] when every stop of the look end `end` is a flawed bar text, by: "judge" (classed BAR
    FLAWED) or "neutral" (the neutral fixer read the criterion flawed); [] when it holds no flawed text or any other
    stop. `end` is maturation_dispatch.look_end's: a judge_loop record (its `stopped` map), or the end of a look whose
    first verdict started no loop (its sealed row's `bar_flawed` clauses, with `other_stops` when the row also holds a
    refusal or a COULD NOT LOOK)."""
    if not isinstance(end, dict):
        return []
    stopped = end.get("stopped")
    if stopped is not None:
        if not isinstance(stopped, dict) or not stopped:
            return []
        out = []
        for bar, why in sorted(stopped.items()):
            w = str(why or "")
            if BAR_FLAWED_RX.search(w):
                out.append({"bar": str(bar), "why": w, "by": "judge"})
            elif NEUTRAL_FLAWED_RX.search(w):
                out.append({"bar": str(bar), "why": w, "by": "neutral"})
            else:
                return []
        return out
    if end.get("other_stops") or not isinstance(end.get("bar_flawed"), list):
        return []
    out = []
    for ent in end["bar_flawed"]:
        ent = ent if isinstance(ent, dict) else {"clause": str(ent)}
        if ent.get("clause"):
            out.append({"bar": str(ent["clause"]), "why": "bar %s classed BAR FLAWED: %s" % (
                ent["clause"], ent.get("why") or "flawed criterion"), "by": "judge"})
    return sorted(out, key=lambda x: x["bar"])


def records(root, mod):
    """-> the bar-text repair records of `mod`, oldest first. A missing file is []; an unreadable one raises OSError."""
    p = os.path.join(root, "design", "concepts", mod, RECORD_REL)
    if not os.path.isfile(p):
        return []
    out = []
    with open(p, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get("kind") == KIND:
                out.append(rec)
    return out


def route(x, end, recs):
    """-> the route of the card look entry `x` (a blind_auto entry) whose end is `end`, or None when the end holds no
    flawed text or any other stop. {"state": ...}:
      owed        no repair run is booked for this end: start one ("flaws")
      again       a flawed text on a bar that an earlier repair read ("bars"): the Conductor reads it, no second run
      repairing   a run is booked and its record is not on the tree ("book")
      failed      the booked run did not start ("book")
      his_choice  the record holds bars whose two texts are both the user's words ("bars", "record")
      repaired    the record is on the tree: a fresh look on HEAD ("record")"""
    fl = flaws(end)
    if not fl or not isinstance(x, dict):
        return None
    bars = [f["bar"] for f in fl]
    book = x.get("text_repair") if isinstance(x.get("text_repair"), dict) else None
    if book and book.get("end_at") != end.get("at"):
        book = None     # booked for an earlier end of this unit
    again = sorted(set(bars) & set(x.get("text_repaired") or []))
    if again and not book:
        return {"state": "again", "bars": again, "flaws": fl}
    if not book:
        return {"state": "owed", "flaws": fl, "bars": bars}
    if book.get("failed"):
        return {"state": "failed", "book": book, "flaws": fl}
    mine = [r for r in recs or [] if isinstance(r, dict) and r.get("look_unit") == x.get("unit")
            and r.get("end_at") == end.get("at")]
    if not mine:
        return {"state": "repairing", "book": book, "flaws": fl}
    rec = mine[-1]
    choice = [b for b in rec.get("bars") or [] if isinstance(b, dict) and b.get("outcome") == "his_choice"]
    if choice:
        return {"state": "his_choice", "bars": choice, "record": rec, "flaws": fl}
    return {"state": "repaired", "record": rec, "flaws": fl}


def choice_said(bars):
    """-> the line that names, for each bar the user chooses on, both texts with their sources."""
    return "; ".join('bar %s: the old text "%s" (%s) and the new text "%s" (%s) are both the user\'s words and give '
                     "the player different things%s" % (
                         b.get("bar"), b.get("old"), b.get("old_source"), b.get("new"), b.get("new_source"),
                         " (%s)" % b["why"] if b.get("why") else "") for b in bars)


def item_words(mod):
    """-> the words of the repair run's item name (maturation_dispatch.fit_name): RIMMANDRAKE_RESTATE_<MOD>_FLAWED_BAR_TEXT.
    Its verb is neither BUILD (a builder: is_build_item) nor a judge's (a blind run: _is_blind_item)."""
    return ["RIMMANDRAKE", "RESTATE", "@" + mod, "FLAWED", "BAR", "TEXT"]


def brief(mod, item, x, end, fl):
    """-> the repair run's brief for card look entry `x` and its end `end` with flawed texts `fl`."""
    unit, end_at = x.get("unit"), end.get("at")
    bars = [f["bar"] for f in fl]
    looks = ", ".join(end.get("looks") or []) or "the sealed rows of unit %s" % unit
    reasons = "\n".join("- `%s` (%s): %s" % (f["bar"], "classed BAR FLAWED by the judge" if f["by"] == "judge"
                                             else "its criterion read flawed by the neutral fixer", f["why"]) for f in fl)
    return """# Bar-text repair: %(mod)s (%(item)s)

Item: %(item)s. Seat BENCH. The Maturation tick started this run (maturation_dispatch.decide_blind, bar_text_repair.py):
the card look `%(unit)s` ended at %(end_at)s with flawed bar texts and no other stop. The mod waits on this one run;
when its record is on origin/main, the tick starts a fresh look on HEAD by itself. Authority: the Conductor's design of
this route, per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM.

The flawed bars, with the reason the look end gives:
%(reasons)s

For each bar, read:
- the judge's reason in the sealed rows of the looks %(looks)s and the loop's `neutral_reads`, in
  `design/concepts/%(mod)s/version/judge_looks/verdicts.jsonl`;
- the bar's text and its source: its entry in `design/concepts/%(mod)s/record.json` (`what`, `scope_source`,
  `owner_cites`) and its row in `version/test_table.json`;
- the user's later words on the mod: `python3 src/RimMandrake/rimflow/owner_rulings.py --grep %(mod)s`, and the ledger's
  `--owner-said` and `--by-card` events of its items;
- the newer bars of the mod (record.json, `version/build_state.md`).

Then decide each bar, one outcome each:
- `restated`: the text is older than the user's later words or than newer bars. Restate it to them, and to what the
  player sees; no number, no scope and no meaning that his words did not give. Edit only the mod's text files:
  `record.json`, `journal.md` (one entry: authority, evidence, what changed, how to undo), `version/bars.md` (the
  changed file's new blob in its row, with a dated re-pin note), `version/build_state.md` and the bar's text in
  `version/test_table.json`. The precedent is commit cad15ef1bcde (WreckedMachines, 2026-12-11).
- `unchanged`: nothing newer contradicts the text, or its own fields already answer the judge's doubt. Change nothing
  and say why.
- `his_choice`: the old text and the new text are both the user's words and give the player different things. Change
  NEITHER. Give both texts word for word with their sources (OWNER:... or the card); the mod then waits for the user.

Rules:
- Change NO check and NO mod file: no file under `src/`, no field of a test in `test_table.json` but `runs_today`, no
  `tree.json` or `exam.json` (a change there voids the Stage 4 exam). The record command refuses a tree that does.
- Restate only the text. A looser bar is the Conductor's act, and a bar the user must choose is his: write those as
  `his_choice` or say them in the record's `why`, and change nothing.
- When a restated file's pin is in `version/bars.md`, run `python3 src/RimMandrake/rimflow/maturation.py certificate
  %(mod)s --run` after the re-pin, and land its stamps with the text.

To end, write `Transient/bar_text_repair.json` as `[{"bar", "outcome", "old", "new", "old_source", "new_source",
"why"}]`, one entry for each of %(bars_csv)s, then run, from the clone's root:

    python3 src/RimMandrake/rimflow/bar_text_repair.py record %(mod)s --look-unit %(unit)s --end-at %(end_at)s --expect %(bars_csv)s --bars-file Transient/bar_text_repair.json

It refuses with each cause named: repair them and
run it again. Land every changed text file and `design/concepts/%(mod)s/version/judge_looks/verdicts.jsonl` in ONE
`./publish -m "..." <paths>` (a separate Bash call), and close the item with the sha that it printed:
`python3 src/RimMandrake/rimflow/cli.py close %(item)s --sha <sha> --seat BENCH`.
""" % {"mod": mod, "item": item, "unit": unit, "end_at": end_at, "reasons": reasons, "looks": looks,
       "bars_csv": ",".join(bars)}


def _git(root, *args):
    p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, timeout=300)  # budget: class=call
    if p.returncode:
        raise Refused("git %s exited %d: %s" % (" ".join(args), p.returncode, p.stderr.strip()))
    return p.stdout


def _changed(root):
    """-> the paths the tree changes against HEAD: every tracked change, and an untracked file under src/ or design/
    (where a new check or mod file would be). Another untracked file (the run's own scratch, Transient/) lands nowhere
    unless the run names it, and refuses nothing."""
    out = []
    for ln in _git(root, "status", "--porcelain", "-z", "--untracked-files=all").split("\0"):
        if len(ln) < 4:
            continue
        code, path = ln[:2], ln[3:]
        if code == "??" and not path.startswith(("src/", "design/")):
            continue
        out.append(path)
    return out


def _checks_moved(root, rel):
    """-> the ids of tests whose fields other than runs_today differ from HEAD in the index or working copy."""
    try:
        head = json.loads(_git(root, "show", "HEAD:%s" % rel))
    except (Refused, ValueError):
        head = {}
    try:
        indexed = _git(root, "ls-files", "--stage", "--", rel)
        index = json.loads(_git(root, "show", ":%s" % rel)) if indexed else {}
    except (Refused, ValueError) as exc:
        return ["the staged table cannot be read (%s)" % exc]
    try:
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            now = json.load(fh)
    except (OSError, ValueError) as exc:
        return ["the table cannot be read (%s)" % exc]

    def bare(t):
        return {k: v for k, v in (t or {}).items() if k != REPAIR_STAMP} if isinstance(t, dict) else t
    baseline = head.get("tests") or {}
    moved = set()
    for table in (index, now):
        tests = table.get("tests") or {}
        moved.update(t for t in baseline.keys() | tests.keys() if bare(baseline.get(t)) != bare(tests.get(t)))
    return sorted(moved)


def check_bars(bars, expect=()):
    """-> [] or the causes that refuse the bars' outcomes."""
    bad = []
    if not isinstance(bars, list):
        return ["the bars are not a list"]
    seen = set()
    for b in bars:
        if not isinstance(b, dict) or not b.get("bar"):
            bad.append("an entry names no bar: %r" % (b,))
            continue
        seen.add(b["bar"])
        out = b.get("outcome")
        if out not in OUTCOMES:
            bad.append("bar %s: outcome %r is not one of %s" % (b["bar"], out, ", ".join(OUTCOMES)))
        elif out in ("restated", "his_choice"):
            for k in ("old", "new", "old_source", "new_source"):
                if not str(b.get(k) or "").strip():
                    bad.append("bar %s (%s) has no %s" % (b["bar"], out, k))
        elif not str(b.get("why") or "").strip():
            bad.append("bar %s (unchanged) says no why" % b["bar"])
    for e in expect or ():
        if e not in seen:
            bad.append("bar %s of the look end has no outcome" % e)
    return bad


def record(root, mod, look_unit, end_at, bars, expect=(), now=None):
    """Append the run's record to the mod's verdicts file. -> the record. Raises Refused, every cause named, when an
    outcome is malformed, a bar of the end has none, or the tree changes a file outside the mod's text files or a check
    of its test table (promise a-bar-text-repair-record-refuses-a-changed-check-or-mod-file)."""
    bad = check_bars(bars, expect)
    base = "design/concepts/%s/" % mod
    allowed = {base + f for f in TEXT_FILES}
    changed = _changed(root)
    bad += ["%s is not a text file of the mod (a restatement changes no check and no mod file)" % p
            for p in changed if p not in allowed]
    if base + TABLE in changed:
        bad += ["check %s of the test table changed (only its runs_today may)" % t
                for t in _checks_moved(root, base + TABLE)]
    if not look_unit or not end_at:
        bad.append("the look unit and the end's time are both needed")
    if bad:
        raise Refused("; ".join(bad))
    rec = {"kind": KIND, "mod": mod, "look_unit": look_unit, "end_at": end_at,
           "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now or time.time())),
           "unit": os.environ.get("RM_DETACHED_UNIT") or os.environ.get("RM_ROLE_UNIT"), "bars": bars,
           "paths": sorted(changed)}
    p = os.path.join(root, base, RECORD_REL)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record", help="append the run's record (refused, each cause named, on a changed check or mod file)")
    r.add_argument("mod")
    r.add_argument("--look-unit", required=True)
    r.add_argument("--end-at", required=True)
    r.add_argument("--expect", default="", help="the bars of the look end, comma-separated: each needs an outcome")
    r.add_argument("--bars-file", required=True)
    r.add_argument("--root", default=os.getcwd())
    a = ap.parse_args(argv)
    try:
        with open(a.bars_file, encoding="utf-8") as fh:
            bars = json.load(fh)
    except (OSError, ValueError) as exc:
        print("REFUSED: the bars file cannot be read: %s" % exc)
        return 1
    try:
        rec = record(a.root, a.mod, a.look_unit, a.end_at, bars, [b for b in a.expect.split(",") if b])
    except Refused as exc:
        print("REFUSED: %s" % exc)
        return 1
    print("RECORDED %s: %s; land design/concepts/%s/%s with the text" % (
        a.mod, ", ".join("%s %s" % (b["bar"], b["outcome"]) for b in rec["bars"]), a.mod, RECORD_REL))
    return 0


if __name__ == "__main__":
    sys.exit(main())
