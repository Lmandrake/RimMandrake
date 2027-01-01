#!/usr/bin/env python3
"""Regen round SERIES and OWNER-WRITTEN PROMPTS for the art-eval fauna loop.

Round series (owner card 2026-10-24 06:29, "After round 3 fate -> 1 + user improved prompts"): a creature whose
regen rounds were spent on foreign-image copies gets fresh rounds. Nobody edits regen_rounds.json or decision logs
for that: a RESET is one appended line in infrastructure/state/art_eval/round_resets.jsonl

    {"at": ISO, "def": DEF, "series": k, "source_run": RUN, "by_card"|"owner_said"|"why": ...}

and every counter reads through it:
  - rounds filed in the current series = 1 (the reset files round 1 from source_run's prompt) + REGEN decisions on
    the subject dated after the reset;
  - job / candidate tags carry the series so fresh jobs never collide with the old ones:
    series 0 -> "r2", series 1 -> "s1r2" (artpipe job arteval_<DEF>_s1r2_<facing>).

Owner prompts: his improvement for a creature is used VERBATIM as the creature description of the next round's
prompt, wrapped by the template sentences (style, alpha, camera/size consistency) that the pipeline owns; the facing
is stamped per job by the artpipe daemon. Sources, newest wins:
  1. infrastructure/state/art_eval/owner_prompts.jsonl  {"at", "def", "text", "owner_said"|"by_card", "source"}
     (the main window appends what he sends in chat with `fauna_drive.py owner-prompt`);
  2. a non-empty `prompt` field on a row of an owner escalation sheet
     Transient/biome_ffar/owner_escalations_*_sheet_*.decisions.json.
A sheet row's free `note` is NEVER a prompt: his notes there are complaints and instructions ("1205 px/cell?! Why?!",
"Keep original", "Make (C) into a new creature"), and pasting one verbatim as the creature description draws garbage
over a creature he may have just kept. When a note IS prompt text, the main window records it with
`fauna_drive.py owner-prompt`. Both sources are re-read on every `rows` call.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STATE = ROOT / "infrastructure/state/art_eval"
RESETS = STATE / "round_resets.jsonl"
OWNER_PROMPTS = STATE / "owner_prompts.jsonl"
ADOPTIONS = STATE / "fauna_run_adoptions.jsonl"   # non-fauna_* runs that judged fauna candidates (append-only)
SHEET_GLOB = "Transient/biome_ffar/owner_escalations_*_sheet_*.decisions.json"

STYLE_HEAD = ("A single RimWorld creature sprite of the {label}, painterly vanilla RimWorld style, realistic, "
              "transparent background.")   # the queue adds HOUSE_ART_REGISTER ("no outlines"); said here, it would not
STYLE_TAIL = ("Same low, angled game camera and the same body size in every drawing. The edges fade cleanly into "
              "transparency with no coloured fringe.")


def _instant(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _order(r: dict) -> tuple:
    """When a reset/stop line happened: its stamp, then its place in the file. Stamps are whole seconds, so a reset
    appended in the same second as a stop is newer only by file order (ROUND_SERIES_FIX_SAME_SECOND_RESTART)."""
    return (_instant(r.get("at")), r.get("_seq", -1))


def _jsonl(p: Path) -> list:
    if not p.is_file():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def resets(path: Path = RESETS) -> dict:
    """{def: latest reset record}; the record's series = how many resets that def has had. A STOP line
    ({"stop": true}) after the reset (stamp, then file order) is attached as rec["stopped"] (the series is over: nothing is filed,
    judged or installed for it until a new reset)."""
    out, stops = {}, {}
    for n, r in enumerate(_jsonl(path)):
        if not r.get("def"):
            continue
        r = dict(r, _seq=n)             # file order breaks a same-second tie (stamps are whole seconds)
        box = stops if r.get("stop") else out
        if r["def"] not in box or _order(r) >= _order(box[r["def"]]):
            box[r["def"]] = r
    memo = None
    for d, s in stops.items():
        if d in out:
            targets = [d]
        else:
            if memo is None:
                memo = _subject_memo()
            me = subject(d, memo)
            targets = [k for k in out if subject(k, memo) == me]
        for k in targets:
            prev = out[k].get("stopped")
            if _order(s) > _order(out[k]) and (prev is None or _order(s) > _order(prev)):
                out[k] = dict(out[k], stopped=s)
    return out


_SUBJECTS: dict = {"aliases": None, "memo": {}}   # memo valid while the art ledger's alias map object is unchanged


def _subject_memo() -> dict:
    import sys
    art = str(HERE.parent / "art")
    if art not in sys.path:
        sys.path.insert(0, art)
    import artledger as AL
    al = AL.subject_aliases()          # the same object until the alias file changes (artledger reloads by mtime)
    if _SUBJECTS["aliases"] is not al:
        _SUBJECTS.update(aliases=al, memo={}, AL=AL)
    return _SUBJECTS["memo"]


def subject(defname: str, memo: dict | None = None) -> str:
    """The creature a def is, following renames (SERIES_STOP_FIX_RENAMED_DEF_ESCAPES): the art ledger's subject key
    ('RSW_Chikka' and 'RM_Chikka' -> 'chikka') folded through its alias file (subject_aliases.json, whose keys may be
    a bare subject key or a whole def), so a reset or stop recorded under an old defName governs the renamed def."""
    memo = _subject_memo() if memo is None else memo
    if defname not in memo:
        AL = _SUBJECTS["AL"]
        memo[defname] = AL.canonical_subject(AL.subject_key(AL.canonical_subject(defname)))
    return memo[defname]


def record(defname: str, rs: dict | None = None):
    """The def's current series record, merged across every def name that is the same creature: the newest reset
    among them, with `stopped` set when the newest stop among them came after it (stamp, then file order). None without
    a reset."""
    rs = resets() if rs is None else rs
    if not rs:
        return None
    memo = _subject_memo()
    me = subject(defname, memo)
    same = [r for d, r in rs.items() if d == defname or subject(d, memo) == me]
    if len(same) <= 1:
        return same[0] if same else None
    cur = max(same, key=_order)
    stops = [r["stopped"] for r in same if r.get("stopped")]
    stop = max(stops, key=_order) if stops else None
    cur = {k: v for k, v in cur.items() if k != "stopped"}
    if stop and _order(stop) > _order(cur):
        cur["stopped"] = stop
    return cur


def stopped(defname: str, rs: dict | None = None):
    """The stop record if the def's current series was stopped (under this name or any name of the same creature),
    else None."""
    r = record(defname, rs)
    return r.get("stopped") if r else None


def add_stop(defname: str, prov: dict, path: Path = RESETS, now: str | None = None) -> dict:
    """End the def's current series (e.g. the owner kept or picked its art meanwhile). Append-only, like a reset."""
    if not any(prov.get(k) for k in ("by_card", "owner_said", "per_ruling", "why")):
        raise ValueError("say why the series stops (--owner-said/--by-card/--per-ruling/--why)")
    rs = resets(path)
    if record(defname, rs) is None:
        raise ValueError(f"{defname} has no fresh series to stop")
    rec = {"at": now or datetime.now().astimezone().isoformat(timespec="seconds"), "def": defname, "stop": True,
           "series": series(defname, rs)}
    rec.update({k: v for k, v in prov.items() if v})
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def keeps_after(keeps: list, judged_at) -> list:
    """The owner keeps made AFTER the first-pass judgement at JUDGED_AT (or with no time, or no judgement time): the
    kept-art card (2026-10-23 06:42, "kept art JUDGED REALLY BAD ... redraw") covers the keep that judgement saw, never
    one he made after it — `fauna_drive install` refuses those rather than overwrite his newer word."""
    j = _instant(judged_at) if judged_at else 0.0
    out = []
    for k in keeps:
        t = _instant(k.get("at") or k.get("ts"))     # his click (`at`) when recorded, else the ledger stamp
        if not j or not t or t > j:
            out.append(k)
    return out


