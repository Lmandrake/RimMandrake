#!/usr/bin/env python3
"""biome_art_rounds.py — take the finished drawings of a donor_regen_jobs.py list the rest of the way: a second judge, then
the install of what it keeps, then the redraw of what it sends back. auto_judge.py reads only fauna and facing jobs, so
498 drawn plants, items, grounds and icons waited unread from October to December (171 of them were deleted at 14 days).

    biome_art_rounds.py state   --jobs jobs.json                     each row: DRAWN / QUEUED / FAILED / LOST / UNFILED
    biome_art_rounds.py judge   --jobs jobs.json --name N [--at-once 4] [--only SUBSTR] [--limit R]
        -> infrastructure/state/delegated/<date>/biome_art_<N>.json, resumable: a judged picture is not asked again
    biome_art_rounds.py redraw  --jobs jobs.json --verdict FILE... --out rows.json
        -> fill_queue.py rows, the next version of every REDO (with the judge's fix) and of every LOST row
    biome_art_rounds.py kept    --verdict FILE... --out ids.json     the drawings that the judge's last look keeps
    then: bulk_accept_renders.py plan --jobs ids.json ; bulk_accept_renders.py apply --verdict FILE

A row is a def's picture with all its facings; it is judged whole, and one bad facing sends the row back. The judge is
picture_judge.py (Gemini, then Claude); Codex draws and never judges. A question that gets no answer leaves its rows
unjudged: they are asked again by the next call."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import bulk_accept_renders as BA  # noqa: E402

REPO = BA.REPO
CANON = REPO / "design/RimStarWars/canon_references"
BRIEF = "design/RimMandrake/art_judge_brief.md"
PER_ASK = 6             # rows of one question: a lost answer loses six rows, and six panels still read at full size
ROUNDS = 3              # drawings of one row before it goes to the list of rows for the user
GROUND = (132, 118, 92)
ASK = """You are the art judge for a RimWorld mod about a desert world. You did not make this art. Judge each numbered subject
below from its picture panel, which has the same number.
A panel shows, left to right: each new drawing large; the same drawing small, as the player sees it at normal zoom, beside a
grey bar that is one person tall; and, where there is one, OLD: the borrowed picture that it replaces. OLD is no target.
Judge the new drawing only by these rules:
B1: painterly vanilla-RimWorld style: a believable painted thing, not a flat cartoon, a photograph or a 3D toy.
B1a: no drawn black outline round the shape. Dark natural edges are fine.
B2: at the small size it reads as a few bold shapes, clearly apart from the ground.
C1: a north view shows the back (no face, no eyes); a south view faces the viewer; an east view is a side view.
C2: the views of one subject are the same thing in the same size and colours.
D3: whole inside the frame, not cut off at an edge, not a small thing lost in an empty frame.
D4: one subject, no backdrop, no halo, no ground patch or scenery that the description does not name.
E4: it is the thing that its description names: a player would believe that this is that thing.
T1 (a ground texture only, shown as four tiles side by side): no visible seam, border, vignette or single feature that
repeats as an obvious pattern; it reads as ground. B1a, B2, C1, C2, D3 and D4 do not apply to a ground texture.
S1 (a subject with "must show" lines only): each must-show line that a sprite can show is there.
REDO needs a fault that a player would notice, and it names the rule. A wish for something finer is KEEP.

{subjects}

