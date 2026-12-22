#!/usr/bin/env python3
"""Run the automated art-evaluation pipeline (skill `rimworld-art-evaluation`) over a set of subjects.

Owner, 2026-10-23: *"Opus scores first. If it says good, auto-accept. If it says really bad, regen. If it says
weak/need a call, send to GPT. If GPT says strong accept, accept, otherwise regen."* The guards (policy-decided
severity, targeted GPT concerns, reason-driven regen with a 3-round cap, owner-kept art redrawn only with a revert record, catch items following
their living animal, every decision logged with prompt versions, model ids and image hashes) are in policy.py.

    python3 runner.py run --pilot RM_Huldu:C RM_HulduCatch:C:D --run-id e2e_20261023 --test
    python3 runner.py run --spec a.json b.json --run-id <id> [--record] [--file-regens]
    python3 runner.py regress [--run-id ID --max-new N]   # re-run the regression set (resumable, in parts)
    python3 runner.py brief RM_Huldu                 # write the departures brief for an invented creature

Reviewers: Opus = `claude -p` (Read tool only, cwd = the card directory), model from ART_EVAL_OPUS_MODEL, else
ANTHROPIC_DEFAULT_OPUS_MODEL, else the CLI alias `opus` (resolved by the CLI from the same environment; nothing
here names an account). The model id actually used is read back from the CLI's `modelUsage` and logged.
GPT = src/RimMandrake/Utils/gpt_consult.py with the images attached (its default model, CODEX_CONSULT_MODEL
overrides; the model is read back from its own log line). Regen prompt edits: `claude -p` on the sonnet rung.

Outputs: cards + raw replies under the agent storage root (art_eval/runs/<run-id>/); the decision log, summary and
regen jobs under infrastructure/state/art_eval/runs/<run-id>/ (committed). The decision log's `reviewer_raw`
stores exact Opus and GPT reply attempts in order (raw_reviews_missing_from_run_record). `--test` runs
never count toward production regen rounds, including after a series reset (test_run_spends_production_round),
or touch the delegated verdict files; `--record` writes
infrastructure/state/delegated/<date>/<subject>.json (delegation_policy §3).
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow"))  # rimflow/effort.py, appended: shadows nothing
import effort as EF  # noqa: E402  the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
import job_title as JT  # noqa: E402  the one title door (RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES)
import time
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cards as C  # noqa: E402
import policy as P  # noqa: E402

CLAUDE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "claude_routed.sh")  # the plan's account route (claude_routed.sh)

ROOT = P.ROOT
STATE = ROOT / "infrastructure/state/art_eval"
PROMPTS = P.REFS / "prompts"
GPT_CONSULT = ROOT / "src/RimMandrake/Utils/gpt_consult.py"


def storage_root() -> Path:
    """The machine's agent storage root (Lodestar agent_storage.py); fails by name if it cannot say."""
    env = os.environ.get("ART_EVAL_WORK")
    if env:
        return Path(env)
    r = subprocess.run([sys.executable, str(Path.home() / "dev/Lodestar/bin/lib/agent_storage.py")],
                       capture_output=True, text=True, timeout=30)
    if r.returncode or not r.stdout.strip():
        raise SystemExit("agent storage root unknown (agent_storage.py failed); set ART_EVAL_WORK")
    return Path(r.stdout.strip()) / "rimmandrake" / "art_eval"


def model_for(rung: str) -> str:
    return (os.environ.get(f"ART_EVAL_{rung.upper()}_MODEL") or os.environ.get(f"ANTHROPIC_DEFAULT_{rung.upper()}_MODEL")
            or rung)


def spec_key(x: dict) -> str:
    """Identity of one judged picture set: the subject, plus its candidate letter when it has one. Two candidates of
    one subject (a pilot's A and C, a regen next to the original) must not share a card dir, a resume entry, a
    regression row or a delegated verdict. Regen ROUNDS stay per subject on purpose: the cap counts redraws of the
    subject, whichever candidate they replace."""
    c = x.get("candidate")
    return f"{x['subject']}__{c}" if c else x["subject"]


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


# ------------------------------------------------------------------ transports
def call_claude(prompt: str, cwd: Path, rung: str = "opus", timeout: int = 420, tools: str = "Read") -> tuple[str, dict]:
    model = model_for(rung)
    cmd = [CLAUDE, "-p", "--output-format", "json", "--model", model, "--dangerously-skip-permissions"] + EF.effort_args(model) \
        + JT.title_args("Art judge", Path(cwd).name)
    if tools:
        cmd += ["--allowed-tools", tools]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, input=prompt, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "", {"error": f"claude -p timed out after {timeout}s", "model_requested": model}
    meta = {"model_requested": model, "seconds": round(time.time() - t0, 1)}
    try:
        env = json.loads(r.stdout)
    except ValueError:
        meta["error"] = (r.stderr or r.stdout or f"exit {r.returncode}")[-500:]
        return "", meta
    meta["models_reported"] = sorted((env.get("modelUsage") or {}).keys())
    meta["cost_usd"] = env.get("total_cost_usd")
    if env.get("is_error"):
        # the result of a failed call is the CLI's error text ("You've hit your session limit ..."): never hand it on
        # as a reply, a caller that forgets meta["error"] would use it as a prompt (ARTEVAL_REGEN_PROMPT_FIX_LIMIT_TEXT)
        meta["error"] = str(env.get("result"))[:500]
        return "", meta
    if r.returncode != 0:
        meta["error"] = (str(env.get("result") or "") + (r.stderr or "") or f"exit {r.returncode}")[-500:]
        return "", meta
    return env.get("result") or "", meta


# The pipeline rule that makes the second look a REQUIRED review round: on a Codex HOLD it still runs (owner routing
# ruling 2026-10-28: reviews stay on Codex and are paced); on EXHAUSTED gpt_consult refuses it (exit 5) and the record
# goes HOLD_ERROR. Experiments (race.py's GPT first pass and replays) pass no rule, so a HOLD refuses them.
SECOND_LOOK_RULE = "art-eval pipeline: a WEAK Opus pass goes to the GPT targeted second look (owner 2026-10-23)"


def call_gpt(prompt: str, images: list, workdir: Path, timeout: int = 900,
             required: str | None = None) -> tuple[str, dict]:
    pf = workdir / "gpt_prompt.md"
    pf.write_text(prompt)
    out = workdir / "gpt_answer.md"
    out.unlink(missing_ok=True)   # a reply left by an earlier attempt must never be read as this one's
    cmd = [sys.executable, str(GPT_CONSULT), "--prompt-file", str(pf), "--out", str(out), "--timeout", str(timeout),
           "--kind", "art"]       # a look at a picture is art work: a Codex stop that spares art only lets it through
    if required:
        cmd += ["--required", required]
    for im in images:
        cmd += ["-i", str(im)]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 60, cwd=str(ROOT))
    except subprocess.TimeoutExpired:
        return "", {"error": "gpt_consult timed out"}
    m = re.search(r"model (\S+), job", r.stderr or "")
    meta = {"model_reported": m.group(1) if m else "UNMEASURED", "seconds": round(time.time() - t0, 1)}
    if r.returncode or not out.is_file():
        meta["error"] = (r.stderr or "")[-500:]
        if r.returncode == 4:   # codex_advice.EXIT_LINE: Codex is at its leave line; refused before Codex ran
            meta["codex_refused"] = "LINE"
        return "", meta
    return out.read_text(), meta


# ------------------------------------------------------------------ prompt assembly
def codes_table(policy: dict, items: list, template: str) -> str:
    """The reason codes a reviewer may use. A code with `templates` is shown to those templates only: a new head or weapon
    code in the creature prompt moved a creature regression row from ACCEPT to REGEN."""
    used = {i["code"] for i in items} | {c for c in policy["codes"] if c.startswith("X_")}
    rest = sorted(c for c, v in policy["codes"].items() if c not in used | {"X_INPUT"} and template in v.get("templates", [template]))
    lines = ["| code | means |", "|---|---|"]
    lines += [f"| `{c}` | {policy['codes'][c]['means']} |" for c in sorted(used - {"X_INPUT"}) + rest]
    return "\n".join(lines)


def image_list(card: dict) -> list:
    order = ["facings", "south", "east", "north", "west", "single", "scale", "wall_context", "living_reference", "head_reference", "siblings",
             "canon_pictures"]
    out = [card["panels"][k] for k in order if isinstance(card["panels"].get(k), str)]
    out += [card["panels"][k] for k in card["panels"].get("parts", [])]   # a sheet each, never tiled smaller
    for many in ("flight", "variants", "assembled"):
        out += [card["panels"][k] for k in card["panels"].get(many, [])]
    return out


GPT_MAX_IMAGES = 8   # attachments one GPT second look takes; honoured by tiling sets, never by dropping images


class ImageCapError(RuntimeError):
    """The card's pictures cannot reach a capped judge whole even after tiling: refuse, never truncate."""


