#!/usr/bin/env python3
"""people_art_rounds.py — take the finished drawings of people art through the rest of the way: fetch, fit, judge, install,
and refile what the judge sends back, for the four drivers whose work people_gear_feed.py queues (species heads, droids,
worn clothing, carried weapons). One call does all that is ready now; run it again when more is drawn.

    python3 src/RimMandrake/Utils/art/people_art_rounds.py plan                 what is drawn and not judged, sent back and
                                                                                not refiled, accepted and not installed
    python3 src/RimMandrake/Utils/art/people_art_rounds.py run [--only KIND] [--sets N] [--at-once N]     do it (default 48 sets, 4 judge
                                                                                runs side by side)
    python3 src/RimMandrake/Utils/art/people_art_rounds.py rule [SUBJECT ...]   the sets that spent their last round: one
                                                                                judge sees every round beside the old
                                                                                picture, and the round it picks goes in

Run it in a clone that will land the result: installs and verdicts are files to commit. It keeps no state of its own: the
drawings, the judge's decision logs and the art queue say what is next. The judge is not the drawer (art_eval: an Opus
review, then a second look by picture_judge.py). `run` only lists a set at the round limit; `rule` settles it."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import carried_gear_redraw as C  # noqa: E402
import droid_redraw as R  # noqa: E402
import item_icon_redraw as I  # noqa: E402
import people_gear_feed as F  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402

sys.path.append(str(HERE.parent))
import picture_judge as PJ  # noqa: E402  (Gemini, then Claude: Codex draws and never judges)

ROUNDS = (1, 2, 3)
PER_RUN = 4             # sets of one judge process: a stopped run loses at most the one it was on
VERDICTS = ("ACCEPT", "REGEN", "ESCALATE")
LEVEL_FIX = ("Every view shows the same whole head at the same size, its skull equally tall in the front, side and back view, "
             "centred, with clear empty canvas on every side.")
GARMENT_FIX = ("Draw one full, continuous empty garment from shoulders to hips with solid fabric covering the whole torso "
               "silhouette, no gaps or missing sections, centred with clear empty canvas around it.")
RULINGS = D.REPO / "infrastructure/state/art_eval/rulings"      # one file per set whose three rounds were ruled on
PREFIX = {"heads": "sphead", "droids": "swdroid", "weapons": "weap", "worn": "wgear", "items": I.PREFIX[:-1]}
REFUSAL_FIX = {"heads": LEVEL_FIX, "worn": GARMENT_FIX}


# Runs on the queue's machine: one more try for a job that ended without a picture (a stopped daemon, a door error), or its
# set would wait for that one view for ever. _requeued_manifests/ is the record that a job had its second try.
# A drawing that the image service's safety system refused is never asked for again: it is only named.
REQUEUE = """import json, os, sys
q, ids = sys.argv[1], sys.argv[2:]
for i in ids:
    f, m, kept = (os.path.join(q, d, i + e) for d, e in (("failed", ".json"), ("failed", ".manifest.json"),
                                                         ("_requeued_manifests", ".manifest.json")))
    if not (os.path.isfile(f) and os.path.isfile(m)):
        continue
    d = json.load(open(m))
    if "safety system" in str((d.get("worker_self_report") or {}).get("note")):
        print("REFUSED:" + i)
    elif not os.path.exists(kept) and d.get("worker_status") in ("worker_error", "rate_limited", "worker_reported_fail"):
        os.rename(m, kept)
        os.rename(f, os.path.join(q, "pending", i + ".json"))
        print(i)
