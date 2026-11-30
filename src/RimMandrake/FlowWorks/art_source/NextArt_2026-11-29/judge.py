"""The art judge of this run: GPT through gpt_consult.py (codex exec), a model that made none of these pictures, with the
pictures attached, against the owner's words, his walk pictures and design/RimMandrake/art_judge_brief.md.

FlowWorks has no Star Wars setting, so canon (brief section A) does not apply: the judge is told so. Each verdict file
goes to infrastructure/state/delegated/2026-11-29/flowworks_next_art_<group>.json; a later round on the same group is kept
under earlier_rounds.

    judge(group, subject, owner_words, candidates, references, extra="") -> verdict dict | None
        candidates: [(name, what it is, [image paths])]; references: [(what it is, image path)]
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import common as C

OUTDIR = C.REPO / "infrastructure/state/delegated/2026-11-29"
BRIEF = C.REPO / "design/RimMandrake/art_judge_brief.md"

ASK = """You are a fresh art judge. You did not make these pictures. Read the inlined art judge brief
(art_judge_brief.md) and judge against it and against the owner's words below. The subject is FlowWorks, a RimWorld mod
with no Star Wars setting: brief section A (canon) does not apply and there is no canon library for it.

Subject: {subject}

The owner's words on this subject (verbatim): "{owner}"

{extra}

Attached images, in order:
{images}

These are candidate pictures for a pick sheet the owner will choose from. Nothing is installed until he picks. For EACH
candidate decide KEEP, REDO or UNSURE: KEEP when it answers his words and has no flaw from the brief (a broken or
unreadable picture, a wrong camera, a missing alpha, a thing that contradicts his words, an object that is not what it
claims to be, a part floating or disconnected); REDO quotes the violated line, says what you SAW, and gives a one-line
redo_brief. Polish (a thing you would merely like better) is not a REDO: put it in notes. Then name your pick among the
KEEPs and why.

