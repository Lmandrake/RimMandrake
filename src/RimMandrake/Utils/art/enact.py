#!/usr/bin/env python3
"""enact.py — `art.py enact <decisions.json>`: carry out a ruled review sheet in ONE pass.

Owner, 2026-10-08: "after a successful art review sheet, I often will say very clearly, delete these things,
accept these things, regenerate these things, and cut this animal from the biome ... What is taking so long?"
(Transient/art_pipeline_latency_2026-10-08.md §B5, fixes F3 + F5.)

    art.py enact <decisions.json> [--apply] [--hold <subject>]... [--mark-done <row>]... [--no-deploy]

Without --apply it is a DRY RUN: the full plan is printed and nothing changes. Steps, in order:

  1 INGEST    the sheet's rulings into the art ledger (ingest.py; content-idempotent, repo-relative `via`).
              His ✕ marks are NOT carried out by ingest (it would release keeps) — step 4 does them.
  2 INSTALL   every keep/pick: per-graphic picks win over the row pick; a `_byname` column on a row with
              several graphics is ambiguous and becomes a CONFLICT. Each facing goes to the slot the ledger
              says is live for that texPath (any of our mods shipping it). A slot that is not ours (donor art
              IN GAME) is left alone. A render picked for a graphic no slot of ours ships goes to OUR path: into a
              Graphic_Random folder of ours as <base>_<letter>.png, or — when the row's def texPaths donor art —
              to <category>/<row>/<row> in that def's mod with the def's texPath moved there (never "already live").
              Variants he TICKED (not the default tick) ship too: folder files, or <res>V_<L> + alternateGraphics.
              A folder this run fills sheds the pictures he did not keep (retired: archived in the store). Anything
              with nowhere to go is a TODO. Authorised by the sheet's keep ruling.
  3 QUEUE     every `redo` row via fill_queue.py at priority 0 (ruled work first), his note verbatim as
              owner_note, the picked/in-game column as canon_reference. A row whose job already exists (its
              note verbatim, or the same target_def filed after his click) is reported, never re-filed. A FAILED
              job is re-filed (failed/ -> pending/, manifest parked in _requeued_manifests/, at most
              REFILE_CAP times) unless the same id has since run or a later job of the row covers its facing; a
              DONE render that is neither live nor purged/rejected is listed as AWAITING OWNER PICK — a row is
              "already handled" only when every job is pending/active or its render shipped or was rejected.
              Reference: "based on (b)" -> column b; a note dropping the art (or a ✕) -> none; else the in-game
              picture. A note that also asks for a rename/description stays OPEN (TODO) until --mark-done records
              the def half — an art job alone never "follows" it. A catch row (RM_XCatch) is not filed while RM_X is
              being redrawn; catch jobs drawn before RM_X was settled are withdrawn (artpipe _withdrawn/), and once
              RM_X is picked the catch is filed with RM_X's picture as its reference.
  4 ✕ DELETE  every ✕ = delete for ever + ban (owner card 2026-10-26 19:54): the picture leaves every game file and the
              art store and a ban refuses its bytes and near-duplicates on every later sheet, install and redraw
              (artledger.x_delete; `art.py unban --owner-said` lifts it). The newest mark wins: a keep of his NEWER
              than the ✕ is a CONFLICT; an in-game picture whose removal would leave a def drawing nothing is X
              PENDING until a replacement is in. A ✕ on the row's OWN pick/variant column wins for that picture,
              and a keep this same row of this same file recorded is released rather than blocking it.
  5 CUT       a row whose decision is `cut`, or `hold` with a note saying cut / not needed, is removed from
              THIS sheet's biome only (inline BiomeDef rosters and every PatchOperation whose own xpath targets
              it, read as XML elements). Our own defs are then deleted with the products/eggs/meat they alone
              use, and their textures retired through the ledger — only when NOTHING else in src/ names them.
              Donor defs are never touched (their roster row is ours; anything more needs a patch: TODO).
  6 TODO      a note on a row that is not a redo and has no queued job is NOT guessed at: it is a TODO line,
              until `--mark-done <row> [--evidence <sha>]` records it as done (an `enact_done` ledger event;
              written even on a dry run, because it records work already done by hand). Evidence starting
              "OWNER:" records the rest of the note as a question for him: it is listed as a CONFLICT.
  7 DEPLOY    only the touched mods (`deploy_custom_mods.py --apply --mod <m>`, or `--compose biomes` for a
              folded biome mod). A plan that would write a DLL while RimWorldWin64 runs is skipped and said so.
  8 SUMMARY   counts per action, CONFLICTS, TODOs; art is visible after the next game restart.

SCHEMA 2 (DESIGN 2026-10-10 §3.5/§3.6; decisions_v2.py): a record with a schema this build does not know is REFUSED.
Per-slot picks (`slots`) win over `picks`/`decision`; a ticked variant ships only on a lane that is a random pool
(`is_pool`), else it is listed as an ignored tick; legacy schema-1 ticks ship only once he says keep in the
sheet row (until then they only protect their pictures); `pool.remove` takes a picture out of a folder pool; a slot set to
`redraw` files a job for THAT slot (its texPath, its facings); `asks.more` files one job per render asked for (catch rows
wait for their creature); a redraw/more/facings ask on a `_flip:` flight slot files NO job (a flip-book is built by
the flyer pipeline) and is a TODO until `--mark-done <row> --ask flipbook`; every other ask (rename, description, size, move, facings) is a TODO until
`--mark-done <row> --ask <kind>`; `asks.cut` cuts like a `cut` decision.

Idempotent: every step compares against the current state, so a second run after success is a no-op.
--hold <subject> (repeatable, case-insensitive substring of the row key) skips those rows in every step.
"""
from __future__ import annotations

import json
import os
import re
import string
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import artledger as L  # noqa: E402
import decisions_v2 as DV  # noqa: E402
import flyer_gate as FG  # noqa: E402
import ingest as I  # noqa: E402

WRITER_TAG = "script:src/RimMandrake/Utils/art/enact.py"
CUT_NOTE = re.compile(r"\bcut\b|\bno longer needed\b|\bnot needed\b|\bremove (it|this|them) from\b", re.I)
# a note that also asks for a DEF edit (name / description): an art job carries only the picture, so such a note is not
# "followed" until --mark-done records the def half (Weeping Stones 2026-10-10: 9 renames/descriptions dropped silently)
DEF_ASK = re.compile(r"\b(re-?nam(e|ed|ing)|call (it|them)|descriptions?|describe)\b", re.I)
# a note that rejects the art in front of him: the row's in-game picture must not ride along as the redraw's reference
DROP_ART = re.compile(r"\b(drop|remove|lose|ditch|scrap)\b[^.]{0,40}\bart\b|\bredo (it )?completely\b"
                      r"|\btotal regen\b|\bstart (over|fresh)\b", re.I)
# "based on (b)" / "based on the current (b)": the column he named IS the reference
BASED_ON = re.compile(r"\b(?:based on|starting from|working from)\s+(?:the\s+)?(?:current\s+)?\(([a-zA-Z])\)", re.I)
CATCH_SUFFIX = "Catch"      # RM_HulduCatch is the catch of RM_Huldu: drawn from it, so filed only once it is settled
FACING_PREF = ("east", "south", "north", "single", "west")
LISTS = ("wildAnimals", "wildPlants", "fishTypes")
DEF_TYPES_WITH_ART = ("graphicData", "bodyGraphicData", "dessicatedBodyGraphicData", "femaleGraphicData")


# ───────────────────────────────────────────────────────────── helpers ──

def artpipe_dirs() -> dict:
    env = os.environ.get("ENACT_ARTPIPE_ROOT")
    if env:
        r = Path(env)
        return {k: r / k for k in ("pending", "active", "done", "failed")}
    sys.path.insert(0, str(HERE.parent / "artpipe"))
    import common as C  # noqa: E402
    return {"pending": C.DEFAULT_PENDING, "active": C.DEFAULT_ACTIVE, "done": C.DEFAULT_DONE,
            "failed": C.DEFAULT_FAILED}


REFILE_CAP = 3  # parked manifests per job id — same cap as requeue_flakes.py --max


def artpipe_aux() -> dict:
    """The state dir's _artsrc/ (finished renders), _requeued_manifests/ (re-file history), _withdrawn/ (jobs taken
    back: never rendered, re-filed or installed)."""
    root = artpipe_dirs()["failed"].parent
    return {"artsrc": root / "_artsrc", "parked": root / "_requeued_manifests", "withdrawn": root / "_withdrawn"}


def withdrawn_ids() -> set:
    d = artpipe_aux()["withdrawn"]
    return {f.stem for f in d.glob("*.json") if not f.name.endswith(".manifest.json")} if d.is_dir() else set()


def withdraw(j: dict, reason: str) -> None:
    """<state>/<id>.json -> _withdrawn/<id>.json with why; its manifest moves with it. An ACTIVE job is the daemon's
    and is never moved (the caller lists it instead)."""
    d, aux = artpipe_dirs(), artpipe_aux()
    src = d[j["_state"]] / f"{j['id']}.json"
    aux["withdrawn"].mkdir(parents=True, exist_ok=True)
    body = json.loads(src.read_text())
    body.update(withdrawn_reason=reason, withdrawn_from=j["_state"],
                withdrawn_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), withdrawn_by=WRITER_TAG)
    dst = aux["withdrawn"] / src.name
    dst.write_text(json.dumps(body, indent=1))
    man = d[j["_state"]] / f"{j['id']}.manifest.json"
    if man.exists():
        man.rename(aux["withdrawn"] / man.name)
    src.unlink()


def job_render_sha(j: dict) -> str | None:
    """sha256 of a done job's PNG in _artsrc/<id>/<id>.png (None when absent)."""
    f = artpipe_aux()["artsrc"] / j["id"] / f"{j['id']}.png"
    try:
        return L.sha256_file(f)
    except OSError:
        return None


def after(a, b) -> bool:
    """Stamp `a` is at or after stamp `b` (aware times; a Z stamp and a -0700 one compare by the instant). No `b`:
    True. An unparseable side falls back to the old 19-character string compare."""
    if not b:
        return True
    ta, tb = I.ts(str(a or "")), I.ts(str(b))
    if ta and tb:
        return ta >= tb
    return str(a or "") >= str(b)[:19]


def job_shas(j: dict, idx: L.Index) -> list[str]:
    """Every picture a done job is known to have drawn: its _artsrc PNG's bytes while that file exists, plus each
    sha a ledger `binding` ties to the job id (installers bind before the PNG is cleared away)."""
    out = []
    s = job_render_sha(j)
    if s:
        out.append(s)
    jm = getattr(idx, "_job_bound", None)
    if jm is None:
        jm = {}
        for sha, evs in getattr(idx, "bindings", {}).items():
            for b in evs:
                if b.get("job"):
                    jm.setdefault(b["job"], []).append(sha)
        try:
            idx._job_bound = jm
        except AttributeError:
            pass
    out += [x for x in jm.get(j.get("id"), []) if x not in out]
    return out


def single_graphic(src, names: set) -> bool:
    """A def of the row (one of `names`) draws Graphic_Single: one picture, no facings to draw or re-file."""
    for n in names:
        for blk in (our_defs_cached(src).get(n) or []):
            m = re.search(r"<graphicClass>\s*([\w.]+)\s*</graphicClass>", blk.get("text") or "")
            if m and m.group(1).rsplit(".", 1)[-1] == "Graphic_Single":
                return True
    return False


def drawn_from_source(row: str, src_row: str, srow: dict, idx: L.Index, since, own_via: str = "") -> str | None:
    """A catch already carried out: the live picture at the row's own texPath carries a ledger binding naming
    `src_row` as its source_creature (made after his note), directly or through the pictures it replaced (`prev`),
    or an owner keep newer than his redo click. Returns that binding/keep id, else None
    (WEEPINGSTONES_SETTLED_FOLLOWUPS_1 drew six by hand; he kept RM_MurrinCatch's picture on 2026-10-19)."""
    res = srow.get("res")
    if not res:
        return None
    for (_m, rel), ev in idx.live.items():
        if not ev.get("sha") or L.parse_texfile(rel)["res"] != res:
            continue
        # he kept the live catch picture AFTER his redo click (RM_MurrinCatch, 2026-10-19): the newest mark wins
        # (a keep this sheet's own click minted is the same mark, not a newer one)
        own = {k["id"] for k in idx.protected(ev["sha"]) if own_via and own_via in (k.get("via"), k.get("source_file"))}
        kept = L.newer_keeps(idx, ev["sha"], since, ignore=own) if since else []
        if kept:
            return f"{kept[0]['id']} (his keep, newer than the redo)"
        cur, seen = ev["sha"], set()
        while cur and cur not in seen:
            seen.add(cur)
            for b in idx.bindings.get(cur, []):
                if b.get("source_creature") == src_row and after(b.get("ts"), since):
                    return f"binding {b.get('id') or cur}"
            cur = next((e.get("prev") for e in idx.events if e.get("type") == "live" and e.get("sha") == cur
                        and e.get("prev")), None)
    return None


def times_refiled(jid: str) -> int:
    d = artpipe_aux()["parked"]
    return len(list(d.glob(f"{jid}.manifest*.json"))) if d.is_dir() else 0


def job_defs(j: dict) -> set:
    """Every def a job is a picture of: target_def, and the originals fill_queue mapped away from (a row ruled
    under RSW_Ultracactus files a job whose target_def is our RM_UltrissPad, target_original the ruled name)."""
    orig = j.get("target_original") or []
    if isinstance(orig, str):
        orig = [x for x in re.split(r"[;,]", orig) if x.strip()]
    return {d.strip() for d in [j.get("target_def") or "", *orig] if d and d.strip()}


def classify_jobs(match: list[dict], jobs: list[dict], idx: L.Index) -> dict:
    """Sort a row's matching jobs: live (pending/active), shipped/rejected done renders, renders AWAITING a pick,
    and failed jobs to RE-FILE (or over the cap). A failed job is covered when its id has since run again, or any
    other job of the same target_def and facing was filed strictly later (the newer ask supersedes it)."""
    out = {"live": [], "handled": [], "awaiting": [], "refile": [], "capped": []}
    alive_ids = {j["id"] for j in jobs if j["_state"] != "failed"}
    for j in match:
        st = j["_state"]
        if st in ("pending", "active"):
            out["live"].append(j)
        elif st == "done":
            sha = job_render_sha(j)
            if sha and (idx.live_anywhere(sha) or idx.is_purged(sha) or idx.rejection(sha)):
                out["handled"].append(j)
            else:
                out["awaiting"].append(j)
        elif st == "failed":
            if j["id"] in alive_ids:
                continue
            c = str(j.get("created") or "")
            if any(k["id"] != j["id"] and job_defs(k) & job_defs(j)
                   and k.get("facing") == j.get("facing") and str(k.get("created") or "") > c for k in jobs):
                continue
            (out["capped"] if times_refiled(j["id"]) >= REFILE_CAP else out["refile"]).append(j)
    return out


def refile(j: dict) -> None:
    """failed/<id>.json -> pending/<id>.json; its manifest parked (requeue_flakes.py's move)."""
    d, aux = artpipe_dirs(), artpipe_aux()
    src = d["failed"] / f"{j['id']}.json"
    man = d["failed"] / f"{j['id']}.manifest.json"
    aux["parked"].mkdir(parents=True, exist_ok=True)
    if man.exists():
        man.rename(aux["parked"] / f"{j['id']}.manifest.{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json")
    src.rename(d["pending"] / src.name)


def load_jobs() -> list[dict]:
    out = []
    for state, d in artpipe_dirs().items():
        if not d.is_dir():
            continue
        for f in d.glob("*.json"):
            if f.name.endswith(".manifest.json"):
                continue
            try:
                j = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if isinstance(j, dict):
                j["_state"] = state
                out.append(j)
    return out


def rel_for(graphic: str, facing: str) -> str:
    """Snapshot column key -> the file under Textures/ it stands for."""
    if graphic.startswith("_flip:"):
        return f"{graphic[6:]}{facing}.png"
    if facing == "single":
        return f"{graphic}.png"
    return f"{graphic}_{facing}.png"


FACING_RE = re.compile(r"_(south|east|north|west)$")


def texpath_of(rel: str) -> str:
    """A file under Textures/ -> the texPath a def would name for it (facing suffix and extension dropped)."""
    return FACING_RE.sub("", rel.rsplit(".", 1)[0])


def foreign_only(src, names: set, texpath: str) -> bool:
    """True when some def of ours names `texpath` and none of them is one of `names` (the file is another def's)."""
    pat = re.compile(r"<texPath>\s*" + re.escape(texpath) + r"\s*</texPath>")
    owners = {n for n, ents in our_defs_cached(src).items() if any(pat.search(e["text"]) for e in ents)}
    return bool(owners) and not (owners & set(names))


def archive_hole(idx, src, sha: str, installs=(), pending=()) -> list[str]:
    """The game files an archive of `sha` would leave drawing NOTHING: a file some def of ours names as a texPath (or whose
    Graphic_Random folder is named) that this picture fills alone, with no installed pick landing on it and no other
    picture left in the folder. An X deletes + bans a live picture only once a replacement exists
    (ENACT_X_FIX_PURGE_OF_KEPT_ART); until then it is pending, never a hole in the game."""
    held = {(i["mod"], i["rel"]) for i in installs}
    holes = []
    slots = set(pending) | {(m, r) for (m, r), ev in idx.live.items() if ev.get("sha") == sha}
    for m, r in sorted(slots):
        if (m, r) in held:
            continue
        folder = r.rsplit("/", 1)[0] if "/" in r else ""
        if folder in src_texpaths(src):
            if any(x[2] != sha for x in folder_slots(idx, folder)):
                continue        # the folder keeps other pictures
        elif texpath_of(r) not in src_texpaths(src):
            continue            # no def draws this file
        holes.append(f"{m}/{r}")
    return holes


def retire_replaced(idx, row: str, v: dict, cols: dict, picks: dict, protect: set, installs: list,
                    src=None, names=None) -> list[dict]:
    """Retire AND replace in ONE pass (owner, 2026-10-12: "I need to be able to Retire the currently used art as well as
    long as I select another with "use this." Right now it requires TWO passes"). A live picture he ✕-retired in a slot
    where he also used another set leaves the game in the same enact as the pick's install. A file the pick's install
    overwrites needs nothing; any other live copy of the retired set is planned for retirement, and the apply step
    retires it only once no XML under src/ still names its texPath (so a slot is never left drawing nothing). With no
    pick in the slot the retire stays a REDRAW: the picture stays until its replacement exists (unchanged).
    With `src` and `names` given, a live copy whose texPath is named only by ANOTHER def (RSW_TunnelSnake sharing
    RM_TunnelSnake's bytes) is not this row's file and is never planned for retirement."""
    out = []
    planned = {(i["mod"], i["rel"]) for i in installs if i["row"] == row}
    for g, letters_ in sorted(DV.lists(v, "retire").items()):
        pk = picks.get(g)
        if not pk:
            continue
        pick_shas = {s for s in (cols.get(pk) or {}).values() if s}
        for lt in letters_:
            if lt == pk:
                continue
            for sha in sorted({s for s in (cols.get(lt) or {}).values() if s}):
                if sha in protect or sha in pick_shas:
                    continue
                for (m, r), ev in sorted(idx.live.items()):
                    if ev.get("sha") != sha or (m, r) in planned:
                        continue
                    if src is not None and names and foreign_only(src, names, texpath_of(r)):
                        continue
                    out.append({"row": row, "mod": m, "rel": r, "sha": sha, "replaced_by": pk, "retired": lt,
                                "pick_live": bool(pick_shas) and all(idx.live_anywhere(s) for s in pick_shas)})
    return out


