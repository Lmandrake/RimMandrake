#!/usr/bin/env python3
"""canon_check_validate.py — the stored verdicts, and new grades by today's judge (canon_check v1 or v2), over an
owner-labelled set; resumable.

    python3 canon_check_validate.py plan  [--keeps N] [--rejects N] [--seed S]   write the frozen sample to <out>/set.json
    python3 canon_check_validate.py run   --split tune|held|all [--mode v1|v2] [--limit N] [-j N]
                                                                       grade, append to results_<mode>.jsonl
    python3 canon_check_validate.py table                              against his labels, per split, and against the stored
                                                                       verdicts, picture by picture

The stored verdicts were graded by Codex (GPT) until 2026-12-22; `v1` and `v2` here are the picture judge of
picture_judge.py (Gemini, then Claude). Nothing here asks Codex.

Split is by SUBJECT (slug, else job-id stem) so near-duplicate renders never straddle tune/held. Rejects: tune
subjects are fixed below (chosen before any v2 run, <= half of the rejects); everything else is held-out.
The stored numbers are the verdicts already in each manifest (same v1 prompt) — not re-spent."""
from __future__ import annotations
import argparse, hashlib, json, random, re, sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import canon_check, canon_check_labelset, common  # noqa: E402

OUT = common.REPO_ROOT / "Transient" / "canon_check_v2"
TUNE_REJECT_SUBJECTS = {"eopie", "iriaz", "worrt", "skennet"}


def subject_of(x: dict) -> str:
    if x.get("slug"):
        return x["slug"]
    return re.sub(r"_(redo|master|v\d+|north|south|east|west|fly).*$", "", x["id"].replace("webwork_", ""))


def split_of(x: dict) -> str:
    sub = subject_of(x)
    if x["label"] == "reject":
        return "tune" if sub in TUNE_REJECT_SUBJECTS else "held"
    return "tune" if int(hashlib.md5(sub.encode()).hexdigest(), 16) % 2 == 0 else "held"


def plan(keeps: int, seed: int, rejects: int | None = None):
    OUT.mkdir(parents=True, exist_ok=True)
    allx = canon_check_labelset.build()
    for x in allx:
        x["subject"] = subject_of(x)
        x["split"] = split_of(x)
    rej = [x for x in allx if x["label"] == "reject"]
    kfail = [x for x in allx if x["label"] == "keep" and x["v1"] == "FAIL"]
    kpass = [x for x in allx if x["label"] == "keep" and x["v1"] == "PASS"]
    rnd = random.Random(seed)
    if rejects is not None:             # a small sample: one render per subject, never one species many times
        rnd.shuffle(rej)
        first = {}
        for x in rej:
            first.setdefault(x["subject"], x)
        rej = list(first.values())[:rejects]
        rnd.shuffle(kfail)
        kfail = kfail[:keeps // 2]
    rest = max(0, keeps - len(kfail))
    # stratified: half canon-kind half owner-kind, one render per subject first so the sample is not one species
    pick = []
    for kind in ("canon", "owner"):
        pool = [x for x in kpass if x["kind"] == kind]
        rnd.shuffle(pool)
        seen, out = set(), []
        for x in pool:
            if x["subject"] not in seen:
                seen.add(x["subject"]); out.append(x)
        pick += out[: rest // 2]
    sel = rej + kfail + pick
    json.dump(sel, open(OUT / "set.json", "w"), indent=1)
    print(Counter((x["split"], x["label"], x["v1"]) for x in sel))


def run(split: str, limit: int | None, jobs: int, mode: str = "v2"):
    sel = [x for x in json.load(open(OUT / "set.json")) if split in ("all", x["split"])]
    resf = OUT / f"results_{mode}.jsonl"
    done = {json.loads(l)["id"] for l in resf.read_text().splitlines()} if resf.is_file() else set()
    todo = [x for x in sel if x["id"] not in done][: limit or None]
    def one(x):
        job = json.loads((common.DEFAULT_DONE / f"{x['id']}.json").read_text())
        spec = canon_check.gather(job)
        png = Path(x.get("png") or common.DEFAULT_ARTSRC / x["id"] / f"{x['id']}.png")
        try:
            r = canon_check.grade(png, spec, mode=mode)
            return {"id": x["id"], "verdict": r["verdict"], "score": r["score"], "gate_failed": r.get("gate_failed"),
                    "judge": r.get("judge"), "model": r.get("model"),
                    "fails": [l["line"][:90] + " :: " + l["reason"][:140] for l in r["lines"] if l["verdict"] == "fail"],
                    "descr": r.get("descriptions")}
        except Exception as exc:  # noqa: BLE001
            return {"id": x["id"], "error": f"{type(exc).__name__}: {exc}"[:300]}
    with ThreadPoolExecutor(max_workers=jobs) as ex, open(resf, "a") as f:
        for rec in ex.map(one, todo):
            f.write(json.dumps(rec) + "\n"); f.flush()
            print(rec["id"], rec.get("verdict") or rec.get("error"), flush=True)


def table():
    sel = {x["id"]: x for x in json.load(open(OUT / "set.json"))}
    new = {}
    for mode in canon_check.MODES:
        p = OUT / f"results_{mode}.jsonl"
        if p.is_file():
            new[mode] = {r["id"]: r for r in map(json.loads, p.read_text().splitlines())}
    for split in ("tune", "held", "all"):
        for ver in ("stored", *new):
            c = Counter(); err = 0; judges = Counter()
            for x in sel.values():
                if split != "all" and x["split"] != split:
                    continue
                if ver == "stored":
                    v = x["v1"]
                    judges[x.get("v1_model") or "unknown"] += 1
                else:
                    r = new[ver].get(x["id"])
                    if r is None:
                        continue
                    if "error" in r:
                        err += 1; continue
                    v = r["verdict"]
                    judges[r.get("model") or "unknown"] += 1
                c[(x["label"], v)] += 1
            nr, nk = (c[(lab, "PASS")] + c[(lab, "FAIL")] for lab in ("reject", "keep"))
            print(f"{split:5} {ver:6}: rejects caught {c[('reject','FAIL')]}/{nr}  keeps wrongly failed {c[('keep','FAIL')]}/{nk}"
                  f"  UNGRADED {c[('reject','UNGRADED')] + c[('keep','UNGRADED')]}  did not run {err}  by {dict(judges)}")
    for ver, rows in new.items():
        both = [(sel[i], r) for i, r in rows.items() if i in sel and "error" not in r]
        same = sum(x["v1"] == r["verdict"] for x, r in both)
        print(f"{ver} and the stored verdict agree on {same}/{len(both)} pictures; "
              + ", ".join(f"stored {a} new {b}: {n}" for (a, b), n in
                          sorted(Counter((x["v1"], r["verdict"]) for x, r in both).items())))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "run", "table"])
    ap.add_argument("--keeps", type=int, default=37); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--rejects", type=int, help="at most N rejected pictures, one per subject (default: all)")
    ap.add_argument("--split", default="all", choices=("tune", "held", "all")); ap.add_argument("--limit", type=int); ap.add_argument("-j", type=int, default=2)
    ap.add_argument("--mode", default="v2")
    a = ap.parse_args()
    {"plan": lambda: plan(a.keeps, a.seed, a.rejects), "run": lambda: run(a.split, a.limit, a.j, a.mode), "table": table}[a.cmd]()