Answer with one JSON array only, one object for each subject, in order:
[{{"n": 1, "verdict": "KEEP" or "REDO", "violated": "<rule id, or null>", "seen": "<what you see, one sentence>",
"fix": "<for REDO: one sentence that tells the artist what to draw instead, stated as what is there, or null>"}}]"""


def ids_of(row: dict) -> list[str]:
    return [f"{row['id']}_{f}" for f in row["facings"]] if row.get("facings") else [row["id"]]


def versions(row: dict) -> list[dict]:
    """The row as each round files it: _v1, _v2, _v3, at whichever round the list starts."""
    return [dict(row, id=re.sub(r"_v\d+$", f"_v{n}", row["id"])) for n in range(1, ROUNDS + 1)]


def pictures(idx) -> dict:
    """job id -> its picture: _artsrc first, else the art store."""
    out = {j: p for j, p in BA.stored_renders(idx).items() if p.is_file()}
    for d in (BA.ART / "_artsrc").iterdir():
        p = d / f"{d.name}.png"
        if p.is_file():
            out[d.name] = p
    return out


def queue() -> dict:
    out = {}
    for st in ("failed", "done", "active", "pending"):          # the later one wins: a job filed again is in flight
        for f in (BA.ART / st).iterdir():
            if f.name.endswith(".json") and not f.name.endswith(".manifest.json"):
                out[f.stem] = st
    return out


def state_of(row: dict, q: dict, pics: dict) -> tuple[str, dict]:
    """(state, the newest version of the row that was filed)."""
    filed = [v for v in versions(row) if any(i in q for i in ids_of(v))]
    if not filed:
        return "UNFILED", row
    v, ids = filed[-1], ids_of(filed[-1])
    sts = {q.get(i) for i in ids}
    if sts & {"pending", "active"}:
        return "QUEUED", v
    if sts == {"done"}:
        return ("DRAWN" if all(i in pics and pics[i].is_file() for i in ids) else "LOST"), v
    return "FAILED", v


def fit(im: Image.Image, w: int, h: int) -> Image.Image:
    k = min(w / im.width, h / im.height)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def panel(row: dict, pics: list[Path], old: Path | None, out: Path) -> Path:
    ims, C = [Image.open(p).convert("RGBA") for p in pics], 340
    if row["kind"] == "terrain":
        t = ims[0].resize((C, C), Image.LANCZOS)
        im = Image.new("RGB", (2 * C, 2 * C))
        for x in (0, C):
            for y in (0, C):
                im.paste(t, (x, y), t)
    else:
        cells = float(row.get("drawsize") or 1)
        px = max(12, round(40 * min(cells, 8)))                     # 40 px a cell: a person is 40 px tall
        cols = len(ims) * C + 60 + len(ims) * (px + 16) + (C if old else 0)
        im = Image.new("RGB", (cols, max(C, px) + 24), GROUND)
        d, x = ImageDraw.Draw(im), 0
        names = row.get("facings") or [""]
        for a, n in zip(ims, names):
            b = fit(a, C - 16, C - 16)
            im.paste(b, (x + (C - b.width) // 2, 20 + (C - b.height) // 2), b)
            d.text((x + 6, 4), f"NEW {n}", fill=(255, 255, 255))
            x += C
        d.rectangle((x + 20, 24, x + 32, 64), fill=(150, 150, 150))
        x += 56
        for a in ims:
            b = fit(a, px, px)
            im.paste(b, (x, 24), b)
            x += px + 16
        if old:
            b = fit(Image.open(old).convert("RGBA"), C - 60, C - 60)
            im.paste(b, (x + 20, 30), b)
            d.text((x + 6, 4), "OLD (borrowed)", fill=(255, 255, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    return out


def old_picture(row: dict) -> Path | None:
    d = (row.get("install_to") or "").replace("{facing}", (row.get("facings") or [""])[0])
    for p in ([REPO / d, REPO / d.replace("/Textures/", "/Textures/StandIn/")] if d else []):
        if p.is_file():
            return p
    return None


def words(row: dict, n: int) -> str:
    must = ""
    if row.get("canon"):
        t = (CANON / row["canon"] / "description.md").read_text(errors="replace")
        m = re.search(r"^## Must show\s*\n(.*?)(?=^## |\Z)", t, re.S | re.M)
        must = "\n   Must show: " + re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    return (f"{n}. {row['target_def']} ({row['kind']}, drawn {row.get('drawsize') or 1} cells large). It was asked for as: "
            f"{re.sub(r'[ ]+', ' ', row['prompt'])[:900]}{must}")


def answers(text: str, n: int) -> dict:
    """{subject number: its verdict}; a malformed or missing one is absent, never a KEEP."""
    m = re.search(r"\[.*\]", text, re.S)
    try:
        got = json.loads(m.group(0)) if m else []
    except ValueError:
        got = []
    return {a["n"]: a for a in got if isinstance(a, dict) and a.get("n") in range(1, n + 1)
            and (a.get("verdict") == "KEEP" or a.get("verdict") == "REDO" and a.get("violated") and a.get("fix"))}


def cmd_state(a) -> int:
    rows, q = json.loads(a.jobs.read_text())["rows"], queue()
    pics, n = pictures(BA.A.Index()), {}
    for r in rows:
        s, v = state_of(r, q, pics)
        n.setdefault((s, r["kind"]), []).append(v["id"])
    for (s, k), v in sorted(n.items()):
        print(f"{s:8} {k:9} {len(v):4}  {', '.join(v[:3])}")
    return 0


def cmd_judge(a) -> int:
    import picture_judge as PJ
    rows, q = json.loads(a.jobs.read_text())["rows"], queue()
    pics = pictures(BA.A.Index())
    out = REPO / "infrastructure/state/delegated" / dt.date.today().isoformat() / f"biome_art_{a.name}.json"
    rec = json.loads(out.read_text()) if out.is_file() else dict(
        judge_model="picture_judge.py", brief=f"{BRIEF}@" + subprocess.run(
            ["git", "-C", str(REPO), "log", "-1", "--format=%h", "--", BRIEF], capture_output=True, text=True, timeout=120).stdout.strip(),
        subject=f"finished drawings that replace borrowed or placeholder pictures of the biomes ({a.name})",
        item=a.item, verdicts=[])
    seen = {v["sha256"] for p in (REPO / "infrastructure/state/delegated").glob("*/biome_art_*.json")
            for v in json.loads(p.read_text())["verdicts"]}
    todo, undrawn = [], {}
    for r in rows:
        if a.only and a.only not in json.dumps([r.get("install_to"), r["target_def"], r.get("why")]):
            continue
        s, v = state_of(r, q, pics)
        if s != "DRAWN":
            undrawn.setdefault(s, []).append(v["id"])
            continue
        files = [BA.wrapped(pics[i], v) for i in ids_of(v)]
        shas = [BA.sha_of(p) for p in files]
        if not set(shas) <= seen:
            todo.append((v, files, shas))
    todo = todo[:a.limit]
    work = BA.ART.parent / "art/biome_art_rounds" / a.name
    batches = [todo[i:i + PER_ASK] for i in range(0, len(todo), PER_ASK)]
    print(f"{len(todo)} rows to judge in {len(batches)} questions", flush=True)

    def one(batch):
        panels = [panel(v, f, old_picture(v), work / f"{v['id']}.png") for v, f, _ in batch]
        ask = ASK.format(subjects="\n".join(words(v, i) for i, (v, _, _) in enumerate(batch, 1)))
        try:
            said = PJ.ask(ask, panels, name="judge of biome art")
        except PJ.NotJudged as e:
            return batch, {}, str(e)[-200:]
        return batch, answers(said, len(batch)), f"{said.provider} {said.model}"

    lost = 0
    with ThreadPoolExecutor(a.at_once) as pool:
        for batch, got, who in pool.map(one, batches):
            for i, (v, files, shas) in enumerate(batch, 1):
                g = got.get(i)
                if not g:
                    lost += 1
                    continue
                for job, sha in zip(ids_of(v), shas):
                    rec["verdicts"].append(dict(job=job, row=v["id"], picture=v["target_def"], sha256=sha, verdict=g["verdict"],
                                                violated=g.get("violated"), seen=g.get("seen"), redo_brief=g.get("fix"), judge=who))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
            print(who[:80], {v["target_def"]: got.get(i, {}).get("verdict", "NO ANSWER") for i, (v, _, _) in enumerate(batch, 1)},
                  flush=True)
    keep = {v["row"] for v in rec["verdicts"] if v["verdict"] == "KEEP"}
    redo = {v["row"] for v in rec["verdicts"] if v["verdict"] == "REDO"}
    print(f"{out.relative_to(REPO)}: rows KEEP {len(keep)}, REDO {len(redo)}, no answer {lost}, not drawn {sum(map(len, undrawn.values()))}")
    for s, ids in sorted(undrawn.items()):
        print(f"  {s}: {', '.join(ids)}")
    return 1 if lost or undrawn else 0


def latest(files: list[Path]) -> dict:
    """row -> its verdicts (one a drawing) in the last file that judged it: a healed ground is looked at again."""
    out = {}
    for p in files:
        rec = {}
        for v in json.loads(p.read_text())["verdicts"]:
            rec.setdefault(v["row"], {})[v["job"]] = v              # a drawing judged twice in one file: the later look
        out.update({row: list(js.values()) for row, js in rec.items()})
    return out


def cmd_kept(a) -> int:
    ids = sorted({v["job"] for vs in latest(a.verdict).values() if all(v["verdict"] == "KEEP" for v in vs) for v in vs})
    a.out.write_text(json.dumps(ids))
    print(f"{len(ids)} kept drawings -> {a.out}")
    return 0


def cmd_redraw(a) -> int:
    rows, q = json.loads(a.jobs.read_text())["rows"], queue()
    pics = pictures(BA.A.Index())
    said = {k: vs[0] for k, vs in latest(a.verdict).items() if vs[0]["verdict"] == "REDO"}
    out, spent = [], []
    for r in rows:
        s, v = state_of(r, q, pics)
        if s == "LOST" or v["id"] in said and s == "DRAWN":
            n = int(re.search(r"_v(\d+)$", v["id"]).group(1)) + 1
            if n > ROUNDS:
                spent.append(v["id"])
                continue
            new = {k: x for k, x in versions(r)[n - 1].items() if not k.startswith("_") and k not in ("kind", "biomes", "why")}
            if v["id"] in said:
                new["prompt"] += " " + said[v["id"]]["redo_brief"].strip()
            out.append(new)
    a.out.write_text(json.dumps(out, indent=1))
    print(f"{len(out)} rows ({sum(len(ids_of(r)) for r in out)} drawings) -> {a.out}; {len(spent)} spent their {ROUNDS} "
          f"rounds: {spent}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("state", cmd_state), ("judge", cmd_judge), ("redraw", cmd_redraw), ("kept", cmd_kept)):
        p = sub.add_parser(name)
        p.add_argument("--jobs", type=Path, required=name != "kept")
        p.set_defaults(fn=fn)
        if name == "judge":
            p.add_argument("--name", required=True)
            p.add_argument("--item", default="RIMMANDRAKE_REGENERATE_THE_DONOR_AND_MISSING_ART_OF_EVERY")
            p.add_argument("--at-once", type=int, default=4)
            p.add_argument("--only")
            p.add_argument("--limit", type=int)
        if name in ("redraw", "kept"):
            p.add_argument("--verdict", type=Path, nargs="*", default=[])
            p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