def slots_for(idx: L.Index, rel: str) -> list[tuple[str, str, str]]:
    """Every (mod, rel, live sha) of OURS shipping exactly this file."""
    return [(m, r, ev["sha"]) for (m, r), ev in idx.live.items() if r == rel and ev.get("sha")]


_TEXPATHS: dict = {}


def src_texpaths(src) -> set:
    """Every <texPath> any XML under src/ names (cached per src root; one grep, not a python walk)."""
    key = str(src)
    if key not in _TEXPATHS:
        import subprocess
        out = subprocess.run(["grep", "-rhoE", "--include=*.xml", r"<texPath>[^<]+</texPath>", key],
                             capture_output=True, text=True).stdout
        _TEXPATHS[key] = {re.sub(r"</?texPath>", "", ln).strip() for ln in out.splitlines()}
    return _TEXPATHS[key]


def def_points_at(src, rel: str) -> bool:
    """A def of ours already names this file (minus its facing suffix) as a texPath: donor art that is live."""
    base = re.sub(r"(_(east|north|south|west))?\.png$", "", rel)
    return base in src_texpaths(src)


_DEFS: dict = {}


def our_defs_cached(src) -> dict:
    key = str(src)
    if key not in _DEFS:
        _DEFS[key] = our_defs(Path(src))
    return _DEFS[key]


def reset_caches() -> None:
    _TEXPATHS.clear()
    _DEFS.clear()
    _SNAP_REVS.clear()


def defs_naming(src, names: set, texpath: str) -> list[dict]:
    """Our def blocks (one of `names`) that name `texpath` as a <texPath>."""
    pat = re.compile(r"<texPath>\s*" + re.escape(texpath) + r"\s*</texPath>")
    defs = our_defs_cached(src)
    return [dict(ent, defName=n) for n in sorted(names) for ent in defs.get(n, []) if pat.search(ent["text"])]


def folder_slots(idx: L.Index, g: str) -> list[tuple[str, str, str]]:
    """Every live (mod, rel, sha) of ours INSIDE the folder `g` (a Graphic_Random texPath: Things/Plant/RM_X/*.png)."""
    return [(m, r, ev["sha"]) for (m, r), ev in idx.live.items() if r.startswith(g + "/") and ev.get("sha")]


def free_alt_res(idx: L.Index, stem: str, letter: str, taken=()) -> str | None:
    """<stem>V_<letter>, or the first <stem>V_<A..Z> no live file of ours (any facing) and no planned install uses.
    The sheet's column letter is not a name the game files already reserve: an alternate shipped from an OLDER sheet
    under the same letter (FanV_C, kept by him) would otherwise be OVERWRITTEN by this sheet's variant C, its
    alternateGraphics entry then drawing the new picture (the folder path's 2026-10-18 bug, on the alternate path).
    `taken` holds the rels other installs of this plan will write; this variant's own facings must not be in it."""
    used = {texpath_of(r) for (_m, r), ev in idx.live.items() if ev.get("sha")} | {texpath_of(t) for t in taken}
    for lt in [letter] + [chr(65 + k) for k in range(26)]:
        if f"{stem}V_{lt}" not in used:
            return f"{stem}V_{lt}"
    return None


def own_slot(idx: L.Index, src, g: str, facing: str, letter: str, row: str, names: set,
             variant: bool = False, taken: set | None = None) -> dict | None:
    """Where a picked/variant picture of ours goes when no slot of ours ships `g` at this facing:
      folder  — `g` is a Graphic_Random folder of ours: <g>/<base>_<letter>.png beside the pictures already there;
      rebind  — a def of ours (the row's) texPaths DONOR art at `g`: the picture goes to our own path
                <g's category>/<row>/<row>[V_<letter>] in that def's mod, and the def's texPath is moved to it.
    Variant of a multi-facing graphic: <g>V_<letter>_<facing>.png, wired as an alternateGraphics entry (the GorgV_G
    convention). None: nowhere to put it (TODO)."""
    fs = folder_slots(idx, g)
    if fs and facing == "single":
        # the sheet's column letter names the file only when that name is free: a folder whose pictures are _b/_c
        # (Veluthar) or _a/_c/_d (Zhorrel) would otherwise have its live picture OVERWRITTEN by the new variant
        # (bug 2026-10-18, tree_art_picks: 3 of 12 installs displaced a picture he kept). Next free letter instead.
        base = g.rsplit('/', 1)[-1]
        occupied = {r for _m, r, _s in fs} | set(taken or ())
        rel = f"{g}/{base}_{letter.lower()}.png"
        if rel in occupied:
            rel = next((c for c in (f"{g}/{base}_{chr(97 + k)}.png" for k in range(26)) if c not in occupied), None)
            if rel is None:
                return None
        return {"mod": fs[0][0], "rel": rel, "kind": "folder", "graphic": g}
    if variant and facing != "single":
        base_slots = slots_for(idx, rel_for(g, facing)) or slots_for(idx, rel_for(g, "east"))
        if base_slots:
            res = free_alt_res(idx, g, letter, taken or ())
            if res is None:
                return None
            return {"mod": base_slots[0][0], "rel": rel_for(res, facing), "kind": "alt", "graphic": g, "res": res}
    if g.count("/") < 2:
        return None
    hits = defs_naming(src, names, g)
    if not hits:
        return None
    new_res = "/".join(g.split("/")[:-2] + [row, row])
    if variant:
        if facing == "single":
            return None
        res = free_alt_res(idx, new_res, letter, taken or ())
        if res is None:
            return None
        return {"mod": mod_of(hits[0]["file"]), "rel": rel_for(res, facing), "kind": "alt", "graphic": new_res,
                "res": res, "rebind": {"old": g, "new": new_res}}
    return {"mod": mod_of(hits[0]["file"]), "rel": rel_for(new_res, facing), "kind": "rebind", "graphic": g,
            "rebind": {"old": g, "new": new_res}}


def rebind_defs(src, names: set, old: str, new: str) -> list[Path]:
    """Move every <texPath>old</texPath> inside our defs named `names` to `new`. A placeholder <color> tint in that same
    graphic block (a vanilla animal recoloured to stand in for ours) is dropped: our own painted art draws untinted."""
    touched = []
    hits = defs_naming(src, names, old)
    by_file: dict = {}
    for h in hits:
        by_file.setdefault(h["file"], []).append(h["span"])
    for f, spans in by_file.items():
        text = f.read_text(encoding="utf-8")
        for s, e in sorted(spans, key=lambda x: -x[0]):
            body = text[s:e]
            out, pos = [], 0
            for d, tag, bs, be in element_spans(body):
                if tag not in DEF_TYPES_WITH_ART or bs < pos:
                    continue
                blk = body[bs:be]
                if not re.search(r"<texPath>\s*" + re.escape(old) + r"\s*</texPath>", blk):
                    continue
                blk2 = re.sub(r"<texPath>\s*" + re.escape(old) + r"\s*</texPath>", f"<texPath>{new}</texPath>", blk)
                blk2 = re.sub(r"\n[ \t]*<color>[^<]*</color>[ \t]*(?=\n)", "", blk2)
                out.append(body[pos:bs] + blk2)
                pos = be
            out.append(body[pos:])
            text = text[:s] + "".join(out) + text[e:]
        f.write_text(text, encoding="utf-8")
        touched.append(f)
    reset_caches()
    return touched


def add_alternate_graphic(src, names: set, base_texpath: str, alt_texpath: str) -> list[Path]:
    """Add <alternateGraphics><li><texPath>alt</texPath></li> to our PawnKindDef(s) in `names` whose body texPath is
    `base_texpath`; alternateGraphicChance becomes n/(n+1) so base + n variants are equally likely. Idempotent."""
    touched = []
    defs = our_defs_cached(src)
    pat = re.compile(r"<texPath>\s*" + re.escape(base_texpath) + r"\s*</texPath>")
    for n in sorted(names):
        for ent in defs.get(n, []):
            if ent["tag"] != "PawnKindDef" or not pat.search(ent["text"]):
                continue
            f = ent["file"]
            text = f.read_text(encoding="utf-8")
            s, e = ent["span"]
            body = text[s:e]
            if re.search(r"<texPath>\s*" + re.escape(alt_texpath) + r"\s*</texPath>", body):
                continue
            ind = re.search(r"\n([ \t]*)<defName>", body)
            ind = ind.group(1) if ind else "    "
            li = f"{ind}  <li>\n{ind}    <texPath>{alt_texpath}</texPath>\n{ind}  </li>\n"
            if "</alternateGraphics>" in body:
                body = re.sub(r"([ \t]*)</alternateGraphics>", lambda m: li + m.group(0), body, count=1)
            else:
                anchor = re.search(r"<race>[^<]*</race>[^\n]*\n", body) or re.search(r"<defName>[^<]*</defName>[^\n]*\n", body)
                body = (body[:anchor.end()] + f"{ind}<alternateGraphicChance>0</alternateGraphicChance>\n"
                        f"{ind}<alternateGraphics>\n{li}{ind}</alternateGraphics>\n" + body[anchor.end():])
            n_alt = len(re.findall(r"<li>\s*<texPath>", body[body.find("<alternateGraphics>"):body.find("</alternateGraphics>")]))
            chance = round(n_alt / (n_alt + 1), 3)
            if "<alternateGraphicChance>" in body:
                body = re.sub(r"<alternateGraphicChance>[^<]*</alternateGraphicChance>",
                              f"<alternateGraphicChance>{chance}</alternateGraphicChance>", body, count=1)
            f.write_text(text[:s] + body + text[e:], encoding="utf-8")
            touched.append(f)
            reset_caches()
            defs = our_defs_cached(src)
    return touched


def is_pool(idx: L.Index, src, srow: dict, g: str | None, names: set) -> bool:
    """The game draws graphic `g` from a RANDOM POOL: a Graphic_Random folder (ours, or one the sheet showed as random
    variants), or a PawnKindDef body that already carries alternateGraphics (or is one of them). Only there can a ticked
    variant ship (owner, by question card 2026-10-10): a flight flip-book, a swimming, young or second-sex graphic, a catch
    item or a by-name render is never a pool, and its tick is reported, not shipped."""
    if not g or g == "_byname" or g.startswith("_flip:"):
        return False
    if g in (srow.get("pools") or []):
        return True
    if folder_slots(idx, g):
        return True
    labels, gof = srow.get("labels") or {}, srow.get("graphic_of") or {}
    if any("random variant" in str(labels.get(l, "")) for l, gg in gof.items() if gg == g):
        return True
    alt = re.compile(r"<alternateGraphics>.*?<texPath>\s*" + re.escape(g) + r"\s*</texPath>", re.S)
    for n in names:
        for ent in our_defs_cached(src).get(n, []):
            if ent["tag"] == "PawnKindDef" and "<alternateGraphics>" in ent["text"] and (
                    re.search(r"<texPath>\s*" + re.escape(g) + r"\s*</texPath>", ent["text"]) or alt.search(ent["text"])):
                return True
    return False


def first_by_facing(col: dict, skip=()) -> str | None:
    for f in FACING_PREF:
        s = (col or {}).get(f)
        if s and s not in skip:
            return s
    return None


def is_held(row: str, holds) -> bool:
    rl = row.lower()
    return any(h.lower() in rl for h in holds)


def row_names(row: str, v: dict, census_rows: dict) -> set[str]:
    names = {row}
    if v.get("carriedFrom"):
        names.add(v["carriedFrom"])
    for k in list(names):
        names |= set((census_rows.get(k) or {}).get("defNames") or [])
        names |= set((census_rows.get(k) or {}).get("donors") or [])
    return names


ALIAS_TWIN = "tier_twin_same_stem"      # the census relation naming one creature under another tier's prefix


def row_aliases(row: str, v: dict, srow: dict, census_rows: dict) -> set[str]:
    """Other names THIS row's creature has carried: the decision's or snapshot row's `carriedFrom` (a rename), a census
    twin of relation ALIAS_TWIN, and the same defName with RSW_ swapped for RM_ (a donor ported under our prefix; the
    census cannot list it once the RSW_ def is gone: leaningscrub RM_Vurra / RSW_Vurra; a name the census DOES list
    as a row is a separate creature and is not swapped in). Never a donor, a shared-texPath
    twin or any other creature that merely shares a picture. (ENACT_ALIAS_KEEP_FIX_BLOCKS_NEWER_PICK)"""
    out = {x for x in (v.get("carriedFrom"), (srow or {}).get("carriedFrom")) if x}
    out |= {t.get("defName") for t in (census_rows.get(row) or {}).get("twins") or []
            if isinstance(t, dict) and t.get("relation") == ALIAS_TWIN and t.get("defName")}
    for a, b in (("RSW_", "RM_"), ("RM_", "RSW_")):
        other = b + row[len(a):]
        # a census row of that name is a creature of its own in this biome (both defs exist): not this row's alias
        # unless carriedFrom / an ALIAS_TWIN already said so (ENACT_ALIAS_FIX_SWAP_SEPARATE_DEF)
        if row.startswith(a) and other not in census_rows:
            out.add(other)
    # a variant row RSW_X_<letter> (the old row name of one lettered variant, e.g. a 10-18 keep under
    # RSW_Dragonsnake_B) is this row's own, for every name above, unless the census lists it as a row of its own
    # (ENACT_KEEP_FIX_VARIANT_ROW_ALIASES)
    for base in {row} | set(out):
        out |= {f"{base}_{c}" for c in string.ascii_uppercase if f"{base}_{c}" not in census_rows}
    out.discard(row)
    return out


def census_rows_for(biome: str) -> dict:
    p = Path(os.environ.get("ENACT_CENSUS") or L.REPO_ROOT / "Transient" / "biome_ffar" / "census.json")
    try:
        c = json.loads(p.read_text())
    except (OSError, ValueError):
        return {}
    return {r["key"]: r for r in ((c.get("biomes") or {}).get(biome) or {}).get("rows") or []}


# ───────────────────────────────────────── XML: element spans by text ──

TAG_RE = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<(/?)([A-Za-z_][\w.\-]*)([^>]*?)(/?)>", re.S)


def element_spans(text: str):
    """[(depth, tag, start, end)] for every element, end exclusive, by a tag tokenizer (keeps formatting)."""
    out, stack = [], []
    for m in TAG_RE.finditer(text):
        if m.group(2) is None:
            continue
        close, tag, _attrs, selfclose = m.group(1), m.group(2), m.group(3), m.group(4)
        if close:
            while stack:
                t, s = stack.pop()
                if t == tag:
                    out.append((len(stack), tag, s, m.end()))
                    break
        elif selfclose:
            out.append((len(stack), tag, m.start(), m.end()))
        else:
            stack.append((tag, m.start()))
    return out


def line_extent(text: str, s: int, e: int) -> tuple[int, int]:
    """Widen [s,e) to whole lines when the span sits alone on them."""
    ls = text.rfind("\n", 0, s) + 1
    le = text.find("\n", e)
    le = len(text) if le < 0 else le + 1
    if text[ls:s].strip() == "" and text[e:le].strip() == "":
        return ls, le
    return s, e


def remove_entry_lines(text: str, region: tuple[int, int], name: str) -> tuple[str, int]:
    """Remove `<name ...>c</name>` lines (with a trailing comment) inside region. -> (text, removed)."""
    s, e = region
    pat = re.compile(r"^[ \t]*<" + re.escape(name) + r"(\s[^>]*)?>[^<]*</" + re.escape(name)
                     + r">[ \t]*(<!--.*?-->)?[ \t]*\r?\n", re.M)
    seg = text[s:e]
    seg2, n = pat.subn("", seg)
    return text[:s] + seg2 + text[e:], n


# ───────────────────────────────────────────────────────────── rosters ──

def roster_sites(src: Path, biome: str, names: set[str]) -> list[dict]:
    """Every place in src/ that puts one of `names` on `biome`'s roster: inline in the BiomeDef, or the
    <value> of a PatchOperation whose OWN xpath targets Defs/BiomeDef[defName="biome"]/<list>."""
    import xml.etree.ElementTree as ET
    xp_re = re.compile(r'BiomeDef\s*\[\s*defName\s*=\s*"' + re.escape(biome)
                       + r'"\s*\]\s*/\s*(wildAnimals|wildPlants|fishTypes)\s*$')
    out = []
    for f in sorted(src.rglob("*.xml")):
        fs = str(f)
        if "/archive" in fs.lower() or ("/Defs/" not in fs and "/Patches/" not in fs):
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        if biome not in text or not any(n in text for n in names):
            continue
        try:
            ET.fromstring(text.encode("utf-8"))
        except ET.ParseError:
            out.append({"file": f, "error": "unparseable XML"})
            continue
        spans = element_spans(text)
        if "/Defs/" in fs:
            for d, tag, s, e in spans:
                if tag != "BiomeDef":
                    continue
                body = text[s:e]
                if not re.search(r"<defName>\s*" + re.escape(biome) + r"\s*</defName>", body):
                    continue
                for d2, t2, s2, e2 in spans:
                    if t2 in LISTS and s <= s2 and e2 <= e and d2 == d + 1:
                        for n in names:
                            if re.search(r"<" + re.escape(n) + r"[\s>]", text[s2:e2]):
                                out.append({"file": f, "kind": "inline", "list": t2, "name": n, "region": (s2, e2)})
        else:
            for m in re.finditer(r"<xpath>(.*?)</xpath>", text, re.S):
                xm = xp_re.search(m.group(1).strip())
                if not xm:
                    continue
                vend = text.find("</value>", m.end())
                if vend < 0:
                    continue
                region = (m.end(), vend)
                for n in names:
                    if re.search(r"<" + re.escape(n) + r"[\s>]", text[region[0]:region[1]]):
                        out.append({"file": f, "kind": "patch", "list": xm.group(1), "name": n, "region": region})
    return out


# ──────────────────────────────────────────────────────── our def index ──

def our_defs(src: Path) -> dict:
    """defName -> [{file, tag, span, text}] for every top-level def in src/**/Defs (not abstract-only)."""
    out: dict = {}
    for f in sorted(src.rglob("*.xml")):
        fs = str(f)
        if "/Defs/" not in fs or "/archive" in fs.lower():
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        for d, tag, s, e in element_spans(text):
            if d != 1:
                continue
            body = text[s:e]
            m = re.search(r"<defName>\s*([\w.\-]+)\s*</defName>", body)
            if m:
                out.setdefault(m.group(1), []).append({"file": f, "tag": tag, "span": (s, e), "text": body})
    return out