"""


class Kind:
    def __init__(self, name, tool, sets, subject, ids, folder):
        self.name, self.tool, self.sets, self.subject, self.ids, self.folder = name, HERE / tool, sets, subject, ids, folder

    def arg(self, subject: str) -> str:
        """What the driver calls the set: a head by its subject, gear by its slot."""
        return subject if self.name == "heads" else subject.split("_", 1)[1]


KINDS = (              # only sets still on a donor's picture: what is ours already is never touched
    Kind("heads", "species_heads_redraw.py", F.donor_heads, lambda s: s["subject"],
         lambda s, n: list(D.job_ids(s, n).values()), D.data),
    Kind("droids", "droid_redraw.py", R.owed, lambda s: f"swdroid_{s['slot']}",
         lambda s, n: [p.stem for p in R.renders(s, n).values()], R.data),
    Kind("weapons", "carried_gear_redraw.py", C.owed, lambda s: f"weap_{s['slot']}", lambda s, n: [C.job_base(s, n)], C.data),
    Kind("worn", "worn_gear_redraw.py", W.owed, lambda s: f"wgear_{s['slot']}",
         lambda s, n: [p.stem for p in W.renders(s, n).values()], W.data),
    Kind("items", "item_icon_redraw.py", F.donor_items, lambda s: I.PREFIX + s["slot"], lambda s, n: [I.job_base(s, n)], I.data),
)


def verdicts(runs: Path) -> dict:
    """{(subject, round): the last decision row, with its run}, over every recorded run of these drivers."""
    out = {}
    for p in runs.glob("*/decisions.jsonl"):
        if not p.parent.name.startswith(F.PREFIXES):
            continue
        for line in p.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("decision") not in VERDICTS:
                continue
            m = re.match(r"r(\d+)", r.get("candidate") or "")
            if m and ((k := (r["subject"], int(m.group(1)))) not in out or out[k]["at"] <= r["at"]):
                out[k] = dict(r, run=p.parent.name)
    return out


def plan(subjects: dict, said: dict, drawn: set, filed: set, refused: set = frozenset(),
         denied: set = frozenset()) -> tuple[list, list, list, list]:
    """(to judge [(subject, round)], to refile [(subject, next round, run)], escalated [subject], accepted by an earlier run
    and still not installed [(subject, run)]).
    subjects {subject: {round: [job ids]}}; drawn = job ids whose picture is here; filed = job ids the queue knows;
    denied = job ids the image service refused: their set is ruled on with what it has."""
    judge, refile, stuck, waiting = [], [], [], []
    for subj, ids in subjects.items():
        done = {n: said[(subj, n)] for n in ids if (subj, n) in said and said[(subj, n)].get("decision") in VERDICTS}
        if yes := [r for r in done.values() if r["decision"] == "ACCEPT"]:
            waiting.append((subj, yes[-1]["run"]))
            continue
        n = max((n for n, i in ids.items() if all(j in drawn for j in i)), default=0)
        last = max(done, default=0)
        newer_filed = any(j in filed for k in ids if k > n for j in ids[k])
        if n > last and (subj, n) not in refused and (not newer_filed or any(j in denied for i in ids.values() for j in i)):
            judge.append((subj, n))
        elif n > last and (subj, n) in refused and n + 1 not in ids:
            stuck.append(subj)
        elif any(j in denied for i in ids.values() for j in i):
            stuck.append(subj)
        elif last and (done[last]["decision"] == "ESCALATE" or last + 1 not in ids):     # the last round is spent
            stuck.append(subj)
        elif last and done[last]["decision"] == "REGEN" and last + 1 in ids and not any(j in filed for j in ids[last + 1]):
            refile.append((subj, last + 1, done[last]["run"]))
    return judge, refile, stuck, waiting


def ready(kind: Kind) -> tuple[list, list, list, list]:
    subjects = {kind.subject(s): {n: kind.ids(s, n) for n in ROUNDS} for s in kind.sets()}
    every = [j for r in subjects.values() for i in r.values() for j in i]
    states, denied = {}, set()
    for k in range(0, len(every), 1000):        # the ids travel on one ssh command line
        states.update(D.queue_states(every[k:k + 1000]))
    if lost := [j for j, st in states.items() if st == "failed"]:
        r = D.remote("python3 - " + " ".join([D.REMOTE_QUEUE, *lost]), REQUEUE)
        denied = {x[8:] for x in r.stdout.split() if x.startswith("REFUSED:")}
        again = [x for x in r.stdout.split() if not x.startswith("REFUSED:")]
        print(f"  {kind.name}: {len(lost)} failed drawing(s); asked for again {again}; refused by the image service "
              f"{sorted(denied)} {r.stderr.strip()[-200:]}")
    here = {p.stem for p in (kind.folder() / "renders").glob("*.png")}
    for n in ROUNDS:
        if any(states[j] == "done" and j not in here for r in subjects.values() for j in r[n]):
            tool(kind, "fetch", "--round", n)
    here = {p.stem for p in (kind.folder() / "renders").glob("*.png")}
    refused = {(m.group(1), int(m.group(2))) for p in (kind.folder() / "specs").glob("*.refused")
               if (m := re.fullmatch(r"(.+)\.r(\d+)", p.stem))}
    return plan(subjects, verdicts(D.RUNS), here, {j for j, st in states.items() if st != "absent"}, refused, denied)


def _run_tool(kind: Kind, *args) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(kind.tool), *map(str, args)], capture_output=True, text=True,
                       timeout=6 * 3600)        # hang guard: the longest call judges four sets, 1-3 min each
    if r.returncode not in (0, 1):
        print(f"  {kind.name} {args[0]} rc {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.returncode, r.stdout + r.stderr


def tool(kind: Kind, *args) -> str:
    return _run_tool(kind, *args)[1]


def gate_said(kind: Kind, subject: str, said: str) -> bool:
    """Whether the driver's size gate refused this set (worn gear: NOT SENT; heads: GATE FLAG)."""
    return bool(re.search(rf"^{re.escape(kind.arg(subject))}\b.*(NOT SENT|GATE FLAG)", said, re.M))