Answer with ONE JSON object and nothing else:
{{"verdicts": [{{"candidate": "<name>", "verdict": "KEEP|REDO|UNSURE", "violated": "<id or empty>",
"quote": "<the violated line or empty>", "seen": "<what you saw>", "redo_brief": "<or empty>", "notes": "<short>"}}],
"pick": "<name or empty>", "pick_why": "<one line>"}}"""


def play_copy(p: Path, ppc: int = 128) -> Path:
    """The picture at 32 px per cell (play zoom; brief: the judge is given the 32 px/cell copy)."""
    from PIL import Image
    out = C.HERE / "judge_panels" / (Path(p).stem + "_play.png")
    out.parent.mkdir(exist_ok=True)
    im = Image.open(p)
    k = ppc // 32
    im.resize((max(1, im.width // k), max(1, im.height // k)), Image.LANCZOS).save(out)
    return out


def alpha_view(p: Path) -> Path | None:
    """The picture over a checkerboard (brief: the judge sees the real alpha), or None when the picture is opaque."""
    from PIL import Image
    im = Image.open(p).convert("RGBA")
    if im.getchannel("A").getextrema()[0] == 255:
        return None
    out = C.HERE / "judge_panels" / (Path(p).stem + "_alpha.png")
    out.parent.mkdir(exist_ok=True)
    board = Image.new("RGBA", im.size)
    sq = max(4, min(im.size) // 16)
    for y in range(0, im.height, sq):
        for x in range(0, im.width, sq):
            board.paste((200, 200, 200, 255) if (x // sq + y // sq) % 2 else (140, 140, 140, 255), (x, y, x + sq, y + sq))
    board.alpha_composite(im)
    board.save(out)
    return out


def human_panel(p: Path, cells, ppc_out: int = 128) -> Path:
    """The picture at its true size in cells (w, h) at 128 px per cell, a vanilla human standing beside it (brief D1)."""
    from PIL import Image
    sys.path.insert(0, str(C.REPO / "src/RimMandrake/Utils/art"))
    import scale_panel
    hum, m, off = scale_panel.human_sprite(ppc_out)
    im = Image.open(p).convert("RGBA").resize((max(1, round(cells[0] * ppc_out)), max(1, round(cells[1] * ppc_out))),
                                              Image.LANCZOS)
    W, H = ppc_out + im.width + ppc_out // 4, max(im.height, ppc_out * 2)
    out = Image.new("RGBA", (W, H), (128, 104, 74, 255))
    out.alpha_composite(hum, (int(ppc_out / 2 - m / 2), int(H - ppc_out / 2 - m / 2 - off)))
    out.alpha_composite(im, (ppc_out + ppc_out // 8, H - im.height))
    q = C.HERE / "judge_panels" / (Path(p).stem + "_scale.png")
    q.parent.mkdir(exist_ok=True)
    out.save(q)
    return q


def judge(group: str, subject: str, owner: str, candidates, references, extra: str = "", ppc: int = 128) -> dict | None:
    """candidates: (name, what, [paths]) or (name, what, [paths], (w, h) cells of the first path). ppc: px per cell of the
    candidate pictures. Each candidate gets, unless given: a 32 px/cell play copy, the checkerboard alpha view of each
    picture with transparency, and (with cells) a true-scale panel beside a vanilla human."""
    full = []
    for c in candidates:
        n, w, ps = c[0], c[1], list(c[2])
        cells = c[3] if len(c) > 3 else None
        extra_ps = []
        if cells:
            extra_ps.append(human_panel(ps[0], cells))
        if not any(str(x).endswith("_play.png") for x in ps):
            extra_ps.append(play_copy(ps[0], ppc))
        for x in ps:
            if not str(x).endswith(("_alpha.png", "_play.png", "_scale.png")):
                a = alpha_view(x)
                if a:
                    extra_ps.append(a)
        full.append((n, w, ps + extra_ps))
    candidates = full
    imgs, desc = [], []
    for what, p in references:
        imgs.append(Path(p)); desc.append(f"REFERENCE (not judged): {what}")
    for name, what, paths in candidates:
        for p in paths:
            imgs.append(Path(p)); desc.append(f"candidate {name}: {what} [{Path(p).name}]")
    images = "\n".join(f"{i + 1}. {d}" for i, d in enumerate(desc))
    q = ASK.format(subject=subject, owner=owner, extra=extra, images=images)
    raw = C.HERE / "judge_raw" / f"gpt_{group}.txt"
    raw.parent.mkdir(exist_ok=True)
    cmd = [sys.executable, str(C.REPO / "src/RimMandrake/Utils/gpt_consult.py"), q, "-f", str(BRIEF), "--out", str(raw),
           "--timeout", "1800"]
    for p in imgs:
        cmd += ["-i", str(p)]
    rc = subprocess.call(cmd, stdout=subprocess.DEVNULL)
    if rc != 0 or not raw.exists():
        print(f"FAILED gpt_consult rc={rc}; no verdict written", file=sys.stderr)
        return None
    m = re.search(r"\{.*\}", raw.read_text(), re.S)
    try:
        v = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        v = None
    if not v or "verdicts" not in v:
        print(f"FAILED: no JSON verdict in {raw}", file=sys.stderr)
        return None
    sha = subprocess.run(["git", "-C", str(C.REPO), "rev-parse", "--short", "HEAD"], capture_output=True,
                         text=True).stdout.strip()
    rec = {"judge_model": "GPT via gpt_consult.py (codex exec, Linux side)", "brief": f"design/RimMandrake/art_judge_brief.md@{sha}",
           "subject": subject, "item": C.ITEM, "given": [str(p.relative_to(C.REPO)) if str(p).startswith(str(C.REPO))
                                                         else str(p) for p in imgs], **v}
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / f"flowworks_next_art_{group}.json"
    if out.exists():
        old = json.loads(out.read_text())
        rec["earlier_rounds"] = old.get("earlier_rounds", []) + [{k: old[k] for k in ("verdicts", "pick", "pick_why")
                                                                   if k in old}]
    out.write_text(json.dumps(rec, indent=1) + "\n")
    for x in v["verdicts"]:
        print(f"{x.get('candidate')}: {x.get('verdict')} {x.get('violated', '')} | {x.get('seen', '')[:160]}")
    print(f"pick: {v.get('pick')} - {v.get('pick_why')}")
    return rec
