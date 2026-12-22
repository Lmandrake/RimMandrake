#!/usr/bin/env python3
"""canon_check_labelset.py — owner-labelled graded renders for validating canon_check modes.
Join: owner ruling target.shas / rejected.sha  ->  the sha of each graded manifest's render: the art ledger's `artpipe`
variant event of that job, else the sha256 of the PNG in _artsrc. The scratch folder is reaped, so most renders are only in
the ledger and its store (2026-12-22: 248 of 3787 graded renders were still in _artsrc, and the old join found 0 labels).
Each row's `png` is a file that exists: the scratch PNG, or the ledger store's copy of the same sha.
Labels: keep -> 'keep'; redo|reject (incl. `rejected` events) -> 'reject'. Prints a JSON list to stdout."""
import hashlib, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

EV = common.REPO_ROOT / "infrastructure/state/art/events"
sys.path.insert(0, str(HERE.parent / "art"))
import artledger as _AL  # noqa: E402  (shard_files: archives + live tail, rotation-safe)


DESC_ONLY = re.compile(r"regenerate the description to match the appearance", re.I)


def owner_labels() -> dict:
    """sha -> (label, said, conflicted). A real reject event beats a keep (14 of the 23 rejects were ALSO keep-ruled in a sheet, so they carry conflicted=True
    and must be reported as a separate stratum). Rejects that only say "regenerate the description to match the
    appearance" keep the ART and count as neither."""
    seen = {}
    for f in _AL.shard_files(EV):
        if f.name.split(".")[0] not in ("BENCH", "FOUNDRY"):
            continue
        for l in f.read_text().splitlines():
            e = json.loads(l)
            if e.get("by") != "owner":
                continue
            v = e.get("verdict")
            if e.get("type") == "rejected" and v in ("redo", "reject"):
                shas = [e["sha"]]
            elif e.get("type") == "ruling" and e.get("trust") in ("ruled", "flawed-sheet") and v in ("keep", "redo", "reject"):
                t = e.get("target") or {}
                shas = (t.get("shas") or []) + ([t["sha"]] if t.get("sha") else [])
            else:
                continue
            for sh in shas:
                seen.setdefault(sh, []).append((e.get("ts", ""), "keep" if v == "keep" else "reject", e.get("said") or e.get("note") or ""))
    out = {}
    for sh, l in seen.items():
        rej = [x for x in l if x[1] == "reject" and not DESC_ONLY.search(x[2])]
        if rej:  # any real reject wins; `conflicted` marks a sha the owner ALSO keep-ruled (usually earlier or later in the same sheet)
            out[sh] = ("reject", max(rej)[2], any(x[1] == "keep" for x in l))
        elif any(x[1] == "keep" for x in l):
            out[sh] = ("keep", max(l)[2], False)
    return out


def ledger_shas() -> dict:
    """artpipe job id -> the sha of its render, from the art ledger's `artpipe` variant events."""
    out = {}
    for f in _AL.shard_files(EV):
        for l in f.read_text().splitlines():
            if '"artpipe"' not in l:
                continue
            e = json.loads(l)
            m = re.fullmatch(r"_artsrc/([^/]+)/([^/]+)\.png", str(e.get("loc") or "")) if e.get("kind") == "artpipe" else None
            if m and m.group(1) == m.group(2):
                out[m.group(1)] = e["sha"]
    return out


def build() -> list:
    lab, known = owner_labels(), ledger_shas()
    out = []
    for mp in sorted(common.DEFAULT_DONE.glob("*.manifest.json")):
        try:
            m = json.loads(mp.read_text())
        except ValueError:
            continue
        cc = m.get("canon_check") if isinstance(m.get("canon_check"), dict) else {}
        if cc.get("status") != "graded":
            continue
        jid = mp.name[:-len(".manifest.json")]
        png = common.DEFAULT_ARTSRC / jid / f"{jid}.png"
        sha = known.get(jid) or (hashlib.sha256(png.read_bytes()).hexdigest() if png.is_file() else None)
        if sha in lab:
            if not png.is_file():
                png = _AL.store_path(sha)
                if not png.is_file():
                    continue
            out.append({"id": jid, "label": lab[sha][0], "owner_said": lab[sha][1][:200], "sha": sha, "conflicted": lab[sha][2],
                        "v1": cc["verdict"], "v1_model": cc.get("model"), "png": str(png), "slug": cc.get("slug"), "kind": cc.get("kind")})
    return out


if __name__ == "__main__":
    print(json.dumps(build(), indent=1))