def keeps_since(keeps: list, reset_at) -> list:
    """The owner keeps stamped strictly AFTER RESET_AT (FRESH_SERIES_STOP_FIX_AFTER_OWNER_KEEP): a keep of the live art
    made after the series reset is his newer word and stops the series until he re-asks (a newer reset). A keep with
    no stamp cannot be shown newer and does not count (it would block every later reset for good)."""
    r = _instant(reset_at) if reset_at else 0.0
    if not r:
        return []
    return [k for k in keeps if _instant(k.get("at") or k.get("ts")) > r]


def series(defname: str, rs: dict | None = None) -> int:
    r = record(defname, rs)
    return int(r["series"]) if r else 0


def tag(defname: str, n: int, rs: dict | None = None) -> str:
    k = series(defname, rs)
    return f"r{n}" if k == 0 else f"s{k}r{n}"


def adopted_runs(path: Path | None = None) -> set:
    return {r["run"] for r in _jsonl(path or ADOPTIONS) if r.get("run")}


def is_fauna_run(run: str, adoptions: Path | None = None) -> bool:
    """A run whose decisions count toward fauna rounds: named fauna_*, or adopted by an append-only line (a fauna
    candidate judged under another run id, e.g. judgestall_20261028). audit_*/wholeset_*/owner_* never count."""
    return run.startswith("fauna_") or run in adopted_runs(adoptions)


