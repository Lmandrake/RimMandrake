#!/usr/bin/env python3
"""early_look.py: the opportunistic early look on a mod version heavy in visuals or UI. No model, no tokens.

Item RIMMANDRAKE_OFFER_EARLY_LOOK_ON_VISUAL_MODS_HE_MAY_SKIP. Boundary page (the promises, each tested):
design/specs/2026-11-30-early-look/boundary.md. Tests: selftest_early_look.py. Ruling: standing_rulings.md
§The opportunistic early look. His card of 11:58 PM PST 2026-11-29, typed: "(1) Yes, unless I say I have no time and
thus skip it. It will be opportunistic."

- The mark: one line in design/concepts/<Mod>/plan.md that starts `Early look:` and names the version(s). The Designer
  writes it; the Conductor adds or removes it (`mark`, `unmark`).
- The record: design/concepts/<Mod>/version/early_look.json. The live driver of the version's first in-game visit writes
  it with the keeper save and its grid key (maturation.ingame_brief_text asks for it while none exists). `skip` and
  `looked` add his answer.
- The line: ready_rows() gives one "early look ready" row for the Maturation page's "Ready for his review" list
  (maturation_nonmod.py) while the version is marked, its save is recorded, he has neither skipped nor looked, and the
  version is not yet at his walk.
- The look itself holds nothing: no save, a ready save, a skip or a look of another version moves no stage. Once he
  has looked and said something, his words are an open fault of the version, and the counted pass of the next in-game
  visit waits until one fix run resolves them (`resolve`; owner, 2026-12-05: "gather more than one fault, then sit and
  fix them ALL at the same time before the next judging"; maturation.open_fix_set).
- One finding per fault (his card of 10:55 PM PST 2026-12-04, "Same-day fix, no hold"; item
  RIMMANDRAKE_START_EARLY_LOOK_FAULT_FIX_THE_SAME_DAY_NO_HOLD): `looked --fault` names each fault in his words, and the
  record keeps a list `faults` of {at, said}. A later look adds its faults beside the open ones; a resolve closes every
  fault named at or before it. Each open fault is one item of the open set, one line of the fixer's brief and one line
  of the Maturation page with the hours since he named it (page_lines). The Dispatch tick starts the batch fix beside
  a live in-game driver (maturation_dispatch.decide_ingame).

  early_look.py mark <Mod> <version> --why "..."     add the mark (the Conductor's act)
  early_look.py unmark <Mod> <version> --why "..."   remove it
  early_look.py skip <Mod> --why "..."               he has no time: the line goes away
  early_look.py looked <Mod> --findings "..." [--fault "..."]...   he looked: each fault goes to the mod's fixer
  early_look.py resolve <Mod> --sha <sha> --why "..." the fix run took his findings: the commit that fixed them
  early_look.py status [<Mod>...]                    what each mod's early look stands at
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PAC = ZoneInfo("America/Los_Angeles")
PLAN = "plan.md"
RECORD = "version/early_look.json"
STAGE_RECORD = "version/stage_record.json"
AFTER = ("his_walk", "passed")      # he walks the finished version: an early look is moot from here
MARK_RE = re.compile(r"^\s*(?:[-*]\s+)?\**\s*early look\s*\**\s*:\s*\**\s*(.*)$", re.I)
VER_RE = re.compile(r"\b\d+\.\d+\.\d+\b")
VERSION_LIST_RE = re.compile(r"%s(?:\s*,\s*%s)*" % (VER_RE.pattern, VER_RE.pattern))


def cdir(root, mod):
    return os.path.join(root, "design", "concepts", mod)


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def mark_lines(text):
    """-> [(line index, [versions], line)] for each mark line of a plan.md text."""
    out = []
    for i, ln in enumerate((text or "").splitlines()):
        m = MARK_RE.match(ln)
        if m:
            versions = VERSION_LIST_RE.match(m.group(1))
            out.append((i, VER_RE.findall(versions.group()) if versions else [], ln))
    return out


def marked(root, mod, version):
    """-> True when plan.md holds a mark line that names version. A missing plan.md is no mark."""
    return any(version in vs for _, vs, _ in mark_lines(_read(os.path.join(cdir(root, mod), PLAN))))


def stage_of(root, mod):
    """-> (version, stage) from the stage record, or (None, None) when it is absent. Raises ValueError when unreadable."""
    t = _read(os.path.join(cdir(root, mod), STAGE_RECORD))
    if t is None:
        return None, None
    r = json.loads(t)
    return r.get("version"), r.get("stage")


def read_record(root, mod):
    """-> the early-look record, or None when it is absent. Raises ValueError when it is not a JSON object."""
    t = _read(os.path.join(cdir(root, mod), RECORD))
    if t is None:
        return None
    r = json.loads(t)
    if not isinstance(r, dict):
        raise ValueError("%s is not a JSON object" % RECORD)
    return r


def record_for(root, mod, version):
    """-> the record when it is of this version, else None (a record of an earlier version is not this one's)."""
    r = read_record(root, mod)
    return r if r and r.get("version") == version else None


def pac(iso):
    try:
        return dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(PAC).strftime(
            "%-I:%M %p PST %Y-%m-%d")
    except ValueError:
        return str(iso)


def save_lines(root, mod, version, visit):
    """-> the in-game brief's early-look section (a list of lines), or [] when the version is unmarked or a record of
    it exists (a save already made, or his skip)."""
    if not marked(root, mod, version) or record_for(root, mod, version) is not None:
        return []
    gk = "design/concepts/%s/version/in_game/visit_%s/early_look_grid_key.md" % (mod, visit)
    return ["", "## Early look: one keeper save for him (opportunistic; no exit reads it)", "",
            "`plan.md` marks %s %s as heavy in visuals or UI. He may take a ten-minute look at this unfinished build. "
            "When your scenes stand on the map, save one keeper save named `EarlyLook_%s_%s` on your game. Write the "
            "grid key `%s`: each place to look at, its cells, and what he should see there. Then write "
            "`design/concepts/%s/%s`: `{\"version\": \"%s\", \"visit\": %s, \"game\": <ArchBig|ArchSmall|Steve1|"
            "Steve2>, \"save\": <the full native path of the save>, \"grid_key\": \"%s\", \"at\": <UTC ISO>, "
            "\"unit\": <your unit>}`. Commit and publish both." % (mod, version, mod, version, gk, mod, RECORD,
                                                                  version, visit, gk),
            "- Do not wait for him. No exit reads this save, and a missing save holds nothing.",
            "- Keep the save until he looks or skips (standing_rulings.md §Options he must LOOK at ship as a savegame)."]


def _instant(iso):
    """An ISO time -> epoch seconds, or None when absent or unreadable."""
    try:
        t = dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()


def _said(x):
    return str((x or {}).get("said") or "").strip() if isinstance(x, dict) else ""


def all_faults(r):
    """-> every fault he named in the record's looks, oldest first: [{at, said}]. The list `faults` when the record has
    one; else a look written before the list existed is one fault, his words whole. A look with no words is none."""
    fs = (r or {}).get("faults")
    if isinstance(fs, list):
        return [{"at": x.get("at"), "said": _said(x)} for x in fs if _said(x)]
    lk = (r or {}).get("looked")
    return [{"at": lk.get("at"), "said": _said(lk)}] if _said(lk) else []


def open_faults(r):
    """-> the faults that no resolve closed: those named after the newest resolve with a sha (a fault whose time or the
    resolve's time cannot be read stays open: could not look is never closed)."""
    rs = (r or {}).get("resolved")
    b = _instant(rs.get("at")) if isinstance(rs, dict) and rs.get("sha") else None
    return [f for f in all_faults(r) if b is None or _instant(f["at"]) is None or _instant(f["at"]) > b]


def findings_lines(root, mod, version):
    """-> his open early-look faults as findings for the version's fixer (a list of lines, one per fault), or [] when
    none is open."""
    try:
        fs = open_faults(record_for(root, mod, version))
    except ValueError as e:
        return ["", "## His early look", "", "Could not look: %s (%s)." % (RECORD, e)]
    if not fs:
        return []
    return (["", "## His early look: findings the next counted pass waits on", "",
             "He looked at %s %s early and named %d fault%s:" % (mod, version, len(fs), "" if len(fs) == 1 else "s"), ""]
            + ["- %s (named %s)" % (f["said"], pac(f["at"])) for f in fs]
            + ["", "Take each fault as a finding for this version: fix what the build owes, test first, or write why it "
               "is already known. The next in-game visit's counted pass waits until `early_look.py resolve %s --sha "
               "<sha> --why \"...\"` records the fix; no bar moves for it." % mod])


def page_lines(root, mod, now=None):
    """-> one Maturation page line per open early-look fault of the mod's current version, with the hours since he
    named it (his card of 2026-12-04: the fix starts the same day, so its age is in sight). [] when none is open. A
    record that cannot be read is one line that says so."""
    try:
        ver, _ = stage_of(root, mod)
        fs = open_faults(record_for(root, mod, ver)) if ver else []
    except (OSError, ValueError) as e:
        return ["Early-look faults: could not look (%s: %s)" % (type(e).__name__, e)]
    now = dt.datetime.now(dt.timezone.utc).timestamp() if now is None else now
    out = []
    for f in fs:
        t = _instant(f["at"])
        age = "age UNMEASURED" if t is None else "%.1f h" % (max(0.0, now - t) / 3600)
        out.append("Early-look fault open %s (named %s): \"%s\"" % (age, pac(f["at"]), f["said"]))
    return out


def ready_rows(root, mods):
    """-> the "Ready for his review" rows: one per mod whose current version is marked, has its save recorded, is not
    skipped or looked, and is not yet at his walk. A store that cannot be read gives a row that says so."""
    out = []
    for mod in mods:
        try:
            ver, stage = stage_of(root, mod)
            if ver is None or stage in AFTER or not marked(root, mod, ver):
                continue
            r = record_for(root, mod, ver)
        except (OSError, ValueError) as e:
            out.append({"at": 0, "what": "%s: early look" % mod, "id": "early look %s" % mod, "title": "early look",
                        "when": "", "note": "", "where": None,
                        "why": "could not look (%s: %s)" % (type(e).__name__, e)})
            continue
        if not r or r.get("skipped") or r.get("looked") or not r.get("save"):
            continue
        try:
            at = dt.datetime.fromisoformat(str(r.get("at")).replace("Z", "+00:00")).timestamp()
        except ValueError:
            at = 0
        out.append({"at": at, "what": "%s %s: early look ready" % (mod, ver), "id": "early look %s %s" % (mod, ver),
                    "title": "early look ready", "when": pac(r.get("at")),
                    "note": "about ten minutes on the unfinished build; skip it when you have no time",
                    "where": "%s, save %s, grid key %s" % (r.get("game") or "game unrecorded", r.get("save"),
                                                           r.get("grid_key") or "unrecorded"),
                    "why": "the version is marked heavy in visuals or UI"})
    return out


def _now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def set_mark(root, mod, version, on, why, by="CONDUCTOR"):
    """Add (on) or remove the mark of version in plan.md. -> the line of what changed."""
    p = os.path.join(cdir(root, mod), PLAN)
    text = _read(p)
    if text is None and not on:
        return "no %s: %s %s is not marked" % (PLAN, mod, version)
    lines = (text or "").splitlines()
    have = marked(root, mod, version)
    if on:
        if have:
            return "%s %s is already marked in %s" % (mod, version, PLAN)
        lines += ["", "Early look: %s (heavy in visuals or UI: %s; marked by %s, %s)" % (version, why, by, _now()[:10])]
    else:
        if not have:
            return "%s %s is not marked in %s" % (mod, version, PLAN)
        keep = []
        versions_by_line = {i: versions for i, versions, _ in mark_lines(text)}
        for i, ln in enumerate(lines):
            versions = versions_by_line.get(i, [])
            if version in versions:
                rest = [v for v in versions if v != version]
                if rest:
                    keep.append("Early look: %s (unmarked %s by %s, %s: %s)" % (", ".join(rest), version, by,
                                                                             _now()[:10], why))
                continue
            keep.append(ln)
        lines = keep
    _write(p, "\n".join(lines).rstrip("\n") + "\n")
    return "%s %s %s in %s" % ("marked" if on else "unmarked", mod, version, os.path.relpath(p, root))


def answer(root, mod, kind, said=None, why=None, by="CONDUCTOR", sha=None, faults=None):
    """Record his skip, his look, or the fix run's resolve of his findings on the current version's record. -> the
    line of what was written. A look adds one fault per entry of `faults` (else his words whole are one fault) to the
    list `faults`, beside the faults of earlier looks. A resolve needs a fault to resolve."""
    ver, _ = stage_of(root, mod)
    if ver is None:
        raise ValueError("%s has no stage record" % mod)
    r = record_for(root, mod, ver) or {"version": ver}
    if kind == "resolved" and not all_faults(r):
        raise ValueError("%s %s has no early look with findings to resolve" % (mod, ver))
    at = _now()
    if kind == "looked":
        new = [str(x).strip() for x in (faults or [said]) if str(x or "").strip()]
        r["faults"] = all_faults(r) + [{"at": at, "said": x} for x in new]
    r[kind] = {k: v for k, v in (("at", at), ("by", by), ("said", said), ("why", why), ("sha", sha)) if v}
    _write(os.path.join(cdir(root, mod), RECORD), json.dumps(r, indent=1) + "\n")
    return "%s %s: early look %s, recorded in design/concepts/%s/%s" % (mod, ver, kind, mod, RECORD)


def status(root, mods):
    lines = []
    for mod in mods:
        try:
            ver, stage = stage_of(root, mod)
            if ver is None:
                continue
            r = record_for(root, mod, ver)
            n = len(open_faults(r))
            if not marked(root, mod, ver):
                st = "not marked"
            elif r and r.get("skipped"):
                st = "skipped"
            elif r and r.get("looked"):
                st = ("looked: %d fault%s open, the next counted pass waits" % (n, "" if n == 1 else "s") if n else
                      "looked: findings resolved by %s" % (r.get("resolved") or {}).get("sha") if all_faults(r) else
                      "looked: no fault named")
            else:
                st = ("at his walk or passed: moot" if stage in AFTER else "ready" if r and r.get("save") else
                      "marked: the first in-game visit saves it")
        except (OSError, ValueError) as e:
            ver, st = "?", "could not look (%s: %s)" % (type(e).__name__, e)
        lines.append("%s %s: %s" % (mod, ver, st))
    return lines


def _mods(root):
    d = os.path.join(root, "design", "concepts")
    return sorted(m for m in os.listdir(d) if os.path.exists(os.path.join(d, m, STAGE_RECORD)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("mark", "unmark"):
        x = sub.add_parser(c)
        x.add_argument("mod")
        x.add_argument("version")
        x.add_argument("--why", required=True)
    x = sub.add_parser("skip")
    x.add_argument("mod")
    x.add_argument("--why", required=True, help="why it is skipped (that he has no time, in his words or yours)")
    x = sub.add_parser("looked")
    x.add_argument("mod")
    x.add_argument("--findings", required=True, help="what he said in the look (his words where you have them): it "
                   "goes to the mod's next builder and in-game driver as findings")
    x.add_argument("--fault", action="append", default=[], help="one fault he named, in his words; repeat for each. "
                   "None given: his words whole are one fault")
    x = sub.add_parser("resolve")
    x.add_argument("mod")
    x.add_argument("--sha", required=True, help="the commit of the fix run that took his findings")
    x.add_argument("--why", required=True, help="what the fix did about each point he made")
    x = sub.add_parser("status")
    x.add_argument("mods", nargs="*")
    a = ap.parse_args(argv)
    root = os.environ.get("RM_EARLY_LOOK_ROOT") or REPO
    if a.cmd in ("mark", "unmark"):
        print(set_mark(root, a.mod, a.version, a.cmd == "mark", a.why))
    elif a.cmd in ("skip", "looked"):
        print(answer(root, a.mod, "skipped" if a.cmd == "skip" else "looked", said=getattr(a, "findings", None),
                     why=getattr(a, "why", None), faults=getattr(a, "fault", None)))
    elif a.cmd == "resolve":
        print(answer(root, a.mod, "resolved", why=a.why, sha=a.sha))
    else:
        print("\n".join(status(root, a.mods or _mods(root))) or "no mod has a stage record")
    if a.cmd != "status":
        print("Commit and publish the changed file by its path.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