def capped_images(card: dict, card_dir: Path, cap: int = GPT_MAX_IMAGES) -> list:
    """Every picture of the card as at most `cap` attachments. Over the cap, each numbered set (flight, variants,
    assembled — largest first) is tiled into ONE labelled sheet `<set>_sheet.png` in card_dir, so a judge with an
    attachment cap still sees every frame (ARTEVAL_FIX_GPT_IMAGE_CAP_DROPS_FLIGHT: [:8] silently dropped 9 of 12
    flight frames). Still over the cap -> ImageCapError. Never a silent slice."""
    card_dir = Path(card_dir)
    pn = card["panels"]
    sets = {m: [pn[k] for k in pn.get(m, [])] for m in ("flight", "variants", "assembled") if pn.get(m)}   # files
    singles = [f for f in image_list(card) if not any(f in v for v in sets.values())]

    def total():
        return len(singles) + sum(len(v) for v in sets.values())
    for m in sorted(sets, key=lambda k: -len(sets[k])):
        if total() <= cap:
            break
        if len(sets[m]) < 2:
            continue
        files = [card_dir / f for f in sets[m]]
        cols = min(4, len(files))
        rows = [C.strip(files[i:i + cols], [Path(f).stem for f in files[i:i + cols]], tile=320,
                        title=(f"{m.upper()} — all {len(files)} frames, tiled, left-to-right then down = frame order" if i == 0 else ""))
                for i in range(0, len(files), cols)]
        sheet = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows)), (60, 50, 40))
        y = 0
        for r in rows:
            sheet.paste(r, (0, y)); y += r.height
        name = f"{m}_sheet.png"
        sheet.save(card_dir / name)
        sets[m] = [name]
    if total() > cap:
        raise ImageCapError(f"{total()} images for a judge capped at {cap} even after tiling the numbered sets — refused, "
                            f"not truncated")
    out = singles + [f for m in ("flight", "variants", "assembled") for f in sets.get(m, [])]
    return [card_dir / f for f in out]


def opus_prompt(card: dict, tpl: dict, items: list, policy: dict, card_dir: Path) -> str:
    imgs = image_list(card)
    return "\n\n".join([
        (PROMPTS / "preamble.md").read_text(),
        "# Class module\n\n" + tpl["module_text"],
        "# Reason codes (use only these)\n\n" + codes_table(policy, items, tpl["template"]),
        "# The card\n\n" + (card_dir / "card.md").read_text(),
        "# Checklist — answer EVERY id\n\n" + "\n".join(f"- `{i['id']}` — {i['q']} (fails as `{i['code']}`)" for i in items),
        "# Images — Read every one\n\n" + "\n".join(f"- {card_dir / f}" for f in imgs),
        (PROMPTS / "opus_first_pass.md").read_text()])


def gpt_prompt(card: dict, tpl: dict, items: list, policy: dict, card_dir: Path, concerns: list, attached: list) -> str:
    return "\n\n".join([
        (PROMPTS / "preamble.md").read_text(),
        "# Class module\n\n" + tpl["module_text"],
        "# Reason codes (use only these)\n\n" + codes_table(policy, items, tpl["template"]),
        "# The card\n\n" + (card_dir / "card.md").read_text(),
        "# Attached images, in order\n\n" + "\n".join(f"{n}. {Path(f).name}" for n, f in enumerate(attached, 1)),
        "# Concerns from the first reviewer\n\n" + "\n".join(
            f"- **{k['id']}** `{k['code']}` at {k['where']}: {k['seen']}" for k in concerns),
        (PROMPTS / "gpt_targeted_second_look.md").read_text()])


def regen_prompt(card: dict, findings: list, previous_prompt: str | None) -> str:
    return "\n\n".join([
        (PROMPTS / "regen_prompt_edit.md").read_text(),
        "# Subject\n\n" + json.dumps({k: card.get(k) for k in ("subject", "label", "template", "module", "description",
                                                                 "departures", "depends_on", "size")}, indent=1),
        "# Previous generator prompt\n\n" + (previous_prompt or "(unknown — write the prompt from the description)"),
        "# Findings that made this render fail\n\n" + json.dumps(
            [{k: f.get(k) for k in ("code", "where", "seen", "fix")} for f in findings], indent=1)])


def prompt_versions(template: str) -> dict:
    v = {n: P.prompt_version(PROMPTS / f"{n}.md") for n in
         ("preamble", "opus_first_pass", "gpt_targeted_second_look", "regen_prompt_edit", "departures_brief")}
    v["template"] = P.prompt_version(P.REFS / "templates" / f"{template}.md")
    v["severity"] = P.prompt_version(P.REFS / "severity_policy.md")
    return v


def versions_key(v: dict) -> str:
    return "+".join(f"{x['tag']}#{x['sha'][:6]}" for _, x in sorted(v.items()))


# ------------------------------------------------------------------ reviewer steps (injectable for the selftest)
class Reviewers:
    def opus(self, prompt, card_dir):
        return call_claude(prompt, card_dir, "opus")

    def gpt(self, prompt, images, work):
        return call_gpt(prompt, images, work, required=SECOND_LOOK_RULE)

    def regen(self, prompt, work):
        return call_claude(prompt, work, "sonnet", timeout=300, tools="")


def ask_validated(ask, validate, retry_note):
    """One re-ask on a schema error. Returns (reply|None, raw_texts, metas, error)."""
    raws, metas, err = [], [], None
    for attempt in (1, 2):
        text, meta = ask("" if attempt == 1 else retry_note.format(err=err))
        raws.append(text); metas.append(meta)
        if meta.get("error"):
            err = meta["error"]
            continue
        try:
            return validate(P.parse_reply(text)), raws, metas, None
        except P.SchemaError as e:
            err = str(e)
    return None, raws, metas, err


# ------------------------------------------------------------------ the pipeline for one subject
_REFERENCE_PANELS = ("scale", "wall_context", "living_reference_", "head_reference_", "siblings_", "canon_pictures_")


def _candidate_panel(panel: str) -> bool:
    """A panel holding the candidate's own pixels (facings, single, assembled/flight/variants sets). The reference
    panels - the living animal, siblings, the scale and wall composites - are not the redraw: a banned picture shown
    there as context must not discard the candidate."""
    return not any(panel == r or (r.endswith("_") and panel.startswith(r)) for r in _REFERENCE_PANELS)


def banned_candidates(spec: dict) -> list:
    """[(panel, refusal)] for every candidate picture his ✕ banned — the same bytes or a near-duplicate redraw (owner
    card 2026-10-26 19:54 "X = delete forever + ban"). Each hit is logged to the art ledger (`ban_hit`, daily digest).
    [] when the ledger cannot be read."""
    try:
        sys.path.insert(0, str(HERE.parent / "art"))
        import artledger as L
        idx = L.cached_index()
        if not idx.bans:
            return []
        out = []
        for panel, f in C.source_files(spec).items():
            if not _candidate_panel(panel):
                continue
            data = Path(f).read_bytes()
            sha = L.sha256_bytes(data)
            hit = L.ban_match(idx, sha=sha, data=data)
            if hit:
                L.ban_hit(sha, hit, where="art_eval", detail=f"{spec.get('subject')} {panel}")
                out.append((panel, L.ban_refusal(hit, sha)))
        return out
    except Exception:                                   # noqa: BLE001
        return []


BANNED_FIX = ("Draw a clearly different design: the owner deleted and banned a picture this redraw nearly repeats "
              "— change the silhouette, pose and palette, not just the details.")


FACING_WAIVERS = HERE.parent / "art" / "facing_scale_waivers.json"
FACING_TRUTH_FIX = {"reseat": "stands with its feet on the same row as the east view's feet",
                    "rescale": "is drawn at the same body height as the east view",
                    "regenerate": "is redrawn as a ground-camera view at the east view's height"}


def subject_def(subject: str) -> str:
    """The defName a card judges: RM_Foo__variant -> RM_Foo; the facing batch's per-view subjects RM_Foo_n / RM_Foo_ns ->
    RM_Foo (a view suffix is stripped only when the bare name is no def and the stripped one is)."""
    d = subject.split("__")[0]
    m = re.fullmatch(r"(.+?)_(?:n|s|ns|e|w)", d)
    if m:
        try:
            known = _creature_texpaths()
        except Exception:  # noqa: BLE001
            return d
        if d not in known and m.group(1) in known:
            return m.group(1)
    return d


def facing_context(spec: dict) -> tuple:
    """(view, body plan, why) for a creature card's facing truth, as facing_scale_lint's gate resolves them: view from
    the live texture's mod (elevation = ours), plan from the def. (None, None, why) when it cannot be resolved."""
    sys.path.insert(0, str(HERE.parent / "art"))
    try:
        import facing_scale_lint as FSL
        _faces, where, view = FSL.faces_of(spec["target_texpath"], True)
        plan, _ev = FSL.kind_plan(subject_def(spec["subject"]))
    except Exception as e:  # noqa: BLE001  (a new def, a missing dump: UNMEASURED, never a crash)
        return None, None, f"{type(e).__name__}: {e}"
    return (None if where == "UNRESOLVED" else view), plan, where


@functools.lru_cache(maxsize=1)
def _creature_texpaths() -> dict:
    """defName -> the distinct Graphic_Multi texPaths it draws with (facing_scale_lint.roster: ~20 s, once a process)."""
    sys.path.insert(0, str(HERE.parent / "art"))
    import facing_scale_lint as FSL
    return {dn: sorted({g["texPath"] for g in k["graphics"]
                        if not g["graphicClass"] or g["graphicClass"].endswith("Graphic_Multi")})
            for dn, k in FSL.roster().items()}