def word_refs(src: Path, name: str, exclude: dict) -> list[str]:
    """Files under src/ (xml, cs, py, json, csv, md) naming `name` as a whole word OUTSIDE the excluded spans
    ({file: [(s,e)...]}). -> ['path:line', ...]."""
    pat = re.compile(r"(?<![\w])" + re.escape(name) + r"(?![\w])")
    hits = []
    for f in src.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in (".xml", ".cs", ".py", ".json", ".csv", ".md", ".txt"):
            continue
        if "/archive" in str(f).lower():
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if name not in text:
            continue
        ex = exclude.get(f, [])
        for m in pat.finditer(text):
            if any(s <= m.start() < e for s, e in ex):
                continue
            hits.append(f"{f.relative_to(src.parent)}:{text.count(chr(10), 0, m.start()) + 1}")
    return hits


def plan_cut(src: Path, biome: str, names: set[str]) -> dict:
    """The full cut of `names` from `biome`: roster lines, then our defs nothing else needs, then their art."""
    sites = roster_sites(src, biome, names)
    defs = our_defs(src)
    exclude: dict = {}
    for st in sites:
        if "region" in st:
            exclude.setdefault(st["file"], []).append(st["region"])
    deleted: dict = {}           # defName -> [entries]
    kept: dict = {}              # defName -> refs
    donors = sorted(n for n in names if n not in defs)
    queue = sorted(n for n in names if n in defs)
    seen = set()
    while queue:
        n = queue.pop(0)
        if n in seen:
            continue
        seen.add(n)
        ex = {k: list(v) for k, v in exclude.items()}
        for dn, ents in list(deleted.items()) + [(n, defs[n])]:
            for ent in ents:
                ex.setdefault(ent["file"], []).append(ent["span"])
        # roster lines are only ours to remove in THIS biome: an inline/patch site that names it elsewhere
        # is a reference, so the def stays
        refs = word_refs(src, n, ex)
        if refs:
            if n in names:
                kept[n] = refs
            continue
        deleted[n] = defs[n]
        for ent in defs[n]:
            ex.setdefault(ent["file"], []).append(ent["span"])
        # what this def alone used: our defs it names (eggs, products, meat, leather, kinds)
        for ent in defs[n]:
            refs_in = set(re.findall(r">\s*([\w.\-]+)\s*<", ent["text"])) | set(re.findall(r"<([\w.\-]+)[\s>/]", ent["text"]))
            for ref in sorted(refs_in):
                if ref and ref in defs and ref not in seen and ref not in deleted and ref != n:
                    queue.append(ref)
    # textures of deleted defs, only when no surviving XML still names the texPath
    tex = set()
    ex_all: dict = {}
    for ents in deleted.values():
        for ent in ents:
            ex_all.setdefault(ent["file"], []).append(ent["span"])
            for m in re.finditer(r"<texPath>\s*([^<\s]+)\s*</texPath>", ent["text"]):
                tex.add(m.group(1))
    tex_retire, tex_kept = [], {}
    for tp in sorted(tex):
        refs = [r for r in word_refs(src, tp, ex_all) if r.endswith(".xml") or ".xml:" in r]
        if refs:
            tex_kept[tp] = refs
        else:
            tex_retire.append(tp)
    return {"sites": sites, "deleted": deleted, "kept": kept, "donors": donors,
            "tex_retire": tex_retire, "tex_kept": tex_kept}


def apply_cut(plan: dict) -> list[Path]:
    """Write the cut: roster lines, then def blocks (highest offset first per file)."""
    touched = set()
    by_file: dict = {}
    for st in plan["sites"]:
        if "region" in st:
            by_file.setdefault(st["file"], []).append(("roster", st["region"], st["name"]))
    for ents in plan["deleted"].values():
        for ent in ents:
            by_file.setdefault(ent["file"], []).append(("def", ent["span"], None))
    for f, ops in by_file.items():
        text = f.read_text(encoding="utf-8")
        for kind, (s, e), name in sorted(ops, key=lambda o: -o[1][0]):
            if kind == "roster":
                text, _n = remove_entry_lines(text, (s, e), name)
            else:
                a, b = line_extent(text, s, e)
                text = text[:a] + text[b:]
        f.write_text(text, encoding="utf-8")
        touched.add(f)
    return sorted(touched)


# ──────────────────────────────────────────────────────────── the plan ──

def effective_picks(v: dict, srow: dict) -> tuple[dict, list[str]]:
    """{graphic: letter} he chose for each graphic of the row, and [(letter, why)] picks that cannot be placed
    (a by-name render on a row with several graphics). Per-graphic picks win over the row pick."""
    cols = srow.get("columns") or {}
    gof = dict(srow.get("graphic_of") or {})
    graphics = sorted({g for g in gof.values() if g != "_byname" and not g.startswith("_reference")}) or (
        [srow["res"]] if srow.get("res") else [])
    for l in cols:
        gof.setdefault(l, graphics[0] if len(graphics) == 1 else "_byname")
    picks = dict(v.get("picks") or {})
    dec = (v.get("decision") or "").strip()
    out, conflicts = {}, []

    def assign(letter, why):
        if letter not in cols:
            return
        g = gof.get(letter)
        if g and g.startswith("_reference"):
            return "reference"
        if g == "_byname":
            if len(graphics) == 1:
                g = graphics[0]
            else:
                return "ambiguous"
        if g and g not in out:
            out[g] = letter
        return None

    for g, l in picks.items():
        if g == "_byname":
            continue
        if l in cols:
            out[g] = l
    if "_byname" in picks:
        if assign(picks["_byname"], "byname pick") == "ambiguous":
            conflicts.append((picks["_byname"], f"pick {picks['_byname']} is a by-name render and the row has "
                                                f"{len(graphics)} graphics; it does not say which one it replaces"))
    if dec in cols and str(gof.get(dec) or "").startswith("_reference"):
        conflicts.append((dec, f"row pick {dec} is a render of the LIVING creature (reference only on a catch row) — "
                               f"it is not a catch picture; pick or redraw the catch"))
    elif dec in cols:
        g = gof.get(dec)
        if g == "_byname" and len(graphics) > 1:
            missing = [x for x in graphics if x not in out]
            if missing and dec != picks.get("_byname"):
                conflicts.append((dec, f"row pick {dec} is a by-name render and the row has {len(graphics)} graphics; "
                                       f"no per-graphic pick for {', '.join(x.rsplit('/', 1)[-1] for x in missing)}"))
        else:
            assign(dec, "row pick")
    return out, conflicts


def gof_resolved(srow: dict, letter: str) -> str | None:
    """The graphic a column stands for; a by-name render resolves only on a row with one graphic."""
    gof = srow.get("graphic_of") or {}
    graphics = sorted({g for g in gof.values() if g != "_byname" and not g.startswith("_reference")}) or (
        [srow["res"]] if srow.get("res") else [])
    g = gof.get(letter) or (graphics[0] if len(graphics) == 1 else None)
    if g and g.startswith("_reference"):
        return None
    if g == "_byname":
        g = graphics[0] if len(graphics) == 1 else None
    return g


# ─────────────────────────────────── the sheet he clicked on (stale lanes) ──
# A rebuild that only ADDS columns keeps the snapshotId (art_sheet: `superset`) while it may rename or move lanes
# (graphic_of), so the snapshot file on disk — and snapshot_by_id — can be a later build than the one he clicked on.
# A slot key or a letter's lane from that earlier build installs at the OLD path (ENACT_STALE_SLOT_KEY_MIGRATE_PATH:
# an RM_BrineElder pick keyed by RM_SaltChimney's texPath; SHEET_SCHEMA1_FIX_MOVED_LETTER). Enact therefore reads the
# revision he saw (built at or before his click) and resolves the lane through it ONLY for a proved rename, else
# refuses by name: a letter moved between two lanes that both exist, a sheet he saw that cannot be read (no copy, an
# unreadable git revision), or a row with no lane data today is refused — never routed by either sheet's lane
# (ENACT_SCHEMA1_MOVE_FIX_OLD_LANE, ENACT_SNAPREV_GIT_HARDEN_READS). The record is
# never rewritten: the resolution is derived on every run and reported in the plan (`lane_resolved`). Left as before:
# a pick whose pictures all ship already (nothing is copied), and an old lane where nothing of ours ships (a donor's:
# the install step sends it to the row's own path) unless the letter moved into a lane that already existed.

_SNAP_REVS: dict = {}


def _when(s) -> float | None:
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp() if s else None
    except ValueError:
        return None


SNAP_REV_MAX = 40          # git revisions of one snapshot file ever read (git on D: is slow; older ones are not his)
SNAP_GIT_TIMEOUT = 30      # seconds per git call; a timeout is a reason, never a crash (ENACT_SNAPREV_GIT_HARDEN_READS)


