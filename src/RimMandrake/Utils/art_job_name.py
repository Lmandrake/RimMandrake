"""art_job_name.py — the one naming helper for every art job sent to Codex.

Ticket RIMMANDRAKE_NAME_ART_CODEX_JOBS_BY_THING_DRAWN_ON_FLEET_NOW.
Every art starter calls `art_job_name()` (or one of its thin adapters `from_artpipe_job()` / `from_out_path()`, which
both delegate to `art_job_name()`) so FLEET_NOW always reads:

    Art: <plain name of the thing> (<size or view>) [· <TICKET_ID>]
    Art: unknown thing (<job id>)

Never a bare hash, never `$imagegen`, and never raw prompt text.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

_HEX_HASH_RE = re.compile(r"^[0-9a-fA-F]{16,}$")
_PROMPT_NOISE_RE = re.compile(r"^\s*(use\s+)?\$imagegen\b|^\s*\[artpipe\s+job\b", re.I)
_FACING_WORDS = ("north", "south", "east", "west")
_PREFIX_STRIP_RE = re.compile(
    r"^(?:front_back_\d{6,8}_|xart_|regen_\d{6,8}_|reskin_\d{6,8}_|"
    r"(?:RM|RSW|RUT|VFEFactory|VFE)_)+"
)
_SUFFIX_NOISE_RE = re.compile(
    r"(?:_raw(?:_\d+)?|_r\d+|_v\d+|_variant|_improve(?:_[a-z])?|_final|_cand\w*|"
    r"_(?:north|south|east|west))+$",
    re.I,
)
_CAMEL_BOUNDARY_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def _clean_single_line(text: object) -> str:
    if text is None:
        return ""
    return " ".join(str(text).split()).strip()


def _is_cryptic(text: str) -> bool:
    if not text:
        return True
    if _HEX_HASH_RE.match(text):
        return True
    if _PROMPT_NOISE_RE.search(text):
        return True
    return False


def plain_thing_name(raw: object) -> str | None:
    """Turn a defName, slug, or plain label into a readable thing name, or None when unknown/cryptic."""
    s = _clean_single_line(raw)
    if _is_cryptic(s):
        return None
    # Keep human phrases (already contain spaces or commas) as written, only stripping leading def prefixes.
    if " " in s or "," in s:
        s2 = re.sub(r"^(?:RM|RSW|RUT)_", "", s).strip()
        return None if _is_cryptic(s2) else s2
    # Technical defName or file slug: strip known prefixes/suffixes, split underscores and CamelCase.
    s2 = _PREFIX_STRIP_RE.sub("", s)
    s2 = _SUFFIX_NOISE_RE.sub("", s2)
    if not s2 or _is_cryptic(s2):
        return None
    parts = []
    for tok in s2.replace("-", "_").split("_"):
        if not tok:
            continue
        if _HEX_HASH_RE.match(tok):
            continue
        parts.append(_CAMEL_BOUNDARY_RE.sub(" ", tok))
    out = _clean_single_line(" ".join(parts))
    return None if _is_cryptic(out) else out


def _canvas_label(canvas: object) -> str | None:
    if not isinstance(canvas, dict):
        return None
    w = canvas.get("width")
    h = canvas.get("height")
    if isinstance(w, (int, float)) and isinstance(h, (int, float)) and w > 0 and h > 0:
        wi, hi = int(w), int(h)
        return f"{wi} px" if wi == hi else f"{wi}x{hi} px"
    return None


def _facing_from_slug(slug: str) -> str | None:
    tokens = [t.lower() for t in re.split(r"[^A-Za-z0-9]+", slug or "") if t]
    for tok in reversed(tokens):
        if tok in _FACING_WORDS:
            return tok
    return None


def art_job_name(
    thing: object = None,
    *,
    size_or_view: object = None,
    ticket: object = None,
    job_id: object = None,
) -> str:
    """Format the canonical display name of an art job sent to Codex.

    Examples:
      art_job_name("Heemin, front and back", size_or_view="128 px")
        -> "Art: Heemin, front and back (128 px)"
      art_job_name("smelter, pristine", size_or_view="4 facings")
        -> "Art: smelter, pristine (4 facings)"
      art_job_name(None, job_id="job-42")
        -> "Art: unknown thing (job-42)"
    """
    clean_thing = _clean_single_line(thing)
    clean_ticket = _clean_single_line(ticket)
    clean_id = _clean_single_line(job_id) or "no id"
    if _is_cryptic(clean_thing):
        base = f"Art: unknown thing ({clean_id})"
    else:
        clean_sv = _clean_single_line(size_or_view)
        base = f"Art: {clean_thing} ({clean_sv})" if clean_sv else f"Art: {clean_thing}"
    if clean_ticket:
        return f"{base} · {clean_ticket}"
    return base


def from_artpipe_job(job: dict | None) -> str:
    """Build the canonical `Art: ...` name from an artpipe job JSON dict."""
    if not isinstance(job, dict):
        return art_job_name(None, job_id="no id")
    job_id = _clean_single_line(job.get("id"))
    candidates = [
        job.get("thing"),
        job.get("subject"),
        job.get("target_def"),
        (job.get("in_game_size") or {}).get("def") if isinstance(job.get("in_game_size"), dict) else None,
        (job.get("owner_ruling") or {}).get("row") if isinstance(job.get("owner_ruling"), dict) else None,
    ]
    tex = _clean_single_line(job.get("target_texpath"))
    if tex:
        candidates.append(Path(tex).name)
    candidates.append(job_id)

    thing = None
    for cand in candidates:
        thing = plain_thing_name(cand)
        if thing:
            break

    view = None
    facing = _clean_single_line(job.get("facing"))
    facings = job.get("facings")
    if facing:
        view = facing.lower()
    elif isinstance(facings, list) and facings:
        view = f"{len(facings)} facings" if len(facings) > 1 else _clean_single_line(facings[0]).lower()
    elif job_id:
        view = _facing_from_slug(job_id)

    size = _canvas_label(job.get("canvas"))
    sv_parts = [p for p in (view, size) if p]
    size_or_view = ", ".join(sv_parts) if sv_parts else None

    owner_ruling = job.get("owner_ruling") if isinstance(job.get("owner_ruling"), dict) else {}
    ticket = job.get("rimflow_item_id") or owner_ruling.get("item") or job.get("ticket")
    return art_job_name(thing, size_or_view=size_or_view, ticket=ticket, job_id=job_id)


def from_out_path(
    out_path: str | os.PathLike,
    *,
    thing: object = None,
    size_or_view: object = None,
    ticket: object = None,
    job_id: object = None,
) -> str:
    """Build the canonical `Art: ...` name from an output PNG path plus optional metadata."""
    p = Path(out_path)
    stem = p.stem
    jid = _clean_single_line(job_id) or stem or p.name
    resolved_thing = _clean_single_line(thing) if thing is not None else ""
    if _is_cryptic(resolved_thing):
        resolved_thing = plain_thing_name(stem) or ""
    resolved_sv = _clean_single_line(size_or_view)
    if not resolved_sv:
        resolved_sv = _facing_from_slug(stem) or ""
    return art_job_name(resolved_thing or None, size_or_view=resolved_sv or None, ticket=ticket, job_id=jid)


def write_item_txt(folder: str | os.PathLike, name: str) -> Path:
    """Write the single-line `item.txt` that FLEET_NOW reads from a job folder."""
    d = Path(folder)
    d.mkdir(parents=True, exist_ok=True)
    target = d / "item.txt"
    target.write_text(_clean_single_line(name) + "\n", encoding="utf-8")
    return target


def unit_description(name: str) -> str:
    """Clean single-line systemd unit Description carrying the art job name."""
    return _clean_single_line(name)