def facing_texpath(spec: dict) -> tuple:
    """(texPath, how) of the picture a creature card would replace: the spec's target_texpath; else an image already
    under a Textures/ folder (a view-only redraw judged beside the installed facings); else the def's one Multi
    texPath. (None, why) when none of those is unambiguous (2026-11-13 census of committed runs: 458 of 1241
    creature records carry no target_texpath, 182 of them beside an installed east)."""
    if spec.get("target_texpath"):
        return spec["target_texpath"], "target_texpath"
    for f in ("east", "south", "north", "west"):
        m = re.search(r"/Textures/(.+)_(?:east|south|north|west)\.png$", str((spec.get("images") or {}).get(f) or ""))
        if m:
            return m.group(1), f"installed {f}"
    try:
        tps = _creature_texpaths().get(subject_def(spec.get("subject", "")), [])
    except Exception as e:  # noqa: BLE001
        return None, f"roster unreadable ({type(e).__name__}: {e})"
    return (tps[0], "the def's one texPath") if len(tps) == 1 else (None, f"no target_texpath; the def draws {len(tps)} texPaths")


def facing_truth(spec: dict) -> dict | None:
    """Player truth (facing_scale_lint gate): a creature is the same size from every side and does not hop when it
    turns. The 2026-11-05 redraw batch installed model-ACCEPTed sets the gate then flagged, so the candidate set is
    held to the gate's own check before any model call. None = not a facing set of ours, or waived."""
    imgs = spec.get("images") or {}
    files = {f: imgs[f] for f in ("east", "south", "north", "west") if imgs.get(f)}
    if spec.get("template") != "creature" or "east" not in files or not ({"south", "north"} & set(files)):
        return None
    tex, how = facing_texpath(spec)
    if not tex:
        return {"verdict": "UNMEASURED", "why": how}
    try:
        waived = json.loads(FACING_WAIVERS.read_text())
    except (OSError, ValueError):
        waived = {}
    if tex in waived:
        return None
    view, plan, why = facing_context(dict(spec, target_texpath=tex))
    if view is None:
        return {"verdict": "UNMEASURED", "why": why}
    if view != "elevation":
        return None
    sys.path.insert(0, str(HERE.parent / "art"))
    import facing_scale_lint as FSL
    return dict(FSL.truth(files, view, plan, texpath=tex), plan=plan, view=view, texpath=tex, texpath_from=how)


def facing_candidate(spec: dict, ft: dict, card_dir: Path) -> tuple[dict, Path]:
    """Save corrected sources outside the card directory, which build_card recreates on every evaluation."""
    sys.path.insert(0, str(HERE.parent / "art"))
    import facing_scale_lint as FSL

    out = Path(tempfile.mkdtemp(prefix=f".{card_dir.name}-facings-", dir=card_dir.parent))
    imgs = dict(spec["images"])
    with Image.open(imgs["east"]) as im:
        east = FSL.silhouette(im)
    if east is None:
        raise ValueError("empty east silhouette before repair")
    for f in sorted(ft["fixes"], key=lambda f: f != "east"):
        fix = ft["fixes"][f]
        with Image.open(imgs[f]) as im:
            if FSL.silhouette(im) is None:
                raise ValueError(f"empty {f} silhouette before {fix['action']}")
            fixed = FSL.rescale(im, fix["scale"], east) if fix["action"] == "rescale" else FSL.reseat(im, east)[0]
        sil = FSL.silhouette(fixed)
        if sil is None:
            raise ValueError(f"empty {f} silhouette after {fix['action']}")
        dst = out / f"{f}.png"
        fixed.save(dst)
        imgs[f] = str(dst)
        if f == "east":
            east = sil
    if "east" in ft["fixes"] and imgs.get("scale"):
        draw = (spec.get("size") or {}).get("drawSize")
        if imgs["scale"] == spec["images"]["east"]:
            imgs["scale"] = imgs["east"]
        elif P.canvas_rule(draw):
            import scale_panel as SP
            size = {"kind": "animal", "drawSize": draw if isinstance(draw, (list, tuple)) else (draw, draw)}
            SP.render_panel(Path(imgs["east"]).read_bytes(), size, out / "scale.png", out / "scale_full.png")
            imgs["scale"] = str(out / "scale.png")
    candidate = dict(spec, images=imgs)
    if ft.get("texpath"):
        candidate["target_texpath"] = ft["texpath"]
    path = out / "candidate.spec.json"
    path.write_text(json.dumps(candidate, indent=1, default=os.fspath))
    return candidate, path