def _git_snap(args: list) -> tuple[bytes | None, str]:
    try:
        r = subprocess.run(["git", "-C", str(L.REPO_ROOT), *args], capture_output=True, timeout=SNAP_GIT_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"git {args[0]} timed out after {SNAP_GIT_TIMEOUT}s"
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"git {args[0]} failed ({type(e).__name__})"
    if r.returncode:
        return None, f"git {args[0]} exit {r.returncode}: {r.stderr.decode('utf-8', 'replace').strip()[:80]}"
    return r.stdout, ""


def snapshot_revisions(snap_path: Path):
    """Every version of a snapshot file, newest first and read LAZILY: the one on disk, then at most SNAP_REV_MAX git
    revisions, each `git show` run only when the walk reaches it (memoised per file). A revision that cannot be read
    or parsed (timeout, bad bytes, not JSON) is yielded as {"_unreadable": why} instead of raising or vanishing: it
    might be the build he saw, so the caller must not let an older one stand in for it."""
    key = str(snap_path)
    memo = _SNAP_REVS.setdefault(key, {"disk": None, "hashes": None, "docs": {}})
    if memo["disk"] is None:
        try:
            memo["disk"] = json.loads(Path(snap_path).read_text())
        except (OSError, ValueError):
            memo["disk"] = {}
    if memo["disk"]:
        yield memo["disk"]
    if memo["hashes"] is None:
        try:
            rel = Path(snap_path).resolve().relative_to(L.REPO_ROOT.resolve()).as_posix()
        except (ValueError, OSError):
            rel = None
        memo["rel"] = rel
        if rel is None:
            memo["hashes"] = []
        else:
            out, why = _git_snap(["log", "--format=%H", "-n", str(SNAP_REV_MAX), "--", rel])
            memo["hashes"] = out.decode("ascii", "replace").split() if out is not None else [("", why)]
    for h in memo["hashes"]:
        if isinstance(h, tuple):                  # git log itself failed: the history is unknown, not empty
            yield {"_unreadable": h[1]}
            return
        if h not in memo["docs"]:
            raw, why = _git_snap(["show", f"{h}:{memo['rel']}"])
            doc = None
            if raw is not None:
                try:
                    doc = json.loads(raw.decode("utf-8"))
                    why = "" if isinstance(doc, dict) else "not a JSON object"
                except (UnicodeDecodeError, ValueError) as e:
                    why = f"not UTF-8 JSON ({type(e).__name__})"
            memo["docs"][h] = doc if not why else {"_unreadable": f"revision {h[:10]} unreadable: {why}"}
        yield memo["docs"][h]


def ruled_snapshot(snap_path: Path, cur: dict, at, seen=None) -> tuple[dict | None, str]:
    """(snapshot he saw when he clicked at `at`, why-not). `seen` is the record's `seen_build`, the `built` stamp of the
    snapshot the page was LOADED from (SHEET_DECISION_WIRE_BUILD_STAMP): when present it decides — the copy (today's or
    a revision) whose `built` is exactly that, or (None, why) when none can be found, never the time inference below, which
    picks a newer build for a tab left open across a rebuild. Without it (records saved before the stamp): `cur` when it
    was built no later than the click, else the revision
    with the NEWEST build stamp at or before the click, over the whole bounded window (SNAP_REV_MAX) — git order is not
    build order (two clones can push builds out of order), so the first match git log reaches may be an older build.
    The record's `rev` is not consulted: a superset rebuild keeps the snapshotId, and real schema-1 records carry
    a `rev` older than the sheet they were clicked on (abyss RM_Cindermare: rev names a build with column A only, the
    click is B), so preferring it walked past the sheet he saw. (None, why) when it cannot be proved: no click time, no
    copy built that early, or an UNREADABLE revision anywhere in the window (its build stamp is unknown, so it may be
    the one he saw)."""
    if seen:
        if cur.get("built") == seen:
            return cur, ""
        bad = ""
        for s in snapshot_revisions(snap_path):
            if s.get("_unreadable"):
                bad = bad or s["_unreadable"]
            elif s.get("built") == seen:
                return s, ""
        if bad:
            return None, f"the sheet you clicked on (built {seen}) may be a copy that is unreadable ({bad})"
        return None, f"the sheet you clicked on (built {seen}) is not on disk or in git"
    t = _when(at)
    if t is None:
        return None, "the record has no click time"
    b = _when(cur.get("built"))
    if b is not None and b <= t:
        return cur, ""
    best, best_w = None, None
    for s in snapshot_revisions(snap_path):
        if s.get("_unreadable"):
            return None, f"a copy of the sheet whose build time cannot be read is unreadable ({s['_unreadable']})"
        w = _when(s.get("built"))
        if w is not None and w <= t and (best_w is None or w > best_w):
            best, best_w = s, w
    if best is not None:
        return best, ""
    if b is None:
        return None, "today's sheet carries no build time and no copy built at or before your click is on disk or in git"
    return None, "no copy of the sheet you clicked on (built at or before your click) is on disk or in git"


def lanes_of(srow: dict) -> set:
    lanes = {x for x in (srow.get("graphic_of") or {}).values() if x and x != "_byname" and not x.startswith("_reference")}
    return lanes or ({srow["res"]} if srow.get("res") else set())


def resolve_ruled_lane(ruled_row: dict, cur_row: dict, lane: str) -> tuple[str | None, str]:
    """Where a lane of the sheet he ruled on lives on today's sheet: itself while today's snapshot has it, else the one
    lane that is NEW today and holds every picture of the old lane under the same letter (a texPath rename).
    (None, why) when that cannot be proved."""
    if lane in lanes_of(cur_row):
        return lane, "same"
    ruled_lanes = lanes_of(ruled_row)
    if lane not in ruled_lanes:
        return None, "it is not a lane of the sheet you clicked on either"
    rc, cc = ruled_row.get("columns") or {}, cur_row.get("columns") or {}
    mine = [l for l in rc if gof_resolved(ruled_row, l) == lane]
    if not mine:
        return None, "no picture sat in that lane on the sheet you clicked on"
    if any(cc.get(l) != rc[l] for l in mine):
        return None, "its pictures are not under the same letters on today's sheet"
    dests = {gof_resolved(cur_row, l) for l in mine}
    if None in dests:
        return None, "its pictures are unassigned (found by name) on today's sheet"
    if len(dests) > 1:
        return None, f"its pictures are split over {len(dests)} lanes on today's sheet"
    d = dests.pop()
    if d in ruled_lanes:
        return None, f"its pictures moved to {d.rsplit('/', 1)[-1]}, a lane that already existed (not a rename)"
    return d, "renamed"


def catch_source(row: str, decs: dict) -> str | None:
    """RM_HulduCatch -> RM_Huldu, when that creature is a row of the same sheet."""
    if row.endswith(CATCH_SUFFIX) and len(row) > len(CATCH_SUFFIX):
        s = row[:-len(CATCH_SUFFIX)]
        return s if isinstance(decs.get(s), dict) and decs[s].get("at") else None
    return None


def source_settled(src_row: str, decs: dict, snap: dict, jobs: list[dict], idx: L.Index, census: dict) -> tuple:
    """(settled, reference sha or None, why). A creature is settled once he has PICKED its picture: a letter on the
    sheet, or a render of the redraw he asked for that is now live in a mod. While it is being redrawn, anything drawn
    from it (its catch) would copy a picture he is about to replace."""
    sv = DV.owner_view(decs[src_row])
    dec = (sv.get("decision") or "").strip()
    srow = (snap.get("rows") or {}).get(src_row) or {}
    cols = srow.get("columns") or {}
    if dec in cols:
        xed = set(sv.get("purge") or [])
        letter = (sv.get("picks") or {}).get("_byname") or dec
        return True, first_by_facing(cols.get(letter) or {}, xed), f"{src_row} pick {letter}"
    if dec == "cut" or (dec == "hold" and CUT_NOTE.search(I.open_note(sv) or "")):
        return False, None, f"{src_row} is cut from this sheet"
    names = row_names(src_row, sv, census)
    mine = [j for j in jobs if job_defs(j) & names and after(j.get("created"), sv.get("at"))]
    for j in mine:
        if j["_state"] == "done":
            # the render's bytes, or (its _artsrc PNG cleared after install) the picture the ledger binds to the job:
            # the 2026-10-18 bulk accept installed RM_Huldu's redraw, whose PNG was gone, so the catch stayed blocked
            for sha in job_shas(j, idx):
                if idx.live_anywhere(sha):
                    return True, sha, f"{src_row} render {j['id']} is live"
    states = sorted({j["_state"] for j in mine})
    return False, None, (f"{src_row} is being redrawn ({len(mine)} job(s) {'/'.join(states) or 'not yet filed'}) and "
                         f"no render of it is picked yet")


def owner_questions(idx: L.Index, sheet: str, row: str, note: str, past: list[str]) -> list[str]:
    """The OWNER: questions --mark-done recorded on this row, for its open note, a followed note, or the row itself."""
    notes = {note or "", *past, ""}
    out = []
    for e in idx.events:
        ev = str(e.get("evidence") or "")
        if e.get("type") == "enact_done" and e.get("sheet") == sheet and e.get("row") == row \
                and ev.startswith("OWNER:") and (e.get("note") or "") in notes:
            q = ev[6:].strip()
            if q and q not in out:
                out.append(q)
    return out


def pending_def_halves(v: dict, sheet: str, row: str, done_marks: set) -> list[str]:
    """Followed notes whose followers are ONLY art jobs, that also ask for a rename/description, with no enact_done."""
    out = []
    for f in v.get("notes_followed") or []:
        if not isinstance(f, dict):
            continue
        nt, by = str(f.get("note") or "").strip(), f.get("followed_by") or []
        if nt and by and not any(b in ("mark-done", "cut") for b in by) and DEF_ASK.search(nt) \
                and (sheet, row, nt) not in done_marks and nt not in out:
            out.append(nt)
    return out


def keep_ruling(idx: L.Index, row: str, letter: str, sha: str):
    for r in reversed(idx.rulings):
        tg = r.get("target") or {}
        if (r.get("by") == "owner" and r.get("trust") in L.TRUST_PROTECTS and L.normalise_verdict(r.get("verdict")) == "keep"
                and tg.get("row") == row and tg.get("column") == letter and sha in (tg.get("shas") or [])):
            return r
    return None


def build_plan(decisions: Path, holds=(), idx: L.Index | None = None, jobs: list[dict] | None = None,
               stale: dict | None = None) -> dict:
    doc = json.loads(decisions.read_text())
    bad_schema = DV.refuse_unknown(doc)
    if bad_schema:
        raise ValueError(bad_schema)
    if not isinstance(doc.get("snapshot"), str) or not doc["snapshot"].strip():
        raise ValueError(f"not a decisions doc: {decisions.name} names no snapshot (a '' would resolve to the repo root)")
    snap_path = Path(doc["snapshot"])
    if not snap_path.is_absolute():
        snap_path = L.REPO_ROOT / snap_path
    if not snap_path.is_file():
        raise ValueError(f"snapshot missing: {snap_path} (named by {decisions.name})")
    snap = json.loads(snap_path.read_text())
    biome = doc.get("biome") or snap.get("biome")
    sheet = doc.get("sheetId") or snap.get("sheetId") or decisions.stem
    idx = idx or L.Index()
    jobs = load_jobs() if jobs is None else jobs
    census = census_rows_for(biome)
    src = L.src_root()
    done_ev = {(e.get("sheet"), e.get("row"), e.get("note")): e.get("evidence") or "" for e in idx.events
               if e.get("type") == "enact_done"}
    x_done = marked_x(idx)     # computed once, not per ✕
    done_marks = set(done_ev)
    P = {"decisions": decisions, "sheet": sheet, "biome": biome, "held": [], "install": [], "installed_already": [],
         "retire": [], "blocked": [], "withdraw": [],
         "install_after_ingest": [], "queue": [], "queued_already": [], "refile": [], "awaiting_pick": [], "purge": [], "x_delete": [], "x_pending": [], "x_done_already": 0, "purged_already": 0,
         "cuts": [], "todo": [], "done": [], "conflicts": [], "in_game_not_ours": 0, "followed": {},
         "ignored_variants": [], "legacy_unconfirmed": [], "asks": [], "lane_resolved": []}
    held_back: set = set()      # (row, letter) picks with a facing refused: no facing of them is installed
    # (row, letter) -> why one facing will not land at the set's target (live at another path, purged, no slot): if any
    # sibling facing would install, the whole set is held (ENACT_VARIANT_FACING_FIX_LIVE_SHA_SKIP)
    partial_skip: dict = {}
    decs = doc.get("decisions") or {}
    wd_ids = withdrawn_ids()
    confs = DV.confirmations()
    by_id = {j["id"]: j for j in jobs}

    def refs_sha(j: dict, sha: str | None) -> bool:
        """The job (or the east master it derives from) attaches `sha` as reference."""
        for k in (j, by_id.get(j.get("derive_from") or "")):
            if k and sha and any(sha in str(x) for x in [k.get("reference") or ""] + list(k.get("canon_reference") or [])):
                return True
        return False
    for row, v in decs.items():
        if not isinstance(v, dict) or not v.get("at"):
            continue
        decided = bool(v.get("decidedAt")) or not v.get("purgeTouched")
        if row in (stale or {}):
            P["conflicts"].append(f"{row}: letter(s) {', '.join(stale[row])} were clicked before the sheet's columns were "
                                  f"rebuilt and cannot be verified against the snapshot he saw — nothing ingested or done "
                                  f"for this row; re-confirm it on the current sheet")
            continue
        if is_held(row, holds):
            P["held"].append(row)
            continue
        srow = (snap.get("rows") or {}).get(row) or {}
        cols = srow.get("columns") or {}
        ov = DV.owner_view(v)        # an agent prefill he never clicked is not his decision (owner 2026-10-12)
        dec = (ov.get("decision") or "").strip()
        note = I.open_note(v)        # a note already followed is history, never an open request
        past = I.followed_notes(v)
        # a note "followed" only by jobs since WITHDRAWN (drawn too early, e.g. a catch before its creature) is open again
        reopened = [str(f.get("note") or "").strip() for f in (v.get("notes_followed") or []) if isinstance(f, dict)
                    and f.get("followed_by") and all(b in wd_ids or any(w.startswith(b + "_") for w in wd_ids)
                                                     for b in f["followed_by"])]
        if not note and reopened:
            note = reopened[-1]
            past = [x for x in past if x != note]
        names = row_names(row, v, census)
        aliases = row_aliases(row, v, srow, census)    # keeps by these rows are this row's own (keep_blocks_pick)
        xed = {s for s in (v.get("purge") or []) if s}     # his ✕ on this row: purged in step 4, never kept/installed
        confirmed, dropped = DV.legacy_answers(v, confs.get((sheet, row)))
        asks = DV.asks_of(v)
        assign = {l: g for l, g in (v.get("assign") or {}).items() if isinstance(g, str) and g not in ("not_needed",)
                  and not g.startswith("other_subject:")}
        v2_slots = {g: st for g, st in (v.get("slots") or {}).items() if isinstance(st, dict) and not st.get("migrated")}
        # ── 5 cut
        is_cut = decided and (dec == "cut" or (dec == "hold" and CUT_NOTE.search(note or "")) or bool(asks.get("cut")))
        if is_cut:
            P["cuts"].append({"row": row, "names": names, "note": note, "raw_note": v.get("note")})
        # FLYER_STABLE_BODY_GATE_1: a keep of a flyer the gate refuted installs nothing; the row is redone or rebuilt
        if decided and dec not in ("", "redo", "hold", "cut") and not is_cut:     # "keep" or a picked column letter
            _fc = FG.cell_for([row, *names])
            if _fc.startswith("flyer: ✗"):
                P["conflicts"].append(f"{row}: keep refused, nothing installed: {_fc}")
                continue
        # ── 2 install
        protect_here = set()
        folders: dict = {}
        picks: dict = {}
        if decided and not is_cut and (dec != "redo" or v2_slots):
            picks, conf = effective_picks(ov, srow) if dec != "redo" else ({}, [])
            # a pick keyed by a lane today's snapshot does not have (an older build's texPath): resolved through the sheet
            # he clicked on when that proves a rename, else refused by name — never installed at the old path
            lanes_now = lanes_of(srow)
            stale_refused: set = set()

            def all_live(letter) -> bool:
                """every picture of the letter already ships somewhere: the install step copies nothing for it,
                whatever lane it is routed to, so an old lane name there is harmless (an enacted row)"""
                shas = [x for x in (cols.get(letter) or {}).values() if x and x not in xed]
                return bool(shas) and all(idx.live_anywhere(x) for x in shas)

            def ships(lane, letter) -> bool:
                """a file or folder of OURS ships at this lane: routing a pick there would overwrite it (an old path
                still on disk, or another def's live path). A lane that ships nothing of ours is a donor's: the install
                step routes its pick to the row's own path (own_slot) or names it a TODO, never writes at the lane"""
                return bool(folder_slots(idx, lane)) or any(slots_for(idx, rel_for(lane, f))
                                                            for f in (cols.get(letter) or {}))

            def moved_in(rrow, old, letter) -> bool:
                """today's sheet files the letter under a lane that already existed on the sheet he clicked on: a move
                between two lanes of the row (a juvenile set filed under the adult), not a rename"""
                now = gof_resolved(srow, letter)
                return bool(rrow) and bool(now) and now != old and now in lanes_of(rrow)

            def donor_proved(rrow, old, new, letter) -> bool:
                """his lane `old` (on the sheet he clicked on) was a DONOR's and routing the pick to today's lane `new` is
                proved: nothing of ours ships at `old`; `old` was the row's own graphic there (res: the def's texPath);
                today no def of the row names `old` and one names `new`, which is where today's sheet files the letter;
                `new` was not already a lane of that sheet (a move, not a repoint); the letter was a set of `old` on
                that sheet (or he assigned it there) — a slot or key naming the donor lane for a letter of another lane
                (a juvenile set re-filed under the adult) proves nothing about where its pictures go; and the letter
                shows the same pictures on both sheets. The fish and catch items moving off a vanilla placeholder to
                our own path (weepingstones RM_Duul, floodedcanyon RM_Tarruq B). Anything else on a donor lane is
                refused by name (ENACT_DONOR_LANE_DECIDE_REFUSE_OR_ROUTE): it used to be routed by today's lane
                unproved."""
                return (bool(rrow) and bool(old) and bool(new) and old != new and new in lanes_now
                        and gof_resolved(srow, letter) == new and letter in cols
                        and (rrow.get("columns") or {}).get(letter) == cols.get(letter)
                        and (gof_resolved(rrow, letter) == old or assign.get(letter) == old)
                        and rrow.get("res") == old and not ships(old, letter) and not moved_in(rrow, old, letter)
                        and not defs_naming(src, names, old) and bool(defs_naming(src, names, new)))
            no_lanes = ("today's sheet has no lane data for this row (no graphic_of, no res), so the key cannot be "
                        "checked against it")
            for g in [g for g, st in v2_slots.items() if st.get("state") == "pick" and g not in lanes_now
                      and not all_live(st.get("pick"))]:
                st = v2_slots.pop(g)
                letter = st.get("pick")
                if not lanes_now:
                    # a row without lane data used to skip this check and install at the key's path unchecked
                    stale_refused.add(letter)
                    P["conflicts"].append(f"{row}: slot {g} pick {letter}: {no_lanes} — refused, nothing installed "
                                          f"for it; rebuild the sheet, then pick again")
                    continue
                ruled, rwhy = ruled_snapshot(snap_path, snap,
                                             st.get("at") or v.get("decidedAt") or v.get("at"),
                                             st.get("seen_build") if st.get("at") else
                                             v.get("seen_build") if v.get("decidedAt") else None)
                rrow = ((ruled or {}).get("rows") or {}).get(row) or {}
                if not rrow:
                    new, why = None, rwhy or "the sheet you clicked on has no such row"
                elif (rrow.get("columns") or {}).get(letter) != cols.get(letter):
                    new, why = None, f"{letter} is not the same pictures on today's sheet"
                elif gof_resolved(rrow, letter) != g and assign.get(letter) != g:
                    new, why = None, f"{letter} was not a set of that lane on the sheet you clicked on either"
                else:
                    new, why = resolve_ruled_lane(rrow, srow, g)
                if new and new in v2_slots:
                    new, why = None, f"it was renamed to {new.rsplit('/', 1)[-1]}, which has a slot record of its own"
                donor = not new and donor_proved(rrow, g, gof_resolved(srow, letter), letter)
                if donor and gof_resolved(srow, letter) in v2_slots:
                    donor, why = False, (f"its def now names {gof_resolved(srow, letter).rsplit('/', 1)[-1]}, which has "
                                         f"a slot record of its own")
                if donor:
                    new = gof_resolved(srow, letter)
                    v2_slots[new] = st
                    P["lane_resolved"].append(f"{row}: slot {g} pick {letter} -> {new} (a donor's lane on the sheet you "
                                              f"clicked on, built {ruled.get('built')}; the row's def now names {new}; "
                                              f"the record is unchanged)")
                elif new:
                    v2_slots[new] = st
                    P["lane_resolved"].append(f"{row}: slot {g} pick {letter} -> {new} (renamed since the sheet you "
                                              f"clicked on, built {ruled.get('built')}; the record is unchanged)")
                else:
                    stale_refused.add(letter)
                    P["conflicts"].append(f"{row}: slot {g} pick {letter} names a lane today's sheet does not have and "
                                          f"{why} — refused, nothing installed for it (not at the old path either); pick "
                                          f"again on the current sheet")
            # schema 2: HIS per-slot choices (a click on the new sheet) win; a migrated slot is only a view of the above
            lanes = {x for x in (srow.get("graphic_of") or {}).values() if x != "_byname" and not x.startswith("_reference")}
            foreign = set()
            for g, st in v2_slots.items():
                if st.get("state") == "pick" and st.get("pick") in cols and g in lanes \
                        and assign.get(st["pick"]) != g and gof_resolved(srow, st["pick"]) != g:
                    # a letter of ANOTHER lane of this snapshot written as this slot's pick (a sheet hotkey reached the
                    # primary slot with any letter, ART_SHEET_LANE_LETTERS_FIX_UNREVIEWED): its bytes would land at this
                    # slot's texPath. Refused by name; the slot installs nothing. A slot key the snapshot does not know
                    # (an older build's path) was resolved or refused above, so every key here is a lane of today.
                    foreign.add(st["pick"])
                    picks.pop(g, None)
                    lane_of = gof_resolved(srow, st["pick"]) or (srow.get("graphic_of") or {}).get(st["pick"]) or "?"
                    lane_of = ("an unassigned render" if lane_of == "_byname" else
                               f"a set of {lane_of.rsplit('/', 1)[-1]}")
                    P["conflicts"].append(f"{row}: slot {g.rsplit('/', 1)[-1]} pick {st['pick']} is {lane_of} "
                                          f"on the sheet, not of this slot — refused, nothing "
                                          f"installed for it; pick again in that slot's own lane")
                elif st.get("state") == "pick" and st.get("pick") in cols:
                    picks[g] = st["pick"]
                    conf = [x for x in conf if x[0] != st["pick"]]
                elif st.get("state") in ("accept", "redraw", "not_drawn"):
                    picks.pop(g, None)
            foreign |= stale_refused
            if foreign:
                # the same letter also reached `decision`, which routes it to its own lane above: he never picked it
                # there (the slot record says where he meant it), so it installs nowhere unless a slot of its own picks it
                own_lane = {g for g, st in v2_slots.items() if st.get("state") == "pick" and st.get("pick") in foreign
                            and picks.get(g) == st["pick"]}
                picks = {g: l for g, l in picks.items() if l not in foreign or g in own_lane}
            # a row pick (`decision`) or a per-graphic `picks{lane}` (schema 1, or a migrated view) is routed by today's
            # snapshot above; if the sheet was rebuilt after his click and the letter's lane moved or was renamed, route
            # it by the sheet he clicked on (SHEET_SCHEMA1_FIX_MOVED_LETTER) only when that is a PROVED rename, else refuse
            # by name. A letter whose lane cannot be proven unchanged is never routed by the rebuilt sheet's lane
            # (ENACT_SCHEMA1_MOVE_FIX_OLD_LANE): a wrong texture installed is the worst outcome, a refusal costs a click.
            from_slot = {g for g, st in v2_slots.items() if st.get("state") == "pick" and picks.get(g) == st.get("pick")}
            keyed = {g: l for g, l in (ov.get("picks") or {}).items() if g != "_byname"}
            ruled1, rwhy1 = None, ""
            for g, letter in sorted(picks.items()):
                if g in from_slot or all_live(letter):
                    continue
                if not lanes_now:
                    picks.pop(g)
                    P["conflicts"].append(f"{row}: pick {letter} for {g}: {no_lanes} — refused, nothing installed for "
                                          f"it; rebuild the sheet, then pick again")
                    continue
                if ruled1 is None:
                    ruled1, rwhy1 = ruled_snapshot(snap_path, snap, v.get("decidedAt") or v.get("at"),
                                                   v.get("seen_build") if v.get("decidedAt") else None)
                    ruled1 = ruled1 or {}
                rrow = (ruled1.get("rows") or {}).get(row) or {}
                same = letter in (rrow.get("columns") or {}) and rrow["columns"][letter] == cols.get(letter)
                is_keyed = keyed.get(g) == letter
                clicked = gof_resolved(rrow, letter) if same else None     # its lane on the sheet he clicked on
                today = gof_resolved(srow, letter)                         # its lane on today's sheet
                intended = g if is_keyed else clicked
                if is_keyed and g.startswith("_reference"):
                    continue        # a reference column, not a lane: nothing to route (the install step names a TODO)
                if is_keyed and g in lanes_now:
                    # a KEYED pick (picks{lane: L}) gets the decision route's guards (ENACT_KEYED_PICK_FIX_MOVED_LANE):
                    # the record names the lane, but the letter may have been re-filed under another lane since
                    # (greentide RSW_Hawkbat G: keyed to the adult flying lane, filed under the juvenile today) or show
                    # other pictures than when he clicked; either way its bytes are not proved to belong at g
                    kwhy = ""
                    if not same:
                        kwhy = (rwhy1 if not rrow else
                                f"{letter} is not the same pictures there as on today's sheet" if letter in (
                                    rrow.get("columns") or {}) else f"{letter} is not a set of this row there")
                        kwhy = f"it cannot be checked against the sheet you clicked on: {kwhy}"
                    elif assign.get(letter) == g:
                        pass        # he assigned the letter to this lane himself
                    elif today and today != g and today in lanes_now:
                        kwhy = (f"today's sheet files {letter} under {today.rsplit('/', 1)[-1]} and both lanes exist, "
                                f"so which one it belongs to cannot be proved")
                    elif clicked and clicked != g and resolve_ruled_lane(rrow, srow, clicked)[0] != g:
                        kwhy = f"it was a set of {clicked.rsplit('/', 1)[-1]} on the sheet you clicked on, not of this lane"
                    if kwhy:
                        picks.pop(g)
                        P["conflicts"].append(f"{row}: pick {letter} is recorded for {g.rsplit('/', 1)[-1]} and {kwhy} "
                                              f"— refused, installed at neither lane; pick again on the current sheet")
                    continue
                if is_keyed and clicked and clicked != g and assign.get(letter) != g:
                    # a keyed pick whose lane is gone today, but the letter was a set of ANOTHER lane on the sheet he
                    # clicked on: following the key's rename would put those pictures at the key's lane (a young set
                    # at the adult path); the slot route refuses the same click
                    picks.pop(g)
                    P["conflicts"].append(f"{row}: pick {letter} is recorded for {g}, a lane "
                                          f"today's sheet does not have, and it was a set of "
                                          f"{clicked.rsplit('/', 1)[-1]} on the sheet you clicked on, not of that "
                                          f"lane — refused, nothing installed for it; pick again on the current sheet")
                    continue
                if intended == g and g in lanes_now:
                    continue        # the lane it had on the sheet he saw is today's lane: proved unchanged
                if intended is None and g in lanes_now:
                    # the sheet was rebuilt after his click and the sheet he saw cannot be read, or shows other
                    # pictures under this letter: the lane cannot be proven unchanged. This used to be routed by the
                    # rebuilt sheet's lane.
                    picks.pop(g)
                    why = (rwhy1 if not rrow else
                           f"{letter} is not the same pictures there as on today's sheet" if letter in (
                               rrow.get("columns") or {}) else f"{letter} is not a set of this row there")
                    P["conflicts"].append(f"{row}: pick {letter} is filed under {g.rsplit('/', 1)[-1]} on today's sheet, "
                                          f"which is not provably the one you clicked on, and its lane there "
                                          f"cannot be proved: {why} — refused, nothing installed for it; pick again on "
                                          f"the current sheet")
                    continue
                if intended and intended != g and donor_proved(rrow, intended, g, letter):
                    # his lane was a donor's and the row's def moved off it to today's lane (proved; see donor_proved)
                    P["lane_resolved"].append(f"{row}: pick {letter} -> {g}: {intended} was a donor's lane on the sheet "
                                              f"you clicked on (built {ruled1.get('built')}) and the row's def now names "
                                              f"{g} (the record is unchanged)")
                    continue
                if intended and intended != g and intended in lanes_now and g in lanes_now:
                    # moved between two lanes that both exist today (a set re-filed by the rebuild, e.g. a juvenile set
                    # filed under the adult): neither lane is proved — the old one is where the rebuild says the
                    # pictures do not belong, the new one is not where he clicked. Schema 2's slot guard refuses the
                    # same click; schema 1 agrees.
                    picks.pop(g)
                    was, now = intended.rsplit('/', 1)[-1], g.rsplit('/', 1)[-1]
                    if was == now:      # two texPaths with one file name (greentide RSW_Fambaa): name them in full
                        was, now = intended, g
                    P["conflicts"].append(f"{row}: pick {letter} was a set of {was} on the sheet "
                                          f"you clicked on (built {ruled1.get('built')}); today's sheet files it under "
                                          f"{now} and both lanes exist, so which one it belongs to "
                                          f"cannot be proved — refused, installed at neither; pick again on the current "
                                          f"sheet")
                    continue
                # a donor lane (nothing of ours ships at it) is no longer routed unproved: a keyed one goes to today's
                # lane only by donor_proved, otherwise both kinds need a proved rename below or are refused by name
                donor = bool(intended) and intended == g and donor_proved(rrow, g, today, letter)
                new, why = (today, "") if donor else resolve_ruled_lane(rrow, srow, intended) if (same and intended) else (
                    None, "today's sheet does not have that lane" + (
                        "" if same else f", and {letter} cannot be checked against the sheet you clicked on"))
                if not new and intended and not ships(intended, letter):
                    why = (f"{why}; it was a donor's lane (nothing of ours ships there) and nothing proves the row's "
                           f"def moved from it to today's lane with the same pictures")
                if new == g:
                    continue
                picks.pop(g)
                if new and picks.get(new, letter) != letter:
                    new, why = None, f"that lane ({new.rsplit('/', 1)[-1]}) has another pick, {picks[new]}"
                if new:
                    picks[new] = letter
                    P["lane_resolved"].append(f"{row}: pick {letter} -> {new}, " + (
                                              "where the row's def now points (the recorded lane was a donor's) on "
                                              if donor else "the lane it had on ") + f"the sheet you clicked "
                                              f"on (built {ruled1.get('built')}); "
                                              + (f"the record names {g}" if keyed.get(g) == letter else
                                                 f"today's sheet puts it in {g}") + " (the record is unchanged)")
                else:
                    P["conflicts"].append(f"{row}: pick {letter} was a set of {intended or g} on the sheet you clicked "
                                          f"on and {why} — refused, nothing installed for it; pick again on the "
                                          f"current sheet")
            for letter, c in conf:
                shas = [x for x in (cols.get(letter) or {}).values() if x and x not in xed]
                protect_here |= set(shas)
                if shas and all(idx.live_anywhere(x) for x in shas):
                    P["installed_already"] += [(row, idx.live_anywhere(x)[0], letter) for x in shas]
                else:
                    P["conflicts"].append(f"{row}: {c} — nothing installed for it")
            for g, letter in sorted(picks.items()):
                lab = (srow.get("labels") or {}).get(letter, "")
                for facing, sha in sorted((cols.get(letter) or {}).items()):
                    if not sha or sha in xed:       # he picked the column but ✕'d this facing: step 4 purges it
                        continue
                    protect_here.add(sha)
                    rel = rel_for(g, facing)
                    if idx.is_purged(sha):      # he picked it, and (on this or another sheet) purged it: his call
                        P["conflicts"].append(f"{row}: pick {letter} {facing} {sha[:12]} was purged by you — it cannot "
                                              f"be installed")
                        partial_skip.setdefault((row, letter), f"{facing} purged")
                        continue
                    anywhere = idx.live_anywhere(sha)
                    if anywhere:
                        # already shipping — at its own slot or as a graphic variant (RM_Fuzz_a, LongtailGorgV_I):
                        # never copy it over the base slot as well
                        P["installed_already"].append((row, anywhere[0], rel))
                        if not set(anywhere) & {f"{m}/Textures/{r}" for m, r, _ in slots_for(idx, rel)}:
                            partial_skip.setdefault((row, letter), f"{facing} already live at {anywhere[0]}")
                        continue
                    slots = slots_for(idx, rel)
                    if not slots:
                        if str(lab).startswith("IN GAME"):
                            P["in_game_not_ours"] += 1
                        elif (sheet, row, note) in done_marks or (sheet, row, "") in done_marks:
                            pass        # --mark-done: the row was carried out by hand (the pick was a reference)
                        elif str(lab).startswith("donor original") and def_points_at(src, rel):
                            # he picked the DONOR picture itself and our def's texPath already names it: nothing to do
                            P["installed_already"].append((row, "def texPath (donor art)", rel))
                        elif (own := own_slot(idx, src, g, facing, letter, row, names,
                                                    taken={i["rel"] for i in P["install"]})):
                            # a render he picked for a graphic no slot of ours ships (a donor texPath, or a
                            # Graphic_Random folder): it goes to OUR path, never "already live" (bug 2026-10-10:
                            # 6 creatures stayed vanilla Warg/Tortoise/Cobra/Squirrel/Muffalo, 7 plants on old A)
                            rul = keep_ruling(idx, row, letter, sha)
                            P["install"].append({"row": row, "mod": own["mod"], "rel": own["rel"], "sha": sha,
                                                 "letter": letter, "ruling": rul["id"] if rul else None,
                                                 "kind": own["kind"], "rebind": own.get("rebind"), "names": names})
                            if own["kind"] == "folder":
                                fo_ = folders.setdefault(g, {"mod": own["mod"], "keep": set()})
                                fo_["keep"].add(sha)
                                fo_.setdefault("picks", set()).add(letter)
                        else:
                            P["todo"].append(f"{row}: pick {letter} {rel} has no slot in any of our mods "
                                             f"(donor art? needs an override texture or a def texPath)")
                            partial_skip.setdefault((row, letter), f"{facing} has no slot")
                        continue
                    for mod, r, live in slots:
                        if live == sha:
                            P["installed_already"].append((row, mod, r))
                            continue
                        # the time of HIS CLICK, not the row's last touch (`at` moves with a later note edit, which made
                        # a keep landing between click and edit read as older: ENACT_KEEP_AGE_FIX_DECIDED_AT)
                        st_ = v2_slots.get(g) or {}
                        mine_at = I.ts((st_.get("at") if st_.get("pick") == letter else None)
                                       or v.get("decidedAt") or v.get("at"))
                        # an owner keep of that live picture from ANOTHER row, or from a LATER ruling on this row in
                        # another decisions file (re-enacting an old file must not undo his newer pick)
                        prot = [k for k in idx.protected(live) if keep_blocks_pick(k, row, mine_at, I.rel_via(decisions),
                                                                                  aliases)]
                        if prot:
                            P["conflicts"].append(f"{row}: {mod.rsplit('/', 1)[-1]}/{r} holds {live[:12]}, owner-kept "
                                                  f"on {Path(prot[0].get('via') or '').name or 'another ruling'}; "
                                                  f"pick {letter} not installed")
                            held_back.add((row, letter))
                            continue
                        rul = keep_ruling(idx, row, letter, sha)
                        P["install"].append({"row": row, "mod": mod, "rel": r, "sha": sha, "letter": letter,
                                             "ruling": rul["id"] if rul else None})
            for vl in DV.protect_letters(v, confirmed, dropped):
                # HIS ticks (and legacy ticks he has not ruled on yet) protect their pictures; a machine-default tick
                # never does (Thozzik, DESIGN §2)
                protect_here |= {s for s in (cols.get(vl) or {}).values() if s and s not in xed}
            # ── 2b variants he TICKED (not the sheet's default tick): shipped beside the pick, never only protected
            # (bug 2026-10-10: Bladderquill/Shadefern/Steamfrond/Verdimoss/Weepmat B and Fanback C were never shipped)
            explicit = [x for x in DV.owner_pool_adds(v, confirmed) if x in cols]
            for vl in v.get("legacyVariants") or []:
                if vl not in confirmed and vl not in dropped and vl in cols:
                    P["legacy_unconfirmed"].append(f"{row}: old variant tick {vl} — not shipped until you say keep on "
                                                   f"that picture in this sheet")
            # a tick outside a random pool (a flight frame set, a swimming/young/second-sex graphic, a by-name render
            # with no graphic) never ships as a variant: listed once, the pictures stay protected (DESIGN §2, §3.5)
            refused = []
            for vl in explicit:
                gv = assign.get(vl) or gof_resolved(srow, vl)
                if gv and picks.get(gv) == vl:
                    continue
                if not is_pool(idx, src, srow, gv, names):
                    refused.append(vl)
                    P["ignored_variants"].append(f"{row}: ignored variant tick {vl} on "
                                                 f"{(gv or 'an unassigned render').rsplit('/', 1)[-1]} — not a random pool")
            # a ticked letter is placed by today's lane, so it gets the picks' guard: the sheet he clicked on must show the
            # same pictures under that letter, in the same lane (when both lanes exist today a re-filed set is not
            # provably his; a juvenile set would ship as an adult pool alternate). ENACT_VARIANT_TICK_FIX_MOVED_LANE
            moved = []
            for vl in explicit:
                if vl in refused or assign.get(vl) or all_live(vl):
                    continue
                gv = gof_resolved(srow, vl)
                if not gv or picks.get(gv) == vl:
                    continue
                if ruled1 is None:
                    ruled1, rwhy1 = ruled_snapshot(snap_path, snap, v.get("decidedAt") or v.get("at"),
                                                   v.get("seen_build") if v.get("decidedAt") else None)
                    ruled1 = ruled1 or {}
                rrow = (ruled1.get("rows") or {}).get(row) or {}
                if not rrow or vl not in (rrow.get("columns") or {}):
                    continue        # the clicked sheet cannot be read: not provable either way (legacy behaviour)
                if rrow["columns"][vl] != cols.get(vl):
                    why = f"{vl} is not the same pictures on the sheet you clicked on as on today's sheet"
                else:
                    clicked = gof_resolved(rrow, vl)
                    if not clicked or clicked == gv or clicked not in lanes_now or gv not in lanes_now:
                        continue
                    why = (f"it was a set of {clicked.rsplit('/', 1)[-1]} on the sheet you clicked on and today's sheet "
                           f"files it under {gv.rsplit('/', 1)[-1]}; both lanes exist, so which one it belongs to "
                           f"cannot be proved")
                moved.append(vl)
                P["conflicts"].append(f"{row}: ticked variant {vl}: {why} — refused, nothing installed for it; "
                                      f"tick it again on the current sheet")
            explicit = [x for x in explicit if x not in refused and x not in moved]
            # a folder this run fills keeps his ticks — and every legacy tick he has not ruled on yet: unknown is never
            # read as "take it out of the game"
            pending = [x for x in (v.get("legacyVariants") or []) if x not in dropped and x not in confirmed]
            for g in list(folders):
                for vl in explicit + refused + pending:
                    folders[g]["keep"] |= {s for s in (cols.get(vl) or {}).values() if s and s not in xed}
            for vl in explicit:
                gv = assign.get(vl) or gof_resolved(srow, vl)
                if not gv or picks.get(gv) == vl:
                    continue            # the pick itself, or a letter of another graphic (a per-graphic pick)
                for facing, sha in sorted((cols.get(vl) or {}).items()):
                    if not sha or sha in xed:
                        continue
                    if idx.is_purged(sha):
                        partial_skip.setdefault((row, vl), f"{facing} purged")
                        continue
                    if idx.live_anywhere(sha):
                        # live at another path (Fuzzrunner C east == the base east): its sibling facings alone
                        # would draw beside whatever that variant slot lacks, so the whole variant is held below
                        P["installed_already"].append((row, idx.live_anywhere(sha)[0], f"variant {vl}"))
                        partial_skip.setdefault((row, vl), f"{facing} already live at {idx.live_anywhere(sha)[0]}")
                        continue
                    own = own_slot(idx, src, gv, facing, vl, row, names, variant=True,
                                   taken={i["rel"] for i in P["install"] if (i["row"], i["letter"]) != (row, vl)})
                    if not own:
                        P["todo"].append(f"{row}: ticked variant {vl} {facing} has no slot it can ship in")
                        partial_skip.setdefault((row, vl), f"{facing} has no slot")
                        continue
                    rul = keep_ruling(idx, row, vl, sha)
                    P["install"].append({"row": row, "mod": own["mod"], "rel": own["rel"], "sha": sha, "letter": vl,
                                         "ruling": rul["id"] if rul else None, "kind": own["kind"],
                                         "rebind": own.get("rebind"), "names": names, "variant": True,
                                         "alt": (own["graphic"], own["res"]) if own["kind"] == "alt" else None})
            # ── 2d pool.remove: a picture he took OUT of a folder pool leaves the folder (archived, never deleted), unless
            # it is the folder's last picture; a pool he edited that has moved since (baseline) is not touched
            for g, rm in DV.owner_pool_removes(v).items():
                base = ((v.get("pool") or {}).get(g) or {}).get("baseline")
                now = sorted(DV.SL.set_id(cols[l]) for l, gg in (srow.get("graphic_of") or {}).items()
                             if gg == g and l in cols and str((srow.get("labels") or {}).get(l, "")).startswith("IN GAME"))
                if base is not None and sorted(base) != now:
                    P["conflicts"].append(f"{row}: the random pool of {g.rsplit('/', 1)[-1]} changed since you edited it "
                                          f"— your pool removals ({', '.join(rm)}) were not applied; look again")
                    continue
                fs = folder_slots(idx, g)
                gone = {sh for l in rm for sh in (cols.get(l) or {}).values()}
                left = [x for x in fs if x[2] not in gone]
                if not fs:
                    P["todo"].append(f"{row}: take {', '.join(rm)} out of the random pool of {g} (alternateGraphics edit)")
                elif not left:
                    P["conflicts"].append(f"{row}: removing {', '.join(rm)} would empty the pool of {g.rsplit('/', 1)[-1]} "
                                          f"— kept; pick or redraw a replacement first")
                else:
                    for m_, r_, sha_ in fs:
                        if sha_ in gone:
                            P["retire"].append({"row": row, "mod": m_, "rel": r_, "sha": sha_, "xed": True})
            # a folder this run adds to ends up holding exactly his pick + ticked variants: the rest leaves the game
            for g, fo in folders.items():
                for m, r, live in folder_slots(idx, g):
                    if live not in fo["keep"]:
                        P["retire"].append({"row": row, "mod": m, "rel": r, "sha": live,
                                            "gate": sorted(fo.get("picks") or ())})
            P["retire"] += retire_replaced(idx, row, v, cols, picks, protect_here, P["install"], src, names)
        # ── 3 queue / 6 todo
        # a note typed on a row he never clicked a letter on is still his ruling: it is followed or listed as a TODO,
        # never dropped (bug 2026-10-22, picks_dessicated RSW_Taozin: "The grub imagery obviously should not by in the
        # adult category..." vanished from the plan because only decided rows reached this step)
        if not is_cut and ((decided and dec == "redo") or note):
            at = v.get("at") or ""
            # a note reopened because its art jobs were withdrawn still owes its picture, even when --mark-done
            # recorded its rename/description half
            fulfilled = False if note and note in reopened else ((sheet, row, note) in done_marks) if note else \
                bool(past or any(d[0] == sheet and d[1] == row for d in done_marks))
            match = [j for j in jobs if job_defs(j) & names and
                     ((note and note in I._note_text(j.get("owner_note"))) or
                      any(t in I._note_text(j.get("owner_note")) for t in past) or
                      str(j.get("created") or "") >= at[:19])]
            earlier = [j for j in jobs if job_defs(j) & names and j["_state"] in ("pending", "active")
                       and j not in match]
            src_row = catch_source(row, decs) if dec == "redo" else None
            cstate = None
            if src_row:
                settled, ref_sha, why = source_settled(src_row, decs, snap, jobs, idx, census)
                drawn = drawn_from_source(row, src_row, srow, idx, v.get("decidedAt") or at,
                                          I.rel_via(decisions)) if settled else None
                if drawn:
                    # already drawn from the settled creature and live: his note is carried out; nothing is withdrawn,
                    # re-filed or queued again (ENACT_OLDSHEET_FIX_FORTY_FIVE_NEAR_MISSES)
                    P["done"].append(f"{row}: catch already carried out for settled {src_row} and live ({drawn})")
                    P["followed"][row] = {"note": v.get("note"), "by": [str(drawn)]}
                    match = []
                    cstate = "done"
                # jobs drawn before the creature was settled (none carries it as reference) are superseded: withdrawn,
                # never awaiting his pick (bug 2026-10-10: 8 catches rendered from no source at all)
                # (not named `stale`: that is build_plan's stale-rows argument, read for every later row)
                early = [j for j in match if not (settled and refs_sha(j, ref_sha))]
                for j in early:
                    if j["_state"] == "active":
                        P["conflicts"].append(f"{row}: job {j['id']} is rendering now, drawn before {src_row} was settled "
                                              f"— withdraw it once it finishes")
                    else:
                        P["withdraw"].append({"row": row, "job": j, "why": f"drawn before {src_row} was settled ({why})"})
                match = [j for j in match if j not in early]
                if not settled:
                    P["blocked"].append(f"{row}: not filed — waiting for {src_row} to be settled ({why})")
                    cstate = "blocked"
                elif not match and not drawn:
                    qnote = note or (past[-1] if past else "")
                    P["queue"].append({"row": row, "names": names, "note": qnote, "srow": srow, "v": v,
                                       "ref_shas": [ref_sha] if ref_sha else [], "source": src_row})
                    cstate = "queued"
            if cstate:
                pass
            elif earlier and not any(j["_state"] != "failed" for j in match):
                P["queued_already"].append(f"{row}: {len(earlier)} job(s) pending, filed BEFORE his latest note — "
                                           f"check they cover {note[:60]!r}")
            elif match:
                cj = classify_jobs(match, jobs, idx)
                one = single_graphic(src, names) and any(j["_state"] == "done" for j in match)
                for j in cj["refile"]:
                    if one:     # a Graphic_Single def reads one picture: a failed sibling facing has no file to fill
                        P["done"].append(f"{row}: {j['id']} not re-filed — {row} is Graphic_Single and a picture of "
                                         f"it is drawn already")
                        continue
                    P["refile"].append({"row": row, "job": j})
                for j in cj["capped"]:
                    P["conflicts"].append(f"{row}: job {j['id']} failed after {REFILE_CAP} re-files — needs its spec "
                                          f"looked at, not another retry")
                if cj["awaiting"]:
                    P["awaiting_pick"].append(f"{row}: {len(cj['awaiting'])} render(s) done, not installed — "
                                              + ", ".join(j["id"] for j in cj["awaiting"][:4])
                                              + (" …" if len(cj["awaiting"]) > 4 else ""))
                carried = [j["id"] for j in match if note and note in I._note_text(j.get("owner_note"))]
                if carried and not cj["capped"]:
                    if DEF_ASK.search(note) and (sheet, row, note) not in done_marks:
                        # the job draws the picture; the rename/description half is still owed — the note stays open
                        P["todo"].append(f"{row}: def half of the note not enacted (the art job carries only the "
                                         f"picture) — {note[:110]!r} (`--mark-done {row}` once the def edit is done)")
                    else:
                        P["followed"][row] = {"note": v.get("note"), "by": carried + (
                            ["mark-done"] if (sheet, row, note) in done_marks else [])}
                if not (cj["refile"] or cj["capped"] or cj["awaiting"]):
                    states = sorted({j["_state"] for j in match})
                    P["queued_already"].append(f"{row}: {len(match)} job(s) {'/'.join(states)}")
            elif dec == "redo" and fulfilled:
                # his note on this row was already carried out (mark-done / moved to notes_followed): a leftover
                # "redo" letter must not re-fire it. Only a NEW open note (not marked done) queues again.
                P["done"].append(f"{row}: note already carried out — redo not re-queued")
                if note and (sheet, row, note) in done_marks:
                    # carried out by hand: the note leaves the open notes like any followed note (RSW_Kaadu 2026-10-22
                    # stayed open after --mark-done, ready to re-fire on the next enact)
                    P["followed"][row] = {"note": v.get("note"), "by": ["mark-done"]}
            elif dec == "redo":
                P["queue"].append({"row": row, "names": names, "note": note, "srow": srow, "v": v})
                if note and DEF_ASK.search(note) and (sheet, row, note) not in done_marks:
                    P["todo"].append(f"{row}: def half of the note not enacted (the art job carries only the "
                                     f"picture) — {note[:110]!r} (`--mark-done {row}` once the def edit is done)")
            elif (sheet, row, note) in done_marks and done_ev[(sheet, row, note)].startswith("OWNER:"):
                pass            # listed with every other OWNER question below (step 6c)
            elif (sheet, row, note) in done_marks:
                P["done"].append(f"{row}: {note[:70]}")
                P["followed"][row] = {"note": v.get("note"), "by": ["mark-done"]}
            else:
                P["todo"].append(f"{row}: note not enacted — {note[:110]!r} (art or def edit? `--mark-done {row}` when done)")
        # ── 3b schema 2: a slot he set to `redraw` (not the row's primary redo, handled above) and every `asks.more`
        # entry is its own job; a catch row's derivative jobs wait for its creature (DESIGN §3.6)
        if decided and not is_cut:
            prim = srow.get("res")
            src_row2 = catch_source(row, decs)
            settled2 = (True, None, "")
            if src_row2:
                settled2 = source_settled(src_row2, decs, snap, jobs, idx, census)
            want = []
            for g, st in v2_slots.items():
                if st.get("state") == "redraw" and not (g == prim and dec == "redo"):
                    want.append({"kind": "slot", "slot": g, "n": 1, "base": None, "how": ""})
            for k, m in enumerate(asks.get("more") or []):
                if isinstance(m, dict):
                    want.append({"kind": "more", "slot": m.get("slot") or prim, "n": max(1, min(int(m.get("n") or 1), 8)),
                                 "base": m.get("base"), "how": m.get("how") or "", "k": k})
            fa = asks.get("facings")
            if isinstance(fa, dict) and fa.get("faces"):
                want.append({"kind": "facings", "slot": fa.get("slot") or prim, "n": 1, "base": fa.get("from"),
                             "how": "draw the missing facing(s) " + ", ".join(fa["faces"]), "faces": fa["faces"]})
            # a flight flip-book is never one artpipe sprite: its frames are whole-body flip-book PNGs built against an
            # accepted body master by the flyer pipeline (design/RimMandrake/flyer_stable_body_study.md section 3.1).
            # Filed as a job it drew ONE sprite with no facings, an empty note and the retired body as its reference
            # (enact_e8de0861_firewasp_v1, SHEET_ENACT_FLIPSLOT_REDRAW_FIX_EMPTY_NOTE): it is a TODO instead
            for g in sorted({w["slot"] for w in want if str(w.get("slot") or "").startswith("_flip:")}):
                if (sheet, row, flipbook_key(g)) not in done_marks:
                    P["asks"].append(f"{row}: ask flipbook — redraw the flight flip-book {g[6:]} with the flyer "
                                     f"pipeline against the row's accepted body (flyer_stable_body_study.md §3.1); "
                                     f"no artpipe job is filed (`--mark-done {row} --ask flipbook` once done)")
            want = [w for w in want if not str(w.get("slot") or "").startswith("_flip:")]
            for w in want:
                if w["kind"] == "slot" and note and (sheet, row, note) in done_marks:
                    # his note on this row was carried out by hand (--mark-done) and it covers the row's slot redraws
                    # too (RSW_Kaadu 2026-10-22: "Just use female also for male at this point" — the male and
                    # male-swimming slots were filled with the female art, so no redraw job may be filed for them)
                    P["done"].append(f"{row}: slot {w['slot'] and w['slot'].rsplit('/', 1)[-1]} — carried out by hand "
                                     f"with the note (--mark-done)")
                    continue
                aid = L.det_id("ask", sheet, row, json.dumps(w, sort_keys=True))[:8]
                have = [j for j in jobs if str(j.get("id", "")).startswith(f"enact_{aid}_")]
                if have:
                    P["queued_already"].append(f"{row}: {w['kind']} {w['slot'] and w['slot'].rsplit('/', 1)[-1]} — "
                                               f"{len(have)} job(s) {'/'.join(sorted({j['_state'] for j in have}))}")
                    continue
                if src_row2 and not settled2[0]:
                    P["blocked"].append(f"{row}: {w['kind']} not filed — waiting for {src_row2} to be settled ({settled2[2]})")
                    continue
                P["queue"].append({"row": row, "names": names, "note": w["how"] or note, "srow": srow, "v": v,
                                   "slot": w["slot"], "ask": w, "ask_id": aid,
                                   **({"ref_shas": [settled2[1]] if settled2[1] else [], "source": src_row2}
                                      if src_row2 else {})})
            # def-side asks: one TODO each until --mark-done <row> --ask <kind> records it done
            for kind in ("rename", "describe", "size", "move"):
                if kind not in asks:
                    continue
                key = f"ask:{kind}:{json.dumps(asks[kind], sort_keys=True)}"
                if (sheet, row, key) in done_marks:
                    continue
                P["asks"].append(f"{row}: ask {kind} — {json.dumps(asks[kind], ensure_ascii=False)[:120]} "
                                 f"(`--mark-done {row} --ask {kind}` once done)")
            # the canon row's non-canon alternative, picked on the sheet (BIOME_FLORAFAUNA_ART_REVIEW_1): building the
            # RM_ stand-in (def + art) is def-side work, one TODO until --mark-done <row> --ask noncanon
            if v.get("noncanon") == "noncanon" and (sheet, row, "ask:noncanon:") not in done_marks:
                nco = (snap.get("noncanonOptions") or {}).get(row) or {}
                what = nco.get("name") or ", ".join(nco.get("defs") or []) or "(no alternative on record)"
                P["asks"].append(f"{row}: use the non-canon alternative {what} instead of the canon creature "
                                 f"(`--mark-done {row} --ask noncanon` once done)")
        # ── 6c every --mark-done --evidence "OWNER: <question>" on this row is a CONFLICT, whatever else the row has
        # (jobs, a followed note, a pick): bug 2026-10-10, 11 of 14 Rot rename questions on rows with art jobs were
        # recorded in the ledger and never shown to him
        if decided and not is_cut:
            for q in owner_questions(idx, sheet, row, note, past):
                line = f"{row}: {q}"
                if line not in P["conflicts"]:
                    P["conflicts"].append(line)
        # ── 6b a note already moved to notes_followed by an ART JOB alone, whose rename/description half nobody did
        if decided and not is_cut:
            for nt in pending_def_halves(v, sheet, row, done_marks):
                P["todo"].append(f"{row}: def half of a followed note not enacted (followed by art job only) — "
                                 f"{nt[:110]!r} (`--mark-done {row}` once the def edit is done)")
        # ── 4 purge
        for sha in v.get("purge") or []:
            # ✕ = DELETE FOREVER + BAN (owner card 2026-10-26 19:54, replacing "X archives"): his ✕ removes the picture
            # from the game and the store and bans its bytes and near-duplicates (artledger.x_delete). Done once per
            # picture; a ban his words lifted (art.py unban) is never re-imposed by a ✕ older than those words
            x_raw = v.get("decidedAt") or v.get("at")
            x_at = I.ts(x_raw)
            lifted = [u for u in idx.lifted.values() if u.get("sha") == sha
                      and (not x_at or (I.ts(u.get("ts")) is not None and I.ts(u.get("ts")) >= x_at))]
            if lifted:
                P["x_done_already"] += 1
                continue
            live = idx.live_anywhere(sha)
            # An append can record some slot removals before failing, leaving other slots live in the index.
            bid = L.det_id("ban", sha, x_raw) if x_raw and sha in idx.bans else None
            pending = L.x_delete_pending_slots(idx, sha, bid) if bid else []
            if bid and not live and not pending and not L.store_has(sha):
                P["x_done_already"] += 1
                continue
            if live and not pending and (sha, x_at) in x_done:
                P["x_done_already"] += 1     # this ✕ archived it (19:06 rule) and his words restored it since
                continue
            if idx.is_purged(sha) and not pending:
                if x_at:     # purged before bans existed: the ✕ still bans it, or its redraws come back (route c)
                    # nothing is left to delete (no game file, no store bytes): ban-only, and reported as such, never as
                    # "deleted for ever" (the 10-05 Weeping Stones sheet read "✕ delete 45" for 45 pictures his
                    # 2026-10-10 purge had already removed; ENACT_OLDSHEET_FIX_FORTY_FIVE_NEAR_MISSES)
                    P["x_delete"].append({"row": row, "sha": sha, "slots": [], "ban_only": True,
                                          "mark": {"sheet": sheet, "row": row, "at": x_raw,
                                                   "via": I.rel_via(decisions), "kind": "x"}})
                else:
                    P["purged_already"] += 1
                continue
            kept_all = idx.protected(sha)
            # a keep minted by THIS row of THIS file (pick or default variant) does not protect a picture the same row
            # ✕'d: ingest used to record both (fixed there; this releases the keeps it already wrote)
            # nor does an OLDER keep by an alias of this row (renamed, or RSW_X ported as RM_X): his newer ✕ on the
            # renamed row releases it, as his newer pick replaces it; both times must be known, a purge is not undone
            # by the next enact (ENACT_ALIAS_KEEP_FIX_BLOCKS_NEWER_PICK)
            # the same age rule holds for an older keep by THIS row from ANOTHER decisions file (as keep_blocks_pick's
            # pick side does); his ✕ is dated by his click (decidedAt), not the row's last touch
            # (ENACT_PURGE_FIX_ALIAS_ASYMMETRY, ENACT_KEEP_AGE_FIX_DECIDED_AT)

            def _older_own(k):
                krow = (k.get("target") or {}).get("row")
                k_at = I.ts(k.get("at") or k.get("ts"))
                return (krow == row or krow in aliases) and bool(x_at and k_at and k_at < x_at)
            kept = [k for k in kept_all if not ((k.get("target") or {}).get("row") == row
                                                and k.get("via") == I.rel_via(decisions))
                    and not _older_own(k)]
            # a ✕ on a picture that ships inside a Graphic_Random folder of ours is a ✕ on a picture IN THE GAME: it takes
            # the archive branch below like any other (never a purge; ENACT_X_FIX_PURGE_OF_KEPT_ART). A pick/variant of this
            # row (protect_here) still protects it.
            # a picture kept only by an OLDER keep of this row/alias was kept by him all the same: archive, never purge
            older_kept = [k for k in kept_all if _older_own(k)]
            if (live or kept or older_kept or pending) and sha not in protect_here and x_at:
                # NEWEST MARK WINS (owner card 2026-10-26 19:06): his ✕ on a picture he once kept or that is in the game
                # deletes it for ever + bans it (19:54) unless a keep of his is NEWER than the ✕
                own = {k["id"] for k in kept_all if (k.get("target") or {}).get("row") == row and k.get("via") == I.rel_via(decisions)}
                newer = L.newer_keeps(idx, sha, v.get("decidedAt") or v.get("at"), ignore=own)
                holes = archive_hole(idx, src, sha, P["install"], pending) if live or pending else []
                if newer:
                    P["conflicts"].append(f"{row}: ✕ {sha[:12]} not deleted - a keep of his is newer "
                                          f"({newer[0]['id']}); the newest mark wins")
                elif holes:
                    P["x_pending"].append(f"{row}: ✕ {sha[:12]} pending - deleting it would leave "
                                          f"{holes[0]} with no texture; "
                                          f"it is deleted + banned once a replacement pick is in the game")
                else:
                    P["x_delete"].append({"row": row, "sha": sha,
                                         "slots": live + [f"{m}/Textures/{r}" for m, r in pending],
                                         "mark": {"sheet": sheet, "row": row, "at": v.get("decidedAt") or v.get("at"),
                                                  "via": I.rel_via(decisions), "kind": "x"}})
                continue
            if live or kept or older_kept or sha in protect_here:
                why = (f"live at {live[0]}" if live else
                       f"owner-kept ({Path(kept[0].get('via') or '').name or kept[0]['id']})" if kept else
                       "it is this row's own pick/variant")
                P["conflicts"].append(f"{row}: ✕ {sha[:12]} not purged — {why}")
                continue
            # neither live nor kept: the same marked act, delete for ever + ban (his own just-minted keep released)
            if x_at:
                P["x_delete"].append({"row": row, "sha": sha, "slots": [],
                                     "mark": {"sheet": sheet, "row": row, "at": v.get("decidedAt") or v.get("at"),
                                              "via": I.rel_via(decisions), "kind": "x"}})
            else:
                P["conflicts"].append(f"{row}: ✕ {sha[:12]} not deleted - the row carries no click time")
    # two picks bound for ONE file with different pictures (rows whose defs once shared a texPath — the bridge
    # anchors' Heavy/Steel/Timber of a look): installing both keeps only whichever runs last, so his other picks
    # vanish without a word. None of them is installed; each is listed (bug 2026-10-24, bridge_art_redraw)
    by_file: dict = {}
    for i in P["install"]:
        by_file.setdefault((i["mod"], i["rel"]), []).append(i)
    clash = {k for k, ins in by_file.items() if len({i["sha"] for i in ins}) > 1}
    for k in sorted(clash):
        ins = by_file[k]
        P["conflicts"].append(f"{', '.join(sorted({i['row'] for i in ins}))}: picks "
                              f"{', '.join(sorted({i['row'] + ' ' + i['letter'] for i in ins}))} all go to ONE file "
                              f"{k[1]} with different pictures — none installed; give each its own texture or pick one")
    P["install"] = [i for i in P["install"] if (i["mod"], i["rel"]) not in clash]
    held_back |= {(i["row"], i["letter"]) for k in clash for i in by_file[k]}
    planned = {(i["row"], i["letter"]) for i in P["install"]}
    for (row, letter), why in sorted(partial_skip.items()):
        if (row, letter) in planned and (row, letter) not in held_back:
            P["conflicts"].append(f"{row}: pick {letter} {why} — its other facings cannot install alone (a mixed "
                                  f"set); install that facing at the set's own path by hand, or re-pick")
            held_back.add((row, letter))
    # a pick with ONE facing refused (owner-kept, or a shared file) installs NO facing: its other facings would draw
    # beside the old pictures of the refused one, a creature mixed from two sets (bug 2026-10-24, leaningscrub_2
    # RM_TunnelSnake B north only, RM_Vurra B north+south); nor does anything it was to replace leave the game
    for row, letter in sorted(held_back):
        part = [i for i in P["install"] if i["row"] == row and i["letter"] == letter]
        if part:
            P["conflicts"].append(f"{row}: pick {letter} not installed at all — a facing of it was refused (above), so "
                                  f"its other {len(part)} file(s) would mix two sets; nothing of it changes")
    P["install"] = [i for i in P["install"] if (i["row"], i["letter"]) not in held_back]
    P["retire"] = [rt for rt in P["retire"] if (rt["row"], rt.get("replaced_by")) not in held_back]
    for c in P["cuts"]:
        c["plan"] = plan_cut(src, biome, c["names"])
    return P


# ───────────────────────────────────────────── freshness for the sheet ──

RULINGS_DIR = L.REPO_ROOT / "infrastructure" / "state" / "art_rulings"


def ruled_decisions_for(sheet_id: str) -> Path | None:
    """The newest ingested ruling file (art_rulings/*.decisions.json) whose sheetId is SHEET_ID."""
    best = None
    for f in sorted(RULINGS_DIR.glob("*.decisions.json")):
        try:
            if json.loads(f.read_text()).get("sheetId") == sheet_id:
                best = f
        except (OSError, ValueError):
            continue
    return best


def ruling_status(decisions: Path, idx: L.Index | None = None, jobs: list[dict] | None = None) -> dict:
    """Per ruled row: is his ruling reflected? From the same plan `enact` would carry out, so the sheet can never
    say "done" for something enact still owes. state is one of
      reflected   the pick is live / the cut is done / the note is marked done / nothing was asked
      redrawn     renders filed for THIS ruling (after his click, or carrying his note) finished, awaiting his pick
      awaiting    its jobs are pending or running
      refiled     its jobs failed and are back in the queue
      conflict    needs him (listed on enact's CONFLICTS)
      not_acted   NOT YET ACTED ON — enact still owes it
    """
    decisions = Path(decisions)
    doc = json.loads(decisions.read_text())
    P = build_plan(decisions, (), idx or L.Index(), jobs)
    def mine(lst, row):
        # a line is "<row>: ..." or, for a shared-file clash, "<rowA>, <rowB>: ..." naming every row it holds back
        return [x for x in lst if (x.get("row") == row if isinstance(x, dict)
                                   else row in str(x).split(":", 1)[0].split(", "))]
    rows = {}
    for row, v in (doc.get("decisions") or {}).items():
        if not isinstance(v, dict) or not v.get("at"):
            continue
        when = (v.get("decidedAt") or v.get("at") or "")[:16].replace("T", " ")
        st, detail = "reflected", "nothing further was asked"
        conf, todo = mine(P["conflicts"], row), mine(P["todo"], row)
        asks = mine(P.get("asks") or [], row)
        q, rf, aw = mine(P["queue"], row), mine(P["refile"], row), mine(P["awaiting_pick"], row)
        qa, dn = mine(P["queued_already"], row), mine(P["done"], row)
        inst = mine(P["install"], row) + mine(P["retire"], row)
        pur = mine(P["purge"], row) + mine(P.get("x_delete") or [], row)
        bl, wdr = mine(P["blocked"], row) + mine(P.get("x_pending") or [], row), mine(P["withdraw"], row)
        cut = [c for c in P["cuts"] if c["row"] == row]
        noslot = [t for t in todo if "has no slot in any of our mods" in t]
        todo = [t for t in todo if t not in noslot]
        conf = conf + [t.replace(" (donor art? needs an override texture or a def texPath)",
                                 " — your pick is donor art no mod of ours ships; showing it means re-pointing that def")
                       for t in noslot]
        if todo or asks or q or inst or pur or wdr or any(c["plan"]["sites"] or c["plan"]["deleted"] for c in cut):
            st = "not_acted"
            detail = "; ".join([t.split(": ", 1)[1].split(" (art or def edit?")[0] for t in todo]
                               + [a.split(": ", 1)[1].split(" (`--mark-done")[0] for a in asks]
                               + (["redraw not yet filed"] if q else []) + (["pick not yet installed"] if inst else [])
                               + (["✕ not yet deleted"] if pur else []) + (["cut not yet done"] if any(c["plan"]["sites"] or c["plan"]["deleted"] for c in cut) else [])
                               + (["early renders not yet withdrawn"] if wdr else []))
        elif conf:
            st, detail = "conflict", "; ".join(c.split(": ", 1)[1] for c in conf)
        elif bl:
            st, detail = "awaiting", "; ".join(x.split(": ", 1)[1] for x in bl)
        elif rf:
            st, detail = "refiled", "failed, re-filed: " + ", ".join(x["job"]["id"] for x in rf[:4])
        elif any("pending" in x or "active" in x for x in qa):
            st, detail = "awaiting", "awaiting render: " + "; ".join(x.split(": ", 1)[1] for x in qa)
        elif aw:
            st, detail = "redrawn", "redrawn after your ruling: " + "; ".join(x.split(": ", 1)[1] for x in aw)
        elif dn:
            st, detail = "reflected", "def edit done: " + "; ".join(x.split(": ", 1)[1] for x in dn)
        elif cut:
            st, detail = "reflected", "cut from this biome"
        elif qa:
            st, detail = "reflected", "redraw shipped or rejected: " + "; ".join(x.split(": ", 1)[1] for x in qa)
        elif any(r == row for r, *_ in P["installed_already"]):
            st, detail = "reflected", "your pick is live in game files"
        rows[row] = {"state": st, "detail": detail[:300], "when": when, "decision": (DV.owner_view(v).get("decision") or "").strip(),
                     "note": I.open_note(v)[:200],
                     "followed": I.followed_notes(v)[-3:]}
    n_ok = sum(1 for r in rows.values() if r["state"] in ("reflected", "redrawn"))
    return {"file": str(decisions), "rows": rows, "total": len(rows), "reflected": n_ok}


# ──────────────────────────────────────────────────────────── applying ──

def marked_x(idx: L.Index) -> set:
    """{(sha, click time)} of every picture a ✕ mark already archived (its `archive` live event or keep release)."""
    out = set()
    for e in idx.events:
        m = e.get("mark")
        if not isinstance(m, dict) or m.get("kind") != "x":
            continue
        sha = e.get("prev") if e.get("type") == "live" else (e.get("target") or {}).get("sha")
        if sha:
            out.add((sha, I.ts(m.get("at"))))
    return out


def keep_blocks_pick(k: dict, row: str, mine_at, via: str, aliases=()) -> bool:
    """Does owner keep K on the live picture stop his pick on ROW (made at MINE_AT, in decisions file VIA) installing?
      * a keep from ANOTHER row: yes;
      * a keep on THIS row, or on one of its ALIASES (row_aliases: the row renamed, RSW_X ported as RM_X, or a
        variant row RSW_X_<letter>), from
        another decisions file: only when it is newer than his pick (bug 2026-10-24, leaningscrub_2 RM_TunnelSnake B /
        RM_Vurra B: keeps by RSW_TunnelSnake / RSW_Vurra from 2026-10-05 refused his newer pick for ever);
      * a row-less keep (`art install --owner-said`, e.g. the 2026-10-16 rescale card): only when it is newer than his
        pick, or either time is unknown. (bug 2026-10-22, picks_dessicated: 13 picks of his made that night were refused
        over 2026-10-16 mechanical rescale installs; and the ledger stamps rulings `ts`, never `at`, so the
        newer-than test never fired at all.)"""
    k_at = I.ts(k.get("at") or k.get("ts"))
    krow = (k.get("target") or {}).get("row")
    newer = bool(mine_at and k_at and k_at > mine_at)
    if krow == row or krow in aliases:
        return k.get("via") != via and newer
    if not krow:
        return not (mine_at and k_at) or newer
    return True


def flipbook_key(slot: str) -> str:
    """The enact_done note recording that a flight flip-book redraw (a `_flip:` slot ask) was carried out by hand."""
    return f"ask:flipbook:{slot}"


def flip_ask_slots(v: dict) -> set[str]:
    """The `_flip:` slots this schema-2 record asks to redraw (a slot set to redraw, or asks.more/facings naming one)."""
    out = {g for g, st in (v.get("slots") or {}).items()
           if g.startswith("_flip:") and isinstance(st, dict) and st.get("state") == "redraw"}
    asks = DV.asks_of(v)
    for m in (asks.get("more") or []) + [asks.get("facings")]:
        if isinstance(m, dict) and str(m.get("slot") or "").startswith("_flip:"):
            out.add(m["slot"])
    return out


def redo_ref_shas(q: dict, idx: L.Index | None = None) -> list[str]:
    """The ONE picture a redraw attaches as anatomy guidance, or none:
      * a catch: its settled creature (q["ref_shas"]);
      * "based on (b)": the column he named;
      * otherwise the row's in-game picture — never when his note rejects the art in front of him ("drop the art",
        "remove the turtle art", "redo completely"), never a flat placeholder shape, and never a picture he ✕'d, purged, rejected or retired (a
        `retire` in ANY lane: the retired body is not the anatomy guide; enact_e8de0861_firewasp_v1).
    (bug 2026-10-10: Ambrosia/Loomu/Vizhik redraws carried the very art he dropped; Vellak's "(b)" carried nothing)"""
    idx = idx or L.cached_index()
    if q.get("source"):
        return [s for s in q.get("ref_shas") or [] if s and L.store_has(s) and not idx.is_purged(s)][:1]
    srow, v, note = q["srow"], q["v"], q.get("note") or ""
    cols, labels = srow.get("columns") or {}, srow.get("labels") or {}
    bad = set(v.get("purge") or [])
    for letters_ in DV.lists(v, "retire").values():
        bad |= {s for lt in letters_ for s in (cols.get(lt) or {}).values() if s}
    base = (q.get("ask") or {}).get("base")
    if base and base in cols:                       # "make N more based on X": X is the reference
        s = first_by_facing(cols[base], bad)
        return [s] if s and L.store_has(s) and not idx.is_purged(s) else []
    m = BASED_ON.search(note)
    if m and m.group(1).upper() in cols:
        s = first_by_facing(cols[m.group(1).upper()], bad)
        return [s] if s and L.store_has(s) and not idx.is_purged(s) else []
    if DROP_ART.search(note):
        return []
    ref_letter = next((l for l, lab in sorted(labels.items()) if str(lab).startswith("IN GAME")), None)
    if not ref_letter:
        return []
    col = cols.get(ref_letter) or {}
    if any(s in bad for s in col.values()):
        return []
    s = first_by_facing(col, bad)
    # a plain redo keeps the picture he sent back as anatomy guidance (the redo verdict itself records it as rejected,
    # so a ledger-rejection filter would strip every reference); only his ✕, a purge or words in the note drop it
    return [s] if s and L.store_has(s) and not idx.is_purged(s) and not is_stand_in(s) else []


def is_stand_in(sha: str) -> bool:
    """A flat placeholder shape: it shows nothing of the subject, so the redraw goes out as "draw it fresh from the note"
    (the maulith was drawn as a beast from a green disc, enact_449ef76f_maulith_v1)."""
    import placeholder_detect
    try:
        return placeholder_detect.is_placeholder(L.store_path(sha))
    except Exception:  # noqa: BLE001 - a picture that Pillow cannot read: kept, as before
        return False


def next_version(base: str) -> int:
    """1, or past every <base>_v<n> already withdrawn or rendered: a re-filed redraw never reuses a withdrawn job's id
    (its render dir in _artsrc/ would be overwritten and the two would be indistinguishable)."""
    aux, n = artpipe_aux(), 1
    while any(d.is_dir() and any(d.glob(f"{base}_v{n}*")) for d in (aux["withdrawn"], aux["artsrc"])):
        n += 1
    return n


def job_rows(P: dict) -> list[dict]:
    rows = []
    idx = L.cached_index()
    dec = str(Path(P["decisions"]).resolve())

    def ruling(row):        # provenance on the job: the sheet and decisions file he ruled the redraw on
        return {"owner_ruling": {"by": "art.py enact", "decisions": dec, "sheet": P["sheet"], "row": row}}
    for q in P["queue"]:
        srow, v, row = q["srow"], q["v"], q["row"]
        refs = [str(L.store_path(s)) for s in redo_ref_shas(q, idx)]
        lane = q.get("slot")
        lane_cols = [c for l, c in (srow.get("columns") or {}).items()
                     if not lane or (srow.get("graphic_of") or {}).get(l) == lane]
        facings = sorted({f for c in lane_cols for f in c if f in ("east", "north", "south")},
                         key=["east", "south", "north"].index)
        if single_graphic(L.src_root(), set(q.get("names") or {row})):
            facings = []        # Graphic_Single: one picture, whatever facings the sheet's donor lane had
        if (q.get("ask") or {}).get("faces"):
            facings = [f for f in ("east", "south", "north") if f in q["ask"]["faces"]] or facings
        note = q["note"]
        label = (srow.get("subject_key") or row).replace("_", " ")
        src_ref = q.get("source") and refs
        guide = (f"the attached image is the settled {q['source']} this is drawn from — match its anatomy, markings and "
                 f"colours exactly" if src_ref else
                 "the attached image is the picture he sent back, a guide only, not a sprite to copy"
                 if refs else "no reference is attached: draw it fresh from the note")
        if q.get("ask_id"):
            a = q["ask"]
            what = {"slot": "its {} picture".format(lane.rsplit("/", 1)[-1] if lane else "body"),
                    "more": f"a NEW additional version of its {lane.rsplit('/', 1)[-1] if lane else 'body'} picture",
                    "facings": "the missing facing(s) of its picture"}[a["kind"]]
            for n in range(a.get("n") or 1):
                base = f"enact_{q['ask_id']}_{L.subject_key(row)}" + (f"_{n + 1}" if (a.get("n") or 1) > 1 else "")
                rows.append({"id": f"{base}_v{next_version(base)}", "rimflow_item_id": "BIOME_FLORAFAUNA_ART_REVIEW_1",
                             "target_def": row, "slot": lane, "ask": a["kind"],
                             "prompt": (f"Owner's request, verbatim, overrides everything below: \"{note}\" " if note else "")
                             + f"RimWorld sprite of the {label}, painterly vanilla-RimWorld house style; draw {what} — {guide}.",
                             "canvas_w": 256, "canvas_h": 256, "facings": facings, "priority": 0,
                             "owner_note": note, "canon_reference": refs, "biome_neutral": True} | ruling(row))
            continue
        base = f"enact_{L.det_id(P['sheet'], row, note, v.get('at'), *(q.get('ref_shas') or []))[:8]}_{L.subject_key(row)}"
        rows.append({"id": f"{base}_v{next_version(base)}",
                     "rimflow_item_id": "BIOME_FLORAFAUNA_ART_REVIEW_1", "target_def": row,
                     "prompt": (f"Owner's note, verbatim, overrides everything below: \"{note}\" " if note else "")
                     + f"RimWorld sprite of the {label}, painterly vanilla-RimWorld house style; redraw it — {guide}.",
                     "canvas_w": 256, "canvas_h": 256, "facings": facings, "priority": 0,
                     "owner_note": note, "canon_reference": refs, "biome_neutral": True} | ruling(row))
    return rows


def deploy(mods: set[str], dry_run: bool) -> list[str]:
    """Deploy only these mod folders (src/<Tier>/<Mod>). -> report lines."""
    if not mods:
        return []
    import importlib
    sys.path.insert(0, str(HERE.parent))
    dcm = importlib.import_module("deploy_custom_mods")
    folded = dcm.folded()
    names = sorted({Path(m).name for m in mods})
    plain = [n for n in names if n not in folded]
    composed = sorted({n for n in names if n in folded})
    out = []
    game = game_running()
    script = str(HERE.parent / "deploy_custom_mods.py")
    calls = ([["--mod", n] for n in plain] and [sum((["--mod", n] for n in plain), [])]) + \
            ([["--compose", "biomes"]] if composed else [])
    for args in calls:
        label = " ".join(args)
        if dry_run:
            out.append(f"would deploy: {label}" + (f" (folded: {', '.join(composed)})" if "--compose" in args else ""))
            continue
        plan = subprocess.run([sys.executable, script] + args, capture_output=True, text=True, cwd=str(L.REPO_ROOT))
        if game and ".dll" in plan.stdout.lower():
            out.append(f"SKIPPED deploy {label}: its plan writes a DLL and RimWorldWin64 is running")
            continue
        r = subprocess.run([sys.executable, script, "--apply"] + args, capture_output=True, text=True,
                           cwd=str(L.REPO_ROOT))
        tail = (r.stdout.strip().splitlines() or [""])[-1]
        out.append(f"deployed {label}: rc={r.returncode} {tail[:120]}")
    return out


def game_running() -> bool:
    """ANY game on this machine, on purpose: this guards a DLL write, and every game loads the one Mods folder. ANY
    game is either exe (game_instance.GAME_EXES): RimWorld 1.7 runs as RimWorld.exe, and a list of RimWorldWin64.exe
    alone read no game under a running 1.7 game (selftest_deploy_guard_sees_one_seven.py)."""
    try:
        import game_instance
        return bool(game_instance.games())
    except Exception:  # noqa: BLE001 - Blind, or no game_instance: cannot tell
        return True      # cannot tell: treat as running (never write a DLL blind)


def enact(decisions: Path, *, apply: bool = False, holds=(), mark_done=(), no_deploy: bool = False,
          redo_jobs_out: Path | None = None, done_evidence: str = "", ask: str | None = None) -> dict:
    decisions = Path(decisions)
    doc = json.loads(decisions.read_text())
    bad_schema = DV.refuse_unknown(doc)
    if bad_schema:
        return {"ok": False, "error": bad_schema}
    held_rows = [r for r in (doc.get("decisions") or {}) if is_held(r, holds)]
    # 1 ingest (dry-run counts what would be added)
    ing = I.ingest(decisions, dry_run=not apply, defer_redo_jobs=True, purge=False, skip_rows=held_rows)
    if not ing.get("ok"):
        return {"ok": False, "error": ing.get("error"), "ingest": ing}
    idx = L.Index()
    P = build_plan(decisions, holds, idx, stale=ing.get("stale_rows"))
    R = {"ok": True, "apply": apply, "ingest_new": ing.get("rulings", 0) + ing.get("rejected", 0),
         "installed": 0, "rebound": 0, "alts_added": 0, "retired": 0, "withdrawn": 0, "queued_jobs": 0, "refiled": 0, "purged": 0, "x_deleted": 0, "x_banned": 0, "cut_rows": 0, "defs_deleted": 0, "textures_retired": 0,
         "deploy": [], "notes_cleared": [], "conflicts": list(P["conflicts"]), "todo": list(P["todo"]), "plan": P}
    touched_mods: set[str] = set()
    sheet = P["sheet"]
    # 6 mark-done
    # --mark-done is a RECORD that a note was enacted by hand, so it is written even on a dry run
    for row in mark_done:
        v = (doc.get("decisions") or {}).get(row) or {}
        if ask == "flipbook":
            fl = sorted(flip_ask_slots(v))
            if not fl:
                R["conflicts"].append(f"--mark-done {row} --ask flipbook: that row asks no flight flip-book redraw — "
                                      f"nothing recorded")
                continue
            w = L.Writer({e["id"] for e in idx.events})
            for g in fl:
                w.add({"type": "enact_done", "id": L.det_id("enact_done", sheet, row, flipbook_key(g)), "sheet": sheet,
                       "row": row, "note": flipbook_key(g), "by": "agent", "evidence": done_evidence or "",
                       "via": I.rel_via(decisions)})
            w.flush()
            P["asks"] = [x for x in P["asks"] if not x.startswith(f"{row}: ask flipbook ")]
            P["done"].append(f"{row}: ask flipbook marked done")
            continue
        if ask:
            a = DV.asks_of(v).get(ask) if ask != "noncanon" else ("" if v.get("noncanon") == "noncanon" else None)
            if a is None:
                R["conflicts"].append(f"--mark-done {row} --ask {ask}: that row carries no such ask — nothing recorded")
                continue
            key = f"ask:{ask}:{json.dumps(a, sort_keys=True)}" if ask != "noncanon" else "ask:noncanon:"
            w = L.Writer({e["id"] for e in idx.events})
            w.add({"type": "enact_done", "id": L.det_id("enact_done", sheet, row, key), "sheet": sheet, "row": row,
                   "note": key, "by": "agent", "evidence": done_evidence or "", "via": I.rel_via(decisions)})
            w.flush()
            P["asks"] = [x for x in P["asks"] if not x.startswith(
                f"{row}: use the non-canon alternative " if ask == "noncanon" else f"{row}: ask {ask} ")]
            P["done"].append(f"{row}: ask {ask} marked done")
            continue
        note = I.open_note(v)
        halves = pending_def_halves(v, sheet, row, {(e.get("sheet"), e.get("row"), e.get("note")) for e in idx.events
                                                    if e.get("type") == "enact_done"}) if not note else []
        if halves:
            # the rename/description half of a note an art job already took off the open list
            w = L.Writer({e["id"] for e in idx.events})
            for nt in halves:
                w.add({"type": "enact_done", "id": L.det_id("enact_done", sheet, row, nt), "sheet": sheet, "row": row,
                       "note": nt, "by": "agent", "evidence": done_evidence or "", "via": I.rel_via(decisions)})
            w.flush()
            R["todo"] = [t for t in R["todo"] if not t.startswith(f"{row}: def half of")]
            if (done_evidence or "").startswith("OWNER:") and f"{row}: {done_evidence[6:].strip()}" not in R["conflicts"]:
                R["conflicts"].append(f"{row}: {done_evidence[6:].strip()}")
            P["done"].append(f"{row}: def half of {len(halves)} followed note(s) marked now")
            continue
        if not note:
            had = [t for t in R["todo"] if t.startswith(f"{row}: pick ") and "has no slot in any of our mods" in t]
            if not had:
                R["conflicts"].append(f"--mark-done {row}: that row carries no note — nothing recorded")
                continue
            # a donor-pick TODO (no note): record it under note "" so the plan stops raising it
            w = L.Writer({e["id"] for e in idx.events})
            w.add({"type": "enact_done", "id": L.det_id("enact_done", sheet, row, ""), "sheet": sheet, "row": row,
                   "note": "", "by": "agent", "evidence": done_evidence or "", "via": I.rel_via(decisions)})
            w.flush()
            R["todo"] = [t for t in R["todo"] if t not in had]
            P["done"].append(f"{row}: donor pick marked done")
            continue
        ev = {"type": "enact_done", "id": L.det_id("enact_done", sheet, row, note), "sheet": sheet, "row": row,
              "note": note, "by": "agent", "evidence": done_evidence or "", "via": I.rel_via(decisions)}
        w = L.Writer({e["id"] for e in idx.events})
        new = w.add(ev)
        w.flush()
        R["todo"] = [t for t in R["todo"] if not t.startswith(f"{row}: note not enacted")
                     and not t.startswith(f"{row}: def half of the note")
                     and not (t.startswith(f"{row}: pick ") and "has no slot in any of our mods" in t)]
        if new:
            P["done"].append(f"{row}: {note[:70]} (marked now)")
        if not (done_evidence or "").startswith("OWNER:"):
            P["followed"][row] = {"note": v.get("note"), "by": ["mark-done"]}
        elif f"{row}: {done_evidence[6:].strip()}" not in R["conflicts"]:
            R["conflicts"].append(f"{row}: {done_evidence[6:].strip()}")
    if not apply:
        R["installed"] = len(P["install"])
        R["rebound"] = len({(i["row"], i["rebind"]["old"]) for i in P["install"] if i.get("rebind")})
        R["alts_added"] = len({(i["row"], i["alt"][1]) for i in P["install"] if i.get("alt")})
        R["retired"] = len(P["retire"])
        R["withdrawn"] = len(P["withdraw"])
        R["queued_jobs"] = len(P["queue"])
        R["refiled"] = len(P["refile"])
        R["purged"] = len(P["purge"])
        R["cut_rows"] = sum(1 for c in P["cuts"] if c["plan"]["sites"] or c["plan"]["deleted"])
        R["defs_deleted"] = sum(len(c["plan"]["deleted"]) for c in P["cuts"])
        R["textures_retired"] = sum(len(c["plan"]["tex_retire"]) for c in P["cuts"])
        for i in P["install"]:
            touched_mods.add(i["mod"])
        for c in P["cuts"]:
            for st in c["plan"]["sites"]:
                touched_mods.add(mod_of(st["file"]))
    else:
        # 2 install (picks, then ticked variants), then the def edits that make the game draw them
        src = L.src_root()
        rebinds, alts, ok_rows, ok_picks = {}, {}, set(), set()
        # a pick lands WHOLE or not at all: every install of a (row, letter) group is pre-checked (dry run) and a group
        # with one refused facing is skipped, so a creature is never drawn from two sets (ENACT_APPLY_REFUSED_HARDEN_PARTIAL_PICK)
        groups: dict = {}
        for i in P["install"]:
            groups.setdefault((i["row"], i["letter"]), []).append(i)
        for (grow, glet), members in groups.items():
            bad = None
            for i in members:
                rid = i["ruling"] or (keep_ruling(L.cached_index(), i["row"], i["letter"], i["sha"]) or {}).get("id")
                if not rid:
                    bad = f"{i['row']}: no keep ruling names {i['sha'][:12]} for pick {i['letter']} — not installed"
                    break
                try:
                    L.install(i["mod"], i["rel"], i["sha"], ruling_id=rid, dry_run=True)
                except L.Refused as e:
                    bad = f"{i['row']}: install {i['rel']} refused — {e}; pick {glet} not installed (no half sets)"
                    break
            if bad:
                R["conflicts"].append(bad)
                continue
            landed = []
            for i in members:
                rid = i["ruling"] or (keep_ruling(L.cached_index(), i["row"], i["letter"], i["sha"]) or {}).get("id")
                try:
                    r = L.install(i["mod"], i["rel"], i["sha"], ruling_id=rid)
                except L.Refused as e:
                    R["conflicts"].append(f"{i['row']}: install {i['rel']} refused — {e}")
                    break
                if r["status"] in ("installed", "already-live"):
                    R["installed"] += r["status"] == "installed"
                    touched_mods.add(i["mod"])
                    landed.append(i)
            if len(landed) == len(members):
                ok_rows.add(grow)
                ok_picks.add((grow, glet))
                for i in landed:
                    if i.get("rebind"):
                        rebinds[(i["row"], i["rebind"]["old"], i["rebind"]["new"])] = i
                    if i.get("alt"):
                        alts[(i["row"], i["alt"][0], i["alt"][1])] = i
        for (row, old, new), i in sorted(rebinds.items()):
            for f in rebind_defs(src, i["names"], old, new):
                R["rebound"] += 1
                touched_mods.add(mod_of(f))
        for (row, base, res), i in sorted(alts.items()):
            for f in add_alternate_graphic(src, i["names"], base, res):
                R["alts_added"] += 1
                touched_mods.add(mod_of(f))
        # 2c a folder this run filled sheds the pictures he did not keep (archived in the store, never deleted)
        _TEXPATHS.clear()       # the rebinds above may have moved a def off a texPath: re-read src/ before retiring
        for rt in P["retire"]:
            if rt.get("replaced_by"):
                # retire + replace in one pass: only once the pick is in game, and never a file a def still draws
                # (that pick's own install, not merely some install on the row: a ticked variant is not the pick)
                if (rt["row"], rt["replaced_by"]) not in ok_picks and not rt.get("pick_live"):
                    R["conflicts"].append(f"{rt['row']}: {rt['retired']} not retired — its replacement "
                                          f"{rt['replaced_by']} was not installed")
                    continue
                tp = texpath_of(rt["rel"])
                if tp in src_texpaths(src) or tp.rsplit("/", 1)[0] in src_texpaths(src):
                    R["conflicts"].append(f"{rt['row']}: {rt['retired']} at {rt['rel']} not retired — a def still draws "
                                          f"{tp}, and {rt['replaced_by']} does not cover that file")
                    continue
            elif rt.get("gate") and not any((rt["row"], lt) in ok_picks for lt in rt["gate"]):
                continue        # the folder's own pick did not land: nothing sheds (a ticked variant is not the pick)
            elif rt["row"] not in ok_rows and not rt.get("xed"):    # a ✕'d random-folder picture leaves on its own
                continue
            try:
                L.retire(L.src_root().parent / rt["mod"] / "Textures" / rt["rel"], reason=WRITER_TAG)
                R["retired"] += 1
                touched_mods.add(rt["mod"])
            except L.Refused as e:
                R["conflicts"].append(f"{rt['row']}: {rt['rel']} not retired — {e}")
        # 3a jobs drawn too early are withdrawn (never rendered, re-filed or offered for a pick)
        for w in P["withdraw"]:
            try:
                withdraw(w["job"], w["why"])
                R["withdrawn"] += 1
            except OSError as e:
                R["conflicts"].append(f"{w['row']}: withdraw of {w['job']['id']} failed — {e}")
        # 3 queue
        rows = job_rows(P)
        if rows:
            jp = redo_jobs_out or (L.REPO_ROOT / "Transient" / f"enact_{sheet}_{time.strftime('%Y%m%d_%H%M%S')}_jobs.json")
            jp.parent.mkdir(parents=True, exist_ok=True)
            jp.write_text(json.dumps(rows, indent=1))
            fq = [sys.executable, str(HERE.parent / "artpipe" / "fill_queue.py"), "--input", str(jp)]
            d = artpipe_dirs()
            fq += ["--pending-dir", str(d["pending"]), "--active-dir", str(d["active"]),
                   "--done-dir", str(d["done"]), "--failed-dir", str(d["failed"])]
            r = subprocess.run(fq, capture_output=True, text=True, cwd=str(L.REPO_ROOT))
            if r.returncode == 0:
                R["queued_jobs"] = len(rows)
                for q in P["queue"]:
                    if q.get("ask_id"):
                        continue        # a slot redraw / asked-for render follows its ASK, never the row's note
                    if q["note"] and not (DEF_ASK.search(q["note"]) and q["row"] not in P["followed"]
                                          and any(x.startswith(f"{q['row']}: def half of the note") for x in R["todo"])):
                        P["followed"][q["row"]] = {"note": q["v"].get("note"),
                                                   "by": [r["id"] for r in rows if r["target_def"] == q["row"]]}
            else:
                R["conflicts"].append(f"fill_queue refused {jp.name}: {(r.stderr or r.stdout).strip()[-300:]}")
        # 3b re-file failed jobs
        for rf in P["refile"]:
            try:
                refile(rf["job"])
                R["refiled"] += 1
            except OSError as e:
                R["conflicts"].append(f"{rf['row']}: re-file of {rf['job']['id']} failed — {e}")
        # 4a ✕ = delete for ever + ban (owner card 2026-10-26 19:54; newest mark wins; never a hole in the game)
        for ar in P.get("x_delete", []):
            idx_now = L.Index()
            slots = [(m, r) for (m, r), e in idx_now.live.items() if e.get("sha") == ar["sha"]]
            bid = L.det_id("ban", ar["sha"], ar["mark"]["at"])
            pending = L.x_delete_pending_slots(idx_now, ar["sha"], bid) if ar["sha"] in idx_now.bans else []
            hole = archive_hole(idx_now, src, ar["sha"], pending=pending) if slots or pending else []
            if hole:        # the replacement did not land (installs ran first): hold, never a hole in the game
                R["conflicts"].append(f"{ar['row']}: ✕ {ar['sha'][:12]} pending - deleting it would leave {hole[0]} "
                                      f"with no texture; it is deleted + banned once a replacement is in the game")
                continue
            try:
                res = L.x_delete(ar["sha"], ar["mark"], subject=ar["row"])
                touched_mods.update(m for m, _r in slots)
                touched_mods.update(mod_of(f) for f in res["files_removed"])
                R["x_banned" if ar.get("ban_only") and not slots else "x_deleted"] += 1
            except L.Refused as e:
                R["conflicts"].append(f"{ar['row']}: ✕ {ar['sha'][:12]} not deleted - {e}")
        # 4 no raw purge: every ✕ went through x_delete above (newest mark wins; ENACT_X_FIX_PURGE_OF_KEPT_ART)
        # 5 cut
        for c in P["cuts"]:
            pl = c["plan"]
            if c.get("note"):
                P["followed"][c["row"]] = {"note": c["raw_note"], "by": ["cut"]}
            if not (pl["sites"] or pl["deleted"]):
                continue
            files = apply_cut(pl)
            R["cut_rows"] += 1
            R["defs_deleted"] += len(pl["deleted"])
            for f in files:
                touched_mods.add(mod_of(f))
            for tp in pl["tex_retire"]:
                for (mod, rel), ev in list(L.cached_index().live.items()):
                    # a Graphic_Random texPath is a folder: its files' res is their own stem, never the folder
                    in_tp = L.parse_texfile(rel)["res"] == tp or rel.rsplit("/", 1)[0] == tp
                    if not in_tp or not ev.get("sha"):
                        continue
                    try:
                        L.retire(L.src_root().parent / mod / "Textures" / rel, reason=WRITER_TAG)
                        R["textures_retired"] += 1
                        touched_mods.add(mod)
                    except L.Refused as e:
                        R["conflicts"].append(f"{c['row']}: texture {rel} kept — {e}")
    # 6b a followed note comes OFF the open notes (owner, 2026-10-08)
    if apply and P["followed"]:
        R["notes_cleared"] = clear_followed(decisions, P["followed"])
    # 7 deploy
    if not no_deploy:
        R["deploy"] = deploy(touched_mods, dry_run=not apply)
    R["touched_mods"] = sorted(Path(m).name for m in touched_mods)
    return R


def clear_followed(decisions: Path, followed: dict) -> list[str]:
    """Move each followed note out of its row's `note` into `notes_followed` (his exact words, when, and by what).
    Re-reads the file immediately before writing and only touches a row whose note STILL equals the followed text,
    so a note he typed meanwhile survives; atomic replace, same JSON layout the sheet's sidecar writes. The bytes are
    re-read once more just before the replace: if his sidecar saved in between, the merge is redone on the new
    content (never replaced over it); after 4 lost races it gives up and the note stays open for the next run."""
    import tempfile
    path = Path(decisions)
    when = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    for _attempt in range(4):
        raw = path.read_bytes()
        doc = json.loads(raw.decode("utf-8"))
        cleared = []
        for row, f in sorted(followed.items()):
            v = (doc.get("decisions") or {}).get(row)
            txt = f.get("note") or ""
            if not isinstance(v, dict) or not txt.strip() or (v.get("note") or "").strip() != txt.strip():
                continue
            v.setdefault("notes_followed", []).append({"note": v["note"], "at": v.get("at"), "followed_by": f["by"], "when": when})
            v["note"] = ""
            cleared.append(row)
        if not cleared:
            return []
        payload = (json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".enact-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            if path.read_bytes() != raw:
                continue
            os.replace(tmp, path)
            return cleared
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    return []


def mod_of(f) -> str:
    """'src/<Tier>/<Mod>' (repo-relative) for a file under src/."""
    root = L.src_root()
    p = Path(f).resolve()
    try:
        parts = p.relative_to(root.resolve()).parts
    except ValueError:
        return str(f)
    return f"{root.name}/{parts[0]}/{parts[1]}"


def report(R: dict) -> str:
    if not R.get("ok"):
        return f"REFUSED: {R.get('error')}"
    P = R["plan"]
    mode = "APPLIED" if R["apply"] else "DRY RUN (nothing changed; --apply to do it)"
    L_ = [f"art enact {P['sheet']} ({P['biome']}) — {mode}"]
    L_.append(f"  ingest     {R['ingest_new']} new ruling/rejected event(s)")
    L_.append(f"  install    {R['installed']} file(s); {len(P['installed_already'])} already live; "
              f"{P['in_game_not_ours']} in-game donor picture(s) left as they are")
    for i in P["install"][:60]:
        L_.append(f"     {i['row']}: {'variant ' if i.get('variant') else ''}{i['letter']} -> "
                  f"{i['mod'].rsplit('/', 1)[-1]}/{i['rel']}"
                  + (f"  (def texPath {i['rebind']['old']} -> {i['rebind']['new']})" if i.get("rebind") else "")
                  + (f"  (alternateGraphics {i['alt'][1]})" if i.get("alt") else "")
                  + ("" if i["ruling"] else "  (ruling recorded by this ingest)"))
    if P["retire"]:
        L_.append(f"  retire     {R['retired']} picture(s) a filled folder no longer keeps, or that you retired "
                  f"while using a replacement")
        for rt in P["retire"]:
            L_.append(f"     {rt['row']}: {rt['mod'].rsplit('/', 1)[-1]}/{rt['rel']}"
                      + (f"  (you retired {rt['retired']}, replaced by {rt['replaced_by']})" if rt.get("replaced_by") else ""))
    if P["withdraw"] or P["blocked"]:
        L_.append(f"  withdraw   {R['withdrawn']} job(s) drawn too early; {len(P['blocked'])} row(s) blocked")
        for w in P["withdraw"]:
            L_.append(f"     {w['row']}: {w['job']['id']} ({w['job']['_state']}) — {w['why'][:90]}")
        for b in P["blocked"]:
            L_.append(f"     blocked: {b}")
    L_.append(f"  queue      {R['queued_jobs']} redraw row(s) to file; {len(P['queued_already'])} already queued/rendered")
    for q in P["queue"]:
        L_.append(f"     {q['row']}: {q['note'][:90]!r}")
    for q in P["queued_already"]:
        L_.append(f"     already: {q}")
    if P.get("legacy_unconfirmed"):
        L_.append(f"  old ticks  {len(P['legacy_unconfirmed'])} legacy variant tick(s) waiting on keep/drop in their rows (nothing shipped)")
        L_ += [f"     {x}" for x in P["legacy_unconfirmed"][:40]]
    if P.get("asks"):
        L_.append(f"  asks       {len(P['asks'])} def-side ask(s) open")
        L_ += [f"     {x}" for x in P["asks"]]
    if P.get("ignored_variants"):
        L_.append(f"  variants   {len(P['ignored_variants'])} tick(s) ignored — not in a random pool (pictures kept, nothing shipped)")
        L_ += [f"     {x}" for x in P["ignored_variants"]]
    L_.append(f"  re-file    {R['refiled']} failed job(s) back to pending/")
    for rf in P["refile"]:
        L_.append(f"     {rf['row']}: {rf['job']['id']}")
    L_.append(f"AWAITING OWNER PICK ({len(P['awaiting_pick'])}) — rendered for his note, neither installed nor rejected:")
    L_ += [f"  {a}" for a in P["awaiting_pick"]] or ["  none"]
    L_.append(f"  purge      {R['purged']} picture(s); {P['purged_already']} already purged")
    xd = [x for x in P["x_delete"] if not x.get("ban_only")]
    xb = [x for x in P["x_delete"] if x.get("ban_only")]
    L_.append(f"  ✕ delete   {len(xd)} picture(s) ✕'d: deleted for ever + banned (newest mark wins; art.py unban --owner-said lifts); {P['x_done_already']} already done")
    if xb:
        L_.append(f"  ✕ ban      {len(xb)} picture(s) an earlier purge of his ✕ already deleted: ban only (no game file, "
                  f"no store bytes, no deploy) - {len({x['row'] for x in xb})} row(s)")
    L_.append(f"  X PENDING  {len(P['x_pending'])} ✕ held until a replacement exists (nothing deleted yet):")
    L_ += [f"     {x}" for x in P["x_pending"]]
    L_.append(f"  cut        {R['cut_rows']} row(s), {R['defs_deleted']} def(s) deleted, {R['textures_retired']} texture(s) retired")
    for c in P["cuts"]:
        pl = c["plan"]
        what = [f"{st['kind']} {st['list']} {st['name']} in {Path(st['file']).name}" for st in pl["sites"] if "region" in st]
        L_.append(f"     {c['row']} ({c['note'][:40]!r}): " + ("; ".join(what) or "not on this biome's roster (already cut)"))
        for dn in pl["deleted"]:
            L_.append(f"        delete def {dn}")
        for dn, refs in pl["kept"].items():
            L_.append(f"        keep def {dn}: still named by {', '.join(refs[:3])}{' …' if len(refs) > 3 else ''}")
        for dn in pl["donors"]:
            if any(st.get("name") == dn for st in pl["sites"]):
                L_.append(f"        {dn} is a donor def: only our roster line is removed")
        for tp in pl["tex_retire"]:
            L_.append(f"        retire texture {tp}")
    if P["held"]:
        L_.append(f"  held       {len(P['held'])} row(s): {', '.join(P['held'])}")
    if R.get("notes_cleared"):
        L_.append(f"  notes followed, taken off the open notes ({len(R['notes_cleared'])}): " + ", ".join(R["notes_cleared"]))
    elif P["followed"]:
        L_.append(f"  notes followed ({len(P['followed'])}) — would be taken off the open notes on --apply: " + ", ".join(sorted(P["followed"])))
    if P["done"]:
        L_.append(f"  notes done {len(P['done'])}: " + "; ".join(d.split(':')[0] for d in P["done"]))
    for d in R["deploy"]:
        L_.append(f"  deploy     {d}")
    if P.get("lane_resolved"):
        L_.append(f"  lanes      {len(P['lane_resolved'])} pick(s) routed by the sheet you clicked on (a lane renamed "
                  f"or moved since):")
        L_ += [f"     {x}" for x in P["lane_resolved"]]
    L_.append(f"CONFLICTS ({len(R['conflicts'])}) — need the owner, nothing was done to them:")
    L_ += [f"  {c}" for c in R["conflicts"]] or ["  none"]
    L_.append(f"TODO ({len(R['todo'])}):")
    L_ += [f"  {t}" for t in R["todo"]] or ["  none"]
    if R["installed"] or R["textures_retired"]:
        L_.append("Art changes are visible after the next game restart (the engine does not hot-swap textures).")
    return "\n".join(L_)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decisions")
    ap.add_argument("--apply", action="store_true", help="do it (default: dry run, prints the plan)")
    ap.add_argument("--dry-run", action="store_true", help="the default; accepted for clarity")
    ap.add_argument("--hold", action="append", default=[], help="skip rows whose key contains this (repeatable)")
    ap.add_argument("--mark-done", action="append", default=[], help="record a row's note as enacted by hand")
    ap.add_argument("--evidence", default="", help="with --mark-done: the commit/file that did it")
    ap.add_argument("--ask", choices=("rename", "describe", "size", "move", "noncanon", "flipbook"),
                    help="with --mark-done: record that row's schema-2 ask of this kind as done (not its note)")
    ap.add_argument("--no-deploy", action="store_true")
    a = ap.parse_args(argv)
    if a.apply and a.dry_run:
        ap.error("--apply and --dry-run together")
    R = enact(Path(a.decisions), apply=a.apply, holds=a.hold, mark_done=a.mark_done, no_deploy=a.no_deploy,
              done_evidence=a.evidence, ask=a.ask)
    print(report(R))
    if a.apply and (R.get("installed") or R.get("textures_retired")):
        import sheet_freshness as FR        # the install-side hook: every sheet this enact just made stale, named
        FR.after_install(None, out=sys.stdout)
    return 0 if R.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