def spec(kind: Kind, todo: list) -> tuple[list, list]:
    """Fit the sets; (subjects with a fresh spec, subjects whose fit the code gate refused). A set the tool failed on is in
    neither: it is named, and its drawing is not made again for a fault of ours."""
    good, refused = [], []
    for n in sorted({n for _, n in todo}):
        mine = [s for s, k in todo if k == n]
        rc, said = _run_tool(kind, "spec", "--round", n, *[kind.arg(s) for s in mine])
        for s in mine:
            p = kind.folder() / "specs" / f"{s}.spec.json"
            fresh = p.is_file() and json.loads(p.read_text())["candidate"] == f"r{n}"
            if fresh:
                (kind.folder() / "specs" / f"{s}.r{n}.refused").unlink(missing_ok=True)
                good.append((s, n))
            elif rc == 0 or gate_said(kind, s, said):
                refused.append((s, n))
            else:
                print(f"  {kind.name} {s} r{n} NOT FITTED (a fault of the tool): {said.strip()[-300:]}")
    return good, refused


def install(kind: Kind, runs: list) -> int:
    """Install the ACCEPTs of the runs; the number of pictures that did not go in (each is printed)."""
    bad = 0
    for run in runs:
        rc, out = _run_tool(kind, "install", *(("--run-id", run) if kind.name == "heads" else (run,)))
        found = 0
        for line in out.splitlines():
            if "NOT INSTALLED" in line or re.search(r"\brc [1-9]", line):
                print("  " + line[:300])
                found += 1
        if rc != 0 and not found:
            tail = out.strip().splitlines()
            print(f"  {kind.name} install {run} rc {rc}: {tail[-1][:300] if tail else ''}")
            found = 1
        bad += found
    return bad