def evaluate(spec: dict, card_dir: Path, rev: Reviewers, policy: dict, settings: dict, living: dict,
             rounds: dict, *, facing_repaired: bool = False) -> dict:
    tpl = P.load_template(spec["template"])
    card = C.build_card(spec, card_dir)
    facts = P.card_facts(card)
    items = P.checklist_for(tpl, card.get("module", ""), facts)
    rec = {"subject": card["subject"], "candidate": card.get("candidate"), "template": spec["template"],
           "module": card.get("module"), "at": now(), "card_sha": card["card_sha"],
           "image_sha256": card["image_sha256"], "source_sha256": card.get("source_sha256", {}),
           "source_files": {k: str(f) for k, f in C.source_files(spec).items()},
           "artpipe_job": spec.get("artpipe_job"), "gates": card["gates"],
           **({"target_texpath": spec["target_texpath"]} if spec.get("target_texpath") else {}), "prompt_versions": prompt_versions(spec["template"]),
           "models": {}, "opus": None, "gpt": None, "regen": None, "reasons": []}
    draw = (card.get("size") or {}).get("drawSize")
    if P.canvas_rule(draw):   # regen_jobs draws at the shipping canvas, never a fixed 1024
        rec["canvas_rule"], rec["drawsize"] = P.canvas_rule(draw), draw[0] if isinstance(draw, (list, tuple)) else draw
    if spec.get("owner_kept_unmeasured"):
        # fauna_spec could not read the art ledger: owner_kept False here means "not established", not "not kept".
        # Judging on would let a REALLY_BAD band regenerate owner-kept art with no revert record (policy: queue art
        # only for NONE/PLACEHOLDER/DONOR) — hold it, no model call, until the ledger reads
        rec["decision"] = "HOLD_INPUT"
        rec["reasons"].append(f"owner_kept unmeasured ({spec['owner_kept_unmeasured']}) — re-spec when the art ledger reads")
        return rec
    living_dec = living.get(card.get("depends_on")) if card.get("depends_on") else None
    pre = P.pre_route(card, tpl, living_dec)
    if pre:
        rec["decision"] = pre
        rec["reasons"].append(f"missing panels {P.missing_panels(tpl, card.get('module', ''), card['panels'])}"
                              if pre == "HOLD_INPUT" else
                              "canvas not the shipping rule for drawSize %s: %s" % (
                                  draw, "; ".join(f"{k} {w}x{h} != {c}x{c}" for k, (w, h), c in P.canvas_mismatch(card)))
                              if pre == "HOLD_CANVAS" else f"living {card['depends_on']} decision {living_dec}")
        return rec
    if card.get("depends_on") and living_dec is None:
        rec["reasons"].append(f"living {card['depends_on']} not decided in this run or the log — judged on its own")

    # 0. his ✕ ban: a candidate that repeats a banned picture is discarded before any model call and re-rolled
    banned = banned_candidates(spec)
    if banned:
        decision, rnd = P.cap_regen("REGEN", rounds.get(card["subject"], 0), settings["max_regen_rounds"])
        rec["decision"], rec["round"] = decision, rnd
        rec["reasons"] += [f"banned by his ✕: {panel} — {why}" for panel, why in banned]
        if decision == "REGEN":
            fs = [{"code": "BANNED_REDRAW", "fix": BANNED_FIX}]
            rec["regen"] = {"findings": ["BANNED_REDRAW"], "request": P.deterministic_regen_prompt(card, fs)}
        return rec

    # 0b. the facing truth: the gate's own deterministic check, before any model spends a call on the set
    ft = facing_truth(spec)
    if facing_repaired and (ft is None or ft["verdict"] == "UNMEASURED"):
        rec.update(decision="HOLD_ERROR", facing_truth=ft)
        rec["reasons"].append(f"could not recheck repaired facings: {(ft or {}).get('why', 'facing truth unavailable')}")
        return rec
    if ft:
        rec["facing_truth"] = ft
        if ft["verdict"] == "UNMEASURED":
            rec["reasons"].append(f"facing truth UNMEASURED ({ft.get('why')}) — judged by the models alone")
        elif ft["verdict"] == "FLAG":
            fixes = ft["fixes"]
            if (not facing_repaired and spec.get("owner_kept") is False and not spec.get("kept_install")
                    and fixes and all(x["action"] in ("rescale", "reseat") for x in fixes.values())):
                try:
                    candidate, path = facing_candidate(spec, ft, card_dir)
                except (OSError, ValueError) as e:
                    rec.update(decision="HOLD_ERROR")
                    rec["reasons"].append(f"facing repair failed: {e}")
                    return rec
                repaired = evaluate(candidate, card_dir, rev, policy, settings, living, rounds, facing_repaired=True)
                repaired.update(facing_candidate_spec=str(path), facing_truth_before=ft)
                return repaired
            decision, rnd = P.cap_regen("REGEN", rounds.get(card["subject"], 0), settings["max_regen_rounds"])
            rec["decision"], rec["round"] = decision, rnd
            said = "; ".join(f"{x['facing']} {x['key']} {x['value']} (band {x['band'][0]:.2f}..{x['band'][1]:.2f})"
                             for x in ft["flags"])
            rec["reasons"].append(f"facing truth FLAG (facing_scale_lint gate, plan {ft.get('plan')}): {said}")
            if decision == "REGEN":
                fix = " ".join(f"The {f} view {FACING_TRUTH_FIX.get(x.get('action'), 'matches the east view')} "
                               f"(measured: {x.get('why') or x.get('action')})." for f, x in sorted(ft["fixes"].items()))
                fs = [{"code": "F_FACING_TRUTH", "fix": fix or "Every view matches the east view's height and feet row."}]
                rec["regen"] = {"findings": ["F_FACING_TRUTH"],
                                "request": P.deterministic_regen_prompt(card, fs, spec.get("previous_prompt"))}
            return rec

    # 0c. the head truth (template head): envelope and greyscale are measured by code, never by a model
    ht = card["gates"].get("head_truth")
    if ht:
        rec["head_truth"] = ht
        if ht["verdict"] == "UNMEASURED":
            rec["reasons"].append(f"head truth UNMEASURED ({ht.get('unread') or ht.get('why')}) — judged by the models alone")
        elif ht["verdict"] == "FLAG":
            decision, rnd = P.cap_regen("REGEN", rounds.get(card["subject"], 0), settings["max_regen_rounds"])
            rec["decision"], rec["round"] = decision, rnd
            rec["reasons"].append("head truth FLAG: " + "; ".join(f"{x['code']} {x['facing']} {x['seen']}" for x in ht["flags"]))
            if decision == "REGEN":
                codes = sorted({x["code"] for x in ht["flags"]})
                fs = [{"code": c, "fix": ht["fix"] if i == 0 else ""} for i, c in enumerate(codes)]
                rec["regen"] = {"findings": codes, "request": P.deterministic_regen_prompt(card, fs, spec.get("previous_prompt"))}
            return rec

    # 1. Opus first pass
    base = opus_prompt(card, tpl, items, policy, card_dir)
    (card_dir / "opus_prompt.md").write_text(base)
    reply, raws, metas, err = ask_validated(
        lambda extra: rev.opus(base + (("\n\n# Your previous reply was rejected\n\n" + extra) if extra else ""), card_dir),
        lambda r: P.validate_opus(r, items),
        "{err}. Return the JSON object exactly as specified, every checklist id answered.")
    rec["models"]["opus"] = metas
    rec["reviewer_raw"] = {"opus": raws}
    (card_dir / "opus_raw.txt").write_text("\n\n=====\n\n".join(raws))
    if reply is None:
        rec["decision"] = "HOLD_ERROR"
        rec["reasons"].append(f"opus: {err}")
        return rec
    band, od = P.opus_band(reply, items, facts, policy)
    rec["opus"] = {"band": band, "reply": reply, "detail": od}
    step = P.after_opus(band, card)
    rec["reasons"].append(f"opus band {band} (model said {reply.get('overall')}); blocking "
                          f"{[f['code'] for f in od['blocking'] + od['gross']]}; polish {[f['code'] for f in od['polish']]}"
                          + (f"; unreadable {od['incomplete']}" if od["incomplete"] else ""))
    gd = greply = None
    if step == "HOLD_KEPT":
        rec["decision"] = "HOLD_KEPT"
        if band != "GOOD":
            rec["reasons"].append("kept-but-flagged: owner-kept art the first reviewer did not pass, and the card has no "
                                  "revert record (kept_install), so it cannot be redrawn — reaches him")
        return rec
    if step == "GPT":
        concerns = P.concerns_from(od)
        try:
            attached = capped_images(card, card_dir)
        except ImageCapError as e:
            rec.update(decision="HOLD_ERROR")
            rec["reasons"].append(f"gpt: {e}")
            return rec
        rec["gpt_attached"] = [Path(f).name for f in attached]
        gp = gpt_prompt(card, tpl, items, policy, card_dir, concerns, attached)
        work = card_dir / "gpt"; work.mkdir(exist_ok=True)
        greply, graws, gmetas, gerr = ask_validated(
            lambda extra: rev.gpt(gp + (("\n\n# Your previous reply was rejected\n\n" + extra) if extra else ""), attached, work),
            lambda r: P.validate_gpt(r, concerns),
            "{err}. Return the JSON object exactly as specified.")
        rec["models"]["gpt"] = gmetas
        rec["reviewer_raw"]["gpt"] = graws
        (card_dir / "gpt_raw.txt").write_text("\n\n=====\n\n".join(graws))
        if greply is None:
            rec.update(decision="HOLD_ERROR")
            rec["reasons"].append(f"gpt: {gerr}")
            return rec
        step, gd = P.gpt_outcome(greply, concerns, facts, policy, settings.get("min_refute_evidence_chars", 15))
        rec["gpt"] = {"concerns": concerns, "reply": greply, "detail": gd, "outcome": step}
        rec["reasons"].append(f"gpt {greply.get('verdict')}: unsettled {gd['unsettled']}, own blocking "
                              f"{[f['code'] for f in gd['blocking']]}")
    decision, rnd = P.cap_regen(step, rounds.get(card["subject"], 0), settings["max_regen_rounds"])
    rec["decision"], rec["round"] = decision, rnd
    if decision == "ESCALATE":
        rec["reasons"].append(f"still failing after {rnd} regen rounds — one line to the owner")
    if decision == "REGEN":
        fs = P.regen_findings(od, gd, greply)
        rp_prompt = regen_prompt(card, fs, spec.get("previous_prompt"))
        text, meta = rev.regen(rp_prompt, card_dir)
        rec["models"]["regen"] = meta
        try:
            rq = P.parse_reply(text)
            if not rq.get("prompt"):
                raise P.SchemaError("no prompt")
            rq["by"] = "model"
        except P.SchemaError as e:
            rq = P.deterministic_regen_prompt(card, fs)
            rq["fallback_why"] = str(e) if not meta.get("error") else meta["error"]
        rec["regen"] = {"findings": [f["code"] for f in fs], "request": rq}
    if P.replaces_kept(card, decision):   # REGEN draws a new picture; ACCEPT installs the judged redraw: both replace his kept art
        rec["replaces_kept"] = True
        rec["kept_install"] = card.get("kept_install") or []
        rec["install_by_card"] = P.KEPT_ART_CARD
        rec["revert"] = P.revert_commands(card, "shadow sheet: replaced your kept art → REVERT")
        rec["reasons"].append("REPLACES YOUR KEPT ART (owner card 2026-10-23 06:42) — on the next shadow sheet with a revert")
    return rec


# ------------------------------------------------------------------ run
def _instant(at) -> dt.datetime:
    """A record's `at` as a UTC instant, so records stamped either side of a DST change (-07:00 / -08:00) order by
    time; ISO strings with different offsets do not sort as text. Missing or unparseable is the earliest instant."""
    try:
        return dt.datetime.fromisoformat(str(at)).astimezone(dt.timezone.utc)
    except (TypeError, ValueError):
        return dt.datetime.min.replace(tzinfo=dt.timezone.utc)


def history_decisions() -> dict:
    """Latest non-test decision per subject across committed runs (for catch dependencies across runs). Latest is by
    the record's own `at`, never by run-dir name: run ids are free text, so their alphabetical order is not time.
    A newer test verdict cannot override the living animal's production decision (catch_history_test_exclusion_untested)."""
    best = {}
    for f in sorted((STATE / "runs").glob("*/decisions.jsonl")):
        meta = f.parent / "run.json"
        if meta.is_file() and json.loads(meta.read_text()).get("test"):
            continue
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            at = _instant(r.get("at"))
            if r["subject"] not in best or at >= best[r["subject"]][0]:
                best[r["subject"]] = (at, r["decision"])
    return {k: v[1] for k, v in best.items()}