def adopt_run(run: str, prov: dict, path: Path | None = None, runs_dir: Path = STATE / "runs",
              now: str | None = None) -> dict:
    """Count RUN's decisions as fauna rounds from now on. Append-only; never edits a decision log."""
    if not any(prov.get(k) for k in ("by_card", "owner_said", "per_ruling", "why")):
        raise ValueError("say why the run is adopted (--owner-said/--by-card/--per-ruling/--why)")
    if not (runs_dir / run / "decisions.jsonl").is_file():
        raise ValueError(f"{run}: no decisions.jsonl under {runs_dir}")
    rec = {"at": now or datetime.now().astimezone().isoformat(timespec="seconds"), "run": run}
    rec.update({k: v for k, v in prov.items() if v})
    dest = path or ADOPTIONS
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def decisions(runs_dir: Path = STATE / "runs", prefix: str = "fauna_", adoptions: Path | None = None):
    adopted = adopted_runs(adoptions) if prefix == "fauna_" else set()
    files = set(runs_dir.glob(f"{prefix}*/decisions.jsonl")) | {runs_dir / r / "decisions.jsonl" for r in adopted}
    for f in sorted(files):
        if not f.is_file():
            continue
        for line in f.read_text().splitlines():
            if line.strip():
                yield f.parent.name, json.loads(line)


PICTURE_KEYS = ("south", "east", "north", "west", "single")   # the judged picture; the scale panel is derived


def picture_key(rec: dict) -> frozenset | None:
    """The judged picture's identity: its facing source shas (decision record `source_sha256`). None when the record
    predates source shas, so it can never be merged with another picture."""
    k = frozenset(v for f, v in (rec.get("source_sha256") or {}).items() if f in PICTURE_KEYS and v)
    return k or None


def round_key(rec: dict) -> frozenset | None:
    """The picture a regen round is counted against: the one that came in. A facing repair judges corrected copies
    (`source_sha256` names those) and records the incoming pictures as `original_source_sha256`."""
    return picture_key({"source_sha256": rec.get("original_source_sha256") or rec.get("source_sha256")})


def production_decisions(runs_dir: Path = STATE / "runs"):
    """(run, record) for every run that was not a --test run (run.json test false); test runs never count rounds."""
    for f in sorted(runs_dir.glob("*/decisions.jsonl")):
        try:
            if json.loads((f.parent / "run.json").read_text()).get("test", True):
                continue
        except (OSError, ValueError):
            continue
        for line in f.read_text().splitlines():
            if line.strip():
                yield f.parent.name, json.loads(line)


def _in_series(r: dict, rs: dict) -> bool:
    cur = record(r["subject"], rs)
    return not (cur and _instant(r.get("at")) <= _instant(cur["at"]))


def regened_pictures(recs, rs: dict | None = None) -> dict:
    """{(def, round_key): {"run", "round"}} for the first REGEN of each picture in the def's current series.
    A picture judged again (the same creature listed in two biome batches) must not spend a second round
    (ARTEVAL_ROUNDS_FIX_REJUDGE_DOUBLE_COUNT: RM_Mullgoth escalated after two renders)."""
    rs = resets() if rs is None else rs
    out = {}
    for run, r in recs:
        k = round_key(r)
        if r.get("decision") != "REGEN" or k is None or not _in_series(r, rs):
            continue
        out.setdefault((r["subject"], k), {"run": run, "round": r.get("round") or 1})
    return out