def spread(sets: list, at_once: int) -> list[list]:
    """`sets` in judge processes: no more than PER_RUN in one, and as many processes as may work at once before one takes a
    second set (a judge reads its sets one after the other, about 3 minutes each: 3 sets in one process took 9)."""
    n = min(len(sets), max(at_once, -(-len(sets) // PER_RUN)))
    return [sets[i::n] for i in range(n)]


def cmd_run(a) -> int:
    room, stamp, bad = a.sets, time.strftime("%Y%m%d_%H%M"), 0
    for kind in (k for k in KINDS if a.only in (None, k.name)):
        judge, refile, stuck, waiting = ready(kind)
        bad += install(kind, sorted({run for _, run in waiting}))
        good, refused = spec(kind, judge[:max(room, 0)])
        room -= len(good)
        prefix = PREFIX[kind.name]
        chunks = spread(good, a.at_once)
        runs = [f"{prefix}_{stamp}_{i + 1}" for i in range(len(chunks))]
        with ThreadPoolExecutor(a.at_once) as pool:
            list(pool.map(lambda x: tool(kind, "judge", "--run-id", x[0], *[kind.arg(s) for s, _ in x[1]]), zip(runs, chunks)))
        said = verdicts(D.RUNS)
        got = {(s, n): said.get((s, n), {}) for s, n in good}
        bad += install(kind, [run for run in runs if any(r.get("run") == run and r["decision"] == "ACCEPT" for r in got.values())])
        refile += [(s, n + 1, r["run"]) for (s, n), r in got.items() if r.get("decision") == "REGEN" and n + 1 in ROUNDS]
        for n, run in sorted({(n, run) for _, n, run in refile}):
            out = tool(kind, "file", "--round", n, "--from-run", run, *[kind.arg(s) for s, k, u in refile if (k, u) == (n, run)])
            for line in out.splitlines():
                if line.startswith("ERROR"):        # a refused row would come back on every run and never be drawn
                    print("  " + line[:400])
                    bad += 1
        for s, n in refused:
            if n + 1 in ROUNDS:
                fix = REFUSAL_FIX.get(kind.name)
                tool(kind, "file", "--round", n + 1, *(("--fix", fix) if fix else ()), kind.arg(s))
            else:
                (kind.folder() / "specs").mkdir(parents=True, exist_ok=True)
                (kind.folder() / "specs" / f"{s}.r{n}.refused").write_text("")
        if kind.name in ("heads", "droids") and (waiting or any(r.get("decision") == "ACCEPT" for r in got.values())):
            print("  " + tool(kind, "wire").strip().replace("\n", "\n  "))
        if kind.name == "heads" and (waiting or any(r.get("decision") == "ACCEPT" for r in got.values())):
            # a species that got its first own head: its icons are cut from it, then its xenotypes wear it
            for args in (("species_icons.py", "install"), ("species_heads_own.py", "wire")):
                r = subprocess.run([sys.executable, str(HERE / args[0]), args[1]], capture_output=True, text=True, cwd=D.REPO,
                                   timeout=6 * 3600)       # hang guard: at most 120 icons of a few seconds each
                print("  " + (r.stdout + r.stderr).strip()[-900:].replace("\n", "\n  "))
                bad += r.returncode != 0
        tally = {}
        for r in got.values():
            tally[r.get("decision", "UNMEASURED")] = tally.get(r.get("decision", "UNMEASURED"), 0) + 1
        print(f"{kind.name}: judged {len(good)} {tally}; fit refused {[s for s, _ in refused]}; refiled {len(refile)}; "
              f"still to judge {len(judge) - len(good) - len(refused)}; escalated {stuck}", flush=True)
    return 1 if bad else 0


def pick_of(answer: str, rounds: list) -> int | None:
    """The round a ruling picks, 0 for the old picture, None when the answer is no ruling."""
    for m in re.finditer(r"\{[^{}]*\}", answer or ""):
        try:
            pick = str(json.loads(m.group(0)).get("pick"))
        except ValueError:
            continue
        if pick == "keep":
            return 0
        if re.fullmatch(r"r\d", pick) and int(pick[1]) in rounds:
            return int(pick[1])
    return None


RULING_ASK = """You are the art judge for a RimWorld mod of Star Wars peoples and gear. You did not make this art. {what}
It should look like: {desc}
The sheet's top row is the OLD picture (a borrowed one the mod wants to replace); each row below is one drawn round (r1, r2 ...)
in the views front, side, back. A set is greyscale where the game tints it.{canon} Each round was sent back for faults; the last
review of each says:
{faults}
Three rounds are spent. Decide what the player should see from now on: the best round, if it reads clearly as the right thing at
RimWorld size and is a better picture than the old one in spite of its faults, or "keep" when every round is wrong in a way a
player would notice (the wrong species or object, a view facing the wrong way, views that do not match, a hole or a cut edge).
Answer with one JSON object only: {{"pick": "r1" | "r2" | "r3" | "keep", "why": "<one sentence>"}}"""


def kept_fit(kind: Kind, subject: str, rnd: int) -> list:
    """Copies of the fitted views of this round: the next round's fit writes over them."""
    keep = kind.folder() / "rulings" / "fitted" / f"{subject}_r{rnd}"
    keep.mkdir(parents=True, exist_ok=True)
    return [Path(shutil.copy(kind.folder() / "specs" / "fitted" / subject / f"{subject}_{f}.png", keep / f"{f}.png")) for f in D.FACINGS]


def ruling_sheet(kind: Kind, s: dict, rounds: list, out: Path, shown: dict | None = None) -> Path:
    """The old picture and every drawn round, one row each, on a mid ground colour. `shown` {round: pictures on the game's canvas}: these keep
    their size beside each other. Cropped to their own edges, a few stray specks made one view half as big as the others, and three species
    were refused for a fault of this sheet (2026-12-25)."""
    from PIL import Image, ImageDraw
    if kind.name == "heads":
        old = [D.TEX / f"{s['tex']}_{f}.png" for f in D.FACINGS]
    elif kind.name == "droids":
        old = [R.pictures(s).get(f) for f in R.FACINGS]
    elif kind.name == "worn":
        pics = W.pictures(s)
        old = [pics.get(("Male" if s["kind"] == "body" else "", f)) for f in W.FACINGS]
    else:
        old = [C.shipped(s)]
    rows = [("OLD", old)] + [(f"r{n}", (shown or {}).get(n) or [kind.folder() / "renders" / f"{j}.png" for j in kind.ids(s, n)]) for n in rounds]
    whole = {p for r in (shown or {}).values() for p in r} | ({p for p in old if p} if shown else set())
    cell = 360
    im = Image.new("RGB", (cell * max(len(r) for _, r in rows) + 60, cell * len(rows)), (132, 118, 92))
    d = ImageDraw.Draw(im)
    for y, (name, row) in enumerate(rows):
        d.text((8, y * cell + cell // 2), name, fill=(255, 255, 255))
        for x, p in enumerate(row):
            if p is None or not p.is_file():
                continue
            a = Image.open(p).convert("RGBA")
            if p not in whole and (box := a.getchannel("A").getbbox()):
                a = a.crop(box)
            k = (cell - 20) / max(a.size)
            a = a.resize((max(1, round(a.width * k)), max(1, round(a.height * k))), Image.LANCZOS)
            im.paste(a, (60 + x * cell + (cell - a.width) // 2, y * cell + (cell - a.height) // 2), a)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    return out


def fits(kind: Kind, subject: str, rnd: int) -> bool:
    """Fit one round again; True when the size gate lets it through (its spec is then the set's current one)."""
    p = kind.folder() / "specs" / f"{subject}.spec.json"
    tool(kind, "spec", "--round", rnd, kind.arg(subject))
    return p.is_file() and json.loads(p.read_text())["candidate"] == f"r{rnd}"


def rule_one(kind: Kind, s: dict, subject: str) -> tuple[int | None, str, str | None]:
    """(round picked, 0 = keep the old picture, None = no ruling; the judge's answer; the judge). Only rounds that fit are shown."""
    said = verdicts(D.RUNS)
    rounds, shown = [], {}
    for n in ROUNDS:
        if all((kind.folder() / "renders" / f"{j}.png").is_file() for j in kind.ids(s, n)) and fits(kind, subject, n):
            rounds.append(n)
            if kind.name == "heads":        # the pictures as the game would show them: each view fitted to one skull size
                shown[n] = kept_fit(kind, subject, n)
    if not rounds:
        return 0, "no drawn round passes the size gate", "the size gate"
    faults = []
    for n in rounds:
        found = ((said.get((subject, n)) or {}).get("regen") or {}).get("request", {}).get("edits", [])
        faults.append(f"r{n}: " + ("; ".join(f"{e['finding']}: {e['change']}" for e in found) or "refused by the size gate, not reviewed"))
    sp = D.SPECIES.get(s.get("species"), {})
    canon = R.CANON / sp["canon"] / sp["ref"] if sp.get("ref") else R.canon_picture(s) if kind.name == "droids" else None
    what = {"heads": f"The set is the head of a {s.get('species')}.", "weapons": f"The picture is a weapon: {s.get('label')}.",
            "items": f"The picture is one item as it lies on the ground: {s.get('label')}.",
            "droids": f"The set is a droid, one whole figure: {s.get('label')}.",
            "worn": f"The set is a piece of worn clothing or armour, empty, as the game lays it over a pawn: {s.get('label')}."}[kind.name]
    desc = {"heads": lambda: sp.get("text"), "droids": lambda: R.words(s), "weapons": lambda: C.text_for(s["key"]), "items": lambda: I.words(s), "worn": lambda: s["desc"]}[kind.name]()
    ask = RULING_ASK.format(what=what, desc=desc, faults="\n".join(faults),
                            canon=" The second image is the canon reference." if canon else "")
    if s.get("own"):
        ask += "\nThe row OLD is empty: today this species wears a plain human head with a few borrowed cartoon parts (ears, a nose, horns) laid on it."
    sheet = ruling_sheet(kind, s, rounds, kind.folder() / "rulings" / f"{subject}.png", shown)
    try:
        said = PJ.ask(ask, [sheet, *([canon] if canon else [])], name=f"ruling on {subject}")
    except PJ.NotJudged as e:
        return None, f"no judge ran: {e}"[-600:], None
    return pick_of(said, rounds), said.strip()[-1500:], f"picture_judge.py: {said.provider} {said.model}"


def cmd_rule(a) -> int:
    bad = 0
    for kind in KINDS:
        known = {kind.subject(s): s for s in kind.sets()}
        todo = [x for x in ready(kind)[2] if not a.subjects or x in a.subjects]
        ruled = {p.stem for p in RULINGS.glob("*.json") if json.loads(p.read_text())["pick"] == "keep"}
        todo = [x for x in todo if x not in ruled]
        with ThreadPoolExecutor(a.at_once) as pool:
            answers = list(pool.map(lambda x: rule_one(kind, known[x], x), todo))
        for subject, (pick, answer, judge) in zip(todo, answers):
            if pick is None:
                print(subject, "NO RULING:", answer[-300:])
                bad += 1
                continue
            s = known[subject]
            RULINGS.mkdir(parents=True, exist_ok=True)
            rf = RULINGS / f"{subject}.json"
            rf.write_text(json.dumps(dict(subject=subject, pick=f"r{pick}" if pick else "keep", ruling=answer,
                                          judge=judge), indent=1) + "\n")
            print(subject, "ruled", f"r{pick}" if pick else "keep the old picture")
            if not pick:
                continue
            if not fits(kind, subject, pick):
                print(subject, "NOT INSTALLED: the size gate refuses the ruled round")
                bad += 1
                continue
            sp = json.loads((kind.folder() / "specs" / f"{subject}.spec.json").read_text())
            if kind.name == "heads":
                rc, out = _run_tool(kind, "install", "--ruled", f"{subject}={D.job_base(s, pick)}", "--ruling",
                                    rf.relative_to(D.REPO).as_posix())
                print("  " + out.strip()[-300:])
                bad += rc != 0
            else:
                vf = D.DELEGATED / dt.date.today().isoformat() / f"{subject}__ruled_r{pick}.json"
                vf.parent.mkdir(parents=True, exist_ok=True)
                vf.write_text(json.dumps(dict(subject=subject, decision=D.RULED_DECISION, artpipe_job=sp["artpipe_job"],
                                              ruling=rf.relative_to(D.REPO).as_posix(), pictures=sp["pictures"]), indent=1) + "\n")
                bad += not W.install_set(subject, s, sp, vf, {"worn": W, "weapons": C, "droids": R, "items": I}[kind.name].install_plan, False)
        if kind.name in ("heads", "droids") and todo:
            print("  " + tool(kind, "wire").strip().replace("\n", "\n  "))
    return 1 if bad else 0


def cmd_plan(a) -> int:
    for kind in (k for k in KINDS if a.only in (None, k.name)):
        judge, refile, stuck, waiting = ready(kind)
        print(f"{kind.name}: to judge {judge}\n  to refile {refile}\n  escalated {stuck}\n  accepted, not installed {waiting}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    only = dict(choices=[k.name for k in KINDS], default=None, help="this kind alone: another worker takes the others today")
    pl = sub.add_parser("plan")
    pl.add_argument("--only", **only)
    pl.set_defaults(fn=cmd_plan)
    p = sub.add_parser("run")
    p.add_argument("--only", **only)
    p.add_argument("--sets", type=int, default=48)
    p.add_argument("--at-once", type=int, default=4)
    p.set_defaults(fn=cmd_run)
    r = sub.add_parser("rule")
    r.add_argument("subjects", nargs="*")
    r.add_argument("--at-once", type=int, default=4)
    r.set_defaults(fn=cmd_rule)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