def run(specs: list, run_id: str, rev: Reviewers | None = None, test: bool = False, record: bool = False,
        work_root: Path | None = None, state_root: Path | None = None, file_regens: bool = False, *,
        run_versions_key: str | None = None) -> list:
    if not test:
        import round_series as RS
        fauna = [s["subject"] for s in specs if str(s.get("provenance", "")).startswith("art-eval regen round")]
        if fauna and not RS.is_fauna_run(run_id):
            # judgestall_20261028: a fauna candidate judged under another run id was invisible to every round counter
            raise SystemExit(f"{', '.join(fauna)}: fauna regen candidates must be judged under a fauna_* run id "
                             f"(or adopt {run_id} in {RS.ADOPTIONS.name}); refusing {run_id}")
    rev = rev or Reviewers()
    policy, settings = P.load_policy(), P.load_settings()
    work = (work_root or storage_root() / "runs") / run_id
    out = (state_root or STATE / "runs") / run_id
    if (out / "run.json").is_file():
        # a --test record (no owner_kept guard, no rounds) appended to a production run would read as production
        # (ARTEVAL_RUNNER_FIX_TEST_RESUMES_PROD_RUN) -- a run id is resumed only in its own mode
        was = json.loads((out / "run.json").read_text()).get("test")
        if was is not test:
            raise SystemExit(f"run {run_id} was started with test={was}: resume it in that mode or use a new run id")
    work.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)
    rounds_file = STATE / "regen_rounds.json"
    rounds = {} if test else (json.loads(rounds_file.read_text()) if rounds_file.is_file() else {})
    rs, seen_pics = {}, {}
    if not test:   # a reset subject (owner card 2026-10-24, round_series.py) counts its fresh series, not the old 3
        import round_series as RS
        rs = RS.resets(RS.RESETS)
        if rs:
            adopted = RS.adopted_runs()
            fauna_recs = ((rid, r) for rid, r in RS.production_decisions(STATE / "runs")
                          if rid.startswith("fauna_") or rid in adopted)
            rounds = RS.apply_to_rounds(rounds, fauna_recs, rs)
        seen_pics = RS.regened_pictures(RS.production_decisions(STATE / "runs" if state_root is None else state_root), rs)
    living = {} if test else history_decisions()
    flyers = functools.cache(flyer_defs)   # read only when a body ACCEPT could be a master: a plant run never needs it
    specs = sorted(specs, key=lambda s: s.get("module") == "catch")      # living animals first
    recs, done = [], set()
    if (out / "decisions.jsonl").is_file():                               # resume: a run id is appended to, never redone
        for line in (out / "decisions.jsonl").read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            recs.append(r); done.add(spec_key(r)); living[r["subject"]] = r["decision"]
            if r["decision"] == "REGEN" and not test:   # a run that died before the merge below still spent these rounds
                rounds[r["subject"]] = max(rounds.get(r["subject"], 0), r.get("round") or 0)
    meta = json.loads((out / "run.json").read_text()) if (out / "run.json").is_file() else {
        "run_id": run_id, "test": test, "started": now(), "subjects": [],
        "versions_key": run_versions_key or versions_key(prompt_versions("creature"))}
    meta["subjects"] = list(dict.fromkeys(meta["subjects"] + [s["subject"] for s in specs]))
    (out / "run.json").write_text(json.dumps(meta, indent=1))
    for s in specs:
        if spec_key(s) in done:
            continue
        if not test and RS.stopped(s["subject"], rs):
            # a stopped series is over: nothing is judged for it until a new reset (ARTEVAL_RUNNER_FIX_JUDGES_STOPPED)
            print(f"[art_eval] {s['subject']}: series STOPPED ({RS.stopped(s['subject'], rs).get('at')}) — not judged",
                  file=sys.stderr)
            continue
        prev = None if test else seen_pics.get((s["subject"], spec_picture_key(s)))
        view = rounds if prev is None else dict(rounds, **{s["subject"]: prev["round"] - 1})
        t0 = time.time()
        rec = evaluate(s, work / spec_key(s), rev, policy, settings, living, view)
        rec["seconds"] = round(time.time() - t0, 1)
        if rec["decision"] == "REGEN" and not test and "owner_kept" not in s:
            # fail closed (owner 2026-10-19: queue art only for NONE/PLACEHOLDER/DONOR): a spec that never looked the
            # art ledger up (pilot_spec, a hand-written --spec) has not shown the art is not kept, so the redraw is
            # neither counted nor filed — fauna_spec.py writes owner_kept (ARTEVAL_RUNNER_FIX_FILES_UNSPECED_KEPT)
            rec["decision"] = "HOLD_INPUT"
            rec["reasons"].append("owner_kept not established by the spec (no art-ledger lookup): judged REGEN, "
                                  "NOT filed and no round counted — re-spec with fauna_spec.py")
        if body_master_job(rec) and rec["subject"] in flyers():
            rec["master_job"] = body_master_job(rec)   # the wing layers of a later flight reroll derive from it
        living[s["subject"]] = rec["decision"]
        if rec["decision"] == "REGEN" and not test:
            if prev is not None:   # the same picture judged again (two biome batches) spends no new round
                rec["reasons"].append(f"same picture already REGEN in run {prev['run']} as round {prev['round']}: "
                                      "round not advanced")
            rounds[s["subject"]] = max(rounds.get(s["subject"], 0), rec["round"])
            k = RS.picture_key(rec)
            if k is not None:
                seen_pics.setdefault((s["subject"], k), {"run": run_id, "round": rec["round"]})
        recs.append(rec)
        with (out / "decisions.jsonl").open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(f"[art_eval] {s['subject']}: {rec['decision']} ({rec['seconds']}s) — {'; '.join(rec['reasons'])[:300]}",
              file=sys.stderr)
    if not test:
        import fcntl   # parallel runs share this file: merge (max per subject) under a lock, never overwrite
        with open(str(rounds_file) + ".lock", "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            cur = json.loads(rounds_file.read_text()) if rounds_file.is_file() else {}
            # only subjects this run REGENed: `rounds` also carries reset-series counts (apply_to_rounds), which
            # round_series promises never to write here (a stopped, never-judged def used to land as round 1)
            for k in {r["subject"] for r in recs if r["decision"] == "REGEN" and not RS.stopped(r["subject"], rs)}:
                cur[k] = max(cur.get(k, 0), rounds.get(k, 0))
            rounds_file.write_text(json.dumps(cur, indent=1, sort_keys=True))
    # a resumed REGEN record may predate a stop: a stopped series files nothing (ARTEVAL_RESUME_FIX_FILES_STOPPED)
    # a flyer body this run ACCEPTed is a master for this run's flight rerolls too; a --test run reads no history
    masters = latest_masters(recs) if test else accepted_masters(state_root or STATE / "runs", recs, run_id=run_id)
    jobs = regen_jobs([r for r in recs if test or not RS.stopped(r["subject"], rs)], run_id, rs=rs, masters=masters)
    if jobs:
        (out / "regen_jobs.json").write_text(json.dumps(jobs, indent=1))
        if file_regens and not test:
            filing = file_regen_jobs(out / "regen_jobs.json")
            (out / "regen_filing.json").write_text(json.dumps(filing, indent=1))
            if not filing["ok"]:
                print(f"[art_eval] REGEN FILING FAILED ({filing['why']}): {len(jobs)} job(s) in {out / 'regen_jobs.json'} "
                      f"are NOT in the artpipe queue", file=sys.stderr)
    if record and not test:
        write_delegated(recs)
    (out / "summary.md").write_text(summary(recs, run_id, test))
    return recs


QUEUE_DIRS = ("pending", "active", "done", "failed")


def artpipe_queue() -> Path:
    return Path(os.environ.get("ARTPIPE_STATE_DIR") or "/mnt/d/ClaudeWork/rimmandrake/artpipe")


def in_queue(row: dict, queue: Path) -> bool:
    """Has fill_queue written this row's jobs (<id>_<facing>.json per facing, or <id>.json)? Any queue state counts:
    the round is filed whether it waits, draws, finished or failed."""
    names = [f"{row['id']}_{f}.json" for f in (row.get("facings") or [])] or [f"{row['id']}.json"]
    return all(any((queue / d / n).is_file() for d in QUEUE_DIRS) for n in names)


def file_regen_jobs(jobs_file: Path, runner=subprocess.run, queue: Path | None = None) -> dict:
    """File regen_jobs.json with fill_queue.py, then CHECK THE QUEUE row by row. fill_queue's exit code cannot say which
    rows were filed (exit 1 = a duplicate id or ANY refused row, the others filed): `filed` / `unfiled` name them, and
    ok is true only when every row's jobs are in the queue. Returned and written beside the run, never dropped; the
    auto-judge pass files a rimflow item per unfiled def (ARTEVAL_REGEN_ROWS_FIX_MISSING_TARGET)."""
    cmd = [sys.executable, str(ROOT / "src/RimMandrake/Utils/artpipe/fill_queue.py"), "--input", str(jobs_file)]
    try:
        r = runner(cmd, check=False, timeout=120, capture_output=True, text=True)
        rc = r.returncode
        tail = ((getattr(r, "stdout", "") or "") + (getattr(r, "stderr", "") or ""))[-800:]
        why = f"fill_queue exit {rc}" if rc else "filed"
    except subprocess.TimeoutExpired:
        rc, tail, why = None, "", "fill_queue timed out after 120s"
    try:
        rows = json.loads(Path(jobs_file).read_text())
    except (OSError, ValueError):
        return {"ok": False, "rc": rc, "why": why + "; rows unreadable: filing UNMEASURED", "tail": tail,
                "filed": [], "unfiled": []}
    q = queue or artpipe_queue()
    filed = [x["id"] for x in rows if in_queue(x, q)]
    unfiled = [x["id"] for x in rows if x["id"] not in filed]
    if unfiled:
        why += f"; {len(unfiled)} row(s) not in the queue: {', '.join(unfiled)}"
    return {"ok": not unfiled and rc is not None and (rc == 0 or bool(rows)), "rc": rc, "why": why, "tail": tail, "filed": filed, "unfiled": unfiled}


def _gate_hits(prompt: str) -> list:
    """Phrases artpipe's per-facing filing gate (common._refuse_contradicted_facing) would refuse in this prompt.
    Reads the gate's own list, so the two cannot drift."""
    return _gate_module().facing_contradictions(prompt)


_GATE_MODULE = None


def _gate_module():
    """artpipe's common.py, loaded once (it is re-read per sentence by gate_clean_prompt otherwise)."""
    global _GATE_MODULE
    if _GATE_MODULE is not None:
        return _GATE_MODULE
    import importlib.util
    ap = ROOT / "src/RimMandrake/Utils/artpipe"
    if str(ap) not in sys.path:
        sys.path.append(str(ap))
    spec = importlib.util.spec_from_file_location("artpipe_common_gate", ap / "common.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    _GATE_MODULE = m
    return m


def gate_clean_prompt(prompt: str, neutralize=None, hits=None) -> tuple:
    """(prompt, how) — a prompt the per-facing filing gate accepts. The regen-prompt model speaks about every facing at
    once ("consistent across all facings", "top-down-friendly"); one job draws one facing, so the prompt is made
    facing-neutral (fauna_drive.neutral_prompt: model rewrite, else drop the offending sentences) and re-checked; a
    prompt that still fails is returned with how='STILL_REFUSED' so the caller can say so rather than file it."""
    hits = hits or _gate_hits
    if not hits(prompt):
        return prompt, "unchanged"
    if neutralize is None:
        import fauna_drive
        neutralize = fauna_drive.neutral_prompt
    new, how = neutralize(prompt)
    if not new.strip() or hits(new):
        sents = re.split(r"(?<=[.!?])\s+", prompt)
        new = " ".join(s for s in sents if not hits(s))
        how = "sentence-drop"
        if not new.strip() or hits(new):
            return prompt, "STILL_REFUSED"
    return new, how


def spec_picture_key(spec: dict) -> frozenset | None:
    """round_series.picture_key for a spec before it is judged: the facing source files' sha256 (None if any is
    missing — then the picture is never merged with another)."""
    import round_series as RS
    fs = {k: v for k, v in C.source_files(spec).items() if k in RS.PICTURE_KEYS}
    if not fs or not all(Path(v).is_file() for v in fs.values()):
        return None
    return RS.picture_key({"source_sha256": {k: C.sha256_file(v) for k, v in fs.items()}})


ROUND_CAND = re.compile(r"^(s\d+)?r\d+$")   # a fauna regen candidate (r2, s2r1), not a pilot letter (A, C)


def regen_job_id(r: dict, rs: dict | None = None) -> str:
    """artpipe job id for a REGEN record. A first pass or a regen-round candidate files the def's NEXT round of its
    series, arteval_<DEF>_<s?r?> — the name round_series / fauna_drive count and look up; a letter candidate keeps
    its own key (arteval_<DEF>__B_rN) so two letters never share a job (ARTEVAL_FILE_REGENS_JOBID_FIX_SERIES_TAG)."""
    import round_series as RS
    n = r.get("round", 1)
    c = r.get("candidate")
    if c and not ROUND_CAND.match(str(c)):
        return f"arteval_{spec_key(r)}_r{n}"
    return f"arteval_{r['subject']}_{RS.tag(r['subject'], n, rs if rs is not None else RS.resets())}"


# artpipe/fill_queue.FLIGHT_FRAME, the same pattern: a flight record is named by its candidate (flight_cut4), its judged
# frames (RM_Shirrel_Flying_1_east) or a flight_<n> source file (ARTEVAL_FLIGHT_HARDEN_REROLLS_SKIP_BODY_LOCK)
FLIGHT_TOKEN = re.compile(r"_fly(?:ing)?_?\d|(?:^|[_/])flight(?![a-z])", re.I)
FLIGHT_ACCEPT = "acceptance: flyer_gate.py flipbook %s (exit 0), never a judge's look at a whole-creature frame"


def is_flight_record(r: dict) -> bool:
    """A judged flip-book (flight frames), not the def's static body."""
    names = [spec_key(r), str(r.get("artpipe_job") or ""), str(r.get("target_texpath") or "")]
    return (any(FLIGHT_TOKEN.search("_" + n) for n in names if n)
            or any(str(k).lower().startswith("flight") for k in (r.get("source_files") or {})))


def is_flight_row(row: dict) -> bool:
    """A regen row flight_layer_rows made (layered or held): later passes must not re-id or re-prompt it."""
    return bool(FLIGHT_TOKEN.search(str(row.get("id") or "")))


def _flyer_gate():
    art = ROOT / "src/RimMandrake/Utils/art"
    if str(art) not in sys.path:
        sys.path.append(str(art))
    import flyer_gate
    return flyer_gate


def flyer_defs() -> set:
    """Every def the flyer pipeline knows: flyer_regen_plan.json's flyers, the cut-out sets, the wing designs."""
    G = _flyer_gate()
    return set(G.plan_rows()) | set(G.DEF_SETS) | set(G.wing_designs())


def body_master_job(r: dict) -> str:
    """The artpipe job an ACCEPTED static body was drawn by, which a flight reroll's wing layers derive from: the row's
    east master (fill_queue derives north/south from `<row>_east`). Only when the judged east picture IS that job's
    render (source_files east named `<artpipe_job>_east`); art drawn outside the pipeline has no job to derive from,
    so it yields "" and the flight reroll stays held (ARTEVAL_WIRE_FLYER_MASTER_NOBODY_WRITES_IT)."""
    if r.get("decision") != "ACCEPT" or is_flight_record(r):
        return ""
    job = str(r.get("artpipe_job") or "").strip()
    east = (r.get("source_files") or {}).get("east")
    if not job or not east or Path(str(east)).stem != f"{job}_east":
        return ""
    return f"{job}_east"


# a verdict ON the body picture; a HOLD_* (error, input, kept) judged nothing, so it neither records nor withdraws
BODY_VERDICTS = ("ACCEPT", "REGEN", "ESCALATE", "REGEN_AFTER_SOURCE")


def latest_masters(recs, eligible=None) -> dict:
    """subject -> master_job when its latest (by `at`) static-body verdict is an ACCEPT that recorded one: a later
    REGEN/ESCALATE of the body (a compare veto, a reroll) withdraws the master; a HOLD_* is no verdict. Per subject,
    not per candidate: a rival candidate's later REGEN withdraws it too, which only holds the reroll (fails safe).
    Check eligibility after selecting the verdict, so a vetoed master never falls back to an older ACCEPT."""
    best = {}
    for r in recs:
        if is_flight_record(r) or r.get("decision") not in BODY_VERDICTS or not r.get("subject"):
            continue
        at = _instant(r.get("at"))
        if r["subject"] not in best or at >= best[r["subject"]][0]:
            best[r["subject"]] = (at, r)
    return {s: r["master_job"] for s, (_, r) in best.items()
            if r["decision"] == "ACCEPT" and r.get("master_job") and (eligible is None or eligible(r))}


def master_finished(job: str, queue: Path | None = None) -> bool:
    """The master job still holds an ok render in the artpipe queue (what artpiped's derive_from needs): a deleted or
    failed master is no master."""
    q = queue or artpipe_queue()
    m = q / "done" / f"{job}.manifest.json"
    try:
        ok = m.is_file() and json.loads(m.read_text()).get("status") == "ok"
    except (OSError, ValueError):
        return False
    return ok and (q / "_artsrc" / job / f"{job}.png").is_file()


def accepted_masters(runs: Path, extra=(), job_ok=master_finished, *, run_id="") -> dict:
    """Live queue masters from production body verdicts, subject to the art ledger's picture verdicts.
    Audit and wholeset redraw requests do not withdraw a master."""
    import round_series as RS

    @functools.cache
    def owner_state():
        art = str(HERE.parent / "art")
        if art not in sys.path:
            sys.path.insert(0, art)
        import artledger as L
        idx = L.cached_index()
        # A queue render can be accepted before its first install.
        displaced = {e["prev"] for e in idx.events
                     if e.get("type") == "live" and e.get("prev") and e["prev"] != e.get("sha")}
        return idx, displaced - {e["sha"] for e in idx.live.values()}

    def eligible(r):
        if job_ok is not None and not job_ok(r["master_job"]):
            return False
        shas = RS.picture_key(r)
        if not shas:
            return True
        idx, displaced = owner_state()
        return not any(sha in displaced or idx.is_purged(sha) or sha in idx.bans
                       or (sha in idx.rejected and idx.rejection(sha)) for sha in shas)

    recs = list(RS.production_decisions(runs))
    recs.extend((run_id, r) for r in extra)
    verdicts = (r for run, r in recs
                if r.get("decision") == "ACCEPT" or not run.startswith(("audit_", "wholeset_")))
    return latest_masters(verdicts, eligible)


def flight_layer_rows(r: dict, base: dict, designs: dict | None = None, def_sets: dict | None = None) -> list:
    """A flight REGEN filed as the layered recipe (flyer_stable_body_study.md 3.1, 3.4): one wing-layer row per facing
    and pose, prompted by flyer_gate.wing_prompt and derived from the accepted body master, accepted only by the
    flip-book gate. Redrawing N whole creatures is the recipe that drifts, so with no wing design or no accepted master
    (`derive_from` / `master_job` on the record) the one row returned keeps no plan and is REFUSED by fill_queue's
    flight-frame gate: reported unfiled with the route, never filed as a whole creature."""
    G = _flyer_gate()
    designs = G.wing_designs() if designs is None else designs
    def_sets = G.DEF_SETS if def_sets is None else def_sets
    subj = r["subject"]
    d = designs.get(subj)
    master = str(r.get("derive_from") or r.get("master_job") or "").strip()
    sets = ", ".join(def_sets.get(subj) or []) or f"<{subj} cut-out set, owed>"
    accept = FLIGHT_ACCEPT % sets
    findings = ", ".join(r["regen"]["findings"])
    if not d or not master:
        owed = "; ".join(x for x in ((f"no wing design for {subj} in {G.WING_DESIGNS.relative_to(ROOT)}" if not d else ""),
                                     ("no accepted body master (derive_from)" if not master else "")) if x)
        # the id carries the flight marker even for a round candidate (arteval_<DEF>_r2), so fill_queue's gate sees it
        rid = base["id"] if FLIGHT_TOKEN.search(base["id"]) else base["id"] + "_flight"
        return [dict(base, id=rid, style_notes=base["style_notes"] + f"; flight reroll held for the layered recipe: "
                     f"{owed}; {accept}")]
    rows = []
    # a layer has its own lane (fill_queue.wing_layer_slot) and no destination: the base row's body target_texpath
    # would bind three poses per facing to the body lane on sheets and installers (ARTEVAL_FIX_WING_LAYERS_SQUAT_BODY_LANE)
    lane = {k: v for k, v in base.items() if k not in ("target_texpath", "install_to", "slot", "ask")}
    for facing in G.FACINGS:
        for pose in G.WING_POSES:
            rows.append(dict(lane, id=f"{base['id']}_flight_{facing}_{pose}", facings=[facing], plan=d["plan"],
                             slot=f"_wing:{subj}/{facing}/{pose}",
                             derive_from=master, prompt=G.wing_prompt(subj, facing, pose) + f" Fixes: {findings}.",
                             style_notes=base["style_notes"] + f"; layered recipe: {pose} wing layer, {facing}, "
                             f"composited by flyer_lock.py compose; {accept}"))
    return rows


def regen_jobs(recs: list, run_id: str, neutralize=None, hits=None, rs: dict | None = None, texpath_of=None,
               designs: dict | None = None, def_sets: dict | None = None, masters: dict | None = None) -> list:
    """fill_queue.py rows (JSON art list) for every REGEN — filed only with --file-regens. A row with facings gets a
    prompt the filing gate accepts (gate_clean_prompt); the row's style_notes say what was done.
    Every row names the texPath it redraws (the judged record's, else TEXPATH_OF(def), default the def's adult body
    texPath from the repo defs): fill_queue infers one only for a def that draws exactly one, and refused flyers
    (body + flight frames) as REFUSED_UNCONFIRMED (ARTEVAL_REGEN_ROWS_FIX_MISSING_TARGET). An unresolvable def gets
    no guessed path: its row is refused at filing and file_regen_jobs reports it unfiled.
    A flight record (is_flight_record) is filed as wing-layer rows, never a whole creature (flight_layer_rows); one
    that names no master of its own takes `masters[subject]` (accepted_masters: the body ACCEPT that recorded it)."""
    if texpath_of is None:
        def texpath_of(d):
            import fauna_spec as FS
            return FS.body_texpath(d)
    rows = []
    for r in recs:
        if r["decision"] != "REGEN":
            continue
        rq = r["regen"]["request"]
        tp = r.get("target_texpath") or texpath_of(r["subject"])
        rows.append({"id": regen_job_id(r, rs), "rimflow_item_id": "ART_EVAL_PIPELINE_BUILD_OPUS_GRADES_FIRST",
                     "target_def": r["subject"], "prompt": rq["prompt"], "canvas_w": r.get("canvas_rule") or 1024, "canvas_h": r.get("canvas_rule") or 1024,
                     "facings": [] if r["module"] in ("catch", "ground_cover", "bush", "tree", "special") else ["south", "east", "north"],
                     "style_notes": "art_eval regen round %s; fixes: %s" % (r.get("round"), ", ".join(r["regen"]["findings"])),
                     "reference": "", "priority": 40, "source_run": run_id}
                    | ({"replaces_kept": True, "install_by_card": r["install_by_card"],
                        "style_notes_kept": "replaces owner-kept art: install with art.py install --by-card \"%s\"; "
                                            "revert record in the run's decisions.jsonl" % r["install_by_card"]}
                       if r.get("replaces_kept") else {})
                    | ({"drawsize": r["drawsize"]} if r.get("drawsize") else {})
                    | ({"module": r["module"]} if r.get("module") else {})
                    | ({"target_texpath": tp} if tp else {}))
        if not r.get("canvas_rule"):
            rows[-1]["style_notes"] += "; canvas 1024: the spec has no drawSize"
        if is_flight_record(r):   # its whole-creature prompt is replaced, not cleaned (no rewrite model call)
            if not (r.get("derive_from") or r.get("master_job")) and (masters or {}).get(r["subject"]):
                r = dict(r, master_job=masters[r["subject"]])
            rows[-1:] = flight_layer_rows(r, rows[-1], designs, def_sets)
            continue
        if rows[-1]["facings"]:
            keep = (rq.get("keep") or "").strip()
            base = rows[-1]["prompt"]
            if keep and keep in base and not (hits or _gate_hits)(keep):
                # a veto's reason is not facing talk to be neutralised away: clean the rest, put the reason back
                base = base.replace(keep, "").strip()
                cleaned, how = gate_clean_prompt(base, neutralize, hits)
                rows[-1]["prompt"] = (cleaned + " " + keep) if how != "STILL_REFUSED" else base + " " + keep
            else:
                rows[-1]["prompt"], how = gate_clean_prompt(base, neutralize, hits)
            if how != "unchanged":
                rows[-1]["style_notes"] += "; prompt_gate: " + how
    return rows


def write_delegated(recs: list):
    day = dt.date.today().isoformat()
    d = ROOT / "infrastructure/state/delegated" / day
    d.mkdir(parents=True, exist_ok=True)
    for r in recs:
        (d / f"{spec_key(r)}.json").write_text(json.dumps({
            "judge_model": r["models"], "brief": "skills/rimworld-art-evaluation (prompt versions inside)",
            "subject": r["subject"], "decision": r["decision"], "reasons": r["reasons"],
            "prompt_versions": r["prompt_versions"], "image_sha256": r["image_sha256"],
            # the judged pictures' own bytes (the card images are processed copies): what a guard checks an install by
            "source_sha256": r.get("source_sha256") or {}}, indent=1))


def summary(recs: list, run_id: str, test: bool) -> str:
    L = [f"# art_eval run {run_id}{' (TEST — nothing installed, no rounds counted)' if test else ''}", "",
         "| subject | cand | template/module | Opus band | GPT | decision | s | reasons |", "|---|---|---|---|---|---|---|---|"]
    for r in recs:
        g = r.get("gpt") or {}
        L.append(f"| {r['subject']} | {r.get('candidate') or ''} | {r['template']}/{r['module']} | "
                 f"{(r.get('opus') or {}).get('band', '-')} | {(g.get('reply') or {}).get('verdict', '-')} | **{r['decision']}** | "
                 f"{r.get('seconds', '')} | {'; '.join(r['reasons'])[:400]} |")
    esc = [r for r in recs if r["decision"] in ("ESCALATE", "HOLD_ERROR", "HOLD_CANVAS") or "kept-but-flagged" in " ".join(r["reasons"])]
    if esc:
        L += ["", "## One line each for the owner"] + [f"- {r['subject']}: {r['decision']} — {r['reasons'][-1]}" for r in esc]
    models = sorted({m for r in recs for k in r["models"].values() for meta in (k if isinstance(k, list) else [k])
                     for m in (meta.get("models_reported") or [meta.get("model_reported")] if meta else []) if m})
    L += ["", f"Models reported: {', '.join(models) or 'none'} · prompt versions: `{versions_key(recs[0]['prompt_versions']) if recs else ''}`"]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ departures brief
def write_brief(defname: str, rev_call=None) -> dict:
    spec = C.pilot_spec(defname + ":A") if ":" not in defname else C.pilot_spec(defname)
    prompt = C.brief_prompt(spec, PROMPTS / "departures_brief.md")
    work = storage_root() / "briefs"; work.mkdir(parents=True, exist_ok=True)
    text, meta = (rev_call or (lambda p: call_claude(p, work, "opus", timeout=240, tools="")))(prompt)
    b = C.finish_brief(P.parse_reply(text), spec, meta, P.prompt_version(PROMPTS / "departures_brief.md"), now())
    C.BRIEFS.mkdir(parents=True, exist_ok=True)
    (C.BRIEFS / f"{spec['subject']}.json").write_text(json.dumps(b, indent=1))
    return b


# ------------------------------------------------------------------ regression
def regress_row(row: dict, subject: str, d: str) -> dict:
    """One row's result. A HOLD_* (transport error, missing panel, kept art) decided nothing: it is UNMEASURED, never a
    pass. (2026-10-23: a session-limit outage made every row HOLD_ERROR and the NOT_ACCEPT rows "passed".)
    A row's `known_miss` names the OPEN criteria-ledger entry of a miss that the judge already had. The row still fails;
    the name only tells it apart from a row that a change broke."""
    measured = d == "ACCEPT" or d in ("REGEN", "ESCALATE", "REGEN_AFTER_SOURCE")
    ok = measured and (d == "ACCEPT") == (row["expect"] == "ACCEPT")
    out = {"subject": subject, "expect": row["expect"], "got": d, "pass": ok,
           "unmeasured": not measured, "why": row.get("why")}
    if measured and not ok and row.get("known_miss"):
        out["known_miss"] = row["known_miss"]
    return out


def regress_set() -> tuple[list, list, str]:
    """(rows, specs, versions key) of the regression set on the current prompts and templates: the key a regress run
    records, so regress_holds.py can tell a run made on these versions from an older one."""
    rows = [json.loads(l) for l in (STATE / "regression.jsonl").read_text().splitlines() if l.strip()]
    specs = [C.pilot_spec(r["pilot"]) if r.get("pilot") else C.load_spec(ROOT / r["spec"]) for r in rows]
    versions = {t: prompt_versions(t) for t in sorted({s["template"] for s in specs})}
    return rows, specs, "regress#" + hashlib.sha256(json.dumps(versions, sort_keys=True).encode()).hexdigest()


def regress(rev: Reviewers | None = None, run_id: str | None = None, max_new: int | None = None) -> dict:
    """Re-run every regression row on the current prompt versions; a row passes when the decision lands in its
    expected class (ACCEPT vs not). Writes infrastructure/state/art_eval/regression_runs/<run>.json.
    run_id resumes a regress run (the set outgrew one 8-minute call); max_new judges at most that many rows this
    call and returns {"incomplete": n} while judgeable rows remain. Missing pictures hold a row unmeasured and
    can be retried on resume. A resume requires a matching fingerprint of the prompts and every template used
    by the set (regression_resume_mixes_plant_versions)."""
    rows, specs, vk = regress_set()
    rid = run_id or "regress_" + dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    rdir = STATE / "runs" / rid
    manifest, decisions = rdir / "run.json", rdir / "decisions.jsonl"
    done = set()
    if manifest.is_file() or decisions.is_file():
        try:
            meta = json.loads(manifest.read_text())
        except (OSError, ValueError):
            meta = {}
        if not isinstance(meta, dict) or meta.get("versions_key") != vk:
            raise SystemExit(f"{rid} has different or unverified prompt versions: start a new regress run")
        if decisions.is_file():
            done = {spec_key(json.loads(l)) for l in decisions.read_text().splitlines() if l.strip()}
    todo = [s for s in specs if spec_key(s) not in done]
    blocked = {}
    for s in todo:
        absent = [panel for panel, path in C.source_files(s).items() if not Path(path).is_file()]
        if absent:
            blocked[spec_key(s)] = absent
    todo = [s for s in todo if spec_key(s) not in blocked]
    recs = {spec_key(r): r for r in run(todo[:max_new] if max_new else todo, rid, rev=rev, test=True, run_versions_key=vk)}
    missing = [spec_key(s) for s in todo if spec_key(s) not in recs]
    if missing:
        return {"run": rid, "incomplete": len(missing), "total": len(specs)}
    res = []
    for row, s in zip(rows, specs):
        absent = blocked.get(spec_key(s))
        res.append(regress_row(row, s["subject"], "HOLD_INPUT" if absent else recs[spec_key(s)]["decision"]))
        if absent:
            res[-1]["missing_images"] = absent
    out = {"versions_key": vk, "run": rid, "at": now(),
           "passed": sum(r["pass"] for r in res), "total": len(res),
           "unmeasured": sum(r["unmeasured"] for r in res), "rows": res}
    (STATE / "regression_runs").mkdir(exist_ok=True)
    (STATE / "regression_runs" / f"{rid}.json").write_text(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------ selftest support (mock reviewers)
def selftest_dry_run(tmp: Path) -> list:
    from PIL import Image, ImageDraw
    def sprite(p, h):
        im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([60, 256 - h, 196, 250], fill=(120, 90, 60, 255))
        im.save(p)
        return str(p)
    imgs = {f: sprite(tmp / f"{f}.png", 150 + i) for i, f in enumerate(("south", "east", "north"))}
    imgs["scale"] = sprite(tmp / "scale.png", 100)
    base = {"template": "creature", "module": "walker", "invented": True, "description": "a beast", "images": imgs}
    specs = [dict(base, subject=n) for n in ("RM_DryGood", "RM_DryBad", "RM_DryWeak", "RM_DryKept")]
    specs[3]["owner_kept"] = True
    specs.append(dict(base, subject="RM_DryKeptRevertible", owner_kept=True,
                      kept_install=[{"mod": "SWBestiary", "rel": "Things/Pawn/X/X_south.png", "sha": "a" * 64}]))
    specs.append(dict(base, subject="RM_DryKeptAccepted", owner_kept=True,
                      kept_install=[{"mod": "SWBestiary", "rel": "Things/Pawn/Y/Y_south.png", "sha": "b" * 64}]))
    specs.append({"subject": "RM_DryBadCatch", "template": "creature", "module": "catch", "invented": True,
                  "depends_on": "RM_DryBad", "description": "dead beast",
                  "images": {"single": imgs["south"], "scale": imgs["scale"], "living_reference": {"south": imgs["south"]}}})
    tpl = P.load_template("creature")

    class Mock(Reviewers):
        def opus(self, prompt, card_dir):
            subj = re.search(r"^# (\S+) —", (card_dir / "card.md").read_text(), re.M).group(1)
            items = P.checklist_for(tpl, "walker", P.card_facts({"invented": True}))
            f = {"RM_DryBad": [{"code": "F_NORTH_FACE", "confidence": 0.95, "fix": "rear view"}],
                 "RM_DryWeak": [{"code": "F_NORTH_FACE", "confidence": 0.4, "fix": "rear view"}],
                 "RM_DryKept": [{"code": "STYLE_CARTOON", "confidence": 0.9}],
                 "RM_DryKeptRevertible": [{"code": "STYLE_CARTOON", "confidence": 0.9, "fix": "realistic"}]}.get(subj, [])
            return json.dumps({"schema": "rm-art-eval/opus@v1", "subject": subj, "observed": {},
                               "checklist": {i["id"]: {"status": "ok", "seen": "-"} for i in items},
                               "findings": f, "overall": "good" if not f else "weak"}), {"models_reported": ["mock-opus"]}

        def gpt(self, prompt, images, work):
            return json.dumps({"schema": "rm-art-eval/gpt@v1", "verdict": "strong_accept", "findings": [],
                               "concerns": [{"id": "K1", "answer": "refuted",
                                             "evidence": "the north tile shows haunches and a tail, no eyes"}]}), {"model_reported": "mock-gpt"}

        def regen(self, prompt, work):
            return json.dumps({"schema": "rm-art-eval/regen@v1", "subject": "x", "edits": [], "invariants": [],
                               "reference": "keep", "prompt": "rear view, seen from behind"}), {"models_reported": ["mock-sonnet"]}

    return run(specs, "selftest", rev=Mock(), test=True, work_root=tmp / "work", state_root=tmp / "state")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--pilot", nargs="*", default=[], metavar="DEF:LETTER[:LIVING]")
    r.add_argument("--spec", nargs="*", default=[])
    r.add_argument("--run-id", required=True)
    r.add_argument("--test", action="store_true", help="no regen rounds counted, no delegated verdicts, no filing")
    r.add_argument("--record", action="store_true", help="write infrastructure/state/delegated/<date>/<subject>.json")
    r.add_argument("--file-regens", action="store_true", help="file the regen jobs with artpipe fill_queue.py")
    b = sub.add_parser("brief"); b.add_argument("defs", nargs="+")
    g = sub.add_parser("regress")
    g.add_argument("--run-id", help="resume this regress run")
    g.add_argument("--max-new", type=int, help="judge at most N rows this call (resume with --run-id)")
    a = ap.parse_args(argv)
    if a.cmd == "brief":
        for d in a.defs:
            print(d, json.dumps(write_brief(d))[:400])
        return 0
    if a.cmd == "regress":
        o = regress(run_id=a.run_id, max_new=a.max_new)
        if o.get("incomplete"):
            print(f"regression {o['run']}: {o['incomplete']}/{o['total']} rows still to judge — "
                  f"resume: runner.py regress --run-id {o['run']}")
            return 2
        for row in o["rows"]:
            if row.get("missing_images"):
                print(f"{row['subject']}: UNMEASURED (missing {', '.join(row['missing_images'])})")
            elif not row["pass"] and not row["unmeasured"]:
                print(f"{row['subject']}: expected {row['expect']}, got {row['got']}"
                      + (f" (known miss {row['known_miss']})" if row.get("known_miss") else " (NOT a known miss)"))
        print(f"regression {o['passed']}/{o['total']} on {o['versions_key']}"
              + (f" — UNMEASURED {o['unmeasured']}/{o['total']} (HOLD_*: nothing decided; not a pass)" if o["unmeasured"] else ""))
        return 0 if o["passed"] == o["total"] else 1
    specs = [C.pilot_spec(x) for x in a.pilot] + [C.load_spec(x) for x in a.spec]
    recs = run(specs, a.run_id, test=a.test, record=a.record, file_regens=a.file_regens)
    for x in recs:
        print(f"{x['subject']}\t{x['decision']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