def regen_counts(recs, rs: dict | None = None) -> dict:
    """{def: rounds filed in the CURRENT series}. Series 0: the number of REGENed PICTURES (one picture judged REGEN
    in two runs is one round). After a reset: 1 (round 1 re-filed by the reset) + REGENed pictures dated after it
    (following renames through `subject()`)."""
    rs = resets() if rs is None else rs
    memo = _subject_memo() if rs else None
    n, seen = {}, set()
    reset_post, reset_seen = {}, set()
    for _, r in recs:
        d = r["subject"]
        if r.get("decision") != "REGEN" or not _in_series(r, rs):
            continue
        k = round_key(r)
        if rs and record(d, rs) is not None:
            n.setdefault(d, 0)
            sub = subject(d, memo)
            if k is not None:
                if (sub, k) in reset_seen:
                    continue
                reset_seen.add((sub, k))
            reset_post[sub] = reset_post.get(sub, 0) + 1
        else:
            if k is not None:
                if (d, k) in seen:
                    continue
                seen.add((d, k))
            n[d] = n.get(d, 0) + 1
    for d in set(rs) | {d for d in n if rs and record(d, rs) is not None}:
        n[d] = 1 + reset_post.get(subject(d, memo), 0)
    return n


def apply_to_rounds(rounds: dict, recs, rs: dict | None = None) -> dict:
    """runner.run's `rounds` (prior regen rounds per subject) with every reset subject replaced by its series count,
    so the cap of 3 applies to the fresh series. regen_rounds.json itself is never rewritten for a reset."""
    rs = resets() if rs is None else rs
    if not rs:
        return rounds
    cnt = regen_counts(recs, rs)
    memo = _subject_memo()
    by_sub = {subject(d, memo): cnt[d] for d in cnt if record(d, rs) is not None}
    out = dict(rounds)
    for d in set(rs) | {d for d in out if record(d, rs) is not None}:
        out[d] = cnt.get(d, by_sub.get(subject(d, memo), 1))
    return out


def add_reset(defname: str, source_run: str, prov: dict, path: Path = RESETS, now: str | None = None) -> dict:
    if not any(prov.get(k) for k in ("by_card", "owner_said", "per_ruling")):
        raise ValueError("a round reset is the owner's decision: give --by-card, --owner-said or --per-ruling")
    rec = {"at": now or datetime.now().astimezone().isoformat(timespec="seconds"), "def": defname,
           "series": series(defname, resets(path)) + 1, "source_run": source_run}
    rec.update({k: v for k, v in prov.items() if v})
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


# ------------------------------------------------------------------ owner prompts
def owner_prompts(root: Path = ROOT, path: Path = OWNER_PROMPTS) -> dict:
    """{def: {"text", "at", "source"}} newest per def across owner_prompts.jsonl and the owner sheets' `prompt` fields."""
    found = {}

    def put(d, text, at, source):
        text = (text or "").strip()
        if not text:
            return
        if d not in found or _instant(at) >= _instant(found[d]["at"]):
            found[d] = {"text": text, "at": at, "source": source}

    for r in _jsonl(path):
        put(r.get("def"), r.get("text"), r.get("at"), f"{path.name}:{r.get('at')}")
    for f in sorted(root.glob(SHEET_GLOB)):
        try:
            sheet = json.loads(f.read_text())
        except (ValueError, OSError):
            continue
        rs = sheet.get("reviewStatus") or {}
        at = rs.get("at") or datetime.fromtimestamp(f.stat().st_mtime).astimezone().isoformat(timespec="seconds")
        decs = sheet.get("decisions")
        if not isinstance(decs, dict):
            continue
        for d, v in decs.items():
            if isinstance(v, dict):
                put(d, v.get("prompt"), at, f"{f.relative_to(root)}#{d}")     # never v["note"]: see module doc
    return found


def compose_owner_prompt(label: str, text: str) -> str:
    """His text verbatim between the template's own sentences. Nothing of his is reworded or dropped."""
    return " ".join([STYLE_HEAD.format(label=label), text.strip(), STYLE_TAIL])


def label_of(spec: dict) -> str:
    lab = spec.get("label") or spec.get("subject", "creature")
    return re.sub(r"\s+", " ", str(lab)).strip()
