"""Shared parts of the 2026-11-29 FlowWorks next-art run (item RIMMANDRAKE_DRAW_FLOWWORKS_NEXT_ART_SHEETS_HE_ORDERED_NOW).

The owner's order, about 4:05 PM PST 2026-11-29: "Launch all new art needed for FlowWorks at this time."
Pictures and pick sheets only: nothing here writes the mod's Textures tree, a def or C#.

    codex_many(jobs)   draw several pictures through Codex $imagegen at once (each call queues on the door's slots),
                       in the foreground of the caller; a job whose raw PNG exists is skipped.
"""
from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
FW = REPO / "src/RimMandrake/FlowWorks"
TEX = FW / "Textures"
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils"))
import art_job_name  # noqa: E402
import image_skills  # noqa: E402

ITEM = "RIMMANDRAKE_DRAW_FLOWWORKS_NEXT_ART_SHEETS_HE_ORDERED_NOW"
STYLE = ("Painterly-realistic RimWorld mod art: a few bold readable shapes, value and colour contrast carry the "
         "silhouette, soft overhead light, no drawn outline or keyline. ")


def codex_one(out: Path, prompt: str, images: list[Path] | None = None, *,
              job_name: str | None = None) -> tuple[str, int]:
    script = image_skills.require(image_skills.CODEX_IMAGE)
    out.parent.mkdir(parents=True, exist_ok=True)
    name = job_name or art_job_name.from_out_path(out, ticket=ITEM)
    art_job_name.write_item_txt(out.parent, name)
    cmd = [sys.executable, str(script), "edit" if images else "generate", "--out", str(out), "--prompt", prompt,
           "--job-name", name, "--force"]
    for im in images or []:
        cmd += ["--image", str(im)]
    env = dict(os.environ)
    env["RM_ART_JOB_NAME"] = name
    log = out.with_suffix(".log")
    with open(log, "w") as fh:
        rc = subprocess.call(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env)
    return out.name, rc


def codex_many(jobs: dict[str, tuple], raw: Path, only: list[str] | None = None, workers: int = 5) -> dict[str, int]:
    """jobs: name -> (prompt, [reference images]). Draws each missing raw/<name>.png; returns name -> rc."""
    jobs = {n: ((j,) if isinstance(j, str) else tuple(j)) for n, j in jobs.items()}
    todo = [n for n in jobs if (only is None or n in only) and not (raw / f"{n}.png").exists()]
    res = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {n: ex.submit(codex_one, raw / f"{n}.png", jobs[n][0], jobs[n][1] if len(jobs[n]) > 1 else None)
                for n in todo}
        for n, f in futs.items():
            res[n] = f.result()[1]
            print(f"{n}: rc={res[n]} exists={(raw / f'{n}.png').exists()}", flush=True)
    return res


OPTIONS = [["A", "use option A"], ["B", "use option B"], ["C", "use option C"], ["D", "use option D"],
           ["ship", "keep what ships now"], ["redraw", "none of these: redraw it"]]


def make_sheet(name: str, label: str, lead: str, rows: dict, explain: str, options=None) -> int:
    """One gated pick sheet through art_sheet.py --subjects (true scale, the scaled-review gate).
    rows: def -> {"refs": [(png path, (w, h) cells, source text)], "prefill", "why", "context"}. Writes
    <group folder>/<name>.references.json and .question.json beside the pictures; returns art_sheet's exit code."""
    import json
    refs = {d: [{"path": str(Path(p).resolve().relative_to(REPO)),
                 "size": {"drawSize": list(sz), "footprint": list(sz), "source": src}} for p, sz, src in r["refs"]]
            for d, r in rows.items()}
    q = {"key": "pick", "label": "Which picture should this use?", "explain": explain,
         "options": options or OPTIONS,
         "rows": {d: {"prefill": r["prefill"], "why": r["why"], "context": r["context"]} for d, r in rows.items()}}
    rp, qp = HERE / f"{name}.references.json", HERE / f"{name}.question.json"
    rp.write_text(json.dumps(refs, indent=1) + "\n")
    qp.write_text(json.dumps(q, indent=1) + "\n")
    cmd = [sys.executable, str(REPO / "src/RimMandrake/Utils/art/art_sheet.py"), "--subjects", *rows.keys(),
           "--name", name, "--label", label, "--lead", lead, "--references", str(rp), "--question", str(qp),
           # every row asks about new pictures beside art he already ruled (kept): show it open, never collapsed
           "--reopen", *rows.keys()]
    return subprocess.call(cmd, cwd=str(REPO))


def fill_prereview(name: str, caught: str, notes: dict, date: str = "2026-11-29") -> None:
    """Fill the pre-review record that `prereview.py init` wrote: notes = row -> (verdict, note)."""
    import json
    p = REPO / "Transient/biome_ffar" / f"{name}_sheet_{date}.prereview.json"
    d = json.loads(p.read_text())
    d["caught"] = caught
    for row, (v, note) in notes.items():
        d["rows"][row]["verdict"] = v
        d["rows"][row]["note"] = note
    left = [r for r, x in d["rows"].items() if x["verdict"] == "TODO"]
    if left:
        raise SystemExit(f"{name}: rows still TODO: {left}")
    p.write_text(json.dumps(d, indent=1) + "\n")
